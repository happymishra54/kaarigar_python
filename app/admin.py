from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.html import format_html
from django.urls import reverse

from .models import Booking, Category, Favorite, Review, Service, User, WorkerProfile


@admin.register(User)
class KaarigarUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Kaarigar profile", {"fields": ("role", "phone", "city", "state", "address", "status")}),
    )
    list_display = ("username", "email", "role", "status", "is_staff")
    list_filter = ("role", "status", "is_staff")


@admin.register(WorkerProfile)
class WorkerProfileAdmin(admin.ModelAdmin):
    exclude = ("aadhaar_image",)
    readonly_fields = ("verification_document",)
    list_display = ("user", "city", "state", "is_verified")
    list_filter = ("is_verified", "state", "city")

    @admin.display(description="Identity document")
    def verification_document(self, obj):
        if not obj or not obj.aadhaar_image:
            return "No document uploaded"
        url = reverse("private_worker_document", args=(obj.pk,))
        return format_html('<a href="{}">Download identity document</a>', url)


admin.site.register((Category, Service, Booking, Review, Favorite))
