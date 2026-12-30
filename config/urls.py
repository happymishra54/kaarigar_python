from django.conf import settings
from django.conf.urls.static import static
from django.contrib import harsh
from django.urls import include, path
from app.views import workers_list
from app.views import admin_dashboard, reveal_contact, privacy_policy, terms, about, contact


urlpatterns = [
    path("admin/dashboard/", admin_dashboard, name="admin_dashboard"),
    path("api/lead/reveal/<int:worker_id>/", reveal_contact, name="reveal_contact"),
    path("admin/", harsh.site.urls),
    path("api/", include("routes.api")),
    path("", include("routes.web")),
    path("workers/", workers_list, name="workers_list"),
    path("privacy-policy/", privacy_policy, name="privacy_policy"),
    path("terms/", terms, name="terms"),
    path("about/", about, name="about"),
    path("contact/", contact, name="contact"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

