"""Create role groups and permissions:  python manage.py setup_roles"""
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

ROLES = {
    "Tourism Admin": {"destination": "acvd", "accommodation": "acvd", "serviceprovider": "acvd", "servicerequest": "acvd",
                      "review": "vd", "safetyalert": "acvd", "booking": "acvd", "sosrequest": "cv", "smslog": "v",
                      "phonepreference": "v"},
    "Accommodation Owner": {"accommodation": "acv", "booking": "cv"},
    "Tour Guide": {"serviceprovider": "cv", "servicerequest": "cv"},
    "Transport Provider": {"serviceprovider": "cv", "servicerequest": "cv"},
    "Safety Admin": {"safetyalert": "acvd", "sosrequest": "cv", "serviceprovider": "cv"},
    "Community Vendor": {},  # Local Market is the next phase
}
VERBS = {"a": "add", "c": "change", "v": "view", "d": "delete"}


class Command(BaseCommand):
    help = "Create Echo Trail role groups with sensible permissions."

    def handle(self, *args, **opts):
        for role, models in ROLES.items():
            group, _ = Group.objects.get_or_create(name=role)
            perms = []
            for model, verbs in models.items():
                for v in verbs:
                    codename = f"{VERBS[v]}_{model}"
                    p = Permission.objects.filter(content_type__app_label="tourism", codename=codename).first()
                    if p:
                        perms.append(p)
            group.permissions.set(perms)
            self.stdout.write(f"{role}: {len(perms)} permissions")
        self.stdout.write(self.style.SUCCESS("Roles ready. Give users 'staff status' and add them to a group."))
