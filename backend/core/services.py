"""Business rules for LeadTrack. Sales representatives work leads; managers see everything and split each lead's commission."""
from collections import Counter
import datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from .models import Comment, Lead, LeadCommission, LeadItem, Payment, Product, User, commission_on

S = Lead.Status
ACTIVE = (S.PRODUCT_INTRODUCED, S.PARTIALLY_WON)  # open leads that are still being worked
QUOTATION_STATUSES = ACTIVE  # a quotation can be produced and sent while the lead is open
CREATION_STATUSES = (S.PRODUCT_INTRODUCED,)  # a new lead is an inquiry; it is won once the money is recorded
PAYMENT_STATUSES = (S.COMPLETED, S.PARTIALLY_WON)  # moving to these records the money received
WON = (S.COMPLETED, S.COMMISSIONED)  # won sales, whether or not their commission has been split yet
CLOSING_WINDOW_HOURS = 72  # working hours, Monday to Friday, 09:00 to 17:00
WORK_DAY_START = 9
WORK_DAY_END = 17
ZERO = Decimal("0.00")


def role_of(user):
    return "admin" if user.is_superuser else getattr(user, "role", "rep")


def is_admin(user):
    return role_of(user) == "admin"


def money(v):
    return Decimal(v).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_date(v):
    try:
        return datetime.date.fromisoformat(v) if v else None
    except (TypeError, ValueError):
        return None


def in_range(qs, field, start, end):
    if start:
        qs = qs.filter(**{f"{field}__date__gte": start})
    if end:
        qs = qs.filter(**{f"{field}__date__lte": end})
    return qs


# ---------- visibility and duplicates ----------
def visible_leads(user):
    """Managers see every lead. Representatives see every active lead (so nobody duplicates one), and any closed lead they
    worked on: their own, or one they commented on or added a product to."""
    if is_admin(user):
        return Lead.objects.all()
    commented = Comment.objects.filter(author=user).values("lead_id")
    products_added = LeadItem.objects.filter(added_by=user).values("lead_id")
    return Lead.objects.filter(Q(owner=user) | Q(status__in=ACTIVE) | Q(pk__in=commented) | Q(pk__in=products_added))


def worked_leads(user):
    """Leads this representative worked on: owns, commented on or changed the status of (payments always write a
    history comment), or added a product to. Used wherever a lead's value or balance must stay private to the people
    who worked on it."""
    commented = Comment.objects.filter(author=user).values("lead_id")
    products_added = LeadItem.objects.filter(added_by=user).values("lead_id")
    return Lead.objects.filter(Q(owner=user) | Q(pk__in=commented) | Q(pk__in=products_added))


def can_update(user, lead):
    """Only representatives work leads, and only while they are active."""
    return role_of(user) == "rep" and lead.status in ACTIVE


def active_duplicates(company_name, company_email, contact_email):
    match = Q(company_name__iexact=company_name)
    if company_email:
        match |= Q(company_email__iexact=company_email)
    if contact_email:
        match |= Q(contact_email__iexact=contact_email)
    return Lead.objects.filter(status__in=ACTIVE).filter(match).select_related("owner")


def duplicate_message(dups):
    parts = [f"{d.reference_id} ({d.company_name}, sales representative {d.owner.display_name}, {d.get_status_display()})" for d in dups[:3]]
    return ("An active lead already exists: " + "; ".join(parts) +
            ". Open it from the Leads list and update it instead of creating a new one.")


# ---------- history ----------
def record(lead, actor, kind, text, from_status=""):
    return Comment.objects.create(lead=lead, author=actor, kind=kind, text=text, from_status=from_status, to_status=lead.status)


def touch(lead, actor):
    lead.updated_by = actor
    Lead.objects.filter(pk=lead.pk).update(updated_by=actor, updated_at=timezone.now())


# ---------- product lines ----------
def _line_text(item):
    return f"{item.product.name} × {item.quantity} at {money(item.unit_price or 0)} each"


def _adder_name(item):
    return item.added_by.display_name if item.added_by else "an unknown user"


def _quotation_back_to_not_sent(lead):
    """The sent quotation no longer matches the products, so it returns to Not yet sent."""
    if lead.quotation_sent_at:
        lead.quotation_sent_at = None
        Lead.objects.filter(pk=lead.pk).update(quotation_sent_at=None)


def _quantity(value):
    try:
        quantity = int(value or 1)
    except (TypeError, ValueError):
        raise ValueError("Quantity must be a whole number.")
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")
    return quantity


def _price(value, current):
    """A unit price entered for a product line; blank keeps the current price (None means the product's list price)."""
    if value in (None, ""):
        return current
    try:
        price = Decimal(str(value))
    except InvalidOperation:
        raise ValueError("Enter a valid unit price.")
    if price < 0:
        raise ValueError("The unit price cannot be negative.")
    return price


def _own_line(lead, actor, item_id):
    """A representative changes only the product lines they added themselves."""
    item = LeadItem.objects.select_related("product", "added_by").filter(lead=lead, pk=item_id).first()
    if item is None:
        raise ValueError("That product line is no longer on the lead.")
    if item.added_by_id != actor.id:
        raise ValueError("You can only change product lines you added.")
    return item


def _apply_item_changes(lead, actor, changes):
    """Applies the product lines a representative staged on the lead: added, changed and removed. Returns one sentence
    for each change, for the history entry of the save."""
    lines = []
    for row in changes.get("add") or []:
        product = Product.objects.filter(pk=row.get("product")).first()
        if product is None:
            raise ValueError("Choose a product.")
        if not product.active:
            raise ValueError(f"{product.name} is no longer offered.")
        item = LeadItem.objects.create(lead=lead, product=product, quantity=_quantity(row.get("quantity")),
                                       unit_price=_price(row.get("unit_price"), None), added_by=actor)
        lines.append(f"Added product: {_line_text(item)}.")
    for row in changes.get("update") or []:
        item = _own_line(lead, actor, row.get("item"))
        before = (item.quantity, item.unit_price)
        item.quantity = _quantity(row.get("quantity"))
        item.unit_price = _price(row.get("unit_price"), item.unit_price)
        item.save()
        if (item.quantity, item.unit_price) != before:
            lines.append(f"Changed product {item.product.name} from {before[0]} × {money(before[1] or 0)} "
                         f"to {item.quantity} × {money(item.unit_price)} each.")
    for item_id in changes.get("remove") or []:
        item = _own_line(lead, actor, item_id)
        if LeadItem.objects.filter(lead=lead).count() <= 1:
            raise ValueError("A lead needs at least one product. Add the replacement product first, then remove this one.")
        lines.append(f"Removed product: {_line_text(item)}, added by {_adder_name(item)}.")
        item.delete()
    if lines:
        _quotation_back_to_not_sent(lead)
    return lines


# ---------- lifecycle ----------
def finish_creation(lead, actor, comment):
    """Call once the lead's products are saved. Every lead has at least one product."""
    if not lead.items.exists():
        raise ValueError("Add at least one product to the lead.")
    record(lead, actor, Comment.Kind.CREATED, comment)
    touch(lead, actor)


def amount_paid(lead):
    return Payment.objects.filter(lead=lead).aggregate(total=Sum("amount"))["total"] or ZERO


def allowed_statuses(lead):
    """Where a lead can go now. A proposal can become Partially Won, Won or Lost. Partially Won can only become Won,
    because money has already been received. Won, Lost and Commission Assigned are closed."""
    if lead.is_locked:
        return []
    if lead.status == S.PRODUCT_INTRODUCED:
        return [S.PRODUCT_INTRODUCED, S.PARTIALLY_WON, S.COMPLETED, S.CANCELLED]
    return [S.PARTIALLY_WON, S.COMPLETED]


def _checked_payment(data, balance):
    """Validates money received, as entered by a representative, against the balance still owed."""
    try:
        amount = Decimal(str(data.get("amount", ""))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Enter the amount paid.")
    if amount <= 0:
        raise ValueError("The amount paid must be more than zero.")
    if amount > balance:
        raise ValueError(f"The amount paid is more than the balance of {money(balance)}.")
    paid_on = parse_date(data.get("paid_on"))
    if paid_on is None:
        raise ValueError("Enter the date the money was paid.")
    if paid_on > timezone.localdate():
        raise ValueError("The date paid cannot be in the future.")
    method = data.get("method")
    if method not in Payment.Method.values:
        raise ValueError("Choose how the money was paid.")
    return {"amount": amount, "paid_on": paid_on, "method": method, "reference": str(data.get("reference") or "").strip()[:60]}


def _payment_note(data):
    reference = f", reference {data['reference']}" if data["reference"] else ""
    return f"Payment of {money(data['amount'])} by {Payment.Method(data['method']).label} on {data['paid_on']}{reference}."


def _money_already_received(lead, target, balance):
    """Won needs nothing left owed. Partially Won needs money already received, for example through an M-Pesa prompt."""
    if target == S.COMPLETED and balance > 0:
        raise ValueError(f"Won needs the lead paid in full. {money(balance)} is still owed. Record the payment first.")
    if target == S.PARTIALLY_WON and amount_paid(lead) <= 0:
        raise ValueError("Enter the amount paid.")


def _set_status(lead, actor, target):
    """A Won lead whose commission is already split is Commission Assigned straight away."""
    won = target == S.COMPLETED
    lead.status = S.COMMISSIONED if won and LeadCommission.objects.filter(lead=lead).exists() else target
    lead.completed_at = timezone.now() if won else None
    lead.updated_by = actor
    lead.save()


@transaction.atomic
def save_changes(lead, actor, data):
    """Everything a representative changes on a lead is saved here in one go: product lines, a status change, money
    received and the comment. It writes one history entry, so one save is one change in the lead's history. If any part
    is refused, nothing is saved."""
    lead = Lead.objects.get(pk=lead.pk)  # fresh, so the totals include the product changes made below
    if lead.is_locked:
        raise ValueError("Closed leads cannot be changed.")
    comment = str(data.get("comment") or "").strip()
    if not comment:
        raise ValueError("Write a comment first.")
    item_lines = _apply_item_changes(lead, actor, data.get("items") or {})

    old, target = lead.status, data.get("status") or lead.status
    if target not in S.values:
        raise ValueError("Choose a status from the list.")
    if target == S.COMMISSIONED:
        raise ValueError("Commission Assigned is set automatically when a won lead's commission is split.")
    if target != old and target not in allowed_statuses(lead):
        raise ValueError("That status is closed for this lead. A Partially Won lead can only become Won, and Won leads are closed.")

    balance = lead.total_value - amount_paid(lead)
    payment = data.get("payment") or None
    money_in = None
    if target != old and target in PAYMENT_STATUSES:
        if payment:
            money_in = _checked_payment(payment, balance)
        else:
            _money_already_received(lead, target, balance)
    elif payment:
        if old != S.PARTIALLY_WON:
            raise ValueError("Payments are recorded on Partially Won leads. Set the status to Won or Partially Won to record money received.")
        money_in = _checked_payment(payment, balance)
        if balance - money_in["amount"] <= 0:
            target = S.COMPLETED
    remaining = balance - money_in["amount"] if money_in is not None else None
    if money_in is not None and target == S.COMPLETED and remaining > 0:
        raise ValueError(f"Won needs the lead paid in full. {money(remaining)} is still owed, so mark it Partially Won.")
    if money_in is not None and target == S.PARTIALLY_WON and remaining <= 0:
        raise ValueError("This payment clears the balance, so mark it Won.")

    details = list(item_lines)
    if money_in is not None:
        Payment.objects.create(lead=lead, recorded_by=actor, **money_in)
        details.append(_payment_note(money_in) + (f" Balance still owed: {money(remaining)}." if remaining > 0 else " Balance cleared."))
    if target != old:
        _set_status(lead, actor, target)
        if lead.status == S.COMMISSIONED:
            details.append("Commission was already assigned, so the lead is marked Commission Assigned.")
        kind = Comment.Kind.STATUS
    elif money_in is not None:
        kind = Comment.Kind.PAYMENT
    elif item_lines:
        kind = Comment.Kind.PRODUCT
    else:
        kind = Comment.Kind.NOTE
    record(lead, actor, kind, " | ".join([comment, *details]), from_status=old if target != old else "")
    touch(lead, actor)
    return lead


# ---------- commission ----------
def reps_who_worked(lead):
    """Sales representatives who have touched a lead: its owner, anyone who commented or changed its status, anyone who added a product."""
    ids = set(lead.comments.values_list("author_id", flat=True)) | set(lead.items.values_list("added_by_id", flat=True)) | {lead.owner_id}
    return sorted(User.objects.filter(pk__in=[i for i in ids if i is not None], role=User.Role.REP).values_list("pk", flat=True))


WORK_LABELS = {
    Comment.Kind.CREATED: "Created lead",
    Comment.Kind.NOTE: "Comments",
    Comment.Kind.STATUS: "Status changes",
    Comment.Kind.QUOTATION: "Quotations sent",
    Comment.Kind.PAYMENT: "Payments recorded",
    Comment.Kind.PRODUCT: "Product changes",
}
PRODUCT_LINES_LABEL = "Product lines on lead"
WORK_ORDER = [*WORK_LABELS.values(), PRODUCT_LINES_LABEL]


def work_summary(lead):
    """What each sales representative did on a lead. It is counted from the history, so work stays credited after a
    product is changed or removed, and from the product lines still on the lead. The manager uses it to split commission."""
    tallies = {}

    def credit(user, label):
        if user is not None and user.role == User.Role.REP:
            tallies.setdefault(user, Counter())[label] += 1

    for entry in lead.comments.all():
        credit(entry.author, WORK_LABELS[entry.kind])
    for item in lead.items.all():
        credit(item.added_by, PRODUCT_LINES_LABEL)
    rows = []
    for user in sorted(tallies, key=lambda u: u.display_name):
        tally = tallies[user]
        activities = [label if tally[label] == 1 else f"{label} ×{tally[label]}" for label in WORK_ORDER if tally[label]]
        rows.append({"rep": user.pk, "rep_name": user.display_name, "activities": activities})
    return rows


@transaction.atomic
def set_commission_splits(lead, splits, actor):
    """Sets the share of each representative named in splits, as (representative, percent) pairs. A share of 0 removes it;
    representatives not named keep theirs. All the shares on a lead together may not exceed 100% of its commission."""
    named = {rep.pk: percent for rep, percent in splits}
    others = lead.commission_shares.exclude(rep_id__in=list(named)).values_list("percent", flat=True)
    total = sum(named.values(), ZERO) + sum(others, ZERO)
    if total > 100:
        raise ValueError(f"The shares would add up to {total}%. Together they cannot be more than 100%.")
    for rep_id, percent in named.items():
        if percent == 0:
            lead.commission_shares.filter(rep_id=rep_id).delete()
        else:
            LeadCommission.objects.update_or_create(lead=lead, rep_id=rep_id, defaults={"percent": percent})
    shares = LeadCommission.objects.filter(lead=lead).select_related("rep")
    if not shares.exists():
        return lead
    summary = ", ".join(f"{s.rep.display_name} {s.percent.normalize():f}%" for s in shares)
    if lead.status == S.COMPLETED:
        lead.status = S.COMMISSIONED
        lead.updated_by = actor
        lead.save()
        record(lead, actor, Comment.Kind.STATUS, f"Commission assigned: {summary}", from_status=S.COMPLETED)
    elif lead.status == S.COMMISSIONED:
        record(lead, actor, Comment.Kind.NOTE, f"Commission split updated: {summary}")
    return lead


def mark_quotation_sent(lead, actor):
    """The representative prints or saves the quotation and sends it to the contact. Recording it here puts it In review."""
    if lead.status not in QUOTATION_STATUSES:
        raise ValueError("A quotation is sent while the lead is Proposal Shared or Partially Won.")
    if lead.quotation_sent_at:
        raise ValueError("This quotation is already in review. Change the products to send a revised one.")
    now = timezone.now()
    lead.quotation_sent_at = now
    Lead.objects.filter(pk=lead.pk).update(quotation_sent_at=now)
    record(lead, actor, Comment.Kind.QUOTATION, f"Quotation QT-{lead.reference_id} sent to {lead.contact_name} ({lead.contact_email}). In review.")
    touch(lead, actor)
    return lead


# ---------- totals, dashboard and reports ----------
def lead_totals(leads, user):
    """Totals shown below the Leads table for whatever the filters show. Commission is for managers only."""
    rows = list(leads)
    out = {"total_leads": len(rows), "active_leads": sum(1 for l in rows if l.status in ACTIVE),
           "value": sum((l.total_value for l in rows), ZERO)}
    if is_admin(user):
        out["commission_completed"] = sum((l.commission_total for l in rows if l.status in WON), ZERO)
        out["commission_open"] = sum((l.commission_total for l in rows if l.status in ACTIVE), ZERO)
    return out


def rep_pipeline(user, period_leads):
    """Every open lead is active, as on the Leads page. Value and balance owed come only from open leads this
    representative worked on. Won and lost are the same, within the period."""
    open_count = Lead.objects.filter(status__in=ACTIVE).count()
    worked_open = list(worked_leads(user).filter(status__in=ACTIVE).prefetch_related("items", "payments"))
    partial = [lead for lead in worked_open if lead.status == S.PARTIALLY_WON]
    won = list(period_leads.filter(status__in=WON, commission_shares__rep=user).distinct().prefetch_related("items"))
    return {
        "active": {"count": open_count, "worked_count": len(worked_open),
                   "value": sum((l.total_value for l in worked_open), ZERO)},
        "partially_won": {"count": len(partial), "value": sum((l.total_value for l in partial), ZERO),
                          "balance": sum((l.balance for l in partial), ZERO)},
        "won": {"count": len(won), "value": sum((l.total_value for l in won), ZERO)},
        "lost": {"count": period_leads.filter(status=S.CANCELLED).count()},
    }


def add_working_hours(moment, hours):
    """The moment `hours` working hours after `moment`, counting Monday to Friday, 09:00 to 17:00 local time."""
    current = timezone.localtime(moment)
    remaining = float(hours)
    while remaining > 0:
        day_start = current.replace(hour=WORK_DAY_START, minute=0, second=0, microsecond=0)
        day_end = current.replace(hour=WORK_DAY_END, minute=0, second=0, microsecond=0)
        if current.weekday() >= 5 or current >= day_end:
            current = (current + datetime.timedelta(days=1)).replace(hour=WORK_DAY_START, minute=0, second=0, microsecond=0)
            continue
        current = max(current, day_start)
        step = min((day_end - current).total_seconds() / 3600, remaining)
        current += datetime.timedelta(hours=step)
        remaining -= step
    return current


def closing_deadline():
    """The last expected close date that still counts as closing soon: 72 working hours from now."""
    return add_working_hours(timezone.localtime(), CLOSING_WINDOW_HOURS).date()


def closing_soon(user):
    """Open leads, shared by every representative, due by the closing deadline. Overdue leads are included.
    The value is shown to a manager, or to a representative who worked on the lead; otherwise it is None."""
    today = timezone.localdate()
    due = (Lead.objects.filter(status__in=ACTIVE, expected_close_date__lte=closing_deadline())
           .prefetch_related("items").order_by("expected_close_date", "id"))
    can_see_all = is_admin(user)
    worked_ids = set() if can_see_all else set(worked_leads(user).values_list("pk", flat=True))
    return [{"id": lead.pk, "reference_id": lead.reference_id, "company_name": lead.company_name,
             "expected_close_date": lead.expected_close_date.isoformat(), "status_label": lead.get_status_display(),
             "total_value": lead.total_value if (can_see_all or lead.pk in worked_ids) else None,
             "overdue": lead.expected_close_date < today} for lead in due]


def dashboard_summary(user, start=None, end=None):
    admin = is_admin(user)
    visible = Lead.objects.all() if admin else worked_leads(user)
    leads = in_range(visible, "created_at", start, end)
    out = {"role": role_of(user), "total_leads": leads.count(),
           "leads_by_status": [{"key": k, "label": lbl, "count": leads.filter(status=k).count()} for k, lbl in Lead.Status.choices],
           "closing_soon": closing_soon(user), "closing_before": closing_deadline().isoformat()}
    if admin:
        completed = leads.filter(status__in=WON).select_related("owner").prefetch_related("items", "commission_shares__rep")
        by_rep = {}
        for lead in completed:
            value = lead.total_value
            for share in lead.commission_shares.all():
                d = by_rep.setdefault(share.rep_id, {"rep": share.rep.username, "name": share.rep.display_name, "sales": 0,
                                                     "value": ZERO, "commission": ZERO})
                d["sales"] += 1
                d["value"] += value
                d["commission"] += commission_on(value, share.percent)
        rows = sorted(by_rep.values(), key=lambda d: d["name"])
        out["completed_value"] = sum((lead.total_value for lead in completed), ZERO)
        out["commission_total"] = sum((d["commission"] for d in rows), ZERO)
        out["commission_by_rep"] = rows
        out["active_leads"] = Lead.objects.filter(status__in=ACTIVE).count()
    else:
        out["pipeline"] = rep_pipeline(user, leads)
    return out


def sales_report(start=None, end=None, rep_id=None):
    """Won sales by completion date. Optionally only the leads where one representative has a commission share."""
    qs = Lead.objects.filter(status__in=WON).select_related("owner", "strategy").prefetch_related("items__product", "commission_shares__rep")
    qs = in_range(qs, "completed_at", start, end)
    if rep_id:
        qs = qs.filter(commission_shares__rep_id=rep_id).distinct()
    rows, by_rep = [], {}
    for lead in qs.order_by("completed_at", "id"):
        value = lead.total_value
        shares = list(lead.commission_shares.all())
        commission = sum((commission_on(value, s.percent) for s in shares), ZERO)
        rows.append({"reference_id": lead.reference_id, "completed_at": timezone.localtime(lead.completed_at).date().isoformat(),
                     "company_name": lead.company_name, "contact_name": lead.contact_name, "rep": lead.owner.display_name,
                     "strategy": lead.strategy.name,
                     "products": "; ".join(f"{i.product.name} x{i.quantity}" for i in lead.items.all()),
                     "value": value, "commission_split": ", ".join(f"{s.rep.display_name} {s.percent.normalize():f}%" for s in shares),
                     "commission": commission})
        for s in shares:
            r = by_rep.setdefault(s.rep_id, {"rep": s.rep.display_name, "sales": 0, "value": ZERO, "commission": ZERO})
            r["sales"] += 1
            r["value"] += value
            r["commission"] += commission_on(value, s.percent)
    totals = {"sales": len(rows), "value": sum((r["value"] for r in rows), ZERO), "commission": sum((r["commission"] for r in rows), ZERO)}
    return {"rows": rows, "totals": totals, "by_rep": sorted(by_rep.values(), key=lambda x: x["rep"])}
