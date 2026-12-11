import csv
import logging

from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action, api_view, authentication_classes, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from . import mpesa as mpesa_service
from . import services
from .models import Lead, LeadStrategy, MpesaPayment, Product, ProductCategory, User
from .permissions import IsAdminRole
from .serializers import (CommissionSplitsSerializer, LeadSerializer, MpesaRequestSerializer, ProductCategorySerializer,
                          ProductSerializer, StrategySerializer, UserSerializer)

log = logging.getLogger(__name__)


def date_params(request):
    return services.parse_date(request.query_params.get("from")), services.parse_date(request.query_params.get("to"))


def fresh_lead(lead):
    """Reload a lead with its history and products so a response shows what was just written."""
    return (Lead.objects.select_related("owner", "strategy", "updated_by")
            .prefetch_related("items__product", "items__added_by", "comments__author", "commission_shares__rep", "payments__recorded_by", "mpesa_requests").get(pk=lead.pk))


class ProtectedDeleteMixin:
    """Deleting a record that history depends on is refused with a clear message."""
    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        try:
            obj.delete()
        except ProtectedError:
            return Response({"detail": "This record is in use, so it cannot be deleted. Mark it inactive instead."}, status=400)
        return Response(status=204)


# ---------- people ----------
class UserViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Managers only: add users with login credentials, view, update and delete them."""
    serializer_class = UserSerializer
    permission_classes = [IsAdminRole]
    pagination_class = None

    def get_queryset(self):
        p, qs = self.request.query_params, User.objects.all().order_by("username")
        if p.get("role"):
            qs = qs.filter(role=p["role"])
        if p.get("active") in ("0", "1"):
            qs = qs.filter(is_active=p["active"] == "1")
        if p.get("q"):
            qs = qs.filter(Q(username__icontains=p["q"]) | Q(first_name__icontains=p["q"]) | Q(last_name__icontains=p["q"]) | Q(email__icontains=p["q"]))
        return qs

    def perform_update(self, serializer):
        if serializer.instance.pk == self.request.user.pk and serializer.validated_data.get("is_active") is False:
            raise PermissionDenied("You cannot deactivate your own account.")
        super().perform_update(serializer)

    def destroy(self, request, *args, **kwargs):
        if self.get_object().pk == request.user.pk:
            return Response({"detail": "You cannot delete your own account."}, status=400)
        return super().destroy(request, *args, **kwargs)


# ---------- leads ----------
class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user, p = self.request.user, self.request.query_params
        qs = services.visible_leads(user).select_related("owner", "strategy", "updated_by").prefetch_related(
            "items__product", "items__added_by", "comments__author", "commission_shares__rep", "payments__recorded_by", "mpesa_requests")
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("scope") == "mine":
            qs = qs.filter(owner=user)
        if p.get("rep") and services.is_admin(user):
            qs = qs.filter(owner_id=p["rep"])
        if p.get("q"):
            q = p["q"]
            qs = qs.filter(Q(reference_id__icontains=q) | Q(company_name__icontains=q) | Q(company_email__icontains=q)
                           | Q(contact_name__icontains=q) | Q(contact_email__icontains=q))
        return services.in_range(qs, "created_at", *date_params(self.request))

    def create(self, request, *args, **kwargs):
        if services.role_of(request.user) != "rep":
            raise PermissionDenied("Only sales representatives create leads.")
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def perform_update(self, serializer):
        lead, user = self.get_object(), self.request.user
        if lead.is_locked or lead.owner_id != user.id:
            raise PermissionDenied("Only the sales representative in charge can edit the details of an active lead.")
        serializer.save()

    def destroy(self, request, *args, **kwargs):
        if not services.is_admin(request.user):
            raise PermissionDenied("Only a manager can delete a lead.")
        self.get_object().delete()
        return Response(status=204)

    @action(detail=False, methods=["get"])
    def totals(self, request):
        return Response(services.lead_totals(self.get_queryset(), request.user))

    def _guard(self, lead):
        if not services.can_update(self.request.user, lead):
            raise PermissionDenied("You cannot update this lead.")

    @action(detail=True, methods=["post"], url_path="save-changes")
    def save_changes(self, request, pk=None):
        """The one save for an active lead: staged product lines, a status change, money received and the comment."""
        lead = self.get_object()
        self._guard(lead)
        try:
            services.save_changes(lead, request.user, request.data)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)
        return Response(self.get_serializer(fresh_lead(lead)).data)

    @action(detail=True, methods=["post"])
    def commission(self, request, pk=None):
        if not services.is_admin(request.user):
            raise PermissionDenied("Only a manager sets commission.")
        lead = self.get_object()
        serializer = CommissionSplitsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            services.set_commission_splits(lead, [(row["rep"], row["percent"]) for row in serializer.validated_data["splits"]], request.user)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)
        return Response(self.get_serializer(fresh_lead(lead)).data)

    @action(detail=True, methods=["post"], url_path="quotation-sent")
    def quotation_sent(self, request, pk=None):
        lead = self.get_object()
        self._guard(lead)
        try:
            services.mark_quotation_sent(lead, request.user)
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)
        return Response(self.get_serializer(fresh_lead(lead)).data)


    @action(detail=True, methods=["post"])
    def mpesa(self, request, pk=None):
        """Sends the customer an M-Pesa prompt. The payment is recorded only once Safaricom confirms it."""
        lead = self.get_object()
        self._guard(lead)
        try:
            prompt = mpesa_service.start_payment(lead, request.user, request.data.get("phone"), request.data.get("amount"))
        except ValueError as e:
            return Response({"detail": str(e)}, status=400)
        except mpesa_service.MpesaNotConfigured:
            return Response({"detail": "M-Pesa is not set up on this server yet. Add the MPESA_ settings to backend/.env."}, status=503)
        except mpesa_service.MpesaError as e:
            return Response({"detail": str(e)}, status=502)
        return Response(MpesaRequestSerializer(prompt).data, status=201)


# ---------- catalogue ----------
class StrategyViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Everyone can list lead sources. Only managers add, edit or delete them."""
    serializer_class = StrategySerializer
    pagination_class = None

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdminRole()]

    def get_queryset(self):
        qs = LeadStrategy.objects.all()
        return qs if services.is_admin(self.request.user) else qs.filter(active=True)


class CategoryViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Product categories. Everyone reads the active ones; only managers add, update and delete them."""
    serializer_class = ProductCategorySerializer
    pagination_class = None

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdminRole()]

    def get_queryset(self):
        qs = ProductCategory.objects.all()
        return qs if services.is_admin(self.request.user) else qs.filter(active=True)


class ProductViewSet(ProtectedDeleteMixin, viewsets.ModelViewSet):
    """Products and packages. Everyone reads the active ones; only managers add, update and delete."""
    serializer_class = ProductSerializer
    pagination_class = None

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in ("list", "retrieve") else [IsAdminRole()]

    def get_queryset(self):
        qs = Product.objects.all()
        return qs if services.is_admin(self.request.user) else qs.filter(active=True)


# ---------- M-Pesa ----------
@api_view(["GET"])
def mpesa_status(request, lead_id, pk):
    """The state of one M-Pesa prompt. While it waits, Safaricom is asked for the answer, so payments land even without a callback."""
    lead = get_object_or_404(services.visible_leads(request.user), pk=lead_id)
    prompt = get_object_or_404(MpesaPayment, pk=pk, lead=lead)
    forced = request.query_params.get("refresh") == "1"  # the Refresh button: ask Safaricom now, not after the usual wait
    if prompt.status == MpesaPayment.Status.PENDING and (forced or timezone.now() - prompt.created_at >= mpesa_service.CHECK_AFTER):
        prompt = mpesa_service.reconcile(prompt)
    return Response(MpesaRequestSerializer(prompt).data)


@api_view(["POST"])
def mpesa_resend(request, lead_id, pk):
    """Sends the prompt again to the same phone for the same amount, once the earlier one has ended without a payment."""
    lead = get_object_or_404(services.visible_leads(request.user), pk=lead_id)
    if not services.can_update(request.user, lead):
        raise PermissionDenied("You cannot update this lead.")
    prompt = get_object_or_404(MpesaPayment, pk=pk, lead=lead)
    try:
        new_prompt = mpesa_service.resend(prompt, request.user)
    except ValueError as e:
        return Response({"detail": str(e)}, status=400)
    except mpesa_service.MpesaNotConfigured:
        return Response({"detail": "M-Pesa is not set up on this server yet. Add the MPESA_ settings to backend/.env."}, status=503)
    except mpesa_service.MpesaError as e:
        return Response({"detail": str(e)}, status=502)
    return Response(MpesaRequestSerializer(new_prompt).data, status=201)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def mpesa_callback(request):
    """Safaricom posts here once the customer answers the prompt. The body is never trusted alone; see core/mpesa.py."""
    try:
        mpesa_service.handle_callback(request.data)
    except Exception:  # Safaricom needs an acknowledgement either way; the status check still settles the request
        log.exception("M-Pesa callback could not be processed")
    return Response({"ResultCode": 0, "ResultDesc": "Accepted"})


# ---------- single endpoints ----------
@api_view(["GET"])
def me(request):
    u = request.user
    return Response({"id": u.id, "username": u.username, "name": u.display_name, "role": services.role_of(u)})


@api_view(["GET"])
def summary(request):
    return Response(services.dashboard_summary(request.user, *date_params(request)))


@api_view(["GET"])
@permission_classes([IsAdminRole])
def sales_report(request):
    """Completed leads for a date range, optionally one representative. Add export=csv to download."""
    data = services.sales_report(*date_params(request), request.query_params.get("rep") or None)
    if request.query_params.get("export") != "csv":
        return Response(data)
    resp = HttpResponse(content_type="text/csv")
    resp["Content-Disposition"] = 'attachment; filename="sales-report.csv"'
    w = csv.writer(resp)
    w.writerow(["Reference", "Completed", "Company", "Contact", "Sales representative", "Lead source", "Products", "Value", "Commission split", "Commission"])
    for r in data["rows"]:
        w.writerow([r["reference_id"], r["completed_at"], r["company_name"], r["contact_name"], r["rep"], r["strategy"],
                    r["products"], r["value"], r["commission_split"], r["commission"]])
    t = data["totals"]
    w.writerow([])
    w.writerow(["Totals", "", "", "", "", "", f"{t['sales']} sales", t["value"], "", t["commission"]])
    return resp
