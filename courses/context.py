LANGS = [
    ("EN", "English", "الإنجليزية"), ("ES", "Español", "Spanish"), ("FR", "Français", "French"),
    ("DE", "Deutsch", "German"), ("PT", "Português", "Portuguese"), ("IT", "Italiano", "Italian"),
    ("TR", "Türkçe", "Turkish"), ("RU", "Русский", "Russian"), ("ZH", "中文", "Chinese"),
    ("JA", "日本語", "Japanese"), ("HI", "हिन्दी", "Hindi"),
]


def ui(request):
    return {"langs": LANGS}
