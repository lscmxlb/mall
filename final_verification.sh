#!/bin/bash

# Set up Django environment
export DJANGO_SETTINGS_MODULE=django_project.settings
export PYTHONPATH=/root/.openclaw/workspace/code/django

# Run verification using virtual environment Python
cd /root/.openclaw/workspace/code/django
./venv/bin/python final_verification_fixed.py