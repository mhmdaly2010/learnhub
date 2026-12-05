from django.core.management import call_command
from django.test import TestCase

from .models import Course, Lesson, Section, Step


class PlatformTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_content", verbosity=0)

    def test_seed_counts(self):
        self.assertEqual(Section.objects.count(), 4)
        self.assertEqual(Lesson.objects.count(), 13)
        types = set(Step.objects.values_list("type", flat=True))
        self.assertEqual(types, {"note", "phrase", "dialog", "diagram", "code", "quiz", "build"})

    def test_seed_is_idempotent_and_keeps_edits(self):
        l = Lesson.objects.get(slug="caching")
        l.title = "عدّلته من الداشبورد"
        l.save()
        call_command("seed_content", verbosity=0)
        self.assertEqual(Lesson.objects.count(), 13)
        self.assertEqual(Lesson.objects.get(slug="caching").title, "عدّلته من الداشبورد")

    def test_pages(self):
        home = self.client.get("/")
        self.assertContains(home, "تصميم الأنظمة")
        self.assertContains(home, 'id="lesson-data"')  # الرئيسية بتعرض أول درس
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
        from django.contrib.auth import get_user_model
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
        self.assertEqual(Lesson.objects.count(), 14)
        self.assertEqual(Section.objects.get(slug="web").order, 4)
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
