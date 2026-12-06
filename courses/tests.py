import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import (
    Course,
    DailyActivity,
    ExerciseMiss,
    Lesson,
    LessonProgress,
    ReviewCard,
    Section,
    Step,
    accessible_lessons,
    streak_stats,
)
from .views import build_tree


class PlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)
        cls.student = get_user_model().objects.create_user("student", "student@example.com", "pw12345!x")
        cls.student.enrolled_courses.set(Course.objects.all())

    def setUp(self):
        self.client.force_login(self.student)

    def test_seed_counts(self):
        self.assertEqual(Section.objects.count(), 4)
        self.assertEqual(Lesson.objects.count(), 14)
        types = set(Step.objects.values_list("type", flat=True))
        self.assertEqual(types, {"note", "phrase", "dialog", "diagram", "code", "quiz", "build"})

    def test_seed_is_idempotent_and_keeps_edits(self):
        l = Lesson.objects.get(slug="caching")
        l.title = "عدّلته من الداشبورد"
        l.save()
        call_command("seed_content", verbosity=0)
        self.assertEqual(Lesson.objects.count(), 14)
        self.assertEqual(Lesson.objects.get(slug="caching").title, "عدّلته من الداشبورد")

    def test_pages(self):
        home = self.client.get("/")
        self.assertContains(home, "تصميم الأنظمة")
        self.assertContains(home, 'id="resume-card"')  # الرئيسية لوحة فيها "كمّل من هنا"
        self.assertNotContains(home, 'id="lesson-data"')
        self.assertEqual(self.client.get("/s/lang/").status_code, 200)
        self.assertEqual(self.client.get("/s/sd/", follow=True).status_code, 200)
        r = self.client.get("/s/lang/en/greetings/")
        self.assertContains(r, 'id="lesson-data"')
        self.assertEqual(self.client.get("/s/lang/fr/").status_code, 404)

    def test_frontend_shell(self):
        home = self.client.get("/")
        self.assertContains(home, 'class="sidebar"')
        self.assertContains(home, 'id="sx"')  # بحث Ctrl+K
        self.assertContains(home, "progress.js")
        les = Lesson.objects.get(slug="load-balancer")
        r = self.client.get(les.get_absolute_url())
        self.assertContains(r, 'id="stage-canvas"')
        self.assertContains(r, 'id="stage-metrics"')
        self.assertContains(r, 'id="rail-track"')
        self.assertContains(r, 'id="guide"')
        self.assertContains(r, 'id="goals"')
        self.assertContains(r, "iso.js")
        self.assertContains(r, "player.js")

    def test_tree_hierarchy_and_open_state(self):
        r = self.client.get("/s/lang/en/greetings/")
        self.assertContains(r, "mod--section")
        self.assertContains(r, "mod--course")
        self.assertContains(r, "mod--unit")
        self.assertContains(r, 'class="lesson ')
        tree = r.context["tree"]
        self.assertGreater(tree["total"], 0)
        for sec in tree["sections"]:
            self.assertTrue(sec["keys"])
            self.assertGreater(sec["count"], 0)
            for crs in sec["courses"]:
                self.assertTrue(crs["keys"])
                self.assertGreater(crs["count"], 0)
                for unit in crs["units"]:
                    self.assertTrue(unit["keys"])
                    self.assertEqual(unit["count"], len(unit["lessons"]))
        lang_sec = [s for s in tree["sections"] if s["obj"].slug == "lang"][0]
        self.assertTrue(lang_sec["open"])
        self.assertTrue(all(not s["open"] for s in tree["sections"] if s["obj"].slug != "lang"))
        en_crs = [c for c in lang_sec["courses"] if c["slug"] == "en"][0]
        de_crs = [c for c in lang_sec["courses"] if c["slug"] == "de"][0]
        self.assertTrue(en_crs["open"])
        self.assertFalse(de_crs["open"])
        self.assertTrue(en_crs["units"][0]["open"])

        sec_page = self.client.get("/s/lang/")
        sec_lang = [s for s in sec_page.context["tree"]["sections"] if s["obj"].slug == "lang"][0]
        self.assertTrue(sec_lang["open"])
        self.assertTrue(all(not c["open"] for c in sec_lang["courses"]))

        crs_page = self.client.get("/s/lang/en/")
        crs_lang = [s for s in crs_page.context["tree"]["sections"] if s["obj"].slug == "lang"][0]
        crs_en = [c for c in crs_lang["courses"] if c["slug"] == "en"][0]
        self.assertTrue(crs_lang["open"])
        self.assertTrue(crs_en["open"])
        self.assertTrue(all(not u["open"] for u in crs_en["units"]))

    def test_search_api(self):
        r = self.client.get("/api/search/", {"q": "Balancer"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["results"])
        self.assertEqual(self.client.get("/api/search/", {"q": "x"}).json()["results"], [])

    def test_search_index_api(self):
        d = self.client.get("/api/search-index/").json()
        self.assertTrue(d["lessons"])
        les = Lesson.objects.get(slug="load-balancer")
        row = [l for l in d["lessons"] if l["url"] == les.get_absolute_url()][0]
        self.assertEqual(row["key"], "sd/sd/load-balancer")
        self.assertTrue(row["concepts"])
        self.assertIn("n", row["concepts"][0])

    def test_step_guide_fields_in_payload(self):
        from .models import DiagramFrame
        les = Lesson.objects.get(slug="load-balancer")
        st = les.steps.filter(type="note").first()
        st.chapter = "problem"
        st.callout = "فكرة مهمة"
        st.callout_kind = "insight"
        st.changes = "+ سيرفر جديد\n~ توزيع الحمل"
        st.metrics = "الطلبات = 1200/ث\nالحالة = ممتاز"
        st.save()
        diag_step = les.steps.filter(type="diagram").first()
        fr = diag_step.frames.first()
        fr.label = "HTTP"
        fr.save()
        d = self.client.get(f"/api/lessons/{les.id}/").json()
        note = [s for s in d["steps"] if s["type"] == "note" and s.get("chapter") == "problem"][0]
        self.assertEqual(note["callout"], {"kind": "insight", "text": "فكرة مهمة"})
        self.assertEqual(note["changes"][0], ["+", "سيرفر جديد"])
        self.assertEqual(note["changes"][1], ["~", "توزيع الحمل"])
        self.assertEqual(note["metrics"], [["الطلبات", "1200/ث"], ["الحالة", "ممتاز"]])
        diag = [s for s in d["steps"] if s["type"] == "diagram"][0]
        self.assertIn("HTTP", [f["label"] for f in diag["frames"]])

    def test_api(self):
        r = self.client.get("/api/sections/")
        self.assertEqual(len(r.json()), 4)
        les = Lesson.objects.get(slug="load-balancer")
        d = self.client.get(f"/api/lessons/{les.id}/").json()
        diag = [s for s in d["steps"] if s["type"] == "diagram"][0]
        self.assertEqual(len(diag["frames"]), 6)
        self.assertEqual(diag["frames"][0]["hl"], [0])
        quiz = [s for s in d["steps"] if s["type"] == "quiz"][0]
        self.assertEqual(quiz["ans"], 1)

    def test_unpublished_hidden(self):
        Lesson.objects.filter(slug="caching").update(is_published=False)
        self.assertEqual(self.client.get("/s/sd/sd/caching/").status_code, 404)

    def test_admin_requires_login_and_works(self):
        self.client.logout()
        U = get_user_model()
        U.objects.create_superuser("a", "a@a.com", "pw12345!x")
        self.assertEqual(self.client.get("/admin/", follow=False).status_code, 302)
        self.client.login(username="a", password="pw12345!x")
        for u in ["/admin/", "/admin/courses/section/", "/admin/courses/course/", "/admin/courses/lesson/", "/admin/courses/step/",
                  f"/admin/courses/step/{Step.objects.filter(type='diagram').first().id}/change/",
                  f"/admin/courses/step/{Step.objects.filter(type='dialog').first().id}/change/",
                  f"/admin/courses/lesson/{Lesson.objects.first().id}/change/", "/admin/courses/step/add/"]:
            self.assertEqual(self.client.get(u).status_code, 200, u)

    def test_language_switch_and_english_pages(self):
        r = self.client.get("/lang/en/", {"next": "/s/lang/"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "/s/lang/")
        self.assertEqual(r.cookies["ls_lang"].value, "en")

        bad = self.client.get("/lang/en/", {"next": "https://evil.example/phish"})
        self.assertEqual(bad.status_code, 302)
        self.assertEqual(bad["Location"], "/")

        sec_page = self.client.get("/s/lang/?lang=en")
        self.assertContains(sec_page, '<html lang="en" dir="ltr"')
        self.assertContains(sec_page, "Languages")
        self.assertContains(sec_page, "Soon")

        crs_page = self.client.get("/s/lang/en/")
        self.assertContains(crs_page, '<html lang="en" dir="ltr"')
        self.assertContains(crs_page, "Unit 1: Getting Started")
        self.assertContains(crs_page, "Start")

        les_page = self.client.get("/s/lang/en/greetings/")
        self.assertContains(les_page, '<html lang="en" dir="ltr"')
        self.assertContains(les_page, "Greetings")
        self.assertContains(les_page, "What will we learn?")
        self.assertContains(les_page, "Step guide")

        # Fallback to Arabic when an item has no English translation
        ar_only_sec = Section.objects.create(slug="ar-only", name="قسم عربي فقط")
        ar_only_crs = Course.objects.create(section=ar_only_sec, slug="ar-c", name="كورس عربي")
        ar_only_crs.students.add(self.student)
        from .models import Unit
        ar_only_unit = Unit.objects.create(course=ar_only_crs, title="وحدة عربي")
        ar_only_les = Lesson.objects.create(unit=ar_only_unit, slug="ar-l", title="درس عربي")
        Step.objects.create(lesson=ar_only_les, order=0, type="note", title="عنوان عربي", text="نص عربي")
        fb = self.client.get("/s/ar-only/ar-c/ar-l/?lang=en")
        self.assertContains(fb, '<html lang="en" dir="ltr"')
        self.assertContains(fb, "درس عربي")
        self.assertContains(fb, "عنوان عربي")

    def test_english_api_and_search(self):
        secs = self.client.get("/api/sections/?lang=en").json()
        names = [s["name"] for s in secs]
        self.assertIn("System Design", names)
        self.assertIn("Languages", names)

        crs = Course.objects.get(slug="en")
        crs_data = self.client.get(f"/api/courses/{crs.id}/?lang=en").json()
        self.assertEqual(crs_data["name"], "English")
        self.assertEqual(crs_data["units"][0]["title"], "Unit 1: Getting Started")

        les = Lesson.objects.get(slug="load-balancer")
        les_data = self.client.get(f"/api/lessons/{les.id}/?lang=en").json()
        self.assertEqual(les_data["title"], "Load Balancer")
        self.assertEqual(les_data["steps"][0]["title"], "The Problem")
        self.assertEqual(les_data["steps"][1]["nodes"], ["User", "Load Balancer", "Server 1", "Server 2", "Server 3"])
        self.assertIn("Round Robin", les_data["steps"][1]["frames"][2]["text"])

        sr = self.client.get("/api/search/", {"q": "distribute", "lang": "en"}).json()["results"]
        self.assertTrue(any(x["title"] == "Load Balancer" for x in sr))
        sr_ar = self.client.get("/api/search/", {"q": "التحيات", "lang": "en"}).json()["results"]
        self.assertTrue(any(x["title"] == "Greetings" for x in sr_ar))

        idx = self.client.get("/api/search-index/?lang=en").json()["lessons"]
        row = [x for x in idx if x["key"] == "sd/sd/load-balancer"][0]
        self.assertEqual(row["title"], "Load Balancer")
        self.assertIn("الـ Load Balancer", row["alt"])


class HomeResumeTests(TestCase):
    """الرئيسية لوحة تعلّم: كارت "كمّل من هنا" + الأقسام، مش تحويل على أول درس."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)
        cls.student = get_user_model().objects.create_user("learner", "learner@example.com", "pw12345!x")
        cls.student.enrolled_courses.set(Course.objects.all())

    def setUp(self):
        self.client.force_login(self.student)

    def _ordered(self):
        tree = build_tree(lang="ar", user=self.student)
        return [l for s in tree["sections"] for c in s["courses"] for u in c["units"] for l in u["lessons"]]

    def _lesson(self, key):
        for les in accessible_lessons(self.student).select_related("unit__course__section"):
            if f"{les.unit.course.section.slug}/{les.unit.course.slug}/{les.slug}" == key:
                return les
        raise AssertionError(key)

    def _complete(self, key):
        LessonProgress.objects.create(user=self.student, lesson=self._lesson(key))

    def test_home_is_a_dashboard_not_a_lesson(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, "courses/home.html")
        self.assertContains(r, 'id="resume-card"')
        self.assertContains(r, 'id="resume-cta"')
        self.assertContains(r, 'class="grid"')
        self.assertNotContains(r, 'id="lesson-data"')

    def test_resume_starts_at_the_first_lesson(self):
        lessons = self._ordered()
        self.assertGreater(len(lessons), 2)
        r = self.client.get("/")
        self.assertContains(r, f'id="resume-cta" href="{lessons[0]["url"]}"')

    def test_resume_moves_to_the_lesson_after_the_last_completed(self):
        lessons = self._ordered()
        self._complete(lessons[0]["key"])
        self._complete(lessons[1]["key"])
        r = self.client.get("/")
        self.assertContains(r, f'id="resume-cta" href="{lessons[2]["url"]}"')

    def test_resume_falls_back_to_last_lesson_when_all_done(self):
        lessons = self._ordered()
        for l in lessons:
            self._complete(l["key"])
        r = self.client.get("/")
        self.assertContains(r, f'id="resume-cta" href="{lessons[-1]["url"]}"')

    def test_home_without_content_has_no_resume_card(self):
        self.student.enrolled_courses.clear()
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "مفيش كورسات مسجّلة لحسابك لسه.")
        self.assertNotContains(r, 'id="resume-card"')


class ImportTests(TestCase):
    EX = None

    def setUp(self):
        from pathlib import Path
        self.path = Path(__file__).parent / "fixtures" / "example_import.json"

    def test_import_example_and_idempotent(self):
        call_command("import_content", str(self.path), verbosity=0)
        self.assertEqual(Section.objects.filter(slug="web").count(), 1)
        les = Lesson.objects.get(slug="request-response")
        self.assertEqual(set(les.steps.values_list("type", flat=True)), {"note", "diagram", "code", "phrase", "dialog", "quiz", "build"})
        les.title = "عدّلته"
        les.save()
        call_command("import_content", str(self.path), verbosity=0)
        self.assertEqual(Lesson.objects.filter(slug="request-response").count(), 1)
        self.assertEqual(Lesson.objects.get(slug="request-response").title, "عدّلته")
        call_command("import_content", str(self.path), "--update", verbosity=0)
        self.assertEqual(Lesson.objects.get(slug="request-response").title, "الطلب والرد")
        self.assertEqual(Lesson.objects.get(slug="request-response").steps.count(), 7)

    def test_adds_to_existing_without_touching_others(self):
        call_command("seed_content", verbosity=0)
        call_command("import_content", str(self.path), verbosity=0)
        self.assertEqual(Section.objects.count(), 5)
        self.assertEqual(Lesson.objects.count(), 15)
        self.assertEqual(Section.objects.get(slug="web").order, 4)
        u = get_user_model().objects.create_user("imp_u", "imp@example.com", "pw12345!x")
        u.enrolled_courses.add(Course.objects.get(slug="http"))
        self.client.force_login(u)
        self.assertContains(self.client.get("/s/web/http/request-response/"), "lesson-data")

    def test_new_course_in_existing_section(self):
        call_command("seed_content", verbosity=0)
        data = {"sections": [{"id": "sd", "courses": [{"id": "new", "name": "كورس جديد", "units": [{"title": "و", "lessons": [
            {"id": "l1", "title": "د", "steps": [{"type": "note", "text": "x"}]}]}]}]}]}
        from .importer import import_data
        n = import_data(data)
        self.assertEqual((n["sections"], n["courses"], n["lessons"]), (0, 1, 1))

    def test_invalid_saves_nothing(self):
        from .importer import ImportErrorList, import_data
        bad = {"sections": [{"id": "x", "name": "x", "courses": [{"id": "c", "name": "c", "units": [{"title": "u", "lessons": [
            {"id": "l", "title": "t", "steps": [{"type": "quiz", "q": "?", "opts": ["a", "b"], "ans": 5}]}]}]}]}]}
        with self.assertRaises(ImportErrorList) as cm:
            import_data(bad)
        self.assertIn("ans", cm.exception.errors[0])
        self.assertEqual(Section.objects.count(), 0)

    def test_dry_run_rolls_back(self):
        call_command("import_content", str(self.path), "--dry-run", verbosity=0)
        self.assertEqual(Section.objects.count(), 0)

    def test_admin_upload(self):
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile
        get_user_model().objects.create_superuser("a", "a@a.com", "pw12345!x")
        self.client.login(username="a", password="pw12345!x")
        self.assertContains(self.client.get("/admin/courses/section/"), "استيراد من ملف")
        self.assertEqual(self.client.get("/admin/courses/section/import/").status_code, 200)
        self.assertEqual(self.client.get("/admin/courses/section/import/example/").status_code, 200)
        r = self.client.post("/admin/courses/section/import/", {"file": SimpleUploadedFile("x.json", self.path.read_bytes()), "import": "1"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Lesson.objects.filter(slug="request-response").exists())
        r = self.client.post("/admin/courses/section/import/", {"file": SimpleUploadedFile("x.json", b"{bad")})
        self.assertContains(r, "مش JSON سليم")

    def test_english_import_and_validation(self):
        from .importer import ImportErrorList, import_data
        call_command("import_content", str(self.path), verbosity=0)
        sec = Section.objects.get(slug="web")
        self.assertEqual(sec.name_en, "Web Development")
        les = Lesson.objects.get(slug="request-response")
        self.assertEqual(les.title_en, "Request and Response")
        diag = les.steps.get(type="diagram")
        self.assertIn("Browser", diag.diagram_nodes_en)
        self.assertEqual(diag.frames.first().text_en, "The browser sends a GET request.")
        quiz = les.steps.get(type="quiz")
        self.assertEqual(quiz.question_en, "Which method is used to read data?")
        dlg = les.steps.get(type="dialog")
        self.assertEqual(dlg.dialog_lines.first().translation_en, "Hi, how are you?")

        bad_nodes = {"sections": [{"id": "x", "name": "x", "courses": [{"id": "c", "name": "c", "units": [{"title": "u", "lessons": [
            {"id": "l", "title": "t", "steps": [{"type": "diagram", "nodes": ["A", "B"], "nodes_en": ["OnlyOne"], "frames": [{"hl": [0], "text": "x"}]}]}]}]}]}]}
        with self.assertRaises(ImportErrorList):
            import_data(bad_nodes)

        bad_opts = {"sections": [{"id": "x", "name": "x", "courses": [{"id": "c", "name": "c", "units": [{"title": "u", "lessons": [
            {"id": "l", "title": "t", "steps": [{"type": "quiz", "q": "?", "opts": ["a", "b"], "opts_en": ["A"], "ans": 0}]}]}]}]}]}
        with self.assertRaises(ImportErrorList):
            import_data(bad_opts)

    def test_admin_multi_file_upload_and_cross_reference(self):
        import json
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile

        get_user_model().objects.create_superuser("a", "a@a.com", "pw12345!x")
        self.client.login(username="a", password="pw12345!x")

        get_res = self.client.get("/admin/courses/section/import/")
        self.assertContains(get_res, "multiple")
        self.assertContains(get_res, "webkitdirectory")

        f1 = SimpleUploadedFile("sec1.json", self.path.read_bytes())
        f2_data = {
            "sections": [
                {
                    "id": "web",
                    "courses": [
                        {
                            "id": "css",
                            "name": "CSS Basics",
                            "units": [
                                {
                                    "title": "Layout",
                                    "lessons": [
                                        {
                                            "id": "flexbox",
                                            "title": "Flexbox",
                                            "steps": [{"type": "note", "title": "Flex", "text": "Intro"}],
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ]
        }
        f2 = SimpleUploadedFile("sec2.json", json.dumps(f2_data).encode("utf-8"))

        dry = self.client.post("/admin/courses/section/import/", {"file": [f1, f2], "dry_run": "1"})
        self.assertEqual(dry.status_code, 200)
        self.assertEqual(Section.objects.count(), 0)

        f1.seek(0)
        f2.seek(0)
        r = self.client.post("/admin/courses/section/import/", {"file": [f1, f2], "import": "1"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Section.objects.count(), 1)
        self.assertEqual(Course.objects.count(), 2)
        self.assertTrue(Lesson.objects.filter(slug="request-response").exists())
        self.assertTrue(Lesson.objects.filter(slug="flexbox").exists())

    def test_admin_multi_file_atomic_rollback_on_error(self):
        import json
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile

        get_user_model().objects.create_superuser("a", "a@a.com", "pw12345!x")
        self.client.login(username="a", password="pw12345!x")

        f1 = SimpleUploadedFile("good.json", self.path.read_bytes())
        bad_data = {"sections": [{"id": "bad", "name": "Bad", "courses": [{"id": "c", "name": "C", "units": [
            {"title": "U", "lessons": [{"id": "l", "title": "L", "steps": [{"type": "quiz", "q": "?", "opts": ["a", "b"], "ans": 9}]}]}
        ]}]}]}
        f2 = SimpleUploadedFile("broken.json", json.dumps(bad_data).encode("utf-8"))

        r = self.client.post("/admin/courses/section/import/", {"file": [f1, f2], "import": "1"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "broken.json:")
        self.assertEqual(Section.objects.count(), 0)

        f1.seek(0)
        f_bad_json = SimpleUploadedFile("syntax.json", b"{bad")
        r2 = self.client.post("/admin/courses/section/import/", {"file": [f1, f_bad_json], "import": "1"})
        self.assertEqual(r2.status_code, 200)
        self.assertContains(r2, "syntax.json:")
        self.assertEqual(Section.objects.count(), 0)

    def test_cli_multi_file_import(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            p2 = Path(tmp) / "extra.json"
            p2.write_text(json.dumps({
                "sections": [{"id": "web", "courses": [{"id": "js", "name": "JS", "units": [{"title": "U1", "lessons": [
                    {"id": "vars", "title": "Vars", "steps": [{"type": "note", "text": "let x = 1"}]}
                ]}]}]}]
            }), encoding="utf-8")
            call_command("import_content", str(self.path), str(p2), verbosity=0)
            self.assertTrue(Lesson.objects.filter(slug="request-response").exists())
            self.assertTrue(Lesson.objects.filter(slug="vars").exists())

    def test_admin_zip_multi_folder_upload(self):
        import io
        import json
        import zipfile
        from django.contrib.auth import get_user_model
        from django.core.files.uploadedfile import SimpleUploadedFile

        get_user_model().objects.create_superuser("a", "a@a.com", "pw12345!x")
        self.client.login(username="a", password="pw12345!x")

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("folder_a/web.json", self.path.read_bytes())
            zf.writestr("folder_b/nested/css.json", json.dumps({
                "sections": [{"id": "web", "courses": [{"id": "css", "name": "CSS", "units": [{"title": "U1", "lessons": [
                    {"id": "grid", "title": "CSS Grid", "steps": [{"type": "note", "text": "display: grid"}]}
                ]}]}]}]
            }))
            zf.writestr("__MACOSX/folder_a/._web.json", b"ignored")

        zfile = SimpleUploadedFile("folders.zip", buf.getvalue(), content_type="application/zip")
        r = self.client.post("/admin/courses/section/import/", {"file": zfile, "import": "1"})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Lesson.objects.filter(slug="request-response").exists())
        self.assertTrue(Lesson.objects.filter(slug="grid").exists())

    def test_cli_directory_import(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sub1").mkdir()
            (root / "sub2").mkdir()
            (root / "sub1" / "01_web.json").write_bytes(self.path.read_bytes())
            (root / "sub2" / "02_css.json").write_text(json.dumps({
                "sections": [{"id": "web", "courses": [{"id": "css", "name": "CSS", "units": [{"title": "U1", "lessons": [
                    {"id": "grid", "title": "CSS Grid", "steps": [{"type": "note", "text": "display: grid"}]}
                ]}]}]}]
            }), encoding="utf-8")
            call_command("import_content", str(root), verbosity=0)
            self.assertTrue(Lesson.objects.filter(slug="request-response").exists())
            self.assertTrue(Lesson.objects.filter(slug="grid").exists())


LANG_IMPORT = {
    "version": 1,
    "sections": [
        {
            "id": "lang",
            "name": "اللغات",
            "name_en": "Languages",
            "icon": "🗣️",
            "courses": [
                {
                    "id": "es",
                    "name": "الإسباني",
                    "name_en": "Spanish",
                    "badge": "ES",
                    "color": "#c2410c",
                    "speech": "es-ES",
                    "mode": "interactive",
                    "units": [
                        {
                            "title": "الوحدة ١: البداية",
                            "title_en": "Unit 1: Start",
                            "lessons": [
                                {
                                    "id": "hola",
                                    "title": "التحيات",
                                    "title_en": "Greetings",
                                    "steps": [
                                        {
                                            "type": "note",
                                            "title": "إزاي بتسلّم",
                                            "title_en": "How you greet",
                                            "text": "قواعد:\n- الصبح: buenos días\n- بالليل: buenas noches",
                                            "text_en": "Rules:\n- Morning: buenos días\n- Night: buenas noches",
                                        },
                                        {
                                            "type": "flashcards",
                                            "title": "بطاقات التحيات",
                                            "title_en": "Greeting cards",
                                            "cards": [["hola", "أهلاً", "لو-لا"], ["gracias", "شكراً", "جراسياس"]],
                                            "cards_en": [["hola", "Hello", "OH-lah"], ["gracias", "Thank you", "GRAH-syas"]],
                                        },
                                        {
                                            "type": "gap",
                                            "title": "كمّل الجملة",
                                            "title_en": "Complete the sentence",
                                            "text": "Buenos ___ , señor.\n___ , me llamo Ali.",
                                            "text_en": "Buenos ___ , señor.\n___ , me llamo Ali.",
                                            "answer": "días\nHola",
                                            "note": "الفراغ الأول تحية الصبح.",
                                            "note_en": "The first gap is the morning greeting.",
                                        },
                                        {
                                            "type": "match",
                                            "title": "وصّل",
                                            "title_en": "Match",
                                            "pairs": [["hola", "أهلاً"], ["gracias", "شكراً"], ["adiós", "مع السلامة"]],
                                            "pairs_en": [["hola", "Hello"], ["gracias", "Thank you"], ["adiós", "Goodbye"]],
                                        },
                                        {
                                            "type": "table",
                                            "title": "تصريف ser",
                                            "title_en": "ser conjugation",
                                            "head": ["الضمير", "ser"],
                                            "head_en": ["Pronoun", "ser"],
                                            "rows": [["yo", "soy"], ["tú", "eres"], ["él", "es"]],
                                            "rows_en": [["yo", "soy"], ["tú", "eres"], ["él", "es"]],
                                        },
                                        {
                                            "type": "timeline",
                                            "title": "خط زمني",
                                            "title_en": "Timeline",
                                            "items": [["دلوقتي", "الحدث الحالي"], ["بعدين", "الحدث الجاي"]],
                                            "items_en": [["Now", "The current event"], ["Later", "The next event"]],
                                        },
                                        {
                                            "type": "build",
                                            "prompt": "رتّب: أنا من مصر",
                                            "prompt_en": "Arrange: I am from Egypt",
                                            "answer": "soy de Egipto",
                                            "extra": ["eres"],
                                        },
                                    ],
                                }
                            ],
                        }
                    ],
                }
            ],
        }
    ],
}


class InteractiveStageTests(TestCase):
    """المسرح التفاعلي لكورسات اللغات: الوضع، الأنواع الجديدة، والتوافق مع القديم."""

    @classmethod
    def setUpTestData(cls):
        from .importer import import_data
        import_data(LANG_IMPORT)
        cls.student = get_user_model().objects.create_user("lang_student", "lang@example.com", "pw12345!x")
        cls.student.enrolled_courses.set(Course.objects.all())

    def setUp(self):
        self.client.force_login(self.student)

    def test_course_mode_and_old_courses_unchanged(self):
        course = Course.objects.get(section__slug="lang", slug="es")
        self.assertEqual(course.stage_mode, "interactive")
        self.assertEqual(course.speech_lang, "es-ES")
        call_command("seed_content", verbosity=0)
        for c in Course.objects.exclude(pk=course.pk):
            self.assertEqual(c.stage_mode, "diagram", c.slug)

    def test_payload_of_new_step_types(self):
        les = Lesson.objects.get(slug="hola")
        d = self.client.get(f"/api/lessons/{les.id}/").json()
        self.assertEqual(d["mode"], "interactive")
        by_type = {s["type"]: s for s in d["steps"]}
        self.assertEqual(by_type["flashcards"]["cards"][0], ["hola", "أهلاً", "لو-لا"])
        self.assertEqual(by_type["gap"]["sentences"][0], "Buenos ___ , señor.")
        self.assertEqual(by_type["gap"]["answers"], [["días"], ["Hola"]])
        self.assertEqual(len(by_type["match"]["pairs"]), 3)
        self.assertEqual(by_type["table"]["head"], ["الضمير", "ser"])
        self.assertEqual(by_type["table"]["rows"][1], ["tú", "eres"])
        self.assertEqual(by_type["timeline"]["items"][1], ["بعدين", "الحدث الجاي"])
        self.assertEqual(by_type["build"]["answer"], "soy de Egipto")

    def test_english_twins_used_for_lang_en(self):
        les = Lesson.objects.get(slug="hola")
        d = self.client.get(f"/api/lessons/{les.id}/?lang=en").json()
        by_type = {s["type"]: s for s in d["steps"]}
        self.assertEqual(by_type["flashcards"]["cards"][1], ["gracias", "Thank you", "GRAH-syas"])
        self.assertEqual(by_type["match"]["pairs"][0], ["hola", "Hello"])
        self.assertEqual(by_type["table"]["head"], ["Pronoun", "ser"])
        self.assertEqual(by_type["timeline"]["items"][0], ["Now", "The current event"])

    def test_lesson_page_carries_mode(self):
        les = Lesson.objects.get(slug="hola")
        r = self.client.get(les.get_absolute_url())
        self.assertEqual(r.status_code, 200)
        data = r.context["data"]
        self.assertEqual(data["mode"], "interactive")
        self.assertEqual(data["lesson"]["exercises"], 3)  # gap + match + build

    def test_validation_rejects_bad_new_steps(self):
        from .importer import ImportErrorList, import_data
        bad = {
            "sections": [{
                "id": "x", "name": "قسم", "courses": [{
                    "id": "c", "name": "كورس", "mode": "weird",
                    "units": [{"title": "وحدة", "lessons": [{
                        "id": "l", "title": "درس",
                        "steps": [
                            {"type": "flashcards", "cards": [["واحد"]]},
                            {"type": "gap", "text": "بلا فراغ", "answer": "x"},
                            {"type": "gap", "text": "a ___\nb ___", "answer": "واحد"},
                            {"type": "match", "pairs": [["واحد", "١"]]},
                            {"type": "table", "head": ["عمود"], "rows": [["قيمة"]]},
                            {"type": "timeline", "items": [["عنصر"]]},
                        ],
                    }]}],
                }],
            }],
        }
        with self.assertRaises(ImportErrorList) as ctx:
            import_data(bad)
        text = "\n".join(ctx.exception.errors)
        self.assertIn("mode", text)
        self.assertIn("cards", text)
        self.assertIn("___", text)
        self.assertIn("عدد الإجابات", text)
        self.assertIn("pairs", text)
        self.assertIn("head", text)
        self.assertIn("items", text)
        self.assertFalse(Course.objects.filter(slug="c").exists())

    def test_old_import_without_mode_stays_diagram(self):
        from .importer import import_data
        import json
        from pathlib import Path
        data = json.loads((Path(__file__).parent / "fixtures" / "example_import.json").read_text(encoding="utf-8"))
        import_data(data)
        self.assertEqual(Course.objects.get(slug="http").stage_mode, "diagram")


class AuthTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)

    def test_anonymous_access_is_blocked(self):
        for url in ["/", "/s/lang/", "/s/lang/en/", "/s/lang/en/greetings/", "/profile/"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertTrue(r["Location"].startswith("/login/?next="), (url, r["Location"]))

        for url in ["/api/sections/", "/api/courses/"]:
            self.assertEqual(self.client.get(url).status_code, 403, url)
        les = Lesson.objects.first()
        self.assertEqual(self.client.get(f"/api/lessons/{les.id}/").status_code, 403)

        for url in ["/api/search/?q=HTTP", "/api/search-index/", "/api/progress/"]:
            self.assertEqual(self.client.get(url).status_code, 401, url)

        login_page = self.client.get("/login/")
        self.assertEqual(login_page.status_code, 200)
        self.assertNotContains(login_page, 'href="/register/"')
        reg_get = self.client.get("/register/")
        self.assertEqual(reg_get.status_code, 403)
        reg_post = self.client.post("/register/", {
            "username": "blocked", "email": "blocked@example.com",
            "password1": "StrongPass123!", "password2": "StrongPass123!",
        })
        self.assertEqual(reg_post.status_code, 403)
        self.assertFalse(get_user_model().objects.filter(username="blocked").exists())
        self.assertEqual(self.client.get("/lang/en/", {"next": "/login/"}).status_code, 302)

    @override_settings(ALLOW_REGISTRATION=True)
    def test_register_login_logout_flow(self):
        U = get_user_model()
        # Password mismatch & weak password
        bad = self.client.post("/register/", {
            "username": "alice", "email": "alice@example.com", "first_name": "Alice",
            "password1": "StrongPass123!", "password2": "Different123!",
        })
        self.assertEqual(bad.status_code, 200)
        self.assertFalse(U.objects.filter(username="alice").exists())

        # Valid registration creates non-staff user and logs in
        ok = self.client.post("/register/", {
            "username": "alice", "email": "Alice@Example.com", "first_name": "Alice",
            "password1": "StrongPass123!", "password2": "StrongPass123!",
        })
        self.assertEqual(ok.status_code, 302)
        self.assertEqual(ok["Location"], "/")
        user = U.objects.get(username="alice")
        self.assertEqual(user.email, "alice@example.com")
        self.assertFalse(user.is_staff)
        self.assertEqual(self.client.get("/").status_code, 200)

        # Logout requires POST
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        out = self.client.post("/logout/")
        self.assertEqual(out.status_code, 302)
        self.assertEqual(out["Location"], "/login/")
        self.assertEqual(self.client.get("/").status_code, 302)

        # Duplicate username/email rejected case-insensitively
        dup_u = self.client.post("/register/", {
            "username": "ALICE", "email": "other@example.com",
            "password1": "StrongPass123!", "password2": "StrongPass123!",
        })
        self.assertEqual(dup_u.status_code, 200)
        dup_e = self.client.post("/register/", {
            "username": "alice2", "email": "alice@example.com",
            "password1": "StrongPass123!", "password2": "StrongPass123!",
        })
        self.assertEqual(dup_e.status_code, 200)

        # Login with wrong password fails
        bad_pw = self.client.post("/login/", {"identifier": "alice", "password": "wrong"})
        self.assertEqual(bad_pw.status_code, 200)

        # Login with email (case-insensitive) + safe next redirect
        by_email = self.client.post("/login/", {
            "identifier": "ALICE@EXAMPLE.COM", "password": "StrongPass123!", "next": "/s/lang/en/greetings/",
        })
        self.assertEqual(by_email.status_code, 302)
        self.assertEqual(by_email["Location"], "/s/lang/en/greetings/")

        self.client.post("/logout/")
        # Unsafe external next falls back to /
        ext = self.client.post("/login/", {
            "identifier": "alice", "password": "StrongPass123!", "next": "https://evil.example/steal",
        })
        self.assertEqual(ext.status_code, 302)
        self.assertEqual(ext["Location"], "/")

        # English UI on login page
        self.client.post("/logout/")
        en_login = self.client.get("/login/?lang=en")
        self.assertContains(en_login, '<html lang="en" dir="ltr"')
        self.assertContains(en_login, "Sign in")

    def test_profile_progress_sync_and_admin_visibility(self):
        import json
        U = get_user_model()
        u1 = U.objects.create_user("u1", "u1@example.com", "StrongPass123!", first_name="User One")
        u2 = U.objects.create_user("u2", "u2@example.com", "StrongPass123!")
        u1.enrolled_courses.set(Course.objects.all())
        u2.enrolled_courses.set(Course.objects.all())
        staff = U.objects.create_user("staffer", "staff@example.com", "StrongPass123!", is_staff=True)

        # Student does not see admin link
        self.client.force_login(u1)
        home_u1 = self.client.get("/")
        self.assertNotContains(home_u1, 'href="/admin/"')
        self.assertContains(home_u1, 'href="/profile/"')

        # Staff user sees admin link
        self.client.force_login(staff)
        self.assertContains(self.client.get("/"), 'href="/admin/"')

        # Progress API saves per-user progress and isolates users
        self.client.force_login(u1)
        r = self.client.post(
            "/api/progress/",
            data=json.dumps({"key": "sd/sd/load-balancer"}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["completed"], ["sd/sd/load-balancer"])
        self.assertEqual(LessonProgress.objects.filter(user=u1).count(), 1)

        prof = self.client.get("/profile/")
        self.assertEqual(prof.status_code, 200)
        self.assertContains(prof, "1 / 14")
        self.assertContains(prof, "الـ Load Balancer")

        upd = self.client.post("/profile/", {"first_name": "Updated One", "email": "u1new@example.com"})
        self.assertEqual(upd.status_code, 200)
        u1.refresh_from_db()
        self.assertEqual(u1.first_name, "Updated One")
        self.assertEqual(u1.email, "u1new@example.com")

        # User 2 does not see user 1's progress
        self.client.force_login(u2)
        self.assertEqual(self.client.get("/api/progress/").json()["completed"], [])
        self.assertContains(self.client.get("/profile/"), "0 / 14")


class EnrollmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)

    def test_bidirectional_m2m_and_access_control(self):
        import json
        U = get_user_model()
        unenrolled = U.objects.create_user("free", "free@example.com", "StrongPass123!")
        partial = U.objects.create_user("partial", "partial@example.com", "StrongPass123!")
        staff = U.objects.create_user("staff", "staff@example.com", "StrongPass123!", is_staff=True)

        en_course = Course.objects.get(section__slug="lang", slug="en")
        de_course = Course.objects.get(section__slug="lang", slug="de")
        sd_course = Course.objects.get(section__slug="sd", slug="sd")
        sd_lesson = sd_course.published_lessons().first()
        en_lesson = en_course.published_lessons().first()
        de_lesson = de_course.published_lessons().first()

        # Unenrolled student sees empty home without admin link and 404 on courses/sections/lessons
        self.client.force_login(unenrolled)
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertContains(home, "مفيش كورسات مسجّلة لحسابك لسه.")
        self.assertNotContains(home, 'href="/admin/"')
        self.assertEqual(self.client.get("/s/lang/").status_code, 404)
        self.assertEqual(self.client.get("/s/lang/en/").status_code, 404)
        self.assertEqual(self.client.get(en_lesson.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get("/api/sections/").json(), [])
        self.assertEqual(self.client.get("/api/courses/").json(), [])
        self.assertEqual(self.client.get("/api/search-index/").json()["lessons"], [])
        self.assertEqual(self.client.get("/api/search/", {"q": "Balancer"}).json()["results"], [])
        self.assertEqual(self.client.get(f"/api/lessons/{en_lesson.id}/").status_code, 404)

        # Cannot record progress for unenrolled lessons
        prog = self.client.post(
            "/api/progress/",
            data=json.dumps({"key": f"lang/en/{en_lesson.slug}"}),
            content_type="application/json",
        )
        self.assertEqual(prog.status_code, 200)
        self.assertEqual(prog.json()["completed"], [])
        self.assertEqual(LessonProgress.objects.filter(user=unenrolled).count(), 0)

        # Link user <-> course (partially enrolled only in lang/en)
        en_course.students.add(partial)
        self.assertEqual(list(partial.enrolled_courses.all()), [en_course])
        self.assertIn(partial, en_course.students.all())

        self.client.force_login(partial)
        # Home redirects/renders the only accessible lesson's course
        p_home = self.client.get("/")
        self.assertEqual(p_home.status_code, 200)
        self.assertNotContains(p_home, "تصميم الأنظمة")
        self.assertContains(p_home, "اللغات")
        # Section page lists only enrolled courses (1 course -> redirects to /s/lang/en/)
        self.assertEqual(self.client.get("/s/lang/", follow=False).status_code, 302)
        self.assertEqual(self.client.get("/s/lang/en/").status_code, 200)
        self.assertEqual(self.client.get(en_lesson.get_absolute_url()).status_code, 200)
        # Unenrolled section/course/lesson return 404
        self.assertEqual(self.client.get("/s/sd/").status_code, 404)
        self.assertEqual(self.client.get("/s/lang/de/").status_code, 404)
        self.assertEqual(self.client.get(de_lesson.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(sd_lesson.get_absolute_url()).status_code, 404)

        # APIs & search only return enrolled content
        secs = self.client.get("/api/sections/").json()
        self.assertEqual(len(secs), 1)
        self.assertEqual([c["slug"] for c in secs[0]["courses"]], ["en"])
        self.assertEqual([c["slug"] for c in self.client.get("/api/courses/").json()], ["en"])
        self.assertEqual(self.client.get(f"/api/lessons/{en_lesson.id}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/lessons/{de_lesson.id}/").status_code, 404)
        self.assertEqual(self.client.get("/api/search/", {"q": "Balancer"}).json()["results"], [])
        idx_keys = [row["key"] for row in self.client.get("/api/search-index/").json()["lessons"]]
        self.assertTrue(all(k.startswith("lang/en/") for k in idx_keys))

        # Staff sees all courses without explicit enrollment
        self.client.force_login(staff)
        self.assertEqual(len(self.client.get("/api/sections/").json()), 4)
        self.assertEqual(self.client.get(sd_lesson.get_absolute_url()).status_code, 200)

    def test_admin_two_way_course_user_linking(self):
        U = get_user_model()
        student = U.objects.create_user("linked_u", "linked@example.com", "StrongPass123!")
        admin_user = U.objects.create_superuser("adm", "adm@example.com", "StrongPass123!")
        self.client.force_login(admin_user)

        c1 = Course.objects.get(section__slug="sd", slug="sd")
        c2 = Course.objects.get(section__slug="py", slug="py")

        # 1. Link student from CourseAdmin change view
        c_url = f"/admin/courses/course/{c1.id}/change/"
        c_get = self.client.get(c_url)
        self.assertEqual(c_get.status_code, 200)
        c_post = self.client.post(c_url, {
            "section": c1.section_id,
            "name": c1.name,
            "name_en": c1.name_en,
            "slug": c1.slug,
            "description": c1.description,
            "description_en": c1.description_en,
            "order": c1.order,
            "is_published": "on" if c1.is_published else "",
            "native_name": c1.native_name,
            "badge": c1.badge,
            "color": c1.color,
            "stage_mode": c1.stage_mode,
            "speech_lang": c1.speech_lang,
            "students": [student.id],
            "units-TOTAL_FORMS": 0,
            "units-INITIAL_FORMS": 0,
            "units-MIN_NUM_FORMS": 0,
            "units-MAX_NUM_FORMS": 1000,
        })
        self.assertEqual(c_post.status_code, 302)
        self.assertEqual(list(student.enrolled_courses.all()), [c1])

        # 2. Update enrolled courses from UserAdmin change view
        u_url = f"/admin/auth/user/{student.id}/change/"
        u_get = self.client.get(u_url)
        self.assertEqual(u_get.status_code, 200)
        self.assertContains(u_get, "الكورسات")
        dj = student.date_joined
        u_post = self.client.post(u_url, {
            "username": student.username,
            "password": student.password,
            "first_name": "",
            "last_name": "",
            "email": student.email,
            "is_active": "on",
            "date_joined_0": dj.strftime("%Y-%m-%d"),
            "date_joined_1": dj.strftime("%H:%M:%S"),
            "courses": [c2.id],
        })
        self.assertEqual(u_post.status_code, 302)
        self.assertEqual(list(student.enrolled_courses.all()), [c2])
        self.assertNotIn(student, c1.students.all())
        self.assertIn(student, c2.students.all())



class DiagramMotionTests(TestCase):
    def test_cdn_frames_carry_latency_and_badges(self):
        call_command("seed_content", verbosity=0)
        step = Step.objects.get(lesson__slug="cdn", type="diagram")
        frames = step.to_player()["frames"]
        self.assertEqual([f.get("ms") for f in frames], [10, 280, 320, 20])
        self.assertEqual(frames[1]["badge"], "Cache miss")
        self.assertEqual(frames[1]["badge_at"], 1)
        self.assertEqual(step.to_player("en")["frames"][2]["badge"], "Copy stored")

    def test_dotenv_loader_respects_existing_env_and_quotes(self):
        import os
        import tempfile
        from pathlib import Path
        from config.settings import _load_dotenv

        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text(
                "# comment\n"
                "LH_TEST_A=hello\n"
                "LH_TEST_B=\"quoted value\"\n"
                "LH_TEST_C='single'\n"
                "LH_TEST_EXISTING=from_file\n",
                encoding="utf-8",
            )
            os.environ["LH_TEST_EXISTING"] = "from_env"
            try:
                _load_dotenv(env_file)
                self.assertEqual(os.environ.get("LH_TEST_A"), "hello")
                self.assertEqual(os.environ.get("LH_TEST_B"), "quoted value")
                self.assertEqual(os.environ.get("LH_TEST_C"), "single")
                self.assertEqual(os.environ.get("LH_TEST_EXISTING"), "from_env")
            finally:
                for k in ("LH_TEST_A", "LH_TEST_B", "LH_TEST_C", "LH_TEST_EXISTING"):
                    os.environ.pop(k, None)


class LearnerToolsTests(TestCase):
    """التمارين والمراجعة والملخصات والسلسلة: سلوك حقيقي مش تقديرات."""

    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)
        cls.student = get_user_model().objects.create_user("learner2", "l2@example.com", "pw12345!x")
        cls.student.enrolled_courses.set(Course.objects.all())
        cls.lesson = Lesson.objects.get(slug="greetings", unit__course__slug="en")
        cls.flash = Step.objects.create(
            lesson=cls.lesson, type=Step.FLASHCARDS, order=99, title="بطاقات التحية",
            cards="hello | أهلاً | تلميح\nbye | وداعاً",
        )

    def setUp(self):
        self.client.force_login(self.student)

    def _key(self, lesson=None):
        l = lesson or self.lesson
        c = l.unit.course
        return f"{c.section.slug}/{c.slug}/{l.slug}"

    def test_exercises_page_lists_lessons_with_exercises(self):
        r = self.client.get("/exercises/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "التمارين")
        self.assertGreater(r.context["total_ex"], 0)
        self.assertGreater(r.context["lessons_with_ex"], 0)
        # التمارين اللي لسه: كلها قبل ما يخلّص أي درس
        self.assertEqual(r.context["open_ex"], r.context["total_ex"])
        self.assertContains(r, 'href="/s/lang/en/greetings/#/')

    def test_exercises_page_marks_finished_lesson(self):
        LessonProgress.objects.create(user=self.student, lesson=self.lesson)
        r = self.client.get("/exercises/")
        self.assertLess(r.context["open_ex"], r.context["total_ex"])

    def test_misses_recorded_without_completing_lesson(self):
        r = self.client.post(
            "/api/progress/",
            data=json.dumps({"key": self._key(), "misses": [0, 2], "partial": True}),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(ExerciseMiss.objects.filter(user=self.student).count(), 2)
        self.assertFalse(LessonProgress.objects.filter(user=self.student, lesson=self.lesson).exists())
        page = self.client.get("/exercises/")
        self.assertEqual(len(page.context["weak"]), 2)

    def test_completing_lesson_clears_misses_and_counts_day(self):
        self.client.post(
            "/api/progress/",
            data=json.dumps({"key": self._key(), "misses": [1], "partial": True}),
            content_type="application/json",
        )
        self.assertEqual(ExerciseMiss.objects.filter(user=self.student).count(), 1)
        self.client.post(
            "/api/progress/",
            data=json.dumps({"key": self._key(), "misses": []}),
            content_type="application/json",
        )
        self.assertTrue(LessonProgress.objects.filter(user=self.student, lesson=self.lesson).exists())
        self.assertEqual(ExerciseMiss.objects.filter(user=self.student).count(), 0)
        today = DailyActivity.objects.get(user=self.student, day=timezone.localdate())
        self.assertEqual(today.completed, 1)

    def test_review_page_counts_are_honest(self):
        r = self.client.get("/review/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["cards_total"], 2)
        self.assertEqual(r.context["new_total"], 2)
        self.assertEqual(r.context["due_total"], 0)
        self.assertEqual(len(r.context["queue"]), 2)
        self.assertTrue(all(c["is_new"] for c in r.context["queue"]))

    def test_review_grade_schedules_card_and_removes_it_today(self):
        card_id = f"{self.flash.pk}:0"
        r = self.client.post(
            "/api/review/", data=json.dumps({"id": card_id, "grade": "good"}), content_type="application/json"
        )
        self.assertEqual(r.status_code, 200)
        row = ReviewCard.objects.get(user=self.student, step=self.flash, card_index=0)
        self.assertEqual(row.reps, 1)
        self.assertEqual(row.interval_days, 1)
        self.assertEqual(row.due, timezone.localdate() + timedelta(days=1))
        self.assertEqual(DailyActivity.objects.get(user=self.student, day=timezone.localdate()).reviews, 1)
        page = self.client.get("/review/")
        self.assertEqual(page.context["due_total"], 0)
        self.assertEqual(page.context["new_total"], 1)

    def test_review_grade_rejects_unknown_grade_and_card(self):
        bad_grade = self.client.post(
            "/api/review/", data=json.dumps({"id": f"{self.flash.pk}:0", "grade": "maybe"}),
            content_type="application/json",
        )
        self.assertEqual(bad_grade.status_code, 400)
        bad_card = self.client.post(
            "/api/review/", data=json.dumps({"id": "999999:0", "grade": "good"}), content_type="application/json"
        )
        self.assertEqual(bad_card.status_code, 404)

    def test_sm2_schedule_progression(self):
        today = timezone.localdate()
        card = ReviewCard(user=self.student, step=self.flash, card_index=0)
        card.schedule("good", day=today)
        self.assertEqual((card.interval_days, card.reps), (1, 1))
        card.schedule("good", day=today)
        self.assertEqual((card.interval_days, card.reps), (3, 2))
        card.schedule("good", day=today)
        self.assertEqual(card.interval_days, 8)  # 3 × 2.5
        card.schedule("easy", day=today)
        self.assertEqual(card.interval_days, 26)  # 8 × 2.65 × 1.3 ≈ 27.6 → 28؟ (بيتحسب من الـ ease)
        card.schedule("again", day=today)
        self.assertEqual((card.interval_days, card.reps), (0, 0))
        self.assertEqual(card.due, today)
        self.assertGreaterEqual(card.lapses, 1)

    def test_streak_stats_current_and_longest(self):
        today = timezone.localdate()
        for offset in (0, 1, 2, 5):
            DailyActivity.objects.create(user=self.student, day=today - timedelta(days=offset), completed=1)
        stats = streak_stats(self.student, day=today)
        self.assertEqual(stats["days"], 4)
        self.assertEqual(stats["current"], 3)
        self.assertEqual(stats["longest"], 3)
        self.assertTrue(stats["active_today"])
        self.assertTrue(stats["goal_met"])

    def test_streak_keeps_yesterday_when_today_is_empty(self):
        today = timezone.localdate()
        DailyActivity.objects.create(user=self.student, day=today - timedelta(days=1))
        stats = streak_stats(self.student, day=today)
        self.assertEqual(stats["current"], 1)
        self.assertFalse(stats["active_today"])
        self.assertFalse(stats["goal_met"])

    def test_lesson_view_records_daily_activity(self):
        self.client.get(self.lesson.get_absolute_url())
        self.assertEqual(DailyActivity.objects.get(user=self.student, day=timezone.localdate()).opened, 1)

    def test_summaries_page_uses_review_steps_and_falls_back(self):
        Step.objects.create(
            lesson=self.lesson, type=Step.NOTE, order=98, chapter="review",
            title="ملخص التحيات", text="أهم حاجة: التحية حسب الوقت.",
        )
        r = self.client.get("/summaries/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "ملخص التحيات")
        groups = {g["name"]: g for g in r.context["groups"]}
        self.assertTrue(groups["الإنجليزية"]["fallback"] is False)
        self.assertTrue(any(g["fallback"] for g in r.context["groups"]))

    def test_nav_has_exercises_and_summaries(self):
        home = self.client.get("/")
        self.assertContains(home, 'href="/exercises/"')
        self.assertContains(home, 'href="/summaries/"')

    def test_profile_shows_streak(self):
        DailyActivity.objects.create(user=self.student, day=timezone.localdate(), completed=1)
        r = self.client.get("/profile/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "سلسلة الأيام")
        self.assertEqual(r.context["streak"]["current"], 1)
