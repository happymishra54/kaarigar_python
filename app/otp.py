import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import PhoneOTP

OTP_EXPIRY_MINUTES = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_ATTEMPTS = 5


def normalize_phone(raw_phone: str) -> str:
    """Keep digits only and normalize 10-digit Indian numbers to +91XXXXXXXXXX."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    if digits:
        return f"+{digits}"
    return ""


def generate_otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def can_send_otp(phone: str) -> tuple[bool, int]:
    """Return (allowed, seconds_remaining) for resend cooldown."""
    last_otp = PhoneOTP.objects.filter(phone=phone).order_by("-created_at").first()
    if not last_otp:
        return True, 0
    elapsed = (timezone.now() - last_otp.created_at).total_seconds()
    if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
        return False, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed)
    return True, 0


def create_and_send_otp(phone: str, purpose: str = "auth") -> tuple[bool, str]:
    """Create a hashed OTP record and deliver it (prints to console when DEBUG=True)."""
    allowed, wait_seconds = can_send_otp(phone)
    if not allowed:
        return False, f"Please wait {wait_seconds}s before requesting a new OTP."

    # Invalidate any older unused OTPs for this phone
    PhoneOTP.objects.filter(phone=phone, is_used=False).update(is_used=True)

    raw_code = generate_otp_code()
    otp = PhoneOTP(
        phone=phone,
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=OTP_EXPIRY_MINUTES),
    )
    otp.set_code(raw_code)
    otp.save()

    if settings.DEBUG:
        print("\n" + "=" * 48)
        print(f" [KAARIGAR DEV OTP] Phone: {phone} | Code: {raw_code}")
        print(f" Valid for {OTP_EXPIRY_MINUTES} minutes ({purpose})")
        print("=" * 48 + "\n")
    else:
        # TODO: Call your SMS provider API here (MSG91 / Fast2SMS / Twilio)
        pass

    return True, "OTP sent successfully."


def verify_otp_code(phone: str, raw_code: str) -> tuple[bool, str]:
    """Verify submitted 6-digit OTP against the latest active record."""
    otp = (
        PhoneOTP.objects.filter(phone=phone, is_used=False)
        .order_by("-created_at")
        .first()
    )
    if not otp:
        return False, "No active OTP found. Please request a new code."

    if otp.is_expired:
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return False, "This OTP has expired. Please request a new code."

    if otp.attempts >= OTP_MAX_ATTEMPTS:
        otp.is_used = True
        otp.save(update_fields=["is_used"])
        return False, "Too many wrong attempts. Please request a new OTP."

    if not otp.verify_code(raw_code.strip()):
        otp.attempts += 1
        otp.save(update_fields=["attempts"])
        remaining = OTP_MAX_ATTEMPTS - otp.attempts
        return False, f"Invalid OTP. {remaining} attempt(s) left."

    otp.is_used = True
    otp.save(update_fields=["is_used"])
    return True, "Phone verified."