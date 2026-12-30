import uuid
from pathlib import Path
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible
from django.utils.text import slugify
from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
import math

@deconstructible
class PrivateDocumentStorage(FileSystemStorage):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("location", Path(settings.BASE_DIR) / "storage" / "private")
        super().__init__(*args, **kwargs)


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        WORKER = "worker", "Worker"
        CUSTOMER = "customer", "Customer"

    email = models.EmailField(unique=True, null=True, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    phone = models.CharField(max_length=30, unique=True, null=True, blank=True)
    is_phone_verified = models.BooleanField(default=False)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    profile_image = models.ImageField(upload_to="profiles/", blank=True)
    status = models.BooleanField(default=True)

    def __str__(self):
        return self.get_full_name() or self.username


class WorkerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="worker_profile")
    aadhaar_number = models.CharField(max_length=32, blank=True)
    aadhaar_image = models.ImageField(
        upload_to="worker-verification/",
        storage=PrivateDocumentStorage(),
        blank=True,
    )
    profile_image = models.ImageField(upload_to="workers/", blank=True)
    bio = models.TextField(blank=True)
    experience = models.CharField(max_length=100, blank=True)
    mobile = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100, blank=True)
    state = models.CharField(max_length=100, blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    daily_wage = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Worker profile: {self.user}"


class Category(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True, blank=True)
    icon = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Service(models.Model):
    worker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="services")
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="services")
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to="services/", blank=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title) or uuid.uuid4().hex[:8]
            self.slug = base_slug
            suffix = 2
            while Service.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base_slug}-{suffix}"
                suffix += 1
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        IN_PROGRESS = "in_progress", "In progress"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    booking_number = models.CharField(max_length=32, unique=True, blank=True)
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="customer_bookings")
    worker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="worker_bookings")
    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="bookings")
    booking_date = models.DateField()
    booking_time = models.TimeField()
    address = models.TextField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.booking_number:
            self.booking_number = f"BK{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.booking_number


class Review(models.Model):
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_given")
    worker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_received")
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rating}/5 for {self.worker}"


class Favorite(models.Model):
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorites")
    worker = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("customer", "worker"), name="unique_customer_worker_favorite")
        ]

    def __str__(self):
        return f"{self.customer} likes {self.worker}"



# phone otp model
class PhoneOTP(models.Model):
    phone = models.CharField(max_length=30, db_index=True)
    code_hash = models.CharField(max_length=128)
    purpose = models.CharField(max_length=20, default="auth")  # "login" or "register"
    attempts = models.PositiveSmallIntegerField(default=0)
    is_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]

    def set_code(self, raw_code: str):
        self.code_hash = make_password(raw_code)

    def verify_code(self, raw_code: str) -> bool:
        return check_password(raw_code, self.code_hash)

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"OTP for {self.phone} ({'used' if self.is_used else 'active'})"
    

class LeadEnquiry(models.Model):
    ACTION_CHOICES = [
        ("call", "Call"),
        ("whatsapp", "WhatsApp"),
    ]

    # Nullable so visitors can enquire without being forced to log in
    customer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="enquiries",
    )
    worker = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="received_enquiries",
    )
    category = models.ForeignKey(
        "Category",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES, default="call")
    user_lat = models.FloatField(null=True, blank=True)
    user_lng = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Lead Enquiry"
        verbose_name_plural = "Lead Enquiries"

    def __str__(self):
        caller = self.customer.username if self.customer else "Guest"
        return f"{caller} -> {self.worker.username} ({self.action})"


# Haversine formula to calculate distance between two lat/lng points in kilometers
def haversine_km(lat1, lng1, lat2, lng2):
    """Return distance in kilometers between two lat/lng points."""
    r = 6371.0  # Earth's radius in km
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lng2) - float(lng1))

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return r * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))