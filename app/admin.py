from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import Category
from .models import Booking, PhoneOTP, Review, Service, WorkerProfile, User
from .models import LeadEnquiry
admin.site.site_header = "Kaarigar Admin"
admin.site.site_title = "Kaarigar Admin Portal"
admin.site.index_title = "Manage Platform, Workers & Bookings"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "phone", "email", "role", "is_phone_verified", "is_staff", "is_active")
    list_filter = ("role", "is_phone_verified", "is_staff", "is_superuser", "is_active")
    search_fields = ("username", "phone", "email", "first_name", "last_name")
    ordering = ("-date_joined",)

    fieldsets = BaseUserAdmin.fieldsets + (
        ("Kaarigar Details", {"fields": ("role", "phone", "is_phone_verified")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Kaarigar Details", {"fields": ("role", "phone", "is_phone_verified")}),
    )


@admin.register(PhoneOTP)
class PhoneOTPAdmin(admin.ModelAdmin):
    list_display = ("phone", "purpose", "attempts", "is_used", "expires_at", "created_at")
    list_filter = ("is_used", "purpose", "created_at")
    search_fields = ("phone",)
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)


@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "city", "is_verified", "created_at")
    list_filter = ("is_verified", "city")
    search_fields = ("user__username", "user__phone", "city")
    list_editable = ("is_verified",)
    actions = ["mark_verified", "mark_unverified"]

    @admin.action(description="Mark selected workers as Verified")
    def mark_verified(self, request, queryset):
        queryset.update(is_verified=True)

    @admin.action(description="Mark selected workers as Unverified")
    def mark_unverified(self, request, queryset):
        queryset.update(is_verified=False)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("title", "worker", "price", "created_at")
    list_filter = ("created_at",)
    search_fields = ("title", "worker__user__username")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "worker", "service", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("customer__username", "customer__phone", "worker__user__username")
    list_editable = ("status",)
    ordering = ("-created_at",)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("booking", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("comment", "booking__customer__username", "booking__worker__user__username")

@admin.register(LeadEnquiry)
class LeadEnquiryAdmin(admin.ModelAdmin):
    list_display = ("worker", "customer", "category", "action", "created_at")
    list_filter = ("action", "category", "created_at")
    search_fields = ("worker__username", "worker__phone", "customer__username")
    readonly_fields = ("created_at",)
    ordering = ("-created_at",)