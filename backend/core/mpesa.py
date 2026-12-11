"""M-Pesa Express (STK Push) for lead payments.

A representative asks for a payment prompt on the customer's phone. The server keeps a pending MpesaPayment and asks
Safaricom to send the prompt. Money is recorded as a Payment only after Safaricom's STK query confirms that the request
succeeded. Safaricom's callback is not signed, so it is a signal to ask Safaricom, never proof of payment.
"""
import base64
import datetime
import logging
import re
from decimal import Decimal, InvalidOperation

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from . import services
from .models import Comment, Lead, MpesaPayment, Payment

log = logging.getLogger(__name__)

HOSTS = {"sandbox": "https://sandbox.safaricom.co.ke", "production": "https://api.safaricom.co.ke"}
REQUEST_TIMEOUT = 30
CANCELLED_ON_PHONE = 1032
STILL_PROCESSING = 4999  # Daraja's STK query answers this while the payment is being finalised: not a failure
CHECK_AFTER = datetime.timedelta(seconds=10)  # give the customer a moment before asking Safaricom for the answer
REVIEW_AFTER = datetime.timedelta(minutes=15)  # no final answer by then: a person checks the M-Pesa statement
REQUIRED_SETTINGS = ("CONSUMER_KEY", "CONSUMER_SECRET", "SHORTCODE", "PASSKEY", "CALLBACK_URL")
UNREACHABLE = "Could not reach M-Pesa. Try again in a moment."
_token = {"value": None, "expires_at": None}


class MpesaError(Exception):
    """Safaricom could not be reached, or answered with something unusable."""


class MpesaNotConfigured(Exception):
    """The MPESA_ settings are missing."""


def config():
    return settings.MPESA


def base_url():
    return HOSTS[config()["ENVIRONMENT"]]


def is_configured():
    return config()["ENVIRONMENT"] in HOSTS and all(config()[key] for key in REQUIRED_SETTINGS)


def normalize_phone(raw):
    """Turns 0712 345 678, +254 712 345 678 or 712345678 into 254712345678."""
    digits = re.sub(r"\D", "", str(raw or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 10 and digits.startswith("0"):
        digits = "254" + digits[1:]
    elif len(digits) == 9:
        digits = "254" + digits
    if not re.fullmatch(r"254[17]\d{8}", digits):
        raise ValueError("Enter a Safaricom mobile number, for example 0712 345 678.")
    return digits


def whole_shillings(raw):
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Enter the amount in whole shillings.")
    if not amount.is_finite() or amount != amount.to_integral_value() or amount < 1:
        raise ValueError("Enter the amount in whole shillings, at least KES 1.")
    return int(amount)


def _kes(value):
    return f"KES {services.money(value):,.2f}"


def _decimal_or_none(value):
    try:
        return Decimal(str(value)) if value is not None else None
    except InvalidOperation:
        return None


def access_token():
    now = timezone.now()
    if _token["value"] and _token["expires_at"] > now:
        return _token["value"]
    credentials = base64.b64encode(f"{config()['CONSUMER_KEY']}:{config()['CONSUMER_SECRET']}".encode()).decode()
    try:
        response = requests.get(f"{base_url()}/oauth/v1/generate", params={"grant_type": "client_credentials"},
                                headers={"Authorization": f"Basic {credentials}"}, timeout=REQUEST_TIMEOUT)
        body = response.json()
        token = body["access_token"]
        lifetime = int(body.get("expires_in", 3599))
    except (requests.RequestException, ValueError, KeyError) as error:
        detail = getattr(locals().get("response"), "text", "")[:300]
        log.error("M-Pesa token request failed (%s): %s %s", base_url(), error, detail)
        raise MpesaError(UNREACHABLE) from error
    _token.update(value=token, expires_at=now + datetime.timedelta(seconds=lifetime - 60))
    return token


def _post(path, payload):
    try:
        response = requests.post(f"{base_url()}{path}", json=payload,
                                 headers={"Authorization": f"Bearer {access_token()}"}, timeout=REQUEST_TIMEOUT)
        body = response.json()
    except (requests.RequestException, ValueError) as error:
        log.error("M-Pesa request to %s failed: %s", path, error)
        raise MpesaError(UNREACHABLE) from error
    still_with_customer = isinstance(body, dict) and body.get("errorCode") == "500.001.1001"  # normal while the PIN is awaited
    if isinstance(body, dict) and not still_with_customer and (body.get("errorCode") or str(body.get("ResponseCode", "0")) != "0"):
        log.warning("M-Pesa %s answered: %s", path, body)
    return body


def _timestamp():
    return timezone.localtime().strftime("%Y%m%d%H%M%S")


def _password(timestamp):
    """Safaricom's password: shortcode, passkey and timestamp, base64 encoded."""
    return base64.b64encode(f"{config()['SHORTCODE']}{config()['PASSKEY']}{timestamp}".encode()).decode()


def send_prompt(lead, phone, amount):
    stamp = _timestamp()
    return _post("/mpesa/stkpush/v1/processrequest", {
        "BusinessShortCode": config()["SHORTCODE"], "Password": _password(stamp), "Timestamp": stamp,
        "TransactionType": config()["TRANSACTION_TYPE"], "Amount": amount, "PartyA": phone,
        "PartyB": config()["SHORTCODE"], "PhoneNumber": phone, "CallBackURL": config()["CALLBACK_URL"],
        "AccountReference": f"LD{lead.pk}"[:12], "TransactionDesc": "Lead payment",
    })


def query_prompt(checkout_request_id):
    stamp = _timestamp()
    return _post("/mpesa/stkpushquery/v1/query", {
        "BusinessShortCode": config()["SHORTCODE"], "Password": _password(stamp), "Timestamp": stamp,
        "CheckoutRequestID": checkout_request_id,
    })


def _finish(prompt, status, message=None):
    prompt.status = status
    if message is not None:
        prompt.result_desc = str(message)[:255]
    prompt.completed_at = timezone.now()
    prompt.save()


def start_payment(lead, user, phone_raw, amount_raw):
    """Reserves a pending request for the lead, then asks Safaricom to send the prompt. Raises ValueError for anything the
    representative can correct, MpesaError when Safaricom cannot be reached, MpesaNotConfigured without settings."""
    if not is_configured():
        raise MpesaNotConfigured()
    phone = normalize_phone(phone_raw)
    amount = whole_shillings(amount_raw)
    with transaction.atomic():
        lead = Lead.objects.select_for_update().get(pk=lead.pk)
        if lead.is_locked:
            raise ValueError("Closed leads cannot take payments.")
        balance = lead.balance
        if balance <= 0:
            raise ValueError("Nothing is owed on this lead.")
        if amount > int(balance):
            raise ValueError(f"The amount is more than the balance of {_kes(balance)}.")
        if lead.mpesa_requests.filter(status=MpesaPayment.Status.PENDING).exists():
            raise ValueError("A payment prompt for this lead is still waiting for the customer. Wait for it to finish first.")
        prompt = MpesaPayment.objects.create(lead=lead, requested_by=user, phone=phone, amount=amount)
    try:
        answer = send_prompt(lead, phone, amount)
    except MpesaError:
        _finish(prompt, MpesaPayment.Status.REVIEW,
                "No answer from M-Pesa. Check the M-Pesa statement before asking the customer to pay again.")
        raise
    if str(answer.get("ResponseCode")) != "0":
        message = answer.get("errorMessage") or answer.get("ResponseDescription") or "M-Pesa did not accept the request."
        _finish(prompt, MpesaPayment.Status.FAILED, message)
        raise ValueError(message)
    prompt.merchant_request_id = answer.get("MerchantRequestID", "")
    prompt.checkout_request_id = answer.get("CheckoutRequestID")
    prompt.save()
    return prompt


def _capture(prompt, description):
    """Records the money as a Payment. Only the amount Safaricom reports as charged counts; a difference goes to a person."""
    if prompt.callback_amount is not None and prompt.callback_amount != prompt.amount:
        _finish(prompt, MpesaPayment.Status.REVIEW,
                f"Safaricom reported {_kes(prompt.callback_amount)} for a request of {_kes(prompt.amount)}. Check the M-Pesa statement.")
        return
    # The conditional update lets only one check win the race when the callback and a status check arrive together.
    claimed = MpesaPayment.objects.filter(pk=prompt.pk, status=MpesaPayment.Status.PENDING).update(
        status=MpesaPayment.Status.SUCCEEDED)
    if not claimed:
        prompt.refresh_from_db()
        return
    payment = Payment.objects.create(lead=prompt.lead, amount=prompt.amount, paid_on=timezone.localdate(),
                                     method=Payment.Method.MPESA, reference=(prompt.mpesa_receipt or prompt.checkout_request_id)[:60],
                                     recorded_by=prompt.requested_by)
    MpesaPayment.objects.filter(pk=prompt.pk).update(payment=payment, result_code=prompt.result_code,
                                                     result_desc=str(description)[:255], completed_at=timezone.now())
    prompt.refresh_from_db()
    lead = prompt.lead
    owed = lead.balance
    receipt = prompt.mpesa_receipt or "to follow"
    outcome = f"Balance still owed: {_kes(owed)}." if owed > 0 else "Balance cleared."
    services.record(lead, prompt.requested_by, Comment.Kind.PAYMENT,
                    f"M-Pesa payment of {_kes(prompt.amount)} from {prompt.phone} received (receipt {receipt}). {outcome}")
    services.touch(lead, prompt.requested_by)


def reconcile(prompt):
    """Asks Safaricom for the final answer on a pending request and records it. Safe to call repeatedly."""
    with transaction.atomic():
        prompt = MpesaPayment.objects.select_for_update().select_related("lead", "requested_by").get(pk=prompt.pk)
        if prompt.status != MpesaPayment.Status.PENDING or not prompt.checkout_request_id:
            return prompt
        try:
            answer = query_prompt(prompt.checkout_request_id)
        except MpesaError:
            log.warning("M-Pesa status check failed for request %s", prompt.pk)
            answer = {}
        try:
            code = int(answer["ResultCode"])
            if code == STILL_PROCESSING:
                raise ValueError("still processing")
        except (KeyError, TypeError, ValueError):
            # Still with the customer (500.001.1001), still being processed (4999), or no usable answer yet.
            if timezone.now() - prompt.created_at > REVIEW_AFTER:
                _finish(prompt, MpesaPayment.Status.REVIEW,
                        "No final answer from M-Pesa. Check the M-Pesa statement before asking the customer to pay again.")
            return prompt
        prompt.result_code = str(code)
        if code == 0:
            _capture(prompt, answer.get("ResultDesc", ""))
            prompt.refresh_from_db()
        elif code == CANCELLED_ON_PHONE:
            _finish(prompt, MpesaPayment.Status.CANCELLED, answer.get("ResultDesc"))
        else:
            _finish(prompt, MpesaPayment.Status.FAILED, answer.get("ResultDesc"))
        return prompt


def resend(prompt, user):
    """Sends the same amount to the same phone again, for a prompt that did not end in a payment (for example the customer
    pressed Cancel by mistake). Safaricom is asked first, so nothing is sent while the first prompt could still be paid or
    when it already was. Raises ValueError with a message the representative can act on."""
    if prompt.lead.mpesa_requests.filter(created_at__gt=prompt.created_at).exists():
        raise ValueError("A newer prompt has been sent for this lead. Use the latest one.")
    prompt = reconcile(prompt)
    if prompt.status == MpesaPayment.Status.PENDING:
        raise ValueError("The customer has not answered the first prompt yet. If they cancelled it, wait a few seconds and "
                         "press Refresh, then send again. Otherwise wait about a minute for it to expire.")
    if prompt.status == MpesaPayment.Status.SUCCEEDED:
        raise ValueError("This prompt was already paid, so there is nothing to send again.")
    if prompt.status == MpesaPayment.Status.REVIEW:
        raise ValueError("This prompt needs checking against the M-Pesa statement before another one is sent.")
    return start_payment(prompt.lead, user, prompt.phone, prompt.amount)


def handle_callback(payload):
    """Safaricom's callback. It records the receipt and amount it reports, then asks Safaricom for the answer."""
    if not isinstance(payload, dict):
        return
    result = (payload.get("Body") or {}).get("stkCallback") or {}
    checkout_id = result.get("CheckoutRequestID")
    if not checkout_id:
        return
    metadata = result.get("CallbackMetadata") or {}
    items = {item.get("Name"): item.get("Value") for item in metadata.get("Item", [])}
    with transaction.atomic():
        prompt = MpesaPayment.objects.select_for_update().filter(
            checkout_request_id=checkout_id, status=MpesaPayment.Status.PENDING).first()
        if prompt is None:
            return
        prompt.callback_amount = _decimal_or_none(items.get("Amount"))
        prompt.mpesa_receipt = str(items.get("MpesaReceiptNumber") or "")[:40]
        prompt.save()
    reconcile(prompt)
