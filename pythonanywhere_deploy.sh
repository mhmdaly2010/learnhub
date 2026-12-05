#!/usr/bin/env bash
set -euo pipefail

pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py seed_content
python manage.py ensure_superuser
python manage.py check

echo ""
echo "تم التجهيز بنجاح! افتح تبويب Web في PythonAnywhere واضغط Reload."
