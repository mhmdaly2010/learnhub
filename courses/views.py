import json
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db.models import F, Prefetch, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, RegisterForm
from .i18n import LANG_COOKIE, SUPPORTED_LANGS, UI, get_lang
from .models import (
    Course,
    DailyActivity,
    ExerciseMiss,
    Lesson,
    LessonProgress,
    ReviewCard,
    Section,
    Step,
    accessible_courses,
    accessible_lessons,
    accessible_sections,
    streak_stats,
    touch_activity,
)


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


def build_tree(active_section=None, active_key=None, active_course=None, active_unit=None, lang="ar", user=None):
    """شجرة المحتوى اللي بتظهر في الشريط الجانبي: أقسام ← كورسات ← وحدات ← دروس."""
    sec_qs = accessible_sections(user) if user is not None else Section.objects.filter(is_published=True).order_by("order", "id")
    crs_qs = accessible_courses(user) if user is not None else _published_courses()
    sections = (
        sec_qs
        .prefetch_related(
            Prefetch("courses", queryset=crs_qs),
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


def _safe_next(request, default="/"):
    nxt = request.POST.get("next") or request.GET.get("next") or ""
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return nxt
    return default


def login_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request, "/"))
    lang = get_lang(request)
    nxt = _safe_next(request, "")
    if request.method == "POST":
        form = LoginForm(request.POST, request=request, lang=lang)
        if form.is_valid():
            login(request, form.user)
            if not form.cleaned_data.get("remember"):
                request.session.set_expiry(0)
            return redirect(_safe_next(request, "/"))
    else:
        form = LoginForm(request=request, lang=lang)
    return render(request, "courses/auth_login.html", {"form": form, "next": nxt})


def register_view(request):
    if request.user.is_authenticated:
        return redirect(_safe_next(request, "/"))
    if not getattr(settings, "ALLOW_REGISTRATION", False):
        return render(request, "courses/auth_register.html", {"form": None, "next": ""}, status=403)
    lang = get_lang(request)
    nxt = _safe_next(request, "")
    if request.method == "POST":
        form = RegisterForm(request.POST, lang=lang)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect(_safe_next(request, "/"))
    else:
        form = RegisterForm(lang=lang)
    return render(request, "courses/auth_register.html", {"form": form, "next": nxt})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


@login_required
def profile_view(request):
    lang = get_lang(request)
    saved = False
    if request.method == "POST":
        form = ProfileForm(request.POST, user=request.user, lang=lang)
        if form.is_valid():
            form.save()
            saved = True
    else:
        form = ProfileForm(user=request.user, lang=lang)

    tree = build_tree(lang=lang, user=request.user)
    done_qs = (
        LessonProgress.objects.filter(
            user=request.user,
            lesson__in=accessible_lessons(request.user),
        )
        .select_related("lesson__unit__course__section")
    )
    done_keys = {
        f"{p.lesson.unit.course.section.slug}/{p.lesson.unit.course.slug}/{p.lesson.slug}"
        for p in done_qs
    }
    section_stats = []
    for s in tree["sections"]:
        s_keys = [k for k in s["keys"].split(",") if k]
        done = sum(1 for k in s_keys if k in done_keys)
        total = len(s_keys)
        section_stats.append({
            "name": s["name"],
            "folder": s["folder"],
            "url": s["obj"].get_absolute_url(),
            "done": done,
            "total": total,
            "pct": round((done / total) * 100) if total else 0,
        })
    recent = [
        {
            "title": p.lesson.loc("title", lang),
            "course": p.lesson.unit.course.loc("name", lang),
            "url": p.lesson.get_absolute_url(),
            "at": p.completed_at,
        }
        for p in done_qs[:10]
    ]
    total_all = tree["total"]
    done_all = len(done_keys)
    pct_all = round((done_all / total_all) * 100) if total_all else 0
    return render(request, "courses/profile.html", {
        "form": form,
        "saved": saved,
        "tree": tree,
        "section_stats": section_stats,
        "recent": recent,
        "done_all": done_all,
        "total_all": total_all,
        "pct_all": pct_all,
        "streak": streak_stats(request.user),
        "nav": "learn",
    })


def _lesson_key(lesson):
    return f"{lesson.unit.course.section.slug}/{lesson.unit.course.slug}/{lesson.slug}"


def _resume_target(user, tree, lang):
    """الدرس اللي المستخدم يكمّل منه: اللي بعده في ترتيب الشجرة لآخر درس خلّصه، وإلا أول درس لسه ما اتخلصش."""
    lessons = [
        dict(l, color=s.get("color") or "")
        for s in tree["sections"]
        for c in s["courses"]
        for u in c["units"]
        for l in u["lessons"]
    ]
    if not lessons:
        return None
    done_rows = list(
        LessonProgress.objects.filter(user=user, lesson__in=accessible_lessons(user))
        .select_related("lesson__unit__course__section")
        .order_by("-completed_at", "-id")
    )
    done = {_lesson_key(p.lesson) for p in done_rows}
    start = 0
    if done_rows:
        last_key = _lesson_key(done_rows[0].lesson)
        for i, l in enumerate(lessons):
            if l["key"] == last_key:
                start = i + 1
                break
    total = len(lessons)
    for i in range(total):
        l = lessons[(start + i) % total]
        if l["key"] not in done:
            return {
                "key": l["key"],
                "title": l["title"],
                "url": l["url"],
                "course": l["course"],
                "color": l["color"],
                "cta": UI[lang]["resume_start"] if not done else UI[lang]["resume_cta"],
                "all_done": False,
            }
    # كل الدروس خلصت: ارجع لآخر درس بدل ما الكارت يختفي
    l = lessons[(start - 1) % total] if start else lessons[-1]
    return {
        "key": l["key"],
        "title": l["title"],
        "url": l["url"],
        "course": l["course"],
        "color": l["color"],
        "cta": UI[lang]["resume_cta"],
        "all_done": True,
    }


@login_required
def home(request):
    lang = get_lang(request)
    sections = []
    for s in accessible_sections(request.user).prefetch_related(
        Prefetch("courses", queryset=accessible_courses(request.user))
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
    tree = build_tree(lang=lang, user=request.user)
    resume = _resume_target(request.user, tree, lang)
    return render(request, "courses/home.html", {
        "sections": sections,
        "tree": tree,
        "resume": resume,
        "nav": "learn",
    })


@login_required
def section(request, section_slug):
    lang = get_lang(request)
    sec = get_object_or_404(accessible_sections(request.user), slug=section_slug)
    courses = list(accessible_courses(request.user).filter(section=sec))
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
    tree = build_tree(active_section=sec.slug, lang=lang, user=request.user)
    return render(request, "courses/section.html", {
        "section": sec,
        "section_name": sec.loc("name", lang),
        "section_desc": sec.loc("description", lang),
        "items": items,
        "tree": tree,
        "nav": "learn",
    })


@login_required
def course(request, section_slug, course_slug):
    lang = get_lang(request)
    c = get_object_or_404(
        accessible_courses(request.user).select_related("section"),
        section__slug=section_slug,
        slug=course_slug,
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
    tree = build_tree(active_section=c.section.slug, active_course=c.slug, lang=lang, user=request.user)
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


@login_required
def lesson(request, section_slug, course_slug, lesson_slug):
    lang = get_lang(request)
    c = get_object_or_404(
        accessible_courses(request.user).select_related("section"),
        section__slug=section_slug,
        slug=course_slug,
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
    tree = build_tree(active_section=c.section.slug, active_course=c.slug, active_unit=les.unit_id, active_key=data["key"], lang=lang, user=request.user)
    touch_activity(request.user, opened=1)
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
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    lang = get_lang(request)
    out = []
    qs = (
        accessible_lessons(request.user)
        .filter(unit__course__coming_soon=False)
        .select_related("unit__course__section")
        .prefetch_related("steps")
    )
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
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    lang = get_lang(request)
    q = (request.GET.get("q") or "").strip()
    if len(q) < 2:
        return JsonResponse({"results": []})
    ql = q.lower()
    results = []
    seen = set()
    allowed_lessons = accessible_lessons(request.user)
    for l in allowed_lessons.select_related("unit__course__section"):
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
            Step.objects.filter(lesson__in=allowed_lessons)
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


def _record_misses(user, lesson, indexes):
    """يسجّل تمارين اتجاوبت غلط (بأرقامها جوّه الدرس) عشان تبان في «نقاط ضعفك»."""
    if not indexes:
        return
    step_ids = list(lesson.steps.values_list("id", flat=True))
    for raw in indexes[:50]:
        try:
            i = int(raw)
        except (TypeError, ValueError):
            continue
        if not 0 <= i < len(step_ids):
            continue
        obj, created = ExerciseMiss.objects.get_or_create(
            user=user, step_id=step_ids[i], defaults={"misses": 1}
        )
        if not created:
            ExerciseMiss.objects.filter(pk=obj.pk).update(misses=F("misses") + 1, last_at=timezone.now())


def _completed_keys(user):
    rows = (
        LessonProgress.objects.filter(
            user=user,
            lesson__in=accessible_lessons(user),
        )
        .select_related("lesson__unit__course__section")
    )
    return [
        f"{p.lesson.unit.course.section.slug}/{p.lesson.unit.course.slug}/{p.lesson.slug}"
        for p in rows
    ]


def user_progress(request):
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    if request.method == "GET":
        return JsonResponse({"completed": _completed_keys(request.user)})
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed."}, status=405)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    keys = []
    if isinstance(payload.get("key"), str):
        keys.append(payload["key"])
    if isinstance(payload.get("keys"), list):
        keys.extend(k for k in payload["keys"] if isinstance(k, str))
    allowed = accessible_lessons(request.user)
    misses = payload.get("misses") if isinstance(payload.get("misses"), list) else []
    partial = bool(payload.get("partial"))
    for k in keys[:50]:
        parts = [p.strip() for p in k.split("/") if p.strip()]
        if len(parts) != 3:
            continue
        sec_slug, crs_slug, les_slug = parts
        les = allowed.filter(
            slug=les_slug,
            unit__course__slug=crs_slug,
            unit__course__section__slug=sec_slug,
        ).first()
        if les is None:
            continue
        _record_misses(request.user, les, misses)
        if partial:
            continue
        _, created = LessonProgress.objects.get_or_create(user=request.user, lesson=les)
        if created:
            touch_activity(request.user, completed=1)
            ExerciseMiss.objects.filter(user=request.user, step__lesson=les).delete()
    return JsonResponse({"ok": True, "completed": _completed_keys(request.user)})


EXERCISE_TYPES = ("quiz", "build", "gap", "match")
EXERCISE_KIND_KEY = {"quiz": "ex_type_quiz", "build": "ex_type_build", "gap": "ex_type_gap", "match": "ex_type_match"}
SUMMARY_WORDS = ("ملخص", "خلاصة", "مراجعة", "summary", "recap", "review")
CARD_LIMIT = 20


def _kind_counts(steps):
    counts = {}
    for s in steps:
        if s.type in EXERCISE_TYPES:
            counts[s.type] = counts.get(s.type, 0) + 1
    return counts


def _kind_text(counts, lang):
    ui = UI[lang]
    return " · ".join(f"{n} {ui.get(EXERCISE_KIND_KEY[t], t)}" for t, n in counts.items())


def _lesson_step_index(lesson):
    return {pk: i for i, pk in enumerate(lesson.steps.values_list("id", flat=True))}


@login_required
def exercises(request):
    """صفحة التمارين: كل درس فيه تمارين، اللي لسه فيه شغل الأول، ونقاط الضعف اللي اتسجلت."""
    lang = get_lang(request)
    ui = UI[lang]
    done_keys = set(_completed_keys(request.user))
    groups = []
    total_ex = 0
    open_ex = 0
    lessons_with_ex = 0
    courses = accessible_courses(request.user).select_related("section").prefetch_related(
        Prefetch("units__lessons", queryset=Lesson.objects.filter(is_published=True).prefetch_related("steps"))
    )
    for c in courses:
        rows = []
        for u in c.units.all():
            for l in u.lessons.all():
                steps = list(l.steps.all())
                counts = _kind_counts(steps)
                n = sum(counts.values())
                if not n:
                    continue
                key = f"{c.section.slug}/{c.slug}/{l.slug}"
                done = key in done_keys
                first = next(i for i, s in enumerate(steps) if s.type in EXERCISE_TYPES)
                total_ex += n
                lessons_with_ex += 1
                if not done:
                    open_ex += n
                rows.append({
                    "title": l.loc("title", lang),
                    "url": l.get_absolute_url(),
                    "start_url": f"{l.get_absolute_url()}#/{first + 1}",
                    "count": n,
                    "kinds": _kind_text(counts, lang),
                    "done": done,
                })
        if rows:
            groups.append({
                "name": c.loc("name", lang),
                "section": c.section.loc("name", lang),
                "color": c.color,
                "url": c.get_absolute_url(),
                "rows": rows,
                "open": sum(1 for r in rows if not r["done"]),
                "count": sum(r["count"] for r in rows),
            })
    weak = []
    miss_qs = (
        ExerciseMiss.objects.filter(user=request.user, step__lesson__in=accessible_lessons(request.user))
        .select_related("step__lesson__unit__course__section")
        .order_by("-last_at", "-id")[:12]
    )
    for m in miss_qs:
        st = m.step
        les = st.lesson
        step_ids = list(les.steps.values_list("id", flat=True))
        idx = step_ids.index(st.pk) if st.pk in step_ids else 0
        label = (
            st.loc("title", lang)
            or st.loc("question", lang)
            or st.loc("build_prompt", lang)
            or ui.get(EXERCISE_KIND_KEY.get(st.type, ""), "")
        )
        weak.append({
            "title": label[:90],
            "kind": ui.get(EXERCISE_KIND_KEY.get(st.type, ""), ""),
            "lesson": les.loc("title", lang),
            "course": les.unit.course.loc("name", lang),
            "url": f"{les.get_absolute_url()}#/{idx + 1}",
            "misses": m.misses,
        })
    tree = build_tree(lang=lang, user=request.user)
    return render(request, "courses/exercises.html", {
        "tree": tree,
        "groups": groups,
        "weak": weak,
        "total_ex": total_ex,
        "open_ex": open_ex,
        "lessons_with_ex": lessons_with_ex,
        "nav": "exercises",
    })


def _flashcards(user, lang):
    """كل بطاقات خطوات «بطاقات بتتقلب» المتاحة للمستخدم، بترتيب الكورس."""
    cards = []
    qs = (
        Step.objects.filter(type=Step.FLASHCARDS, lesson__in=accessible_lessons(user))
        .select_related("lesson__unit__course__section")
        .order_by(
            "lesson__unit__course__section__order", "lesson__unit__course__order",
            "lesson__unit__order", "lesson__order", "order", "id",
        )
    )
    indexes = {}
    for st in qs:
        rows = st._rows(st.loc("cards", lang))
        if not rows:
            continue
        les = st.lesson
        if les.pk not in indexes:
            indexes[les.pk] = _lesson_step_index(les)
        pos = indexes[les.pk].get(st.pk, 0)
        for i, row in enumerate(rows):
            if len(row) < 2:
                continue
            cards.append({
                "id": f"{st.pk}:{i}",
                "front": row[0],
                "back": row[1],
                "hint": row[2] if len(row) > 2 else "",
                "lesson": les.loc("title", lang),
                "course": les.unit.course.loc("name", lang),
                "url": f"{les.get_absolute_url()}#/{pos + 1}",
            })
    return cards


@login_required
def review(request):
    """راجع النهارده: بطاقات مستحقة + بطاقات جديدة، بأعداد حقيقية."""
    lang = get_lang(request)
    today = timezone.localdate()
    cards = _flashcards(request.user, lang)
    rows = {(r.step_id, r.card_index): r for r in ReviewCard.objects.filter(user=request.user)}
    due, new = [], []
    for c in cards:
        step_id, idx = (int(x) for x in c["id"].split(":", 1))
        row = rows.get((step_id, idx))
        if row is None:
            new.append(c)
        elif row.due <= today:
            due.append((row, c))
    due.sort(key=lambda t: (t[0].due, t[0].id))
    queue = []
    for row, c in due[:CARD_LIMIT]:
        queue.append(dict(c, is_new=False))
    for c in new[:max(0, CARD_LIMIT - len(queue))]:
        queue.append(dict(c, is_new=True))
    tree = build_tree(lang=lang, user=request.user)
    return render(request, "courses/review.html", {
        "tree": tree,
        "queue": queue,
        "due_total": len(due),
        "new_total": len(new),
        "cards_total": len(cards),
        "learned": sum(1 for r in rows.values() if r.reps),
        "nav": "exercises",
    })


@require_POST
def review_grade(request):
    """تقييم بطاقة: again / hard / good / easy → بترجع تاريخ الاستحقاق الجديد."""
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=401)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"detail": "Invalid JSON."}, status=400)
    raw = str(payload.get("id") or "")
    grade = str(payload.get("grade") or "").strip().lower()
    if grade not in ReviewCard.GRADES:
        return JsonResponse({"detail": "Unknown grade."}, status=400)
    try:
        step_id, idx = (int(x) for x in raw.split(":", 1))
    except ValueError:
        return JsonResponse({"detail": "Unknown card."}, status=400)
    step = Step.objects.filter(
        pk=step_id, type=Step.FLASHCARDS, lesson__in=accessible_lessons(request.user)
    ).first()
    if step is None:
        return JsonResponse({"detail": "Unknown card."}, status=404)
    row, _ = ReviewCard.objects.get_or_create(user=request.user, step=step, card_index=idx)
    row.schedule(grade)
    row.save()
    touch_activity(request.user, reviews=1)
    return JsonResponse({
        "ok": True,
        "due": row.due.isoformat(),
        "interval": row.interval_days,
        "ease": round(row.ease, 2),
    })


def _is_summary_step(step):
    if (step.chapter or "") == "review":
        return True
    hay = " ".join(x for x in (step.title, step.title_en) if x).lower()
    return any(w in hay for w in SUMMARY_WORDS)


def _summary_text(step, lang):
    text = step.loc("text", lang) or step.loc("callout", lang)
    if not text and step.type == Step.TABLE:
        text = " · ".join(" / ".join(r) for r in step._rows(step.loc("table_rows", lang))[:3])
    if not text and step.type == Step.TIMELINE:
        text = " · ".join(r[0] for r in step._rows(step.loc("timeline_items", lang))[:4] if r)
    return (text or "").strip()[:220]


@login_required
def summaries(request):
    """صفحة الملخصات: خطوات المراجعة/الملخص في كل كورس.

    لو كورس مفيهوش خطوة ملخص متسمّاة، بنعرض آخر خطوة في كل درس كخلاصة،
    ومكتوب جنبها إنها آخر خطوة (مش ملخص مكتوب).
    """
    lang = get_lang(request)
    ui = UI[lang]
    groups = []
    total = 0
    courses = accessible_courses(request.user).select_related("section").prefetch_related(
        Prefetch("units__lessons", queryset=Lesson.objects.filter(is_published=True).prefetch_related("steps"))
    )
    for c in courses:
        items = []
        for u in c.units.all():
            for l in u.lessons.all():
                steps = list(l.steps.all())
                for i, s in enumerate(steps):
                    if not _is_summary_step(s):
                        continue
                    items.append({
                        "title": s.loc("title", lang) or ui["summary_untitled"],
                        "text": _summary_text(s, lang),
                        "lesson": l.loc("title", lang),
                        "url": f"{l.get_absolute_url()}#/{i + 1}",
                        "fallback": False,
                    })
        fallback = False
        if not items:
            fallback = True
            for u in c.units.all():
                for l in u.lessons.all():
                    steps = list(l.steps.all())
                    if not steps:
                        continue
                    last = steps[-1]
                    items.append({
                        "title": last.loc("title", lang) or last.loc("question", lang) or ui["summary_untitled"],
                        "text": _summary_text(last, lang),
                        "lesson": l.loc("title", lang),
                        "url": f"{l.get_absolute_url()}#/{len(steps)}",
                        "fallback": True,
                    })
        if items:
            groups.append({
                "name": c.loc("name", lang),
                "section": c.section.loc("name", lang),
                "color": c.color,
                "url": c.get_absolute_url(),
                "items": items,
                "count": len(items),
                "fallback": fallback,
            })
            total += len(items)
    tree = build_tree(lang=lang, user=request.user)
    return render(request, "courses/summaries.html", {
        "tree": tree,
        "groups": groups,
        "total": total,
        "nav": "summaries",
    })
