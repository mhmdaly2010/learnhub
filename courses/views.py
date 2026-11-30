from django.db.models import Prefetch, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import Course, Lesson, Section, Step


def _published_courses():
    return Course.objects.filter(is_published=True).order_by("order", "id")


def build_tree(active_section=None, active_key=None):
    """شجرة المحتوى اللي بتظهر في الشريط الجانبي: أقسام ← دروس."""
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
        lessons = []
        for c in s.courses.all():
            if c.coming_soon:
                continue
            for u in c.units.all():
                for l in u.lessons.all():
                    lessons.append({
                        "title": l.title,
                        "url": l.get_absolute_url(),
                        "key": f"{s.slug}/{c.slug}/{l.slug}",
                        "course": c.name,
                    })
        if not lessons:
            continue
        total_lessons += len(lessons)
        color = s.courses.first().color if s.courses.exists() else "#d6e5f6"
        out.append({
            "obj": s,
            "lessons": lessons,
            "count": len(lessons),
            "color": color,
            "open": (active_section == s.slug) or (active_section is None and len(out) == 0),
        })
    return {"sections": out, "total": total_lessons, "active_key": active_key}


def home(request):
    sections = []
    for s in Section.objects.filter(is_published=True).prefetch_related(
        Prefetch("courses", queryset=_published_courses())
    ):
        courses = [c for c in s.courses.all() if not c.coming_soon]
        lessons = [l for c in courses for l in c.published_lessons()]
        keys = [f"{s.slug}/{c.slug}/{l.slug}" for c in courses for l in c.published_lessons()]
        sections.append({
            "obj": s,
            "count": len(lessons),
            "keys": ",".join(keys),
            "courses": len(courses),
            "color": courses[0].color if courses else "#d6e5f6",
        })
    tree = build_tree()
    return render(request, "courses/home.html", {"sections": sections, "tree": tree, "nav": "learn"})


def section(request, section_slug):
    sec = get_object_or_404(Section, slug=section_slug, is_published=True)
    courses = list(sec.courses.filter(is_published=True))
    if len(courses) == 1 and not courses[0].coming_soon:
        return redirect(courses[0].get_absolute_url())
    items = []
    for c in courses:
        keys = [f"{sec.slug}/{c.slug}/{l.slug}" for l in c.published_lessons()]
        items.append({"obj": c, "count": len(keys), "keys": ",".join(keys)})
    tree = build_tree(active_section=sec.slug)
    return render(request, "courses/section.html", {"section": sec, "items": items, "tree": tree, "nav": "learn"})


def course(request, section_slug, course_slug):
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
                "lessons": [{"obj": l, "key": f"{c.section.slug}/{c.slug}/{l.slug}", "steps": l.steps.count()} for l in lessons],
            })
    tree = build_tree(active_section=c.section.slug)
    return render(request, "courses/course.html", {"course": c, "section": c.section, "units": units, "tree": tree, "total": total, "nav": "learn"})


def _learn_list(lesson):
    """قائمة "هتتعلم" — عناوين الخطوات المهمة في الدرس."""
    items = []
    for s in lesson.steps.all():
        if s.type in (Step.NOTE, Step.DIAGRAM) and s.title:
            items.append(s.title)
        elif s.type == Step.QUIZ and s.question:
            items.append(s.question)
    if not items:
        items = [lesson.description] if lesson.description else []
    return items[:6]


def lesson(request, section_slug, course_slug, lesson_slug):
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
    steps = les.steps_payload()
    data = {
        "key": f"{c.section.slug}/{c.slug}/{les.slug}",
        "title": les.title,
        "color": c.color,
        "speech": c.speech_lang or "en-US",
        "steps": steps,
        "courseUrl": c.get_absolute_url(),
        "next": {"title": nxt.title, "url": nxt.get_absolute_url()} if nxt else None,
        "lesson": {
            "section": c.section.name,
            "course": c.name,
            "index": idx + 1,
            "of": len(ordered),
            "minutes": max(3, round(len(steps) * 1.2)),
            "exercises": sum(1 for s in steps if s["type"] in ("quiz", "build")),
            "level": "مبتدئ" if idx < 3 else "متوسط",
        },
    }
    tree = build_tree(active_section=c.section.slug, active_key=data["key"])
    return render(request, "courses/lesson.html", {
        "course": c,
        "section": c.section,
        "lesson": les,
        "data": data,
        "tree": tree,
        "learn": _learn_list(les),
        "nav": "learn",
    })


def search(request):
    """بحث بسيط للدرس/الفكرة — بيرجع JSON للواجهة (Ctrl+K)."""
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    results = []
    seen = set()
    for l in Lesson.objects.filter(is_published=True, unit__course__is_published=True).select_related("unit__course__section"):
        key = l.pk
        if q.lower() in (l.title or "").lower() or q.lower() in (l.description or "").lower():
            if key not in seen:
                seen.add(key)
                results.append({
                    "title": l.title,
                    "url": l.get_absolute_url(),
                    "section": l.unit.course.section.name,
                    "course": l.unit.course.name,
                    "snippet": l.description or "",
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
            results.append({
                "title": l.title,
                "url": l.get_absolute_url(),
                "section": l.unit.course.section.name,
                "course": l.unit.course.name,
                "snippet": (s.title or s.question or s.target or s.text or "")[:90],
            })
    return JsonResponse({"results": results[:20]})


def _step_q(q):
    return (
        Q(title__icontains=q)
        | Q(text__icontains=q)
        | Q(question__icontains=q)
        | Q(target__icontains=q)
        | Q(meaning__icontains=q)
    )
