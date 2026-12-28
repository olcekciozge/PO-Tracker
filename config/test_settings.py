"""Sadece testler için: parolaları hızlı şifreler (gerçek sitede kullanılmaz).

Çalıştırma: python manage.py test --settings=config.test_settings
"""
from config.settings import *  # noqa: F401,F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]