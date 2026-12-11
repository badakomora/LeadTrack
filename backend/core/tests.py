import datetime
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from . import services
from .models import Lead, LeadStrategy, Product, ProductCategory, User

STRONG = "Str0ng-pass-123"


class Base(TestCase):
    def setUp(self):
        self.manager = User.objects.create_superuser("boss", "boss@x.co", "x", first_name="Mary", last_name="Boss")
        self.a = User.objects.create_user("repA", password="x", role="rep", first_name="Alice", last_name="A")
        self.b = User.objects.create_user("repB", password="x", role="rep", first_name="Bob", last_name="B")
        self.award = ProductCategory.objects.create(name="Award")
        self.exhibition = ProductCategory.objects.create(name="Exhibition")
        self.item = ProductCategory.objects.create(name="Item")
        self.p = Product.objects.create(name="Gold Award", category=self.award, unit_price=1000)
        self.p2 = Product.objects.create(name="Booth", category=self.exhibition, unit_price=500)
        self.strategy = LeadStrategy.objects.create(name="LinkedIn")
        self.api = APIClient()

    def payload(self, **kw):
        d = {"company_name": "Acme Ltd", "company_email": "info@acme.co", "company_phone": "+254700000000",
             "industry": "Manufacturing", "contact_name": "Jane Doe", "contact_title": "Marketing Director",
             "contact_email": "jane@acme.co", "strategy": self.strategy.pk,
             "strategy_details": "Connected at a LinkedIn event in March",
             "status": "product_introduced", "comment": "Asked for a proposal",
             "new_items": [{"product": self.p.pk, "quantity": 2}]}
        d.update(kw)
        return d

    def create(self, user, **kw):
        self.api.force_authenticate(user)
        r = self.api.post("/api/leads/", self.payload(**kw), format="json")
        self.assertEqual(r.status_code, 201, r.data)
        return Lead.objects.get(pk=r.data["id"])

    def pay(self, amount, **kw):
        return {"amount": str(amount), "paid_on": timezone.localdate().isoformat(), "method": "mpesa",
                "reference": "QWE123R", **kw}

    def save(self, user, lead, body):
        """One save of an active lead, the way the Comment changes and update button sends it."""
        self.api.force_authenticate(user)
        return self.api.post(f"/api/leads/{lead.pk}/save-changes/", body, format="json")

    def move(self, user, lead, status, comment="progress", payment=None):
        body = {"status": status, "comment": comment}
        if payment is not None:
            body["payment"] = payment
        return self.save(user, lead, body)

    def take_payment(self, user, lead, payment):
        return self.save(user, lead, {"comment": "Payment received", "payment": payment})

    def note(self, user, lead, text):
        return self.save(user, lead, {"comment": text})

    def add_product(self, user, lead, product, quantity=1):
        return self.save(user, lead, {"comment": "Added product", "items": {"add": [{"product": product.pk, "quantity": quantity}]}})

    def change_line(self, user, lead, line, quantity, unit_price=None):
        change = {"item": line.pk, "quantity": quantity, "unit_price": unit_price}
        return self.save(user, lead, {"comment": "Changed product", "items": {"update": [change]}})

    def remove_line(self, user, lead, line):
        return self.save(user, lead, {"comment": "Removed product", "items": {"remove": [line.pk]}})

    def set_splits(self, lead, *rows):
        """Manager sets (representative, percent) shares on a lead through the API."""
        self.api.force_authenticate(self.manager)
        return self.api.post(f"/api/leads/{lead.pk}/commission/",
                             {"splits": [{"rep": rep.pk, "percent": percent} for rep, percent in rows]}, format="json")


class LeadTests(Base):
    def test_new_lead_needs_lead_source_details(self):
        self.api.force_authenticate(self.a)
        r = self.api.post("/api/leads/", self.payload(strategy_details="  "), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("strategy_details", r.data)
        lead = self.create(self.a, strategy_details="Nairobi Trade Fair, 12 March, stand B4")
        self.assertEqual(lead.strategy_details, "Nairobi Trade Fair, 12 March, stand B4")

    def test_rep_creates_lead_with_full_contact_details_and_opening_history(self):
        lead = self.create(self.a)
        self.assertEqual((lead.owner, lead.contact_title), (self.a, "Marketing Director"))
        self.assertEqual(lead.total_value, Decimal("2000.00"))
        first = lead.comments.get()
        self.assertEqual((first.kind, first.author), ("created", self.a))

    def test_only_reps_create_leads(self):
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.post("/api/leads/", self.payload(), format="json").status_code, 403)

    def test_contact_email_and_opening_note_are_required(self):
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post("/api/leads/", self.payload(contact_email=""), format="json").status_code, 400)
        self.assertEqual(self.api.post("/api/leads/", self.payload(comment=""), format="json").status_code, 400)

    def test_duplicate_active_lead_is_blocked_and_named(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.b)
        dup = self.api.post("/api/leads/", self.payload(), format="json")
        self.assertEqual(dup.status_code, 400)
        self.assertIn(lead.reference_id, str(dup.data))

    def test_reps_see_active_leads_and_closed_leads_they_worked_on_only(self):
        c = User.objects.create_user("repC", password="x", role="rep", first_name="Carol", last_name="C")
        lead = self.create(self.a)
        self.note(self.b, lead, "Spoke to the CFO")
        self.assertEqual(self.move(self.a, lead, "cancelled", "Client withdrew").status_code, 200)
        self.api.force_authenticate(self.b)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").status_code, 200)
        self.api.force_authenticate(c)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").status_code, 404)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").status_code, 200)
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").status_code, 200)

    def test_new_lead_starts_as_proposal_shared_only(self):
        self.api.force_authenticate(self.a)
        for status in ("completed", "partially_won", "cancelled"):
            with self.subTest(status=status):
                r = self.api.post("/api/leads/", self.payload(status=status, company_name=f"Co {status}",
                                                              company_email=f"{status}@x.co", contact_email=f"{status}@x.co"), format="json")
                self.assertEqual(r.status_code, 400)
        lead = self.create(self.a, company_name="Fresh", company_email="fresh@x.co", contact_email="fresh@x.co")
        self.assertEqual(lead.status, "product_introduced")

    def test_status_options_keep_current_next_and_lost_then_close_on_partial_win(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.a)
        options = self.api.get(f"/api/leads/{lead.pk}/").data["status_options"]
        self.assertEqual([o["value"] for o in options], ["product_introduced", "partially_won", "completed", "cancelled"])
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.api.force_authenticate(self.b)
        options = self.api.get(f"/api/leads/{lead.pk}/").data["status_options"]
        self.assertEqual([o["value"] for o in options], ["partially_won", "completed"])
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").data["status_options"], [])

    def test_won_and_lost_leads_cannot_go_back_to_proposal_shared(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(2000)).status_code, 200)
        self.assertEqual(self.move(self.a, lead, "product_introduced", "Going back").status_code, 403)

    def test_won_requires_the_full_balance_and_partial_requires_less(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(500)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "partially_won", "Paid all", self.pay(2000)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "partially_won", "Deposit", self.pay(500)).status_code, 200)
        lead.refresh_from_db()
        self.assertEqual((lead.status, lead.payments.get().amount), ("partially_won", Decimal("500.00")))

    def test_payment_details_are_checked(self):
        lead = self.create(self.a)
        tomorrow = (timezone.localdate() + datetime.timedelta(days=1)).isoformat()
        self.assertEqual(self.move(self.a, lead, "completed", "Paid").status_code, 400)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(0)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(2500)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(2000, paid_on=tomorrow)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "completed", "Paid", self.pay(2000, method="barter")).status_code, 400)
        self.assertEqual(lead.payments.count(), 0)

    def test_partially_won_takes_more_payments_until_the_balance_is_cleared(self):
        lead = self.create(self.a)
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.assertEqual(self.take_payment(self.a, lead, self.pay(700)).status_code, 200)
        lead.refresh_from_db()
        self.assertEqual(lead.status, "partially_won")
        self.assertEqual(self.take_payment(self.a, lead, self.pay(900)).status_code, 400)
        r = self.take_payment(self.a, lead, self.pay(800))
        self.assertEqual(r.status_code, 200, r.data)
        lead.refresh_from_db()
        self.assertEqual(lead.status, "completed")
        self.assertIn("Balance cleared", lead.comments.last().text)

    def test_partially_won_cannot_be_lost_once_money_is_received(self):
        lead = self.create(self.a)
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.assertEqual(self.move(self.a, lead, "cancelled", "Changed mind").status_code, 400)

    def test_manager_cannot_take_payments(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.manager, lead, "completed", "Paid", self.pay(2000)).status_code, 403)
        self.assertEqual(self.take_payment(self.manager, lead, self.pay(100)).status_code, 403)

    def test_status_change_needs_a_comment(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.a, lead, "partially_won", "", self.pay(500)).status_code, 400)
        self.assertEqual(self.move(self.a, lead, "partially_won", "Agreed", self.pay(500)).status_code, 200)

    def test_a_lead_needs_a_product_at_creation_and_keeps_one(self):
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post("/api/leads/", self.payload(new_items=[]), format="json").status_code, 400)
        lead = self.create(self.a)
        self.assertEqual(self.remove_line(self.a, lead, lead.items.get()).status_code, 400)

    def test_other_rep_updates_and_history_shows_who_and_which_status(self):
        lead = self.create(self.a)
        self.move(self.b, lead, "partially_won", "Deposit received", self.pay(500))
        self.assertEqual(list(lead.comments.values_list("author__username", "from_status", "to_status")),
                         [("repA", "", "product_introduced"), ("repB", "product_introduced", "partially_won")])

    def test_manager_views_but_cannot_work_leads_and_only_owner_edits_details(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.b)
        self.assertEqual(self.api.patch(f"/api/leads/{lead.pk}/", {"company_name": "Hacked"}, format="json").status_code, 403)
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.patch(f"/api/leads/{lead.pk}/", {"company_name": "Hacked"}, format="json").status_code, 403)

    def test_rep_can_change_only_the_product_lines_they_added(self):
        lead = self.create(self.a)
        line_a = lead.items.get()
        self.assertEqual(self.add_product(self.b, lead, self.p2).status_code, 200)
        line_b = lead.items.get(product=self.p2)
        self.assertEqual(self.change_line(self.b, lead, line_a, 5).status_code, 400)
        self.assertEqual(self.remove_line(self.b, lead, line_a).status_code, 400)
        r = self.change_line(self.b, lead, line_b, 3, "450")
        self.assertEqual(r.status_code, 200, r.data)
        line_b.refresh_from_db()
        self.assertEqual((line_b.quantity, line_b.unit_price), (3, Decimal("450.00")))
        self.assertEqual(self.remove_line(self.b, lead, line_b).status_code, 200)
        self.assertEqual(self.remove_line(self.a, lead, line_a).status_code, 400)

    def test_adding_a_product_to_a_partially_won_lead_raises_the_balance(self):
        lead = self.create(self.a)
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.assertEqual(self.add_product(self.a, lead, self.p2).status_code, 200)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").data["balance"], "2000.00")

    def test_product_lines_cannot_change_once_the_lead_is_closed(self):
        lead = self.create(self.a)
        line = lead.items.get()
        self.assertEqual(self.move(self.a, lead, "cancelled", "Client withdrew").status_code, 200)
        self.assertEqual(self.change_line(self.a, lead, line, 9).status_code, 403)

    def test_manager_filters_leads_by_rep_and_status(self):
        self.create(self.a)
        self.create(self.b, company_name="Beta", company_email="b@beta.co", contact_email="r@beta.co")
        self.api.force_authenticate(self.manager)
        r = self.api.get(f"/api/leads/?rep={self.a.pk}")
        self.assertEqual([x["owner_name"] for x in r.data["results"]], ["Alice A"])
        self.assertEqual(self.api.get("/api/leads/?status=completed").data["count"], 0)


class SaveChangesTests(Base):
    def test_one_save_is_one_history_entry_for_all_its_changes(self):
        lead = self.create(self.a)
        self.assertEqual(self.save(self.b, lead, {"comment": "Booth for the expo",
                                                  "items": {"add": [{"product": self.p2.pk, "quantity": 1}]}}).status_code, 200)
        line = lead.items.get(product=self.p2)
        self.assertEqual(self.save(self.b, lead, {"comment": "Bigger booth",
                                                  "items": {"update": [{"item": line.pk, "quantity": 3, "unit_price": "450"}]}}).status_code, 200)
        entries = list(lead.comments.order_by("id").values_list("kind", "author__username", "text"))
        self.assertEqual(entries[1:], [
            ("product", "repB", "Booth for the expo | Added product: Booth × 1 at 500.00 each."),
            ("product", "repB", "Bigger booth | Changed product Booth from 1 × 500.00 to 3 × 450.00 each."),
        ])

    def test_product_status_and_payment_in_one_save_make_one_status_entry(self):
        lead = self.create(self.a)
        r = self.save(self.a, lead, {"status": "partially_won", "comment": "Deposit agreed", "payment": self.pay(500),
                                     "items": {"add": [{"product": self.p2.pk, "quantity": 1}]}})
        self.assertEqual(r.status_code, 200, r.data)
        lead.refresh_from_db()
        self.assertEqual((lead.status, lead.total_value, lead.amount_paid), ("partially_won", Decimal("2500.00"), Decimal("500.00")))
        entry = lead.comments.last()
        self.assertEqual((entry.kind, entry.from_status, entry.to_status), ("status_change", "product_introduced", "partially_won"))
        self.assertTrue(entry.text.startswith("Deposit agreed | Added product: Booth × 1 at 500.00 each. | Payment of 500.00"))
        self.assertEqual(lead.comments.count(), 2)

    def test_a_refused_save_changes_nothing(self):
        lead = self.create(self.a)
        r = self.save(self.b, lead, {"comment": "Trying", "status": "commissioned",
                                     "items": {"add": [{"product": self.p2.pk, "quantity": 1}]}})
        self.assertEqual(r.status_code, 400)
        lead.refresh_from_db()
        self.assertEqual(lead.items.count(), 1)
        self.assertEqual(lead.comments.count(), 1)

    def test_a_comment_alone_is_a_note(self):
        lead = self.create(self.a)
        self.assertEqual(self.note(self.b, lead, "Called the CFO").status_code, 200)
        self.assertEqual(lead.comments.last().kind, "note")

    def test_a_save_needs_a_comment(self):
        lead = self.create(self.a)
        self.assertEqual(self.save(self.a, lead, {"comment": "  ", "items": {"add": [{"product": self.p2.pk}]}}).status_code, 400)
        self.assertEqual(lead.items.count(), 1)


class QuotationAndWonTests(Base):
    def test_won_lead_becomes_commission_assigned_when_its_commission_is_split(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.a, lead, "completed", "Payment received", self.pay(2000)).status_code, 200)
        lead.refresh_from_db()
        self.assertEqual(lead.status, "completed")
        self.assertEqual(self.set_splits(lead, (self.a, "10")).status_code, 200)
        lead.refresh_from_db()
        self.assertEqual(lead.status, "commissioned")
        self.assertEqual((lead.comments.last().from_status, lead.comments.last().to_status), ("completed", "commissioned"))

    def test_won_with_commission_already_assigned_is_commission_assigned_on_win(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.assertEqual(self.take_payment(self.a, lead, self.pay(1500)).status_code, 200)
        lead.refresh_from_db()
        self.assertEqual(lead.status, "commissioned")
        self.assertIn("Commission was already assigned", lead.comments.last().text)

    def test_commission_assigned_cannot_be_chosen_directly_and_is_closed(self):
        lead = self.create(self.a)
        self.assertEqual(self.move(self.a, lead, "commissioned", "Done").status_code, 400)
        self.move(self.a, lead, "completed", "Paid", self.pay(2000))
        self.set_splits(lead, (self.a, "10"))
        self.assertEqual(self.move(self.a, lead, "product_introduced", "Reopen").status_code, 403)

    def test_quotation_is_available_from_proposal_shared_and_tracks_review(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.a)
        self.assertTrue(self.api.get(f"/api/leads/{lead.pk}/").data["quotation_available"])
        r = self.api.post(f"/api/leads/{lead.pk}/quotation-sent/")
        self.assertEqual(r.status_code, 200, r.data)
        self.assertIsNotNone(r.data["quotation_sent_at"])
        self.assertEqual(lead.comments.last().kind, "quotation")
        self.assertEqual(self.api.post(f"/api/leads/{lead.pk}/quotation-sent/").status_code, 400)
        self.assertEqual(self.add_product(self.a, lead, self.p2).status_code, 200)
        self.api.force_authenticate(self.a)
        self.assertIsNone(self.api.get(f"/api/leads/{lead.pk}/").data["quotation_sent_at"])

    def test_quotation_stays_available_while_partially_won_and_not_after_won(self):
        lead = self.create(self.a)
        self.move(self.a, lead, "partially_won", "Deposit", self.pay(500))
        self.api.force_authenticate(self.a)
        self.assertTrue(self.api.get(f"/api/leads/{lead.pk}/").data["quotation_available"])
        self.take_payment(self.a, lead, self.pay(1500))
        self.api.force_authenticate(self.a)
        self.assertFalse(self.api.get(f"/api/leads/{lead.pk}/").data["quotation_available"])


class CommissionTests(Base):
    def test_manager_splits_commission_between_every_rep_who_worked_the_lead(self):
        lead = self.create(self.a)
        self.note(self.b, lead, "Called the finance team")
        r = self.set_splits(lead, (self.a, "10"), (self.b, "5"))
        self.assertEqual(r.status_code, 200, r.data)
        amounts = {s["rep_name"]: s["amount"] for s in r.data["commission_splits"]}
        self.assertEqual(amounts, {"Alice A": "200.00", "Bob B": "100.00"})
        self.assertEqual(r.data["commission_total"], "300.00")
        self.assertEqual(sorted(r.data["worked_on_ids"]), sorted([self.a.pk, self.b.pk]))

    def test_shares_cannot_add_up_to_more_than_100_percent(self):
        lead = self.create(self.a)
        r = self.set_splits(lead, (self.a, "60"), (self.b, "50"))
        self.assertEqual(r.status_code, 400)
        self.assertIn("100%", str(r.data))
        self.assertFalse(lead.commission_shares.exists())

    def test_rep_not_named_keeps_their_share_and_zero_removes_it(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.set_splits(lead, (self.b, "5"))
        self.assertEqual({s.rep: s.percent for s in lead.commission_shares.all()}, {self.a: Decimal("10.00"), self.b: Decimal("5.00")})
        self.set_splits(lead, (self.a, "0"))
        self.assertEqual([s.rep for s in lead.commission_shares.all()], [self.b])

    def test_only_sales_representatives_can_receive_a_share(self):
        lead = self.create(self.a)
        self.assertEqual(self.set_splits(lead, (self.manager, "10")).status_code, 400)

    def test_rep_cannot_set_commission_and_cannot_see_it(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post(f"/api/leads/{lead.pk}/commission/", {"splits": []}, format="json").status_code, 403)
        r = self.api.get(f"/api/leads/{lead.pk}/")
        for hidden in ("commission_splits", "commission_total", "worked_on_ids", "work_summary"):
            self.assertNotIn(hidden, r.data)
        self.assertNotIn("commission_total", self.api.get("/api/summary/").data)

    def test_rep_cannot_change_commission_through_lead_edit(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.api.force_authenticate(self.a)
        self.api.patch(f"/api/leads/{lead.pk}/", {"commission_splits": [], "commission_total": "0"}, format="json")
        self.assertEqual(lead.commission_shares.get().percent, Decimal("10.00"))

    def test_worked_on_lists_only_reps_who_touched_the_lead(self):
        lead = self.create(self.a)
        self.note(self.b, lead, "Spoke to the CFO")
        self.api.force_authenticate(self.manager)
        r = self.api.get(f"/api/leads/{lead.pk}/")
        self.assertEqual(sorted(r.data["worked_on_ids"]), sorted([self.a.pk, self.b.pk]))

    def test_dashboard_commission_is_manager_only_and_counts_won_leads(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.move(self.a, lead, "completed", "Paid", self.pay(2000))
        s = services.dashboard_summary(self.manager)
        self.assertEqual(s["completed_value"], Decimal("2000.00"))
        self.assertEqual(s["commission_by_rep"][0]["commission"], Decimal("200.00"))
        self.assertNotIn("commission_total", services.dashboard_summary(self.a))


class DashboardTests(Base):
    def test_rep_pipeline_counts_open_work_and_balance_owed(self):
        self.create(self.a)
        partial = self.create(self.a, company_name="Beta", company_email="b@beta.co", contact_email="c@beta.co")
        self.move(self.a, partial, "partially_won", "Deposit", self.pay(500))
        pipeline = services.dashboard_summary(self.a)["pipeline"]
        self.assertEqual(pipeline["active"]["count"], 2)
        self.assertEqual(pipeline["active"]["value"], Decimal("4000.00"))
        self.assertEqual(pipeline["partially_won"]["balance"], Decimal("1500.00"))
        self.assertEqual(pipeline["won"]["count"], 0)

    def test_closing_soon_uses_72_working_hours_and_is_shared_by_all_reps(self):
        deadline = services.closing_deadline()
        today = timezone.localdate()
        within = self.create(self.a, expected_close_date=deadline.isoformat())
        self.create(self.a, company_name="Later", company_email="l@x.co", contact_email="l2@x.co",
                    expected_close_date=(deadline + datetime.timedelta(days=1)).isoformat())
        overdue = self.create(self.a, company_name="Late", company_email="late@x.co", contact_email="late2@x.co",
                              expected_close_date=(today - datetime.timedelta(days=2)).isoformat())
        won = self.create(self.a, company_name="Won", company_email="won@x.co", contact_email="won2@x.co",
                          expected_close_date=deadline.isoformat())
        self.move(self.a, won, "completed", "Paid", self.pay(2000))
        for user in (self.a, self.b):
            closing = services.dashboard_summary(user)["closing_soon"]
            self.assertEqual([c["reference_id"] for c in closing], [overdue.reference_id, within.reference_id])
            self.assertEqual([c["overdue"] for c in closing], [True, False])
        self.assertEqual(services.dashboard_summary(self.b)["closing_before"], deadline.isoformat())

    def test_closed_leads_count_only_for_reps_who_worked_them(self):
        lead = self.create(self.a)
        self.move(self.a, lead, "cancelled", "Client withdrew")
        self.assertEqual(services.dashboard_summary(self.a)["pipeline"]["lost"]["count"], 1)
        self.assertEqual(services.dashboard_summary(self.b)["pipeline"]["lost"]["count"], 0)


class HistoryAndActiveLeadTests(Base):
    def test_removed_product_keeps_its_adder_credited_and_visible_on_closed_leads(self):
        lead = self.create(self.a)
        self.add_product(self.b, lead, self.p2)
        self.assertEqual(self.remove_line(self.b, lead, lead.items.get(product=self.p2)).status_code, 200)
        self.assertEqual(self.move(self.a, lead, "cancelled", "Client withdrew").status_code, 200)
        self.api.force_authenticate(self.b)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").status_code, 200)
        self.api.force_authenticate(self.manager)
        r = self.api.get(f"/api/leads/{lead.pk}/")
        self.assertIn(self.b.pk, r.data["worked_on_ids"])
        summary = {row["rep_name"]: row["activities"] for row in r.data["work_summary"]}
        self.assertEqual(summary, {"Alice A": ["Created lead", "Status changes", "Product lines on lead"],
                                   "Bob B": ["Product changes ×2"]})

    def test_commission_summary_shows_what_each_rep_did(self):
        lead = self.create(self.a)
        self.note(self.b, lead, "Called the CFO")
        self.note(self.b, lead, "Sent the deck")
        self.api.force_authenticate(self.manager)
        summary = {row["rep_name"]: row["activities"] for row in self.api.get(f"/api/leads/{lead.pk}/").data["work_summary"]}
        self.assertEqual(summary, {"Alice A": ["Created lead", "Product lines on lead"], "Bob B": ["Comments ×2"]})

    def test_rep_does_not_see_work_summary(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.a)
        self.assertNotIn("work_summary", self.api.get(f"/api/leads/{lead.pk}/").data)

    def test_every_open_lead_counts_as_active_for_each_rep_and_the_manager(self):
        self.create(self.a)
        pipeline = services.dashboard_summary(self.b)["pipeline"]
        self.assertEqual((pipeline["active"]["count"], pipeline["active"]["worked_count"], pipeline["active"]["value"]),
                         (1, 0, Decimal("0.00")))
        self.assertEqual(services.dashboard_summary(self.manager)["active_leads"], 1)


class CatalogueAndReportTests(Base):
    def test_in_use_product_cannot_be_deleted_and_reps_cannot_edit_products(self):
        self.create(self.a)
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.delete(f"/api/products/{self.p.pk}/").status_code, 400)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post("/api/products/", {"name": "x", "category": self.item.pk, "unit_price": "1"}, format="json").status_code, 403)

    def test_only_managers_add_and_edit_lead_sources(self):
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post("/api/strategies/", {"name": "Trade Fair"}, format="json").status_code, 403)
        self.assertEqual(self.api.patch(f"/api/strategies/{self.strategy.pk}/", {"name": "x"}, format="json").status_code, 403)
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.post("/api/strategies/", {"name": "Trade Fair"}, format="json").status_code, 201)

    def test_sales_report_is_manager_only_and_lists_won_leads_with_their_split(self):
        lead = self.create(self.a)
        self.set_splits(lead, (self.a, "10"))
        self.move(self.a, lead, "completed", "Paid", self.pay(2000))
        self.api.force_authenticate(self.manager)
        r = self.api.get("/api/reports/sales/").data
        self.assertEqual((r["totals"]["sales"], r["totals"]["commission"]), (1, Decimal("200.00")))
        self.assertEqual(r["rows"][0]["commission_split"], "Alice A 10%")
        self.assertIn("Acme Ltd", self.api.get("/api/reports/sales/?export=csv").content.decode())
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.get("/api/reports/sales/").status_code, 403)

    def test_users_are_managed_by_manager_only(self):
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.get("/api/users/").status_code, 403)
        self.api.force_authenticate(self.manager)
        r = self.api.post("/api/users/", {"username": "newrep", "first_name": "New", "last_name": "Rep", "email": "n@x.co", "role": "rep", "password": STRONG}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(Lead.objects.count(), 0)
        self.assertEqual(User.objects.get(username="newrep").role, "rep")


class ProductCategoryTests(Base):
    def test_managers_manage_categories_and_reps_only_see_active_ones(self):
        self.api.force_authenticate(self.manager)
        r = self.api.post("/api/categories/", {"name": "Workshop"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        workshop = ProductCategory.objects.get(name="Workshop")
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.post("/api/categories/", {"name": "Nope"}, format="json").status_code, 403)
        self.assertEqual(self.api.patch(f"/api/categories/{workshop.pk}/", {"name": "x"}, format="json").status_code, 403)
        self.assertIn("Workshop", [c["name"] for c in self.api.get("/api/categories/").data])
        self.api.force_authenticate(self.manager)
        self.assertEqual(self.api.patch(f"/api/categories/{workshop.pk}/", {"active": False}, format="json").status_code, 200)
        self.api.force_authenticate(self.a)
        self.assertNotIn("Workshop", [c["name"] for c in self.api.get("/api/categories/").data])

    def test_product_needs_an_active_category(self):
        retired = ProductCategory.objects.create(name="Retired", active=False)
        self.api.force_authenticate(self.manager)
        r = self.api.post("/api/products/", {"name": "Old", "category": retired.pk, "unit_price": "10"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("no longer offered", str(r.data))
        r = self.api.post("/api/products/", {"name": "New", "category": self.item.pk, "unit_price": "10"}, format="json")
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data["category_name"], "Item")

    def test_category_in_use_cannot_be_deleted(self):
        self.api.force_authenticate(self.manager)
        r = self.api.delete(f"/api/categories/{self.award.pk}/")
        self.assertEqual(r.status_code, 400)
        self.assertIn("in use", r.data["detail"])
        self.assertTrue(ProductCategory.objects.filter(pk=self.award.pk).exists())

    def test_lead_lines_show_the_category_name(self):
        lead = self.create(self.a)
        self.api.force_authenticate(self.a)
        self.assertEqual(self.api.get(f"/api/leads/{lead.pk}/").data["items"][0]["category_name"], "Award")


class WorkingHoursTests(TestCase):
    def test_working_hours_skip_the_weekend(self):
        friday_afternoon = timezone.make_aware(datetime.datetime(2026, 12, 4, 16, 0))
        self.assertEqual(services.add_working_hours(friday_afternoon, 2),
                         timezone.make_aware(datetime.datetime(2026, 12, 7, 10, 0)))

    def test_before_work_starts_the_count_begins_at_nine(self):
        early_monday = timezone.make_aware(datetime.datetime(2026, 12, 7, 7, 0))
        self.assertEqual(services.add_working_hours(early_monday, 3),
                         timezone.make_aware(datetime.datetime(2026, 12, 7, 12, 0)))
