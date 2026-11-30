"""The downloaded blank template must remain compatible with real imports."""
import csv
import io
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog, User


class ImportTemplateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root')
        cls.manager = User.objects.create_user('manager', role='admin', is_staff=True)
        cls.student = User.objects.create_user('private-student', email='private@example.edu')
        cls.head = User.objects.create_user('head', role='head', department_code='CSE')
        cls.fake_admin = User.objects.create_user('fake-admin', role='admin', is_staff=False)

    def test_managers_download_only_headers_with_no_account_data(self):
        for user in (self.root, self.manager):
            self.client.force_login(user)
            count_before = AuditLog.objects.count()
            response = self.client.get(reverse('accounts:user_import_template'))
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.content.startswith(b'\xef\xbb\xbf'))
            self.assertIn('attachment;', response['Content-Disposition'])
            rows = list(csv.reader(io.StringIO(response.content.decode('utf-8-sig'))))
            self.assertEqual(rows, [['username', 'role', 'first_name', 'last_name', 'email',
                                     'student_number', 'department_code']])
            self.assertNotIn('private@example.edu', response.content.decode())
            self.assertEqual(AuditLog.objects.count(), count_before)

    def test_non_managers_cannot_download_or_see_template_link(self):
        for user in (self.student, self.head, self.fake_admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('accounts:user_import_template')).status_code, 403)
        self.client.force_login(self.head)
        self.assertNotContains(self.client.get(reverse('accounts:user_list')), 'Hesap içe aktarım şablonunu indir')
        self.client.logout()
        self.assertEqual(self.client.get(reverse('accounts:user_import_template')).status_code, 302)

    def test_download_is_get_only(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(reverse('accounts:user_import_template')).status_code, 405)

    def test_downloaded_template_accepts_turkish_identity_data_in_import(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse('accounts:user_import_template'))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'accounts.csv'
            path.write_bytes(response.content)
            with path.open('a', encoding='utf-8', newline='') as handle:
                csv.writer(handle).writerow(['newstudent', 'student', 'Çağrı', 'Şen',
                                             'cagri@example.edu', 'S999', 'CSE'])
            call_command('import_accounts', str(path), dry_run=True, stdout=io.StringIO())
            self.assertFalse(User.objects.filter(username='newstudent').exists())
            call_command('import_accounts', str(path), stdout=io.StringIO())
        new = User.objects.get(username='newstudent')
        self.assertEqual(new.get_full_name(), 'Çağrı Şen')
        self.assertEqual(new.student_number, 'S999')
        self.assertFalse(new.has_usable_password())
        self.assertTrue(AuditLog.objects.filter(target=new, action='user_created').exists())

    def test_manager_roster_links_to_template(self):
        self.client.force_login(self.manager)
        self.assertContains(self.client.get(reverse('accounts:user_list')),
                            'href="' + reverse('accounts:user_import_template') + '"')
