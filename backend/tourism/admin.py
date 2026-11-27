"""Admin = the role-based dashboards.

Roles (created by `python manage.py setup_roles`):
  Tourism Admin        — everything
  Accommodation Owner  — only their own accommodation and its bookings
  Tour Guide           — only their own guide profile
  Safety Admin         — safety alerts and SOS requests
  Community Vendor     — reserved for the Local Market (next phase)
"""
from django.contrib import admin, messages

from engine import bookings as booking_service
from engine import services as service_logic

from .models import (Accommodation, Booking, Destination, PhonePreference, Review, SafetyAlert, ServiceProvider,
                     ServiceRequest, SmsLog, SosRequest)
from .repo import REPO


def _full_access(request):
    u = request.user
    return u.is_superuser or u.groups.filter(name="Tourism Admin").exists()


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "budget_level", "family_friendly", "is_published", "is_demo")
    list_filter = ("is_published", "budget_level", "family_friendly", "region")
    search_fields = ("name", "summary", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Accommodation)
class AccommodationAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "destination", "price_from_ugx", "rooms", "bookable", "provider_phone", "is_demo")
    list_filter = ("kind", "bookable", "is_demo", "destination")
    search_fields = ("name",)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if _full_access(request) else qs.filter(owner=request.user)

    def save_model(self, request, obj, form, change):
        if not change and not obj.owner_id and not _full_access(request):
            obj.owner = request.user
        super().save_model(request, obj, form, change)


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("ref", "accommodation_name", "traveler_name", "traveler_phone", "check_in", "nights",
                    "guests", "status", "channel", "created_at")
    list_filter = ("status", "channel", "check_in")
    search_fields = ("ref", "traveler_phone", "traveler_name", "accommodation_name")
    actions = ["confirm_and_notify", "decline_and_notify"]
    readonly_fields = ("created_at", "updated_at")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if _full_access(request) else qs.filter(accommodation__owner=request.user)

    def _respond(self, request, queryset, accept):
        done = 0
        for b in queryset.filter(status="pending"):
            booking_service.respond(REPO, ref=b.ref, from_phone=b.provider_phone, accept=accept)
            done += 1
        self.message_user(request, f"{done} booking(s) updated and traveller notified by SMS.", messages.SUCCESS)

    @admin.action(description="Confirm selected bookings (sends SMS)")
    def confirm_and_notify(self, request, queryset):
        self._respond(request, queryset, True)

    @admin.action(description="Decline selected bookings (sends SMS)")
    def decline_and_notify(self, request, queryset):
        self._respond(request, queryset, False)


@admin.register(ServiceProvider)
class ServiceProviderAdmin(admin.ModelAdmin):
    list_display = ("name", "kind", "verified", "verified_by", "licence_no", "verified_on", "bookable", "is_demo")
    list_filter = ("kind", "verified", "bookable", "is_demo", "destinations")
    search_fields = ("name", "licence_no", "verified_by")
    filter_horizontal = ("destinations",)
    fieldsets = (
        (None, {"fields": ("kind", "name", "destinations", "languages", "description", "user", "is_demo")}),
        ("Service & price", {"fields": ("vehicle", "capacity", "price_from_ugx", "price_unit", "phone", "bookable")}),
        ("Verification (only tick 'verified' after checking the licence with the issuing body)",
         {"fields": ("verified", "verified_by", "licence_no", "verified_on")}),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if _full_access(request) else qs.filter(user=request.user)

    def get_readonly_fields(self, request, obj=None):
        # Providers can edit their profile but cannot verify themselves.
        return () if _full_access(request) else ("verified", "verified_by", "licence_no", "verified_on")


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("ref", "provider_name", "kind", "traveler_name", "traveler_phone", "date", "pickup", "status", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("ref", "traveler_phone", "provider_name")
    actions = ["confirm_and_notify", "decline_and_notify"]

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if _full_access(request) else qs.filter(provider__user=request.user)

    def _respond(self, request, queryset, accept):
        done = 0
        for r in queryset.filter(status="pending"):
            service_logic.respond(REPO, ref=r.ref, from_phone=r.provider_phone, accept=accept)
            done += 1
        self.message_user(request, f"{done} request(s) updated and traveller notified by SMS.", messages.SUCCESS)

    @admin.action(description="Confirm selected requests (sends SMS)")
    def confirm_and_notify(self, request, queryset):
        self._respond(request, queryset, True)

    @admin.action(description="Decline selected requests (sends SMS)")
    def decline_and_notify(self, request, queryset):
        self._respond(request, queryset, False)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("provider", "rating", "request_ref", "created_at", "comment")
    list_filter = ("rating",)


@admin.register(SafetyAlert)
class SafetyAlertAdmin(admin.ModelAdmin):
    list_display = ("title", "level", "destination", "verified", "active", "source", "created_at")
    list_filter = ("level", "verified", "active")

    def save_model(self, request, obj, form, change):
        if not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(SosRequest)
class SosRequestAdmin(admin.ModelAdmin):
    list_display = ("created_at", "phone", "channel", "status", "message")
    list_filter = ("status", "channel")


@admin.register(SmsLog)
class SmsLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "direction", "to", "status", "message")
    list_filter = ("direction",)
    search_fields = ("to", "message")


admin.site.register(PhonePreference)
