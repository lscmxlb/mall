import os
import sys

BACK_DIR = os.path.dirname(os.path.abspath(__file__))
if BACK_DIR not in sys.path:
    sys.path.insert(0, BACK_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'django_project.settings')

import django

django.setup()
