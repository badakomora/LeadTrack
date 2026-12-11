"""Django's own /admin is only a recovery tool for the superuser. Everyone, including managers, uses the web system."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Comment, Lead, LeadItem, LeadStrategy, Product, ProductCategory, User

admin.site.register(User, UserAdmin)
admin.site.register([ProductCategory, Product, LeadStrategy, Lead, LeadItem, Comment])
