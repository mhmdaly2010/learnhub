from .i18n import OTHER_LANGS, UI, UI_JS, get_lang


def ui(request):
    lang = get_lang(request)
    return {
        "langs": OTHER_LANGS,
        "lang": lang,
        "other_lang": "en" if lang == "ar" else "ar",
        "dir": "ltr" if lang == "en" else "rtl",
        "ui": UI[lang],
        "ui_js": UI_JS[lang],
    }
