from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Avg, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import BookingForm, LoginForm, RegistrationForm, ServiceForm, WorkerProfileForm
from .models import Booking, Category, Favorite, Review, Service, User, WorkerProfile


def home(request):
    search = request.GET.get("search", "").strip()
    city = request.GET.get("city", "").strip()
    state = request.GET.get("state", "").strip()
    verified_profiles = WorkerProfile.objects.filter(
        is_verified=True,
        user__status=True,
        user__role=User.Role.WORKER,
    )
    workers = WorkerProfile.objects.filter(
        is_verified=True,
        user__status=True,
        user__role=User.Role.WORKER,
    ).select_related("user").annotate(average_rating=Avg("user__reviews_received__rating"))
    if search:
        workers = workers.filter(
            Q(bio__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
            | Q(user__services__title__icontains=search)
            | Q(user__services__category__name__icontains=search)
        ).distinct()
    if city:
        workers = workers.filter(Q(city__icontains=city) | Q(user__city__icontains=city))
    if state:
        workers = workers.filter(Q(state__icontains=state) | Q(user__state__icontains=state))
    workers = workers.order_by("-created_at")[:12]
    context = {
        "categories": Category.objects.filter(status=True).order_by("name"),
        "services": Service.objects.filter(status=True, worker__status=True).select_related(
            "category", "worker"
        ).filter(worker__worker_profile__is_verified=True).order_by("-created_at")[:6],
        "workers": workers,
        "favorite_ids": set(
            Favorite.objects.filter(customer=request.user).values_list("worker_id", flat=True)
        ) if request.user.is_authenticated and request.user.role == User.Role.CUSTOMER else set(),
        "verified_workers": verified_profiles.count(),
        "total_bookings": Booking.objects.filter(status=Booking.Status.COMPLETED).count(),
        "total_cities": verified_profiles.exclude(city="").values("city").distinct().count(),
        "average_rating": verified_profiles.filter(
            user__reviews_received__isnull=False
        ).aggregate(value=Avg("user__reviews_received__rating"))["value"] or 0,
        "reverse_geocode_url": settings.GEOCODER_REVERSE_URL,
        "search": search,
        "city": city,
        "state": state,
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
