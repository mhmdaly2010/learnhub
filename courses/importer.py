"""استيراد المحتوى من ملف JSON (نفس الصيغة اللي بيستخدمها seed_content).

الصيغة موثقة في README.md وفي ملف المثال courses/fixtures/example_import.json
"""
import json

from django.db import transaction
from django.db.models import Max

from .models import Course, DiagramFrame, DialogLine, Lesson, Section, Step, Unit

STEP_TYPES = {"note", "phrase", "dialog", "diagram", "code", "quiz", "build",
              "flashcards", "gap", "match", "table", "timeline"}
STAGE_MODES = {"diagram", "interactive"}


class ImportErrorList(Exception):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("\n".join(errors))


def _req(obj, key, where, errors, kind=str):
    v = obj.get(key)
    if v in (None, "") or not isinstance(v, kind):
        errors.append(f"{where}: الحقل «{key}» مطلوب")
        return None
    return v


def validate(data, known_sections=None, known_courses=None, reset=False):
    """يرجّع قايمة أخطاء بالعربي (فاضية = الملف سليم). مبيلمسش قاعدة البيانات."""
    errors = []
    if not isinstance(data, dict) or not isinstance(data.get("sections"), list) or not data["sections"]:
        return ["الملف لازم يكون فيه «sections» (قايمة فيها قسم واحد على الأقل)"]
    for si, s in enumerate(data["sections"], 1):
        w = f"القسم #{si}"
        if not isinstance(s, dict):
            errors.append(f"{w}: لازم يكون كائن {{}}")
            continue
        sec_id = _req(s, "id", w, errors)
        exists = (not reset and Section.objects.filter(slug=sec_id).exists()) or (
            known_sections is not None and sec_id in known_sections
        )
        if not exists:
            if _req(s, "name", w, errors) and sec_id and known_sections is not None:
                known_sections.add(sec_id)
        for ci, c in enumerate(s.get("courses", []), 1):
            w2 = f"{w} / كورس #{ci}"
            if not isinstance(c, dict):
                errors.append(f"{w2}: لازم يكون كائن {{}}")
                continue
            c_id = _req(c, "id", w2, errors)
            if "mode" in c and c["mode"] not in STAGE_MODES:
                errors.append(f"{w2}: «mode» لازم يكون diagram (رسم متحرك) أو interactive (مسرح تفاعلي)")
            c_exists = (not reset and Course.objects.filter(section__slug=sec_id, slug=c_id).exists()) or (
                known_courses is not None and (sec_id, c_id) in known_courses
            )
            if not c_exists:
                if _req(c, "name", w2, errors) and sec_id and c_id and known_courses is not None:
                    known_courses.add((sec_id, c_id))
            for ui, u in enumerate(c.get("units", []), 1):
                w3 = f"{w2} / وحدة #{ui}"
                _req(u, "title", w3, errors)
                for li, l in enumerate(u.get("lessons", []), 1):
                    w4 = f"{w3} / درس #{li}"
                    _req(l, "id", w4, errors)
                    _req(l, "title", w4, errors)
                    for ti, st in enumerate(l.get("steps", []), 1):
                        _validate_step(st, f"{w4} / خطوة #{ti}", errors)
    return errors


def _validate_step(st, w, errors):
    if not isinstance(st, dict) or st.get("type") not in STEP_TYPES:
        errors.append(f"{w}: «type» لازم يكون واحد من: {', '.join(sorted(STEP_TYPES))}")
        return
    t = st["type"]
    if t == "note" and not (st.get("title") or st.get("text")):
        errors.append(f"{w}: الشرح محتاج «title» أو «text»")
    elif t == "phrase":
        _req(st, "t", w, errors)
        _req(st, "a", w, errors)
    elif t == "dialog":
        lines = st.get("lines")
        if not lines or not all(isinstance(x, list) and len(x) >= 2 and x[0] in ("A", "B") for x in lines):
            errors.append(f"{w}: «lines» قايمة من [\"A\" أو \"B\", الجملة, الترجمة]")
    elif t == "diagram":
        nodes, frames = st.get("nodes"), st.get("frames")
        nodes_en = st.get("nodes_en")
        if not isinstance(nodes, list) or len(nodes) < 2:
            errors.append(f"{w}: «nodes» لازم عنصرين على الأقل")
        elif nodes_en and (not isinstance(nodes_en, list) or len(nodes_en) != len(nodes)):
            errors.append(f"{w}: «nodes_en» لازم يكون بنفس عدد عناصر «nodes» ({len(nodes)})")
        elif not isinstance(frames, list) or not frames:
            errors.append(f"{w}: «frames» لازم خطوة واحدة على الأقل")
        else:
            for fi, f in enumerate(frames, 1):
                if not isinstance(f, dict) or not f.get("text") or not isinstance(f.get("hl"), list) \
                        or not all(isinstance(i, int) and 0 <= i < len(nodes) for i in f["hl"]):
                    errors.append(f"{w} / frame #{fi}: «text» مطلوب و«hl» أرقام عناصر من 0 إلى {len(nodes) - 1}")
                elif f.get("ms") is not None and (not isinstance(f["ms"], int) or isinstance(f["ms"], bool) or f["ms"] < 0):
                    errors.append(f"{w} / frame #{fi}: «ms» لازم رقم صحيح موجب (مللي ثانية)")
    elif t == "code":
        _req(st, "code", w, errors)
    elif t == "quiz":
        opts = st.get("opts")
        opts_en = st.get("opts_en")
        _req(st, "q", w, errors)
        if not isinstance(opts, list) or len(opts) < 2:
            errors.append(f"{w}: «opts» خيارين على الأقل")
        elif opts_en and (not isinstance(opts_en, list) or len(opts_en) != len(opts)):
            errors.append(f"{w}: «opts_en» لازم يكون بنفس عدد عناصر «opts» ({len(opts)})")
        elif not isinstance(st.get("ans"), int) or not 0 <= st["ans"] < len(opts):
            errors.append(f"{w}: «ans» رقم الإجابة الصحيحة يبدأ من 0 (0 = الخيار الأول)")
    elif t == "build":
        _req(st, "prompt", w, errors)
        _req(st, "answer", w, errors)
    elif t == "flashcards":
        cards, cards_en = st.get("cards"), st.get("cards_en")
        if not isinstance(cards, list) or len(cards) < 2:
            errors.append(f"{w}: «cards» لازم بطاقتين على الأقل، كل بطاقة [الوش, الضهر] أو [الوش, الضهر, تلميح]")
        elif not all(isinstance(c, list) and len(c) >= 2 and c[0] and c[1] for c in cards):
            errors.append(f"{w}: كل بطاقة لازم يكون فيها وش وضهر")
        elif cards_en and (not isinstance(cards_en, list) or len(cards_en) != len(cards)):
            errors.append(f"{w}: «cards_en» لازم يكون بنفس عدد البطاقات ({len(cards)})")
    elif t == "gap":
        sents, answers, opts = st.get("text"), st.get("answer"), st.get("opts")
        if not isinstance(sents, str) or not sents.strip():
            errors.append(f"{w}: «text» هو الجملة (أو الجمل) وفيها ___ مكان الفراغ")
        elif "___" not in sents:
            errors.append(f"{w}: حدد الفراغ بـ ___ في «text»")
        if not isinstance(answers, str) or not answers.strip():
            errors.append(f"{w}: «answer» هو إجابة الفراغ (سطر لكل جملة)")
        else:
            n_s, n_a = len([x for x in sents.splitlines() if x.strip()]), len([x for x in answers.splitlines() if x.strip()])
            if n_s != n_a:
                errors.append(f"{w}: عدد الإجابات ({n_a}) لازم يساوي عدد الجمل ({n_s})")
        if opts is not None and (not isinstance(opts, list) or len(opts) < 2):
            errors.append(f"{w}: «opts» لو موجود لازم خيارين على الأقل")
        elif opts and len([x for x in sents.splitlines() if x.strip()]) > 1:
            errors.append(f"{w}: «opts» بتشتغل مع جملة واحدة بس؛ سيبها فاضية لو فيه أكتر من جملة")
        if opts and isinstance(answers, str):
            acc = [x.strip() for x in answers.splitlines() if x.strip()]
            if len(acc) == 1 and not any(str(o).strip() == acc[0] for o in opts):
                errors.append(f"{w}: الإجابة لازم تكون واحدة من «opts»")
    elif t == "match":
        pairs, pairs_en = st.get("pairs"), st.get("pairs_en")
        if not isinstance(pairs, list) or len(pairs) < 2:
            errors.append(f"{w}: «pairs» لازم زوجين على الأقل، كل زوج [شمال, يمين]")
        elif not all(isinstance(p, list) and len(p) >= 2 and p[0] and p[1] for p in pairs):
            errors.append(f"{w}: كل زوج لازم يكون فيه ناحيتين")
        elif pairs_en and (not isinstance(pairs_en, list) or len(pairs_en) != len(pairs)):
            errors.append(f"{w}: «pairs_en» لازم يكون بنفس عدد الأزواج ({len(pairs)})")
    elif t == "table":
        head, rows = st.get("head"), st.get("rows")
        if not isinstance(head, list) or len(head) < 2:
            errors.append(f"{w}: «head» لازم عمودين على الأقل")
        elif not isinstance(rows, list) or not rows:
            errors.append(f"{w}: «rows» لازم صف واحد على الأقل، كل صف قايمة خلايا")
        elif not all(isinstance(r, list) and len(r) == len(head) for r in rows):
            errors.append(f"{w}: كل صف لازم يكون فيه {len(head)} خلايا زي «head»")
    elif t == "timeline":
        items = st.get("items")
        if not isinstance(items, list) or len(items) < 2:
            errors.append(f"{w}: «items» لازم عنصرين على الأقل، كل عنصر [العنوان, الملاحظة] أو [العنوان]")
        elif not all(isinstance(i, list) and len(i) >= 1 and i[0] for i in items):
            errors.append(f"{w}: كل عنصر في الخط الزمني لازم يكون فيه عنوان")


def _next_order(qs):
    m = qs.aggregate(m=Max("order"))["m"]
    return 0 if m is None else m + 1


def _apply_data(data, update=False):
    n = {"sections": 0, "courses": 0, "lessons": 0, "steps": 0, "skipped": 0}
    for si, s in enumerate(data["sections"]):
        sec = Section.objects.filter(slug=s["id"]).first()
        sdef = dict(
            name=s.get("name"),
            name_en=s.get("name_en"),
            icon=s.get("icon", "📘"),
            description=s.get("desc", ""),
            description_en=s.get("desc_en"),
        )
        if s.get("published") is not None:
            sdef["is_published"] = bool(s["published"])
        if sec is None:
            sec = Section.objects.create(slug=s["id"], order=_next_order(Section.objects.all()), **{k: v for k, v in sdef.items() if v is not None})
            n["sections"] += 1
        elif update:
            sec.name = s.get("name") or sec.name
            if "name_en" in s:
                sec.name_en = s["name_en"]
            if "icon" in s:
                sec.icon = s["icon"]
            if "desc" in s:
                sec.description = s["desc"]
            if "desc_en" in s:
                sec.description_en = s["desc_en"]
            if "published" in s:
                sec.is_published = bool(s["published"])
            sec.save()
        for c in s.get("courses", []):
            course = Course.objects.filter(section=sec, slug=c["id"]).first()
            cdef = dict(name=c.get("name"), name_en=c.get("name_en"), badge=c.get("badge"), color=c.get("color"), speech_lang=c.get("speech"),
                        stage_mode=c.get("mode"),
                        description=c.get("desc"), description_en=c.get("desc_en"), native_name=c.get("native"),
                        coming_soon=bool(c["soon"]) if "soon" in c else None,
                        is_published=bool(c["published"]) if "published" in c else None)
            cdef = {k: v for k, v in cdef.items() if v is not None}
            if cdef.get("native_name") == cdef.get("name"):
                cdef["native_name"] = ""
            if course is None:
                course = Course.objects.create(section=sec, slug=c["id"], order=_next_order(sec.courses.all()), **cdef)
                n["courses"] += 1
            elif update:
                for k, v in cdef.items():
                    setattr(course, k, v)
                course.save()
            for u in c.get("units", []):
                unit = Unit.objects.filter(course=course, title=u["title"]).first()
                if unit is None:
                    unit = Unit.objects.create(course=course, title=u["title"], title_en=u.get("title_en", ""), order=_next_order(course.units.all()))
                elif update and "title_en" in u:
                    unit.title_en = u["title_en"]
                    unit.save()
                for l in u.get("lessons", []):
                    lesson = Lesson.objects.filter(unit__course=course, slug=l["id"]).first()
                    if lesson and not update:
                        n["skipped"] += 1
                        continue
                    if lesson is None:
                        lesson = Lesson(unit=unit, order=_next_order(unit.lessons.all()), slug=l["id"])
                    lesson.unit, lesson.title, lesson.description = unit, l["title"], l.get("desc", "")
                    lesson.title_en, lesson.description_en = l.get("title_en", ""), l.get("desc_en", "")
                    if "published" in l:
                        lesson.is_published = bool(l["published"])
                    lesson.save()
                    lesson.steps.all().delete()
                    n["lessons"] += 1
                    for oi, st in enumerate(l.get("steps", [])):
                        _make_step(lesson, oi, st)
                        n["steps"] += 1
    return n


@transaction.atomic
def import_data(data, update=False, reset=False, dry_run=False):
    """يستورد. update=اكتب فوق الموجود، reset=امسح كل شيء الأول، dry_run=جرّب وارجع."""
    errors = validate(data, reset=reset)
    if errors:
        raise ImportErrorList(errors)
    if reset:
        Section.objects.all().delete()
    n = _apply_data(data, update=update)
    if dry_run:
        transaction.set_rollback(True)
    return n


@transaction.atomic
def import_many(items, update=False, reset=False, dry_run=False):
    """يستورد أكتر من ملف/محتوى في عملية واحدة (كلهم ينجحوا أو كلهم يترفضوا)."""
    items = list(items)
    if not items:
        raise ImportErrorList(["مفيش ملفات للاستيراد"])
    known_sections = set()
    known_courses = set()
    all_errors = []
    multi = len(items) > 1
    for label, data in items:
        errs = validate(data, known_sections=known_sections, known_courses=known_courses, reset=reset)
        for e in errs:
            all_errors.append(f"{label}: {e}" if multi else e)
    if all_errors:
        raise ImportErrorList(all_errors)
    if reset:
        Section.objects.all().delete()
    total = {"sections": 0, "courses": 0, "lessons": 0, "steps": 0, "skipped": 0}
    for _, data in items:
        part = _apply_data(data, update=update)
        for k in total:
            total[k] += part[k]
    if dry_run:
        transaction.set_rollback(True)
    return total


def _join_rows(rows):
    """قايمة صفوف → سطر لكل صف، والخلية مفصولة بـ |"""
    out = []
    for r in rows or []:
        cells = [str(c).replace("|", "/").strip() for c in r]
        out.append(" | ".join(cells))
    return "\n".join(out)


def _make_step(lesson, order, st):
    t = st["type"]
    step = Step(lesson=lesson, order=order, type=t)
    if t == "note":
        step.title, step.text = st.get("title", ""), st.get("text", "")
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en", "")
    elif t == "phrase":
        step.target, step.pronunciation, step.meaning, step.text = st["t"], st.get("p", ""), st["a"], st.get("note") or ""
        step.pronunciation_en, step.meaning_en, step.text_en = st.get("p_en", ""), st.get("a_en", ""), st.get("note_en") or ""
        step.dots = st.get("n")
    elif t == "code":
        step.title, step.code, step.output, step.text = st.get("title", ""), st["code"], st.get("out") or "", st.get("text") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en") or ""
    elif t == "quiz":
        step.question, step.options, step.correct_option, step.explanation = st["q"], "\n".join(st["opts"]), st["ans"] + 1, st.get("why", "")
        step.question_en, step.options_en, step.explanation_en = st.get("q_en", ""), "\n".join(st.get("opts_en") or []), st.get("why_en", "")
    elif t == "build":
        step.build_prompt, step.build_answer, step.build_extra = st["prompt"], st["answer"], " ".join(st.get("extra", []))
        step.build_prompt_en = st.get("prompt_en", "")
    elif t == "diagram":
        step.title, step.diagram_nodes = st.get("title", ""), "\n".join(st["nodes"])
        step.title_en, step.diagram_nodes_en = st.get("title_en", ""), "\n".join(st.get("nodes_en") or [])
    elif t == "flashcards":
        step.title, step.text = st.get("title", ""), st.get("text") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en") or ""
        step.cards = _join_rows(st["cards"])
        step.cards_en = _join_rows(st.get("cards_en") or [])
    elif t == "gap":
        # «text» هو الجملة/الجمل اللي فيها الفراغ، و«note» هي ملاحظة اللوحة الجانبية
        step.title, step.text = st.get("title", ""), st.get("note") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("note_en") or ""
        step.gap_text, step.gap_text_en = st["text"], st.get("text_en") or ""
        step.gap_answer = st["answer"]
        step.gap_options, step.gap_options_en = "\n".join(st.get("opts") or []), "\n".join(st.get("opts_en") or [])
    elif t == "match":
        step.title, step.text = st.get("title", ""), st.get("text") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en") or ""
        step.pairs, step.pairs_en = _join_rows(st["pairs"]), _join_rows(st.get("pairs_en") or [])
    elif t == "table":
        step.title, step.text = st.get("title", ""), st.get("text") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en") or ""
        step.table_head, step.table_head_en = _join_rows([st["head"]]), _join_rows([st["head_en"]] if st.get("head_en") else [])
        step.table_rows, step.table_rows_en = _join_rows(st["rows"]), _join_rows(st.get("rows_en") or [])
    elif t == "timeline":
        step.title, step.text = st.get("title", ""), st.get("text") or ""
        step.title_en, step.text_en = st.get("title_en", ""), st.get("text_en") or ""
        step.timeline_items = _join_rows(st["items"])
        step.timeline_items_en = _join_rows(st.get("items_en") or [])
    step.chapter = st.get("chapter") if st.get("chapter") in ("problem", "idea", "technique", "solution", "review", "warn") else ""
    co = st.get("callout")
    if isinstance(co, str):
        co = {"kind": "insight", "text": co}
    if isinstance(co, dict) and co.get("text"):
        step.callout = str(co["text"])
        step.callout_kind = co.get("kind") if co.get("kind") in ("insight", "tip", "warn", "next") else "insight"
    co_en = st.get("callout_en")
    if isinstance(co_en, dict):
        co_en = co_en.get("text", "")
    if co_en:
        step.callout_en = str(co_en)
    elif isinstance(co, dict) and co.get("text_en"):
        step.callout_en = str(co["text_en"])
    ch = st.get("changes")
    if isinstance(ch, list):
        step.changes = "\n".join((c if isinstance(c, str) else f"{c[0]} {c[1]}") for c in ch if c)
    ch_en = st.get("changes_en")
    if isinstance(ch_en, list):
        step.changes_en = "\n".join((c if isinstance(c, str) else f"{c[0]} {c[1]}") for c in ch_en if c)
    ms = st.get("metrics")
    if isinstance(ms, dict):
        ms = list(ms.items())
    if isinstance(ms, list):
        step.metrics = "\n".join(f"{m[0]} = {m[1]}" for m in ms if isinstance(m, (list, tuple)) and len(m) == 2)
    ms_en = st.get("metrics_en")
    if isinstance(ms_en, dict):
        ms_en = list(ms_en.items())
    if isinstance(ms_en, list):
        step.metrics_en = "\n".join(f"{m[0]} = {m[1]}" for m in ms_en if isinstance(m, (list, tuple)) and len(m) == 2)
    step.save()
    if t == "dialog":
        for i, ln in enumerate(st["lines"]):
            DialogLine.objects.create(
                step=step,
                order=i,
                speaker=ln[0],
                text=ln[1],
                translation=ln[2] if len(ln) > 2 else "",
                translation_en=ln[3] if len(ln) > 3 else "",
            )
    if t == "diagram":
        for i, f in enumerate(st["frames"]):
            DiagramFrame.objects.create(
                step=step,
                order=i,
                highlight=",".join(str(x + 1) for x in f["hl"]),
                text=f["text"],
                text_en=f.get("text_en", ""),
                label=str(f.get("label") or "")[:60],
                label_en=str(f.get("label_en") or "")[:60],
                ms=f.get("ms"),
                badge=str(f.get("badge") or "")[:40],
                badge_en=str(f.get("badge_en") or "")[:40],
                badge_node=(f["badge_at"] + 1) if isinstance(f.get("badge_at"), int) and 0 <= f["badge_at"] < len(st["nodes"]) else None,
                badge_tone=f.get("tone") if f.get("tone") in ("good", "warn", "bad") else "",
            )


def load_text(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ImportErrorList([f"الملف مش JSON سليم: سطر {e.lineno}، عمود {e.colno}: {e.msg}"])


def summary(n):
    return "%(sections)d أقسام جديدة، %(courses)d كورسات جديدة، %(lessons)d درس، %(steps)d خطوة (اتخطّى %(skipped)d درس موجود)" % n
