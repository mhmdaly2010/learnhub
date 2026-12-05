from django.db.models import Prefetch, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .i18n import LANG_COOKIE, SUPPORTED_LANGS, UI, get_lang
from .models import Course, Lesson, Section, Step


FOLDERS = ["sand", "violet", "green", "orange", "blue", "teal", "rose", "slate", "olive"]


def _published_courses():
    return Course.objects.filter(is_published=True).order_by("order", "id")


def set_lang(request, code):
    lang = code.lower() if code.lower() in SUPPORTED_LANGS else "ar"
    nxt = request.GET.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        nxt = "/"
    resp = redirect(nxt)
    resp.set_cookie(LANG_COOKIE, lang, max_age=31536000, samesite="Lax")
    return resp


def build_tree(active_section=None, active_key=None, active_course=None, active_unit=None, lang="ar"):
    """شجرة المحتوى اللي بتظهر في الشريط الجانبي: أقسام ← كورسات ← وحدات ← دروس."""
    sections = (
        Section.objects.filter(is_published=True)
        .order_by("order", "id")
        .prefetch_related(
            Prefetch("courses", queryset=_published_courses()),
            Prefetch("courses__units__lessons", queryset=Lesson.objects.filter(is_published=True).order_by("order", "id")),
        )
    )
    out = []
    total_lessons = 0
    for s in sections:
        courses_out = []
        section_keys = []
        for c in s.courses.all():
            if c.coming_soon:
                continue
            units_out = []
            course_keys = []
            c_name = c.loc("name", lang)
            for u in c.units.all():
                u_lessons = [
                    {
                        "title": l.loc("title", lang),
                        "url": l.get_absolute_url(),
                        "key": f"{s.slug}/{c.slug}/{l.slug}",
                        "course": c_name,
                    }
                    for l in u.lessons.all()
                ]
                if not u_lessons:
                    continue
                u_keys = [l["key"] for l in u_lessons]
                unit_open = (active_unit is not None and u.id == active_unit) or (
                    active_key is not None and active_key in u_keys
                )
                units_out.append({
                    "id": u.id,
                    "title": u.loc("title", lang),
                    "lessons": u_lessons,
                    "count": len(u_lessons),
                    "keys": ",".join(u_keys),
                    "open": unit_open,
                })
                course_keys.extend(u_keys)
            if not units_out:
                continue
            course_open = (active_section == s.slug and active_course == c.slug) or any(
                u["open"] for u in units_out
            )
            courses_out.append({
                "obj": c,
                "name": c_name,
                "slug": c.slug,
                "color": c.color,
                "units": units_out,
                "count": len(course_keys),
                "keys": ",".join(course_keys),
                "open": course_open,
            })
            section_keys.extend(course_keys)
        if not courses_out:
            continue

        total_lessons += len(section_keys)
        section_open = (
            (active_section == s.slug)
            or any(c["open"] for c in courses_out)
            or (active_section is None and active_key is None and len(out) == 0)
        )
        out.append({
            "obj": s,
            "name": s.loc("name", lang),
            "courses": courses_out,
            "count": len(section_keys),
            "keys": ",".join(section_keys),
            "color": courses_out[0]["color"] or "#d6e5f6",
            "folder": FOLDERS[len(out) % len(FOLDERS)],
            "open": section_open,
        })
    return {"sections": out, "total": total_lessons, "active_key": active_key}


def home(request):
    lang = get_lang(request)
    sections = []
    for s in Section.objects.filter(is_published=True).prefetch_related(
        Prefetch("courses", queryset=_published_courses())
    ):
        courses = [c for c in s.courses.all() if not c.coming_soon]
        lessons = [l for c in courses for l in c.published_lessons()]
        keys = [f"{s.slug}/{c.slug}/{l.slug}" for c in courses for l in c.published_lessons()]
        sections.append({
            "obj": s,
            "name": s.loc("name", lang),
            "desc": s.loc("description", lang),
            "count": len(lessons),
            "keys": ",".join(keys),
            "courses": len(courses),
            "color": courses[0].color if courses else "#d6e5f6",
        })
    first = None
    for sec in sections:
        for c in [c for c in sec["obj"].courses.filter(is_published=True) if not c.coming_soon]:
            first = c.published_lessons().first()
            if first:
                break
        if first:
            break
    if first:
        c = first.unit.course
        return lesson(request, c.section.slug, c.slug, first.slug)
    tree = build_tree(lang=lang)
    return render(request, "courses/home.html", {"sections": sections, "tree": tree, "nav": "learn"})


def section(request, section_slug):
    lang = get_lang(request)
    sec = get_object_or_404(Section, slug=section_slug, is_published=True)
    courses = list(sec.courses.filter(is_published=True))
    if len(courses) == 1 and not courses[0].coming_soon:
        return redirect(courses[0].get_absolute_url())
    items = []
    for c in courses:
        keys = [f"{sec.slug}/{c.slug}/{l.slug}" for l in c.published_lessons()]
        items.append({
            "obj": c,
            "name": c.loc("name", lang),
            "desc": c.loc("description", lang),
            "count": len(keys),
            "keys": ",".join(keys),
        })
    tree = build_tree(active_section=sec.slug, lang=lang)
    return render(request, "courses/section.html", {
        "section": sec,
        "section_name": sec.loc("name", lang),
        "section_desc": sec.loc("description", lang),
        "items": items,
        "tree": tree,
        "nav": "learn",
    })


def course(request, section_slug, course_slug):
    lang = get_lang(request)
    c = get_object_or_404(
        Course.objects.select_related("section"),
        section__slug=section_slug,
        slug=course_slug,
        is_published=True,
        section__is_published=True,
    )
    if c.coming_soon:
        raise Http404
    units = []
    total = 0
    for u in c.units.all():
        lessons = list(u.lessons.filter(is_published=True))
        if lessons:
            total += len(lessons)
            units.append({
                "unit": u,
                "title": u.loc("title", lang),
                "lessons": [{
                    "obj": l,
                    "title": l.loc("title", lang),
                    "desc": l.loc("description", lang),
                    "key": f"{c.section.slug}/{c.slug}/{l.slug}",
                    "steps": l.steps.count(),
                } for l in lessons],
            })
    tree = build_tree(active_section=c.section.slug, active_course=c.slug, lang=lang)
    return render(request, "courses/course.html", {
        "course": c,
        "section": c.section,
        "section_name": c.section.loc("name", lang),
        "course_name": c.loc("name", lang),
        "course_desc": c.loc("description", lang),
        "units": units,
        "tree": tree,
        "total": total,
        "nav": "learn",
    })


def _learn_list(lesson, lang="ar"):
    """قائمة "هتتعلم" — عناوين الخطوات المهمة، كل عنوان مربوط برقم الخطوة اللي بيتحقق عندها."""
    items = []
    for i, s in enumerate(lesson.steps.all()):
        label = ""
        if s.type in (Step.NOTE, Step.DIAGRAM, Step.CODE, Step.FLASHCARDS, Step.TABLE, Step.TIMELINE,
                      Step.MATCH, Step.GAP):
            label = s.loc("title", lang)
        elif s.type == Step.QUIZ:
            label = s.loc("question", lang)
        if label:
            items.append({"text": label, "step": i})
    if not items:
        desc = lesson.loc("description", lang)
        if desc:
            items = [{"text": desc, "step": 0}]
    return items[:5]


def lesson(request, section_slug, course_slug, lesson_slug):
    lang = get_lang(request)
    c = get_object_or_404(
        Course.objects.select_related("section"),
        section__slug=section_slug,
        slug=course_slug,
        is_published=True,
        section__is_published=True,
    )
    les = get_object_or_404(Lesson, unit__course=c, slug=lesson_slug, is_published=True)
    ordered = list(c.published_lessons())
    idx = [l.pk for l in ordered].index(les.pk)
    nxt = ordered[idx + 1] if idx + 1 < len(ordered) else None
    steps = les.steps_payload(lang=lang)
    sec_name = c.section.loc("name", lang)
    course_name = c.loc("name", lang)
    les_title = les.loc("title", lang)
    les_desc = les.loc("description", lang)
    data = {
        "key": f"{c.section.slug}/{c.slug}/{les.slug}",
        "title": les_title,
        "color": c.color,
        "speech": c.speech_lang or "en-US",
        "mode": c.stage_mode or "diagram",
        "steps": steps,
        "courseUrl": c.get_absolute_url(),
        "next": {"title": nxt.loc("title", lang), "url": nxt.get_absolute_url()} if nxt else None,
        "lesson": {
            "section": sec_name,
            "course": course_name,
            "index": idx + 1,
            "of": len(ordered),
            "minutes": max(3, round(len(steps) * 1.2)),
            "exercises": sum(1 for s in steps if s["type"] in ("quiz", "build", "gap", "match")),
            "level": UI[lang]["level_beginner"] if idx < 3 else UI[lang]["level_intermediate"],
        },
    }
    tree = build_tree(active_section=c.section.slug, active_course=c.slug, active_unit=les.unit_id, active_key=data["key"], lang=lang)
    return render(request, "courses/lesson.html", {
        "course": c,
        "section": c.section,
        "section_name": sec_name,
        "course_name": course_name,
        "lesson": les,
        "lesson_title": les_title,
        "lesson_desc": les_desc,
        "data": data,
        "tree": tree,
        "learn": _learn_list(les, lang=lang),
        "nav": "learn",
    })


def search_index(request):
    """فهرس كامل للبحث السريع (Ctrl+K): كل الدروس مع أفكارها، بيتفلتر في المتصفح."""
    lang = get_lang(request)
    out = []
    qs = Lesson.objects.filter(is_published=True, unit__course__is_published=True, unit__course__coming_soon=False,
                               unit__course__section__is_published=True).select_related("unit__course__section").prefetch_related("steps")
    qs = qs.order_by("unit__course__section__order", "unit__course__order", "unit__order", "order")
    for l in qs:
        c = l.unit.course
        concepts = []
        alt_parts = [l.title, l.title_en, l.description, l.description_en, c.name, c.name_en, c.section.name, c.section.name_en]
        for st in l.steps.all():
            lab = st.loc("title", lang) or st.loc("question", lang) or st.target or ""
            alt_parts.extend([st.title, st.title_en, st.question, st.question_en, st.target, st.meaning, st.meaning_en])
            if lab and st.type in ("note", "diagram", "code", "quiz", "phrase"):
                txt = st.loc("text", lang) or st.loc("explanation", lang) or st.loc("meaning", lang) or ""
                concepts.append({
                    "t": lab[:80],
                    "x": txt[:110],
                    "n": st.order + 1,
                    "alt": " ".join(p for p in [st.title, st.title_en, st.question, st.question_en, st.text, st.text_en, st.meaning, st.meaning_en] if p),
                })
        out.append({
            "title": l.loc("title", lang),
            "desc": l.loc("description", lang),
            "url": l.get_absolute_url(),
            "key": f"{c.section.slug}/{c.slug}/{l.slug}",
            "section": c.section.loc("name", lang),
            "course": c.loc("name", lang),
            "color": c.color,
            "steps": len(concepts) or l.steps.count(),
            "concepts": concepts[:12],
            "alt": " ".join(p for p in alt_parts if p),
        })
    return JsonResponse({"lessons": out})


def search(request):
    """بحث بسيط للدرس/الفكرة — بيرجع JSON للواجهة (Ctrl+K)."""
    lang = get_lang(request)
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    ql = q.lower()
    results = []
    seen = set()
    for l in Lesson.objects.filter(is_published=True, unit__course__is_published=True).select_related("unit__course__section"):
        key = l.pk
        hay = " ".join(p for p in [l.title, l.title_en, l.description, l.description_en] if p).lower()
        if ql in hay:
            if key not in seen:
                seen.add(key)
                results.append({
                    "title": l.loc("title", lang),
                    "url": l.get_absolute_url(),
                    "section": l.unit.course.section.loc("name", lang),
                    "course": l.unit.course.loc("name", lang),
                    "snippet": l.loc("description", lang) or "",
                })
    if len(results) < 12:
        steps = (
            Step.objects.filter(lesson__is_published=True)
            .select_related("lesson__unit__course__section")
            .filter(_step_q(q))
            .order_by("lesson__order", "order")[:20]
        )
        for s in steps:
            l = s.lesson
            if l.pk in seen:
                continue
            seen.add(l.pk)
            snippet = s.loc("title", lang) or s.loc("question", lang) or s.target or s.loc("text", lang) or ""
            results.append({
                "title": l.loc("title", lang),
                "url": l.get_absolute_url(),
                "section": l.unit.course.section.loc("name", lang),
                "course": l.unit.course.loc("name", lang),
                "snippet": snippet[:90],
            })
    return JsonResponse({"results": results[:20]})


def _step_q(q):
    return (
        Q(title__icontains=q)
        | Q(title_en__icontains=q)
        | Q(text__icontains=q)
        | Q(text_en__icontains=q)
        | Q(question__icontains=q)
        | Q(question_en__icontains=q)
        | Q(target__icontains=q)
        | Q(meaning__icontains=q)
        | Q(meaning_en__icontains=q)
        | Q(gap_text__icontains=q)
        | Q(gap_text_en__icontains=q)
        | Q(cards__icontains=q)
        | Q(pairs__icontains=q)
        | Q(table_rows__icontains=q)
        )
