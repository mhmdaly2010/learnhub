import zipfile
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from courses.importer import ImportErrorList, import_many, load_text, summary


def _collect_inputs(raw_paths):
    parsed = []
    for raw in raw_paths:
        path = Path(raw)
        if not path.exists():
            raise CommandError(f"المسار مش موجود: {path}")
        if path.is_dir():
            files = sorted(
                p for p in path.rglob("*.json")
                if p.is_file() and not p.name.startswith("._")
            )
            if not files:
                raise CommandError(f"المجلد مفيش فيه ملفات JSON: {path}")
            for f in files:
                label = str(f.relative_to(path))
                try:
                    parsed.append((label, load_text(f.read_text(encoding="utf-8-sig"))))
                except ImportErrorList as e:
                    raise CommandError(f"{label}: " + "\n - ".join(e.errors))
        elif path.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(path) as zf:
                    entries = sorted(
                        info.filename
                        for info in zf.infolist()
                        if not info.is_dir()
                        and info.filename.lower().endswith(".json")
                        and not info.filename.startswith("__MACOSX/")
                        and not Path(info.filename).name.startswith("._")
                    )
                    if not entries:
                        raise CommandError(f"الأرشيف مفيش فيه ملفات JSON: {path}")
                    for entry in entries:
                        label = f"{path.name}/{entry}"
                        try:
                            parsed.append((label, load_text(zf.read(entry).decode("utf-8-sig"))))
                        except ImportErrorList as e:
                            raise CommandError(f"{label}: " + "\n - ".join(e.errors))
                        except UnicodeDecodeError:
                            raise CommandError(f"{label}: الملف لازم يكون بترميز UTF-8")
            except zipfile.BadZipFile:
                raise CommandError(f"ملف ZIP مش سليم: {path}")
        else:
            try:
                parsed.append((path.name, load_text(path.read_text(encoding="utf-8-sig"))))
            except ImportErrorList as e:
                raise CommandError(f"{path.name}: " + "\n - ".join(e.errors))
    return parsed


class Command(BaseCommand):
    help = "يستورد أقسام/كورسات/دروس من ملف JSON أو مجلد أو ZIP. آمن للتكرار: الموجود بيتخطّى (تعديلاتك محفوظة) إلا لو --update."

    def add_arguments(self, parser):
        parser.add_argument("files", nargs="+", help="مسار ملف JSON أو مجلد أو ZIP (واحد أو أكتر)")
        parser.add_argument("--update", action="store_true", help="اكتب فوق العناصر الموجودة بنفس المعرّف")
        parser.add_argument("--reset", action="store_true", help="امسح كل المحتوى الحالي الأول")
        parser.add_argument("--dry-run", action="store_true", help="فحص بس: يوريك هيحصل إيه من غير ما يحفظ")

    def handle(self, *args, **o):
        parsed = _collect_inputs(o["files"])
        try:
            n = import_many(parsed, update=o["update"], reset=o["reset"], dry_run=o["dry_run"])
        except ImportErrorList as e:
            raise CommandError("في أخطاء في الملفات (مفيش حاجة اتحفظت):\n - " + "\n - ".join(e.errors))
        prefix = "(تجربة، مفيش حاجة اتحفظت) " if o["dry_run"] else "تم الاستيراد: "
        self.stdout.write(self.style.SUCCESS(prefix + summary(n)))
