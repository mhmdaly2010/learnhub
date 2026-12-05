"""
PythonAnywhere WSGI configuration template for LearnHub.

In PythonAnywhere -> Web -> Code -> WSGI configuration file:
Replace YOUR_USERNAME with your PythonAnywhere username, then copy this file's contents there.
"""
import os
import sys

project_home = "/home/m7md3li/learnhub"
if project_home not in sys.path:
    sys.path.insert(0, project_home)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

from config.wsgi import application  # noqa: E402,F401
