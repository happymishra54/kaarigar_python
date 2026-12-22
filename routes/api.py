import json
from datetime import date, time
from decimal import Decimal, InvalidOperation
from json import JSONDecodeError

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import path
from django.views.decorators.http import require_GET, require_POST

from app.models import Booking, Category, Service, User, WorkerProfile


@require_GET
def categories(request):
    rows = Category.objects.filter(status=True).order_by("name")
    return JsonResponse({"results": [
        {"id": row.pk, "name": row.name, "slug": row.slug, "description": row.description}
        for row in rows
    ]})


@require_GET
def services(request):
    rows = Service.objects.filter(
        status=True, worker__status=True, worker__worker_profile__is_verified=True
    ).select_related(
        "category", "worker"
    ).order_by("-created_at")
    return JsonResponse({"results": [
        {
            "id": row.pk,
            "title": row.title,
            "slug": row.slug,
            "description": row.description,
            "price": str(row.price),
            "category": row.category.name,
            "worker": row.worker.get_full_name() or row.worker.username,
        }
        for row in rows
    ]})


@require_GET
def workers(request):
    rows = WorkerProfile.objects.filter(
        is_verified=True, user__status=True, user__role=User.Role.WORKER
    ).select_related("user").order_by("-created_at")
    search = request.GET.get("search", "").strip()
    city = request.GET.get("city", "").strip()
    if search:
        rows = rows.filter(bio__icontains=search)
    if city:
        rows = rows.filter(city__icontains=city)
    return JsonResponse({"results": [
        {
            "id": row.user_id,
            "name": row.user.get_full_name() or row.user.username,
            "bio": row.bio,
            "city": row.city,
            "state": row.state,
            "daily_wage": str(row.daily_wage) if row.daily_wage is not None else None,
        }
        for row in rows
    ]})


@require_POST
def bookings(request):
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    if request.user.role != User.Role.CUSTOMER:
        return JsonResponse({"detail": "Only customers can create bookings."}, status=403)
    try:
        payload = json.loads(request.body)
        service = get_object_or_404(
            Service,
            pk=payload.get("service_id"),
            status=True,
            worker__status=True,
            worker__worker_profile__is_verified=True,
        )
        booking_date = date.fromisoformat(payload["booking_date"])
        booking_time = time.fromisoformat(payload["booking_time"])
        address = payload["address"]
        if not isinstance(address, str):
            raise ValueError
        address = address.strip()
        amount = Decimal(payload.get("amount", service.price))
    except (JSONDecodeError, KeyError, TypeError, ValueError, InvalidOperation):
        return JsonResponse(
            {"detail": "Provide a valid service, date, time, address, and amount."},
            status=400,
        )
    if not address or not amount.is_finite() or amount != service.price:
        return JsonResponse(
            {"detail": "Address is required and amount must match the service price."},
            status=400,
        )
    booking = Booking.objects.create(
        customer=request.user,
        worker=service.worker,
        service=service,
        booking_date=booking_date,
        booking_time=booking_time,
        address=address,
        amount=service.price,
    )
    return JsonResponse(
        {"id": booking.pk, "booking_number": booking.booking_number, "status": booking.status},
        status=201,
    )


urlpatterns = [
    path("categories/", categories, name="api_categories"),
    path("services/", services, name="api_services"),
    path("workers/", workers, name="api_workers"),
    path("bookings/", bookings, name="api_bookings"),
]
