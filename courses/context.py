from django.conf import settings

from .i18n import OTHER_LANGS, UI, UI_JS, get_lang
from .models import LessonProgress


def ui(request):
    lang = get_lang(request)
    progress_keys = []
    progress_uid = ""
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        progress_uid = str(user.pk)
        rows = (
            LessonProgress.objects.filter(
                user=user,
                lesson__is_published=True,
                lesson__unit__course__is_published=True,
                lesson__unit__course__section__is_published=True,
            )
            .select_related("lesson__unit__course__section")
        )
        progress_keys = [
            f"{p.lesson.unit.course.section.slug}/{p.lesson.unit.course.slug}/{p.lesson.slug}"
            for p in rows
        ]
    return {
        "langs": OTHER_LANGS,
        "lang": lang,
        "other_lang": "en" if lang == "ar" else "ar",
        "dir": "ltr" if lang == "en" else "rtl",
        "ui": UI[lang],
        "ui_js": UI_JS[lang],
        "user_progress_keys": progress_keys,
        "user_progress_id": progress_uid,
        "allow_registration": getattr(settings, "ALLOW_REGISTRATION", False),
    }
