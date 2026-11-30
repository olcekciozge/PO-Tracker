"""Exercise reset links, token reuse, old sessions and throttled login."""
from unittest.mock import patch

from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.models import AuditLog, User


class AuthLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user('student', password='Initial-password-826!',
                                           email='student@example.edu')

    def setUp(self):
        cache.clear()

    def reset_path(self):
        return reverse('accounts:password_reset_confirm', kwargs={
            'uidb64': urlsafe_base64_encode(force_bytes(self.user.pk)),
            'token': default_token_generator.make_token(self.user),
        })

    def password_data(self):
        return {'new_password1': 'New-password-826!', 'new_password2': 'New-password-826!'}

    def test_reset_audits_once_invalidates_old_session_and_token(self):
        old_session = Client()
        old_session.force_login(self.user)
        self.user.refresh_from_db()
        original_link = self.reset_path()
        response = self.client.get(original_link)
        self.assertEqual(response.status_code, 302)
        reset_form_path = response.url
        response = self.client.post(reset_form_path, self.password_data())
        self.assertRedirects(response, reverse('accounts:password_reset_complete'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('New-password-826!'))
        event = AuditLog.objects.get(action='password_changed')
        self.assertEqual(event.target, self.user)
        self.assertEqual(event.metadata, {'source': 'password_reset'})
        self.assertEqual(old_session.get(reverse('accounts:profile')).status_code, 302)
        self.assertContains(self.client.get(original_link), 'geçersiz')
        self.client.post(reset_form_path, self.password_data())
        self.assertEqual(AuditLog.objects.filter(action='password_changed').count(), 1)

    def test_invalid_reset_does_not_log_success(self):
        reset_form_path = self.client.get(self.reset_path()).url
        self.client.post(reset_form_path, {'new_password1': 'short', 'new_password2': 'other'})
        self.assertFalse(AuditLog.objects.filter(action='password_changed').exists())

    def test_reset_audit_failure_rolls_back_password(self):
        reset_form_path = self.client.get(self.reset_path()).url
        with patch('accounts.views.log_event', side_effect=RuntimeError('audit unavailable')):
            with self.assertRaises(RuntimeError):
                self.client.post(reset_form_path, self.password_data())
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('Initial-password-826!'))

    @override_settings(ACCOUNTS_LOGIN_FAILURE_LIMIT=1)
    def test_throttled_request_never_authenticates_during_render(self):
        url = reverse('accounts:login')
        self.client.post(url, {'username': 'student', 'password': 'bad'})
        with patch('django.contrib.auth.forms.authenticate') as authenticate:
            response = self.client.post(url, {'username': 'student', 'password': 'Initial-password-826!'})
        self.assertContains(response, 'Çok fazla giriş denemesi', status_code=429)
        authenticate.assert_not_called()
        self.assertNotIn('_auth_user_id', self.client.session)
