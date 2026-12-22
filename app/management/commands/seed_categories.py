from django.core.management.base import BaseCommand

from app.models import Category


class Command(BaseCommand):
    help = "Create the common Kaarigar home-service categories."

    def handle(self, *args, **options):
        for name in ("Electrician", "Plumber", "Carpenter", "Painter", "Cleaner", "Mechanic"):
            category, created = Category.objects.get_or_create(
                slug=name.lower(),
                defaults={"name": name, "icon": f"images/categories/{name.lower()}.png"},
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Created category: {category.name}"))
