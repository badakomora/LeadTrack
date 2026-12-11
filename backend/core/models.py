from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def commission_on(value, percent):
    """The commission a percentage earns on a value, to the cent."""
    return (value * percent / 100).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class User(AbstractUser):
    """Two kinds of user: sales representatives (create and work leads) and managers (oversee leads and split commission)."""
    class Role(models.TextChoices):
        REP = "rep", "Sales representative"
        ADMIN = "admin", "Manager"
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.REP)

    def save(self, *args, **kwargs):
        self.is_staff = self.is_superuser          # Django's own /admin is only a recovery tool for the superuser
        if self.is_superuser:
            self.role = self.Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def display_name(self):
        return self.get_full_name() or self.username


class ProductCategory(models.Model):
    """A kind of product (Award, Exhibition ...). Managers add, rename and deactivate them in Settings."""
    name = models.CharField(max_length=80, unique=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "product categories"

    def __str__(self):
        return self.name


class Product(models.Model):
    """A product or package the company sells."""
    name = models.CharField(max_length=120)
    category = models.ForeignKey(ProductCategory, on_delete=models.PROTECT, related_name="products")
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal("0"))])
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.category.name})"


class LeadStrategy(models.Model):
    """Where the lead came from (Through Ads, Referral, LinkedIn ...). Representatives add new ones with the + button."""
    name = models.CharField(max_length=80, unique=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "lead sources"

    def __str__(self):
        return self.name


class Lead(models.Model):
    class Status(models.TextChoices):
        PRODUCT_INTRODUCED = "product_introduced", "Proposal Shared"
        COMPLETED = "completed", "Won"
        PARTIALLY_WON = "partially_won", "Partially Won"
        CANCELLED = "cancelled", "Lost"
        COMMISSIONED = "commissioned", "Commission Assigned"

    reference_id = models.CharField(max_length=20, unique=True, editable=False, blank=True)

    company_name = models.CharField(max_length=160)
    # company_email = models.EmailField(blank=True)
    company_phone = models.CharField(max_length=40, blank=True)
    # company_website = models.URLField(blank=True)
    industry = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)

    company_email = models.EmailField(blank=True, default="")
    company_website = models.URLField(blank=True, default="")

    contact_name = models.CharField(max_length=120)
    contact_title = models.CharField(max_length=100, blank=True)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=40, blank=True)

    strategy = models.ForeignKey(LeadStrategy, on_delete=models.PROTECT, related_name="leads", verbose_name="lead source")
    strategy_details = models.TextField(blank=True, verbose_name="lead source details",
                                        help_text="How, when and where the lead came from, for example the fair name, date and booth.")
    expected_close_date = models.DateField(null=True, blank=True)
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="leads", verbose_name="sales representative")
    updated_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PRODUCT_INTRODUCED)
    quotation_sent_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.reference_id:
            self.reference_id = f"LD-{self.created_at.year}-{self.pk:06d}"
            super().save(update_fields=["reference_id"])

    @property
    def is_locked(self):
        return self.status in (self.Status.COMPLETED, self.Status.COMMISSIONED, self.Status.CANCELLED)

    @property
    def total_value(self):
        return sum((i.line_total for i in self.items.all()), Decimal("0.00"))

    @property
    def amount_paid(self):
        return sum((p.amount for p in self.payments.all()), Decimal("0.00"))

    @property
    def balance(self):
        return self.total_value - self.amount_paid

    @property
    def commission_total(self):
        value = self.total_value
        return sum((commission_on(value, share.percent) for share in self.commission_shares.all()), Decimal("0.00"))

    def __str__(self):
        return self.reference_id


class LeadItem(models.Model):
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True,
                                     help_text="Agreed price. Blank uses the product's list price at the time.")
    added_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    added_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if self.unit_price is None:
            self.unit_price = self.product.unit_price
        super().save(*args, **kwargs)

    @property
    def line_total(self):
        return (self.unit_price or 0) * self.quantity


class LeadCommission(models.Model):
    """One sales representative's share of a lead's commission. The manager sets each share by hand."""
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="commission_shares")
    rep = models.ForeignKey(User, on_delete=models.PROTECT, related_name="commission_shares", limit_choices_to={"role": User.Role.REP})
    percent = models.DecimalField(max_digits=5, decimal_places=2,
                                  validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))])

    class Meta:
        constraints = [models.UniqueConstraint(fields=["lead", "rep"], name="one_commission_share_per_rep_per_lead")]
        ordering = ["rep__first_name", "rep__username"]

    @property
    def amount(self):
        return commission_on(self.lead.total_value, self.percent)

    def __str__(self):
        return f"{self.lead.reference_id} {self.rep.display_name} {self.percent}%"


class Payment(models.Model):
    """Money received against a lead. The lead is Partially Won while a balance is owed, and Won once payments cover its total."""
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        MPESA = "mpesa", "M-Pesa"
        BANK = "bank", "Bank transfer"
        CHEQUE = "cheque", "Cheque"
        CARD = "card", "Card"
        OTHER = "other", "Other"

    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    paid_on = models.DateField()
    method = models.CharField(max_length=10, choices=Method.choices)
    reference = models.CharField(max_length=60, blank=True, help_text="M-Pesa code, bank reference or cheque number")
    recorded_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["paid_on", "id"]


class Comment(models.Model):
    """One immutable line of lead history: creation, status change or comment, with who and when."""
    class Kind(models.TextChoices):
        CREATED = "created", "Lead created"
        STATUS = "status_change", "Status change"
        NOTE = "note", "Comment"
        QUOTATION = "quotation", "Quotation sent"
        PAYMENT = "payment", "Payment recorded"
        PRODUCT = "product", "Product change"
    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    kind = models.CharField(max_length=14, choices=Kind.choices, default=Kind.NOTE)
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24, blank=True, help_text="Status of the lead when this was written")
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def _label(self, v):
        return dict(Lead.Status.choices).get(v, "")

    @property
    def from_label(self):
        return self._label(self.from_status)

    @property
    def to_label(self):
        return self._label(self.to_status)

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("Lead history entries are immutable.")
        super().save(*args, **kwargs)


class MpesaPayment(models.Model):
    """One M-Pesa prompt sent to a customer for a lead. It becomes a Payment only once Safaricom confirms it."""
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for the customer"
        SUCCEEDED = "succeeded", "Paid"
        FAILED = "failed", "Not paid"
        CANCELLED = "cancelled", "Cancelled on the phone"
        REVIEW = "review", "Needs checking"

    lead = models.ForeignKey(Lead, on_delete=models.CASCADE, related_name="mpesa_requests")
    requested_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    phone = models.CharField(max_length=12)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("1"))])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    merchant_request_id = models.CharField(max_length=64, blank=True)
    checkout_request_id = models.CharField(max_length=64, unique=True, null=True, blank=True)
    result_code = models.CharField(max_length=10, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    mpesa_receipt = models.CharField(max_length=40, blank=True)
    callback_amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    payment = models.OneToOneField(Payment, on_delete=models.SET_NULL, null=True, blank=True, related_name="mpesa_request")
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.lead.reference_id} {self.phone} {self.amount} {self.get_status_display()}"
