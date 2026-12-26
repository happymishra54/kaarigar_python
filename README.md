# Kaarigar (Django)

This is the Python/Django counterpart to the Laravel Kaarigar marketplace. It keeps the same product structure and core concepts: customers, verified worker profiles, service categories, service listings, bookings, favorites, and reviews. Laravel PHP source files have not been copied into this project.

## Run locally

1. Use Python 3.10 or newer and install the dependencies:

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Create the local SQLite database, seed the common service categories, and create an administrator:

   ```powershell
   python manage.py migrate
   python manage.py seed_categories
   python manage.py createsuperuser
   ```

3. Start Django:

   ```powershell
   python manage.py runserver
   ```

Visit `http://127.0.0.1:8000/`. Manage catalog data, user accounts, and worker verification at `/admin/`.

## Production configuration

Do not deploy with `DEBUG=True` or the local development secret key. Configure these environment variables before starting Django:

- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY` with a unique, randomly generated secret
- `DJANGO_ALLOWED_HOSTS` with the production hostnames, comma-separated
- `DJANGO_DB_ENGINE` and `DJANGO_DB_NAME` for the production database
- `DJANGO_DB_USER`, `DJANGO_DB_PASSWORD`, `DJANGO_DB_HOST`, and `DJANGO_DB_PORT` when required by that database
- `GEOCODER_REVERSE_URL` to select a reverse-geocoding endpoint (defaults to OpenStreetMap Nominatim)

Install the compatible Django database driver for the selected production database backend.

With debug disabled, startup fails if the secret key, allowed hosts, or database name is missing. HTTPS redirects and secure session/CSRF cookies are enabled by default; configure the trusted proxy's HTTPS forwarding in Django if TLS terminates upstream. Set `DJANGO_SECURE_HSTS_SECONDS` to control the HSTS duration. Enable `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=True` or `DJANGO_SECURE_HSTS_PRELOAD=True` only after confirming every affected hostname is HTTPS-only. Run `python manage.py check --deploy` and `python manage.py collectstatic` as part of deployment.

The homepage requests browser location only after the visitor selects “Use my location”; it sends coordinates to the configured reverse-geocoder to suggest an editable city and state. The default public Nominatim service has a strict maximum of one request per second per application and is intended for moderate, user-triggered use. Use a hosted or self-managed endpoint via `GEOCODER_REVERSE_URL` if traffic may exceed that limit.

## Structure

- `app/`: Django models, forms, marketplace views, and admin registration; domain folders parallel the Laravel `app/` layout.
- `config/`: Django project configuration and ASGI/WSGI entry points.
- `bootstrap/`: Python bootstrap package; active runtime settings reside in `config/`.
- `routes/`: web and JSON API URL declarations.
- `resources/views/`: Django templates arranged by the same domain areas as the Laravel Blade views.
- `resources/css/` and `resources/js/`: carried-over frontend assets.
- `public/images/`: carried-over public image assets.
- `database/`: Django SQLite database location, factories, seeders, and generated migrations.
- `storage/`: public uploaded media, private worker verification documents, and collected static files.
- `tests/`: focused Django marketplace behavior tests.

The JSON endpoints are available under `/api/` for categories, services, verified workers, and customer booking creation. Django's built-in administration is used for catalog maintenance and worker verification.
