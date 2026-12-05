from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from courses.importer import ImportErrorList, import_data, load_text, summary

DEFAULT = Path(__file__).resolve().parents[2] / "fixtures" / "v1_content.json"


class Command(BaseCommand):
    help = "يحمّل محتوى النسخة الأولى (4 أقسام و13 درس). آمن للتكرار: مبيلمسش الموجود (تعديلاتك محفوظة) إلا لو --update. (بيستخدم نفس محرك import_content)"

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(DEFAULT))
        parser.add_argument("--update", action="store_true")
        parser.add_argument("--reset", action="store_true")

    def handle(self, *args, **o):
        try:
            n = import_data(load_text(Path(o["file"]).read_text(encoding="utf-8-sig")), update=o["update"], reset=o["reset"])
        except ImportErrorList as e:
            raise CommandError("\n".join(e.errors))
        self.stdout.write(self.style.SUCCESS("تم التحميل: " + summary(n)))
