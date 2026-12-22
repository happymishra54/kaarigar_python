# Kaarigar (Django)

This is the Python/Django counterpart to the Laravel Kaarigar marketplace. It keeps the same product structure and core concepts: customers, verified worker profiles, service categories, service listings, bookings, favorites, and reviews. Laravel PHP source files have not been copied into this project.

## Run locally

1. Use Python 3.10 or newer and install the dependencies:

   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Create the local database, seed the common service categories, and create an administrator:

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
