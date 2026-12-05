from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from courses.importer import ImportErrorList, import_data, load_text, summary


class Command(BaseCommand):
    help = "يستورد أقسام/كورسات/دروس من ملف JSON. آمن للتكرار: الموجود بيتخطّى (تعديلاتك محفوظة) إلا لو --update."

    def add_arguments(self, parser):
        parser.add_argument("file", help="مسار ملف JSON")
        parser.add_argument("--update", action="store_true", help="اكتب فوق العناصر الموجودة بنفس المعرّف")
        parser.add_argument("--reset", action="store_true", help="امسح كل المحتوى الحالي الأول")
        parser.add_argument("--dry-run", action="store_true", help="فحص بس: يوريك هيحصل إيه من غير ما يحفظ")

    def handle(self, *args, **o):
        path = Path(o["file"])
        if not path.exists():
            raise CommandError(f"الملف مش موجود: {path}")
        try:
            n = import_data(load_text(path.read_text(encoding="utf-8-sig")), update=o["update"], reset=o["reset"], dry_run=o["dry_run"])
        except ImportErrorList as e:
            raise CommandError("في أخطاء في الملف (مفيش حاجة اتحفظت):\n - " + "\n - ".join(e.errors))
        prefix = "(تجربة، مفيش حاجة اتحفظت) " if o["dry_run"] else "تم الاستيراد: "
        self.stdout.write(self.style.SUCCESS(prefix + summary(n)))
