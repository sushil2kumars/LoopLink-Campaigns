from django.contrib import admin

from .models import Campaign, Enrollment, Offer


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ["name", "status", "starts_at", "ends_at", "version", "created_at"]
    list_filter = ["status"]
    search_fields = ["name"]


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ["campaign", "type", "position"]
    list_filter = ["type"]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ["campaign", "identity_type", "identity_norm", "created_at"]
    list_filter = ["identity_type"]
