import base64
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from . import mpesa
from .models import MpesaPayment
from .tests import Base

CONFIG = {
    "ENVIRONMENT": "sandbox", "CONSUMER_KEY": "key", "CONSUMER_SECRET": "secret", "SHORTCODE": "174379",
    "PASSKEY": "passkey", "CALLBACK_URL": "https://example.test/api/mpesa/callback/",
    "TRANSACTION_TYPE": "CustomerPayBillOnline",
}
PUSH_ACCEPTED = {"MerchantRequestID": "merchant-1", "CheckoutRequestID": "ws_CO_1", "ResponseCode": "0",
                 "CustomerMessage": "Success. Request accepted for processing"}
SUCCESS = {"ResponseCode": "0", "ResultCode": "0", "ResultDesc": "The service request is processed successfully."}
CANCELLED = {"ResultCode": "1032", "ResultDesc": "Request cancelled by user"}
SECOND_PUSH = {**PUSH_ACCEPTED, "MerchantRequestID": "merchant-2", "CheckoutRequestID": "ws_CO_2"}
STILL_PROCESSING = {"ResponseCode": "0", "ResultCode": "4999", "ResultDesc": "The transaction is still under processing"}
PROCESSING = {"requestId": "req-1", "errorCode": "500.001.1001", "errorMessage": "The transaction is being processed"}


def token_response():
    return mock.Mock(json=mock.Mock(return_value={"access_token": "token", "expires_in": "3599"}))


def body_response(body):
    return mock.Mock(json=mock.Mock(return_value=body))


def daraja_token():
    return mock.patch("core.mpesa.requests.get", return_value=token_response())


def daraja_answer(body):
    return mock.patch("core.mpesa.requests.post", return_value=body_response(body))


@override_settings(MPESA=CONFIG)
class MpesaPaymentTests(Base):
    def setUp(self):
        super().setUp()
        mpesa._token.update(value=None, expires_at=None)
        self.lead = self.create(self.a)  # KES 2,000 owed

    def prompt(self, amount=2000, phone="0712345678", user=None):
        self.api.force_authenticate(user or self.a)
        with daraja_token(), daraja_answer(PUSH_ACCEPTED):
            return self.api.post(f"/api/leads/{self.lead.pk}/mpesa/", {"phone": phone, "amount": amount}, format="json")

    def status_later(self, prompt_id, answer):
        """Asks for the status once the first seconds have passed, the way the open window does."""
        MpesaPayment.objects.filter(pk=prompt_id).update(created_at=timezone.now() - timedelta(minutes=1))
        self.api.force_authenticate(self.a)
        with daraja_token(), daraja_answer(answer):
            return self.api.get(f"/api/leads/{self.lead.pk}/mpesa/{prompt_id}/")

    def callback(self, checkout="ws_CO_1", result_code=0, amount=2000, receipt="QWE12ABC", answer=None):
        stk = {"MerchantRequestID": "merchant-1", "CheckoutRequestID": checkout, "ResultCode": result_code,
               "ResultDesc": "The service request is processed successfully."}
        if result_code == 0:
            stk["CallbackMetadata"] = {"Item": [{"Name": "Amount", "Value": amount},
                                                {"Name": "MpesaReceiptNumber", "Value": receipt},
                                                {"Name": "PhoneNumber", "Value": 254712345678}]}
        self.api.force_authenticate(None)
        with daraja_token(), daraja_answer(answer or {}):
            return self.api.post("/api/mpesa/callback/", {"Body": {"stkCallback": stk}}, format="json")

    def test_phone_numbers_are_normalised_to_the_wallet_format(self):
        self.assertEqual(mpesa.normalize_phone("0712 345 678"), "254712345678")
        self.assertEqual(mpesa.normalize_phone("+254 110 000 111"), "254110000111")
        self.assertEqual(mpesa.normalize_phone("712345678"), "254712345678")
        for bad in ("12345", "0212345678", ""):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mpesa.normalize_phone(bad)

    def test_rep_sends_the_prompt_for_the_amount_and_phone_given(self):
        self.api.force_authenticate(self.a)
        with daraja_token(), daraja_answer(PUSH_ACCEPTED) as post:
            r = self.api.post(f"/api/leads/{self.lead.pk}/mpesa/", {"phone": "0712 345 678", "amount": 2000}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        payload = post.call_args.kwargs["json"]
        self.assertEqual((payload["Amount"], payload["PhoneNumber"], payload["PartyA"]), (2000, "254712345678", "254712345678"))
        self.assertEqual(payload["CallBackURL"], CONFIG["CALLBACK_URL"])
        self.assertEqual(base64.b64decode(payload["Password"]).decode(),
                         f"{CONFIG['SHORTCODE']}{CONFIG['PASSKEY']}{payload['Timestamp']}")
        prompt = MpesaPayment.objects.get()
        self.assertEqual((prompt.status, prompt.checkout_request_id, prompt.amount), ("pending", "ws_CO_1", Decimal("2000")))

    def test_amount_must_be_whole_shillings_within_the_balance(self):
        for amount in (2500, "10.5", 0):
            with self.subTest(amount=amount):
                self.assertEqual(self.prompt(amount=amount).status_code, 400)
        self.assertFalse(MpesaPayment.objects.exists())

    def test_only_one_prompt_waits_at_a_time(self):
        self.assertEqual(self.prompt().status_code, 201)
        second = self.prompt(amount=500)
        self.assertEqual(second.status_code, 400)
        self.assertIn("still waiting", second.data["detail"])

    def test_managers_and_closed_leads_cannot_request_a_prompt(self):
        self.assertEqual(self.prompt(user=self.manager).status_code, 403)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.move(self.a, self.lead, "cancelled", "Withdrew").status_code, 200)
        self.assertEqual(self.prompt().status_code, 403)

    def test_missing_settings_are_reported_clearly(self):
        with self.settings(MPESA={**CONFIG, "PASSKEY": ""}):
            r = self.prompt()
        self.assertEqual(r.status_code, 503)
        self.assertIn("MPESA_", r.data["detail"])

    def test_safaricom_confirmation_records_the_payment_once(self):
        prompt_id = self.prompt().data["id"]
        r = self.status_later(prompt_id, SUCCESS)
        self.assertEqual(r.data["status"], "succeeded")
        payment = self.lead.payments.get()
        self.assertEqual((payment.amount, payment.method, payment.reference), (Decimal("2000"), "mpesa", "ws_CO_1"))
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.balance, 0)
        self.assertIn("Balance cleared", self.lead.comments.last().text)
        self.status_later(prompt_id, SUCCESS)
        self.assertEqual(self.lead.payments.count(), 1)

    def test_callback_records_the_receipt_and_repeats_change_nothing(self):
        self.prompt()
        self.assertEqual(self.callback(answer=SUCCESS).data["ResultCode"], 0)
        self.assertEqual(self.lead.payments.get().reference, "QWE12ABC")
        self.assertEqual(self.callback(answer=SUCCESS).status_code, 200)
        self.assertEqual(self.lead.payments.count(), 1)

    def test_a_prompt_cancelled_on_the_phone_records_no_payment(self):
        prompt_id = self.prompt().data["id"]
        self.callback(result_code=1032, answer=CANCELLED)
        self.assertEqual(MpesaPayment.objects.get(pk=prompt_id).status, "cancelled")
        self.assertFalse(self.lead.payments.exists())

    def test_a_prompt_still_with_the_customer_stays_pending(self):
        prompt_id = self.prompt().data["id"]
        self.assertEqual(self.status_later(prompt_id, PROCESSING).data["status"], "pending")
        self.assertFalse(self.lead.payments.exists())

    def test_result_4999_means_still_processing_not_failed(self):
        prompt_id = self.prompt().data["id"]
        self.assertEqual(self.status_later(prompt_id, STILL_PROCESSING).data["status"], "pending")
        self.assertFalse(self.lead.payments.exists())
        self.assertEqual(self.status_later(prompt_id, SUCCESS).data["status"], "succeeded")
        self.assertEqual(self.lead.payments.count(), 1)

    def test_a_different_amount_from_safaricom_goes_to_review(self):
        prompt_id = self.prompt().data["id"]
        self.callback(amount=1500, answer=SUCCESS)
        self.assertEqual(MpesaPayment.objects.get(pk=prompt_id).status, "review")
        self.assertFalse(self.lead.payments.exists())

    def test_a_callback_for_an_unknown_request_is_accepted_quietly(self):
        self.assertEqual(self.callback(checkout="ws_CO_unknown", answer=SUCCESS).status_code, 200)
        self.assertFalse(self.lead.payments.exists())

    def test_won_needs_no_second_entry_once_mpesa_has_paid_the_balance(self):
        prompt_id = self.prompt().data["id"]
        self.status_later(prompt_id, SUCCESS)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.move(self.a, self.lead, "completed", "Paid by M-Pesa").status_code, 200)
        self.lead.refresh_from_db()
        self.assertEqual(self.lead.status, "completed")

    def test_partially_won_is_set_once_a_deposit_has_come_in_by_mpesa(self):
        prompt_id = self.prompt(amount=500).data["id"]
        self.status_later(prompt_id, SUCCESS)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.move(self.a, self.lead, "partially_won", "Deposit paid").status_code, 200)
        self.lead.refresh_from_db()
        self.assertEqual((self.lead.status, self.lead.balance), ("partially_won", Decimal("1500.00")))

    def refresh(self, prompt_id, answer):
        """The Refresh button: asks right away, even inside the first seconds."""
        self.api.force_authenticate(self.a)
        with daraja_token(), daraja_answer(answer):
            return self.api.get(f"/api/leads/{self.lead.pk}/mpesa/{prompt_id}/?refresh=1")

    def resend(self, prompt_id, status_answer, push=None, user=None):
        self.api.force_authenticate(user or self.a)
        with daraja_token(), mock.patch("core.mpesa.requests.post", side_effect=[body_response(status_answer), body_response(push or SECOND_PUSH)]):
            return self.api.post(f"/api/leads/{self.lead.pk}/mpesa/{prompt_id}/resend/")

    def test_refresh_asks_safaricom_at_once_and_sees_a_cancel(self):
        prompt_id = self.prompt().data["id"]
        self.api.force_authenticate(self.a)
        with daraja_token(), daraja_answer(CANCELLED) as post:
            plain = self.api.get(f"/api/leads/{self.lead.pk}/mpesa/{prompt_id}/")
        self.assertEqual((plain.data["status"], post.called), ("pending", False))  # inside the first seconds: no question asked
        self.assertEqual(self.refresh(prompt_id, CANCELLED).data["status"], "cancelled")

    def test_a_cancelled_prompt_can_be_sent_again_to_the_same_phone_and_amount(self):
        first = self.prompt(phone="0712345678").data["id"]
        r = self.resend(first, CANCELLED)
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual((r.data["status"], r.data["phone"], r.data["amount"]), ("pending", "254712345678", "2000.00"))
        self.assertEqual(MpesaPayment.objects.get(pk=first).status, "cancelled")
        self.assertEqual(MpesaPayment.objects.count(), 2)
        self.assertFalse(self.lead.payments.exists())

    def test_nothing_is_sent_again_while_the_first_prompt_could_still_be_paid(self):
        first = self.prompt().data["id"]
        r = self.resend(first, PROCESSING)
        self.assertEqual(r.status_code, 400)
        self.assertIn("not answered", r.data["detail"])
        self.assertEqual(MpesaPayment.objects.count(), 1)

    def test_a_prompt_that_was_paid_is_not_sent_again(self):
        first = self.prompt().data["id"]
        r = self.resend(first, SUCCESS)
        self.assertEqual(r.status_code, 400)
        self.assertIn("already paid", r.data["detail"])
        self.assertEqual((self.lead.payments.count(), MpesaPayment.objects.count()), (1, 1))

    def test_resend_is_refused_for_managers(self):
        first = self.prompt().data["id"]
        self.assertEqual(self.resend(first, CANCELLED, user=self.manager).status_code, 403)

    def test_only_the_latest_prompt_can_be_sent_again(self):
        first = self.prompt().data["id"]
        self.assertEqual(self.resend(first, CANCELLED).status_code, 201)
        MpesaPayment.objects.filter(checkout_request_id="ws_CO_2").update(status="cancelled")
        r = self.resend(first, CANCELLED)
        self.assertEqual(r.status_code, 400)
        self.assertIn("newer prompt", r.data["detail"])

