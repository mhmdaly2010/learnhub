"""ينشئ حساب مدير من متغيرات البيئة لو مش موجود (مفيد للاستضافات اللي مفيهاش Shell)."""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "ينشئ superuser من DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD لو مش موجود."

    def handle(self, *args, **opts):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if not username or not password:
            self.stdout.write("متغيرات المدير مش مضبوطة، تخطيت إنشاء الحساب.")
            return
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"المدير {username} موجود بالفعل.")
            return
        User.objects.create_superuser(username, os.environ.get("DJANGO_SUPERUSER_EMAIL", ""), password)
        self.stdout.write(self.style.SUCCESS(f"اتعمل حساب المدير {username}."))
