from decimal import Decimal

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers

from . import services
from .models import Comment, Lead, LeadItem, LeadStrategy, MpesaPayment, Payment, Product, ProductCategory, User, commission_on


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True, style={"input_type": "password"})
    role = serializers.ChoiceField(choices=User.Role.choices)
    has_activity = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "email", "role", "is_active", "last_login", "date_joined", "password", "has_activity"]
        read_only_fields = ["last_login", "date_joined"]
        extra_kwargs = {"email": {"required": True}, "first_name": {"required": True}, "last_name": {"required": True}}

    def get_has_activity(self, u):  # people who have worked on leads cannot be deleted, only deactivated
        return (u.leads.exists() or Comment.objects.filter(author=u).exists() or Lead.objects.filter(updated_by=u).exists()
                or LeadItem.objects.filter(added_by=u).exists() or MpesaPayment.objects.filter(requested_by=u).exists())

    def validate(self, attrs):
        pw = attrs.get("password")
        if self.instance is None and not pw:
            raise serializers.ValidationError({"password": "Set a password for the new user."})
        if pw:
            validate_password(pw, self.instance)
        return attrs

    def create(self, data):
        return User.objects.create_user(password=data.pop("password"), **data)

    def update(self, instance, data):
        pw = data.pop("password", None)
        user = super().update(instance, data)
        if pw:
            user.set_password(pw)
            user.save()
        return user


class ProductCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductCategory
        fields = ["id", "name", "active"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "name", "category", "category_name", "unit_price", "active"]

    def validate_category(self, c):
        if not c.active and (self.instance is None or self.instance.category_id != c.pk):
            raise serializers.ValidationError("That product category is no longer offered.")
        return c


class StrategySerializer(serializers.ModelSerializer):
    class Meta:
        model = LeadStrategy
        fields = ["id", "name", "active"]


class LeadItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    category_name = serializers.CharField(source="product.category.name", read_only=True)
    added_by_name = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = LeadItem
        fields = ["id", "product", "product_name", "category_name", "quantity", "unit_price", "line_total", "added_by_name", "is_mine"]
        extra_kwargs = {"unit_price": {"required": False, "allow_null": True}}

    def get_added_by_name(self, i):
        return i.added_by.display_name if i.added_by else ""

    def get_is_mine(self, i):
        return i.added_by_id == self.context["request"].user.id

    def validate_quantity(self, v):
        if v < 1:
            raise serializers.ValidationError("Quantity must be at least 1.")
        return v


class CommentSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.display_name", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "kind", "author_name", "from_status", "to_status", "from_label", "to_label", "text", "created_at"]


class PaymentSerializer(serializers.ModelSerializer):
    recorded_by_name = serializers.CharField(source="recorded_by.display_name", read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "amount", "paid_on", "method", "method_label", "reference", "recorded_by_name", "created_at"]


class MpesaRequestSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    requested_by_name = serializers.CharField(source="requested_by.display_name", read_only=True)

    class Meta:
        model = MpesaPayment
        fields = ["id", "phone", "amount", "status", "status_label", "mpesa_receipt", "result_desc",
                  "requested_by_name", "created_at", "completed_at"]


class LeadSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    updated_by_name = serializers.SerializerMethodField()
    strategy_name = serializers.CharField(source="strategy.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    total_value = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    amount_paid = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    balance = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    mpesa_requests = MpesaRequestSerializer(many=True, read_only=True)
    commission_splits = serializers.SerializerMethodField()
    commission_total = serializers.SerializerMethodField()
    worked_on_ids = serializers.SerializerMethodField()
    work_summary = serializers.SerializerMethodField()
    items = LeadItemSerializer(many=True, read_only=True)
    comments = CommentSerializer(many=True, read_only=True)
    can_update = serializers.SerializerMethodField()
    is_mine = serializers.SerializerMethodField()
    quotation_available = serializers.SerializerMethodField()
    status_options = serializers.SerializerMethodField()
    # Inputs used only when a lead is created.
    comment = serializers.CharField(write_only=True, required=False, allow_blank=True)
    new_items = LeadItemSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Lead
        fields = ["id", "reference_id",
                  "company_name", "company_email", "company_phone", "company_website", "industry", "address",
                  "contact_name", "contact_title", "contact_email", "contact_phone",
                  "strategy", "strategy_name", "strategy_details", "expected_close_date",
                  "owner", "owner_name", "updated_by_name", "status", "status_label",
                  "commission_splits", "commission_total", "worked_on_ids", "work_summary",
                  "total_value", "amount_paid", "balance", "payments", "mpesa_requests", "created_at", "updated_at", "completed_at",
                  "items", "comments", "can_update", "is_mine", "quotation_available", "quotation_sent_at", "status_options",
                  "comment", "new_items"]
        read_only_fields = ["reference_id", "owner", "completed_at"]
        extra_kwargs = {"company_name": {"required": True}, "contact_name": {"required": True}, "contact_email": {"required": True}}

    def to_representation(self, lead):
        data = super().to_representation(lead)
        if not services.is_admin(self.context["request"].user):  # commission shares are visible to managers only
            for key in ("commission_splits", "commission_total", "worked_on_ids", "work_summary"):
                data.pop(key)
        return data

    def get_commission_splits(self, lead):
        value = lead.total_value
        return [{"rep": s.rep_id, "rep_name": s.rep.display_name, "percent": str(s.percent), "amount": str(commission_on(value, s.percent))}
                for s in lead.commission_shares.all()]

    def get_commission_total(self, lead):
        return str(lead.commission_total)

    def get_worked_on_ids(self, lead):
        return services.reps_who_worked(lead)

    def get_work_summary(self, lead):
        return services.work_summary(lead)

    def get_updated_by_name(self, lead):
        return lead.updated_by.display_name if lead.updated_by else ""

    def get_can_update(self, lead):
        return services.can_update(self.context["request"].user, lead)

    def get_is_mine(self, lead):
        return lead.owner_id == self.context["request"].user.id

    def get_quotation_available(self, lead):
        return services.can_update(self.context["request"].user, lead) and lead.status in services.QUOTATION_STATUSES

    def get_status_options(self, lead):
        user = self.context["request"].user
        if not services.can_update(user, lead):
            return []
        return [{"value": status, "label": Lead.Status(status).label} for status in services.allowed_statuses(lead)]

    def validate_strategy(self, s):
        if not s.active and (self.instance is None or self.instance.strategy_id != s.pk):
            raise serializers.ValidationError("That lead source is no longer offered.")
        return s

    def validate(self, attrs):
        if self.instance is not None:
            return attrs
        if not (attrs.get("strategy_details") or "").strip():
            raise serializers.ValidationError({"strategy_details": "Tell us more about the lead source: how, when and where the lead came from."})
        status = attrs.get("status", Lead.Status.PRODUCT_INTRODUCED)
        if status not in services.CREATION_STATUSES:
            raise serializers.ValidationError({"status": "A new lead starts as Proposal Shared. Record the payment once it is won."})
        new_items = attrs.get("new_items", [])
        if not (attrs.get("comment") or "").strip():
            raise serializers.ValidationError({"comment": "Add an opening note on the lead's current situation."})
        if not new_items:
            raise serializers.ValidationError({"new_items": "Add at least one product to the lead."})
        for it in new_items:
            if not it["product"].active:
                raise serializers.ValidationError({"new_items": f"{it['product'].name} is no longer offered."})
        dups = services.active_duplicates(attrs["company_name"], attrs.get("company_email", ""), attrs["contact_email"])
        if dups.exists():
            raise serializers.ValidationError({"company_name": services.duplicate_message(dups)})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = self.context["request"].user
        comment = validated_data.pop("comment", "").strip()
        items = validated_data.pop("new_items", [])
        lead = Lead.objects.create(updated_by=user, **validated_data)
        for it in items:
            LeadItem.objects.create(lead=lead, product=it["product"], quantity=it.get("quantity", 1),
                                    unit_price=it.get("unit_price"), added_by=user)
        services.finish_creation(lead, user, comment)
        return lead

    def update(self, instance, validated_data):
        for k in ("comment", "new_items", "status"):
            validated_data.pop(k, None)  # status changes go through the transition action
        validated_data["updated_by"] = self.context["request"].user
        return super().update(instance, validated_data)


class CommissionShareSerializer(serializers.Serializer):
    rep = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(role=User.Role.REP))
    percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal("0"), max_value=Decimal("100"))


class CommissionSplitsSerializer(serializers.Serializer):
    splits = CommissionShareSerializer(many=True)

    def validate_splits(self, rows):
        reps = [row["rep"].pk for row in rows]
        if len(reps) != len(set(reps)):
            raise serializers.ValidationError("Each sales representative can appear only once.")
        return rows
