import dj_database_url
import os 
DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL:
    database_config = dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=600,
        ssl_require=not DEBUG,
    )
else:
    DATABASE_ENGINE = os.environ.get("DJANGO_DB_ENGINE", "django.db.backends.sqlite3")
    DATABASE_NAME = os.environ.get("DJANGO_DB_NAME", str(BASE_DIR / "database" / "db.sqlite3"))
    if not DEBUG and not os.environ.get("DJANGO_DB_NAME"):
        raise ImproperlyConfigured(
            "Either DATABASE_URL or DJANGO_DB_NAME must be set when DEBUG is disabled."
        )
    database_config = {"ENGINE": DATABASE_ENGINE, "NAME": DATABASE_NAME}