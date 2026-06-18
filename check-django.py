import sys
print('Python version:', sys.version)

try:
    import django
    print('Django installed:', django.get_version())
except ImportError as e:
    print('Django not installed:', e)