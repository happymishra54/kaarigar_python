from datetime import date, time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from app.models import Booking, Category, Service, User, WorkerProfile


class MarketplaceTests(TestCase):
    def setUp(self):
        self.worker = User.objects.create_user(
            username="worker@example.com",
            email="worker@example.com",
            password="SecurePass123!",
            first_name="Asha",
            role=User.Role.WORKER,
        )
        self.profile = WorkerProfile.objects.create(
            user=self.worker, bio="Plumbing and pipe repair", city="Chandigarh", is_verified=True
        )
        self.category = Category.objects.create(name="Plumber", slug="plumber")
        self.service = Service.objects.create(
            worker=self.worker,
            category=self.category,
            title="Tap repair",
            description="Repair leaking taps.",
            price=Decimal("450.00"),
        )
        self.customer = User.objects.create_user(
            username="customer@example.com",
            email="customer@example.com",
            password="SecurePass123!",
            role=User.Role.CUSTOMER,
        )

    def test_home_lists_only_verified_workers_and_searches_services(self):
        response = self.client.get(reverse("home"), {"search": "Tap"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Asha")

        self.profile.is_verified = False
        self.profile.save(update_fields=("is_verified",))
        response = self.client.get(reverse("home"))
        self.assertNotContains(response, "Asha")

    def test_home_offers_location_detection_and_editable_city_state_fields(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, 'id="detect-location"')
        self.assertContains(response, 'id="location-status" class="visually-hidden"')
        self.assertContains(response, 'id="location-privacy" class="visually-hidden"')
        self.assertContains(response, "© OpenStreetMap contributors")
        self.assertContains(response, 'id="city"')
        self.assertContains(response, 'id="state"')
        self.assertContains(
            response,
            'data-reverse-geocode-url="https://nominatim.openstreetmap.org/reverse"',
        )

    def test_home_footer_includes_requested_navigation_and_contact_links(self):
        response = self.client.get(reverse("home"))

        self.assertContains(response, "Your trusted platform for finding skilled and verified professionals.")
        self.assertContains(response, "Popular Services")
        self.assertContains(response, 'href="/?search=Electrician"')
        self.assertContains(response, 'href="mailto:info@kaarigar.net"')
        self.assertContains(response, 'href="tel:+918558008825"')
        self.assertContains(response, 'href="https://wa.me/918558008825"')
        self.assertContains(response, "Chat with Kaarigar on WhatsApp at +91 85580-08825")
        self.assertContains(response, "Privacy Policy")
        self.assertContains(response, "Terms &amp; Conditions")

    def test_home_completed_booking_stat_excludes_pending_bookings(self):
        booking_data = {
            "customer": self.customer,
            "worker": self.worker,
            "service": self.service,
            "booking_date": date.today() + timedelta(days=1),
            "booking_time": time(10, 30),
            "address": "12 Market Road",
            "amount": self.service.price,
        }
        Booking.objects.create(**booking_data, status=Booking.Status.PENDING)
        Booking.objects.create(**booking_data, status=Booking.Status.COMPLETED)

        response = self.client.get(reverse("home"))

        self.assertEqual(response.context["total_bookings"], 1)

    def test_customer_can_book_and_cancel_pending_service(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("create_booking", args=(self.service.pk,)),
            {
                "booking_date": (date.today() + timedelta(days=1)).isoformat(),
                "booking_time": time(10, 30).isoformat(),
                "address": "12 Market Road",
            },
        )
        booking = Booking.objects.get()
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(booking.amount, self.service.price)
        self.assertEqual(booking.worker, self.worker)

        response = self.client.post(reverse("cancel_booking", args=(booking.pk,)))
        booking.refresh_from_db()
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(booking.status, Booking.Status.CANCELLED)

    def test_worker_cannot_change_another_workers_booking(self):
        booking = Booking.objects.create(
            customer=self.customer,
            worker=self.worker,
            service=self.service,
            booking_date=date.today() + timedelta(days=1),
            booking_time=time(10, 30),
            address="12 Market Road",
            amount=self.service.price,
        )
        other_worker = User.objects.create_user(
            username="other@example.com",
            email="other@example.com",
            password="SecurePass123!",
            role=User.Role.WORKER,
        )
        self.client.force_login(other_worker)
        response = self.client.post(
            reverse("update_booking_status", args=(booking.pk,)),
            {"status": Booking.Status.ACCEPTED},
        )
        self.assertEqual(response.status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING)

    def test_registration_cannot_assign_admin_role(self):
        response = self.client.post(reverse("register"), {
            "first_name": "Mallory",
            "last_name": "Example",
            "email": "mallory@example.com",
            "phone": "9999999999",
            "role": User.Role.ADMIN,
            "password1": "UncommonPassword.2046",
            "password2": "UncommonPassword.2046",
        })
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="mallory@example.com").exists())

    def test_completed_booking_can_be_reviewed_by_its_customer(self):
        booking = Booking.objects.create(
            customer=self.customer,
            worker=self.worker,
            service=self.service,
            booking_date=date.today() + timedelta(days=1),
            booking_time=time(10, 30),
            address="12 Market Road",
            amount=self.service.price,
            status=Booking.Status.COMPLETED,
        )
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("create_review", args=(booking.pk,)),
            {"rating": "5", "comment": "Excellent service"},
        )
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(booking.review.rating, 5)

    def test_customer_cannot_download_worker_identity_documents(self):
        self.client.force_login(self.customer)
        response = self.client.get(reverse("private_worker_document", args=(self.profile.pk,)))
        self.assertEqual(response.status_code, 404)

    def test_favorite_toggle_rejects_external_redirects(self):
        self.client.force_login(self.customer)
        response = self.client.post(
            reverse("toggle_favorite", args=(self.worker.pk,)),
            {"next": "https://example.com"},
        )
        self.assertRedirects(response, reverse("home"))
