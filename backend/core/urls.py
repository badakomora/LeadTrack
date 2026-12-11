from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register("leads", views.LeadViewSet, basename="lead")
router.register("users", views.UserViewSet, basename="user")
router.register("strategies", views.StrategyViewSet, basename="strategy")
router.register("categories", views.CategoryViewSet, basename="category")
router.register("products", views.ProductViewSet, basename="product")

urlpatterns = [
    path("mpesa/callback/", views.mpesa_callback),
    path("leads/<int:lead_id>/mpesa/<int:pk>/", views.mpesa_status),
    path("leads/<int:lead_id>/mpesa/<int:pk>/resend/", views.mpesa_resend),
    path("me/", views.me),
    path("summary/", views.summary),
    path("reports/sales/", views.sales_report),
    path("", include(router.urls)),
]
