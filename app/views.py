from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Avg, Q
from django.http import FileResponse, Http404, request
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from .models import Booking, LeadEnquiry, Service, User, WorkerProfile
from .forms import BookingForm, LoginForm, RegistrationForm, ServiceForm, WorkerProfileForm
from .models import Booking, Category, Favorite, Review, Service, User, WorkerProfile
import uuid
from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import redirect, render
from .models import User, WorkerProfile
from .otp import create_and_send_otp, normalize_phone, verify_otp_code
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Q
from .models import Category, WorkerProfile, haversine_km
from .models import Booking, Service, User, WorkerProfile
import json
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.shortcuts import redirect, render
from .models import Category, LeadEnquiry, WorkerProfile


def home(request):
    search = request.GET.get("search", "").strip()
    city = request.GET.get("city", "").strip()
    state = request.GET.get("state", "").strip()

    workers_qs = WorkerProfile.objects.select_related("user").filter(is_verified=True)

    if search:
        workers_qs = workers_qs.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(city__icontains=search)
            | Q(state__icontains=search)
            | Q(address__icontains=search)
            | Q(bio__icontains=search)
            | Q(user__services__title__icontains=search)
            | Q(user__services__category__name__icontains=search)
        ).distinct()

    if city:
        workers_qs = workers_qs.filter(city__icontains=city)

    if state:
        workers_qs = workers_qs.filter(state__icontains=state)

    workers = list(workers_qs)

    # Distance sorting using Haversine formula when lat/lng are present
    user_lat = request.GET.get("lat")
    user_lng = request.GET.get("lng")
    location_active = False

    if user_lat and user_lng:
        try:
            u_lat = float(user_lat)
            u_lng = float(user_lng)
            location_active = True

            for w in workers:
                if w.latitude is not None and w.longitude is not None:
                    w.distance_km = round(haversine_km(u_lat, u_lng, w.latitude, w.longitude), 1)
                else:
                    w.distance_km = None

            workers.sort(key=lambda w: (w.distance_km is None, w.distance_km or 9999))
        except ValueError:
            location_active = False

    services = Service.objects.select_related("category", "worker").filter(status=True)[:6]

    context = {
        "categories": Category.objects.filter(status=True),
        "services": services,
        "workers": workers,
        "search": search,
        "city": city,
        "state": state,
        "location_active": location_active,
        "user_lat": user_lat or "",
        "user_lng": user_lng or "",
        "verified_workers": WorkerProfile.objects.filter(is_verified=True).count(),
        "total_cities": WorkerProfile.objects.filter(is_verified=True)
        .exclude(city="")
        .values("city")
        .distinct()
        .count(),
    }
    return render(request, "welcome.html", context)

def service_detail(request, slug):
    service = get_object_or_404(
        Service.objects.select_related("category", "worker", "worker__worker_profile"),
        slug=slug,
        status=True,
        worker__status=True,
        worker__worker_profile__is_verified=True,
    )
    return render(request, "user/service/show.html", {"service": service})


def worker_detail(request, worker_id):
    profile = get_object_or_404(
        WorkerProfile.objects.select_related("user").prefetch_related(
            "user__services__category", "user__reviews_received__customer"
        ),
        pk=worker_id,
        is_verified=True,
        user__status=True,
    )
    return render(request, "worker/show.html", {"worker": profile})


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your Kaarigar account is ready.")
        return redirect("dashboard")
    return render(request, "auth/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = LoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if not user.status:
            form.add_error(None, "This account is currently disabled.")
        else:
            login(request, user)
            return redirect("dashboard")
    return render(request, "auth/login.html", {"form": form})


@login_required
def dashboard(request):
    user = request.user
    if user.role == User.Role.ADMIN or user.is_staff or user.is_superuser:
        if not (user.is_staff or user.is_superuser):
            raise Http404
        context = {
            "users_count": User.objects.filter(role__in=(User.Role.CUSTOMER, User.Role.ADMIN)).count(),
            "workers_count": User.objects.filter(role=User.Role.WORKER).count(),
            "categories_count": Category.objects.count(),
            "services_count": Service.objects.count(),
            "bookings_count": Booking.objects.count(),
            "pending_workers": WorkerProfile.objects.filter(is_verified=False).select_related("user"),
            "recent_bookings": Booking.objects.select_related("customer", "worker", "service").order_by(
                "-created_at"
            )[:10],
        }
        return render(request, "admin/dashboard.html", context)
    if user.role == User.Role.WORKER:
        profile = WorkerProfile.objects.filter(user=user).first()
        bookings = Booking.objects.filter(worker=user).select_related("customer", "service").order_by(
            "-created_at"
        )
        return render(request, "worker/dashboard.html", {
            "profile": profile,
            "bookings": bookings[:10],
            "services_count": Service.objects.filter(worker=user).count(),
            "pending_count": bookings.filter(status=Booking.Status.PENDING).count(),
            "completed_count": bookings.filter(status=Booking.Status.COMPLETED).count(),
        })
    bookings = Booking.objects.filter(customer=user).select_related(
        "worker", "service", "service__category"
    ).order_by("-created_at")
    favorites = Favorite.objects.filter(customer=user).select_related(
        "worker", "worker__worker_profile"
    )
    return render(request, "customer/dashboard.html", {
        "bookings": bookings[:10],
        "favorites": favorites,
        "bookings_count": bookings.count(),
        "pending_count": bookings.filter(status=Booking.Status.PENDING).count(),
        "completed_count": bookings.filter(status=Booking.Status.COMPLETED).count(),
    })


@login_required
def create_booking(request, service_id):
    service = get_object_or_404(
        Service,
        pk=service_id,
        status=True,
        worker__status=True,
        worker__worker_profile__is_verified=True,
    )
    if request.user.role != User.Role.CUSTOMER:
        messages.error(request, "Only customer accounts can book a service.")
        return redirect("service_detail", slug=service.slug)
    form = BookingForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        booking = form.save(commit=False)
        booking.customer = request.user
        booking.worker = service.worker
        booking.service = service
        booking.amount = service.price
        booking.save()
        messages.success(request, f"Booking {booking.booking_number} was placed.")
        return redirect("dashboard")
    return render(request, "user/service/bookings/create.html", {"form": form, "service": service})


@login_required
def manage_services(request):
    if request.user.role != User.Role.WORKER:
        raise Http404
    services = Service.objects.filter(worker=request.user).select_related("category").order_by("-created_at")
    return render(request, "worker/services/index.html", {"services": services})


@login_required
def edit_worker_profile(request):
    if request.user.role != User.Role.WORKER:
        raise Http404
    profile, _ = WorkerProfile.objects.get_or_create(user=request.user)
    form = WorkerProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            saved_profile = form.save()
            User.objects.filter(pk=request.user.pk).update(
                phone=saved_profile.mobile,
                city=saved_profile.city,
                state=saved_profile.state,
                address=saved_profile.address,
            )
        messages.success(request, "Your worker profile has been updated.")
        return redirect("dashboard")
    return render(request, "worker/profile/edit.html", {"form": form})


@login_required
def private_worker_document(request, profile_id):
    if not request.user.is_staff:
        raise Http404
    profile = get_object_or_404(WorkerProfile, pk=profile_id)
    if not profile.aadhaar_image:
        raise Http404
    profile.aadhaar_image.open("rb")
    return FileResponse(
        profile.aadhaar_image,
        as_attachment=True,
        filename=profile.aadhaar_image.name.rsplit("/", 1)[-1],
    )


@login_required
def create_service(request):
    if request.user.role != User.Role.WORKER:
        raise Http404
    form = ServiceForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        service = form.save(commit=False)
        service.worker = request.user
        service.save()
        messages.success(request, "Your service listing has been saved.")
        return redirect("manage_services")
    return render(request, "worker/services/form.html", {"form": form, "title": "Add a service"})


@login_required
def edit_service(request, service_id):
    if request.user.role != User.Role.WORKER:
        raise Http404
    service = get_object_or_404(Service, pk=service_id, worker=request.user)
    form = ServiceForm(request.POST or None, request.FILES or None, instance=service)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your service listing has been updated.")
        return redirect("manage_services")
    return render(request, "worker/services/form.html", {"form": form, "title": "Edit service"})


@login_required
@require_POST
def delete_service(request, service_id):
    if request.user.role != User.Role.WORKER:
        raise Http404
    service = get_object_or_404(Service, pk=service_id, worker=request.user)
    service.delete()
    messages.success(request, "The service listing has been removed.")
    return redirect("manage_services")


@login_required
def create_review(request, booking_id):
    booking = get_object_or_404(
        Booking,
        pk=booking_id,
        customer=request.user,
        status=Booking.Status.COMPLETED,
    )
    if hasattr(booking, "review"):
        messages.info(request, "You have already reviewed this booking.")
        return redirect("dashboard")
    if request.method == "POST":
        try:
            rating = int(request.POST.get("rating", ""))
        except ValueError:
            rating = 0
        comment = request.POST.get("comment", "").strip()
        if rating not in range(1, 6):
            messages.error(request, "Choose a rating from 1 to 5.")
        else:
            Review.objects.create(
                booking=booking,
                customer=request.user,
                worker=booking.worker,
                rating=rating,
                comment=comment,
            )
            messages.success(request, "Thank you for reviewing your worker.")
            return redirect("dashboard")
    return render(request, "customer/review.html", {"booking": booking})


@login_required
@require_POST
def cancel_booking(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id, customer=request.user)
    if request.method == "POST" and booking.status == Booking.Status.PENDING:
        booking.status = Booking.Status.CANCELLED
        booking.save(update_fields=("status", "updated_at"))
        messages.success(request, "The booking was cancelled.")
    return redirect("dashboard")


@login_required
@require_POST
def toggle_favorite(request, worker_id):
    if request.user.role != User.Role.CUSTOMER:
        messages.error(request, "Favorites are available to customer accounts.")
        return redirect("home")
    worker = get_object_or_404(
        User,
        pk=worker_id,
        role=User.Role.WORKER,
        status=True,
        worker_profile__is_verified=True,
    )
    favorite, created = Favorite.objects.get_or_create(customer=request.user, worker=worker)
    if not created:
        favorite.delete()
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect("home")


@login_required
@require_POST
def update_booking_status(request, booking_id):
    booking = get_object_or_404(Booking, pk=booking_id, worker=request.user)
    allowed = {
        Booking.Status.PENDING: {Booking.Status.ACCEPTED, Booking.Status.CANCELLED},
        Booking.Status.ACCEPTED: {Booking.Status.IN_PROGRESS, Booking.Status.CANCELLED},
        Booking.Status.IN_PROGRESS: {Booking.Status.COMPLETED},
    }
    new_status = request.POST.get("status")
    if new_status not in allowed.get(booking.status, set()):
        messages.error(request, "That booking status change is not allowed.")
    else:
        booking.status = new_status
        booking.save(update_fields=("status", "updated_at"))
        messages.success(request, "Booking status updated.")
    return redirect("dashboard")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        phone = normalize_phone(request.POST.get("phone", ""))
        if len(phone) < 10:
            messages.error(request, "Please enter a valid 10-digit mobile number.")
            return render(request, "auth/login.html")

        user = User.objects.filter(phone=phone).first()
        if not user:
            messages.error(request, "No account found with this number. Please register first.")
            return redirect("register")

        if user.role == User.Role.ADMIN or user.is_superuser:
            messages.error(request, "Admin accounts must sign in via /admin/.")
            return redirect("/admin/")

        ok, msg = create_and_send_otp(phone, purpose="login")
        if not ok:
            messages.error(request, msg)
            return render(request, "auth/login.html")

        request.session["otp_phone"] = phone
        request.session["otp_purpose"] = "login"
        request.session.pop("otp_reg_data", None)
        messages.success(request, f"We sent a 6-digit code to {phone}.")
        return redirect("verify_otp")

    return render(request, "auth/login.html")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        full_name = (request.POST.get("full_name") or "").strip()
        phone = normalize_phone(request.POST.get("phone", ""))
        role = request.POST.get("role", User.Role.CUSTOMER)

        if not full_name:
            messages.error(request, "Please enter your full name.")
            return render(request, "auth/register.html")

        if len(phone) < 10:
            messages.error(request, "Please enter a valid 10-digit mobile number.")
            return render(request, "auth/register.html")

        if role not in (User.Role.CUSTOMER, User.Role.WORKER):
            role = User.Role.CUSTOMER

        if User.objects.filter(phone=phone).exists():
            messages.error(request, "This mobile number is already registered. Please log in.")
            return redirect("login")

        ok, msg = create_and_send_otp(phone, purpose="register")
        if not ok:
            messages.error(request, msg)
            return render(request, "auth/register.html")

        request.session["otp_phone"] = phone
        request.session["otp_purpose"] = "register"
        request.session["otp_reg_data"] = {
            "full_name": full_name,
            "role": role,
        }
        messages.success(request, f"We sent a 6-digit verification code to {phone}.")
        return redirect("verify_otp")

    return render(request, "auth/register.html")


def verify_otp_view(request):
    phone = request.session.get("otp_phone")
    purpose = request.session.get("otp_purpose", "login")
    if not phone:
        return redirect("login")

    if request.method == "POST":
        raw_code = (request.POST.get("otp") or "").strip()
        ok, msg = verify_otp_code(phone, raw_code)
        if not ok:
            messages.error(request, msg)
            return render(request, "auth/verify_otp.html", {"phone": phone, "purpose": purpose})

        if purpose == "register":
            reg = request.session.pop("otp_reg_data", {}) or {}
            full_name = reg.get("full_name", "")
            parts = full_name.split(" ", 1)
            first_name = parts[0]
            last_name = parts[1] if len(parts) > 1 else ""
            role = reg.get("role", User.Role.CUSTOMER)

            username = f"u_{phone.replace('+', '')}_{uuid.uuid4().hex[:4]}"
            user = User(
                username=username,
                phone=phone,
                first_name=first_name,
                last_name=last_name,
                role=role,
                is_phone_verified=True,
            )
            user.set_unusable_password()
            user.save()

            if role == User.Role.WORKER:
                WorkerProfile.objects.get_or_create(user=user, defaults={"mobile": phone})

            messages.success(request, "Account created and phone verified!")
        else:
            user = User.objects.filter(phone=phone).first()
            if not user:
                messages.error(request, "Account not found. Please register.")
                return redirect("register")
            if not user.is_phone_verified:
                user.is_phone_verified = True
                user.save(update_fields=["is_phone_verified"])
            messages.success(request, "Welcome back!")

        request.session.pop("otp_phone", None)
        request.session.pop("otp_purpose", None)
        login(request, user)
        return redirect("dashboard")

    return render(request, "auth/verify_otp.html", {"phone": phone, "purpose": purpose})


def resend_otp_view(request):
    if request.method == "POST":
        phone = request.session.get("otp_phone")
        purpose = request.session.get("otp_purpose", "login")
        if not phone:
            return redirect("login")

        ok, msg = create_and_send_otp(phone, purpose=purpose)
        if ok:
            messages.success(request, f"A new OTP has been sent to {phone}.")
        else:
            messages.error(request, msg)

    return redirect("verify_otp")

@staff_member_required
def admin_dashboard(request):
    context = {
        "total_users": User.objects.count(),
        "total_services": Service.objects.count(),
        "total_bookings": Booking.objects.count(),
        "pending_workers_count": WorkerProfile.objects.filter(is_verified=False).count(),
        "pending_workers": WorkerProfile.objects.filter(is_verified=False).select_related("user")[:6],
        "recent_bookings": Booking.objects.select_related("customer", "worker").order_by("-created_at")[:6],
    }
    return render(request, "admin/dashboard.html", context)


# for non login users, redirect to login page
@require_POST
def reveal_contact(request, worker_id):
    profile = get_object_or_404(
        WorkerProfile.objects.select_related("user"),
        pk=worker_id,
        is_verified=True,
    )

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = {}

    action = payload.get("action", "call")
    if action not in ("call", "whatsapp"):
        action = "call"

    user_lat = payload.get("lat")
    user_lng = payload.get("lng")

    # 1. Fallback between User.phone and WorkerProfile.mobile
    raw_phone = (profile.user.phone or profile.mobile or "").strip()
    digits = re.sub(r"\D", "", raw_phone)

    if not digits:
        return JsonResponse(
            {"ok": False, "error": "Phone number not added yet."},
            status=404,
        )

    # 2. Format for Indian tel: and WhatsApp links
    if len(digits) == 10:
        tel_url = f"tel:+91{digits}"
        wa_digits = f"91{digits}"
    else:
        tel_url = f"tel:+{digits}"
        wa_digits = digits

    # 3. Pre-filled WhatsApp message mentioning Kaarigar
    worker_name = profile.user.first_name or profile.user.get_full_name() or "there"
    city_part = f" in {profile.city}" if profile.city else ""
    wa_message = (
        f"Hi {worker_name}, I found your profile on Kaarigar{city_part} "
        f"and need help with a service. Are you available?"
    )
    whatsapp_url = f"https://wa.me/{wa_digits}?text={quote(wa_message)}"

    # 4. Log the enquiry (works for both logged-in and guest visitors)
    LeadEnquiry.objects.create(
        worker=profile,
        action=action,
        user=request.user if request.user.is_authenticated else None,
        latitude=user_lat if user_lat is not None else None,
        longitude=user_lng if user_lng is not None else None,
    )

    return JsonResponse(
        {
            "ok": True,
            "phone": raw_phone,
            "tel_url": tel_url,
            "whatsapp_url": whatsapp_url,
            "action": action,
        }
    )


@staff_member_required
def admin_dashboard(request):
    context = {
        "total_users": User.objects.count(),
        "total_services": Service.objects.count(),
        "total_bookings": Booking.objects.count(),
        "total_enquiries": LeadEnquiry.objects.count(),
        "pending_workers_count": WorkerProfile.objects.filter(is_verified=False).count(),
        "pending_workers": WorkerProfile.objects.filter(is_verified=False).select_related("user")[:6],
        "recent_bookings": Booking.objects.select_related("customer", "worker").order_by("-created_at")[:6],
        "recent_enquiries": LeadEnquiry.objects.select_related("customer", "worker", "category").order_by("-created_at")[:6],
    }
    return render(request, "admin/dashboard.html", context)

def workers_list(request):
    search = request.GET.get("search", "").strip()
    city = request.GET.get("city", "").strip()
    state = request.GET.get("state", "").strip()

    workers_qs = WorkerProfile.objects.select_related("user").filter(is_verified=True)

    if search:
        workers_qs = workers_qs.filter(
            Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__username__icontains=search)
            | Q(city__icontains=search)
            | Q(state__icontains=search)
            | Q(address__icontains=search)
            | Q(bio__icontains=search)
            | Q(user__services__title__icontains=search)
            | Q(user__services__category__name__icontains=search)
        ).distinct()

    if city:
        workers_qs = workers_qs.filter(city__icontains=city)

    if state:
        workers_qs = workers_qs.filter(state__icontains=state)

    workers = list(workers_qs)

    # Haversine distance sorting when lat/lng are provided
    user_lat = request.GET.get("lat")
    user_lng = request.GET.get("lng")
    location_active = False

    if user_lat and user_lng:
        try:
            u_lat = float(user_lat)
            u_lng = float(user_lng)
            location_active = True

            for w in workers:
                if w.latitude is not None and w.longitude is not None:
                    w.distance_km = round(haversine_km(u_lat, u_lng, w.latitude, w.longitude), 1)
                else:
                    w.distance_km = None

            workers.sort(key=lambda w: (w.distance_km is None, w.distance_km or 9999))
        except ValueError:
            location_active = False

    context = {
        "workers": workers,
        "categories": Category.objects.filter(status=True),
        "search": search,
        "city": city,
        "state": state,
        "location_active": location_active,
        "user_lat": user_lat or "",
        "user_lng": user_lng or "",
        "total_results": len(workers),
    }
    return render(request, "workers_list.html", context)

# Privacy Policy view

def privacy_policy(request):
    return render(request, "privacy_policy.html")

# terms and conditions view

def terms(request):
    return render(request, "terms.html")

def about(request):
    context = {
        "verified_workers": WorkerProfile.objects.filter(is_verified=True).count(),
        "total_categories": Category.objects.filter(status=True).count(),
        "total_cities": WorkerProfile.objects.filter(is_verified=True)
        .exclude(city="")
        .values("city")
        .distinct()
        .count(),
    }
    return render(request, "about.html", context)

#  Contact form view

def contact(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        topic = request.POST.get("topic", "General Enquiry").strip()
        message_text = request.POST.get("message", "").strip()

        if name and message_text:
            # Optional: print to console during dev testing (or save to DB/email later)
            print(f"[KAARIGAR CONTACT] {name} ({phone}) | {topic}: {message_text}")
            messages.success(
                request,
                "Thank you for reaching out! We have received your message and will get back to you soon.",
            )
            return redirect("contact")
        else:
            messages.error(request, "Please enter your name and message.")

    return render(request, "contact.html")