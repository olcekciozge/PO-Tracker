"""Audit search/export share filters, permissions and local calendar dates."""
import csv
import io
from datetime import datetime, timezone

from django.test import TestCase
from django.urls import reverse

from accounts.models import AuditLog, User
from accounts.selectors import audit_entries_for, role_totals_for


class AuditSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root')
        cls.student = User.objects.create_user('student', department_code='CSE')
        cls.head = User.objects.create_user('head', role='head', department_code='CSE')
        cls.other = User.objects.create_user('other', department_code='BME')
        # 21:30 UTC is 00:30 on the following Istanbul calendar day.
        cls.event = AuditLog.objects.create(
            actor=cls.root, target=cls.student, action='user_updated',
            created_at=datetime(2026, 11, 29, 21, 30, tzinfo=timezone.utc),
            metadata={'fields': ['email'], 'private_extra': 'do-not-export'},
        )
        AuditLog.objects.create(actor=cls.root, target=cls.other, action='user_created',
                                created_at=datetime(2026, 11, 29, 20, tzinfo=timezone.utc))

    def setUp(self):
        self.client.force_login(self.root)

    def test_combined_filters_and_inclusive_local_date(self):
        filters = dict(actor='roo', target='stu', action='user_updated',
                       start_date='2026-11-30', end_date='2026-11-30')
        response = self.client.get(reverse('accounts:audit_list'), filters)
        self.assertEqual(list(response.context['page_obj']), [self.event])
        exported = self.client.get(reverse('accounts:audit_export'), filters)
        rows = list(csv.DictReader(io.StringIO(exported.content.decode('utf-8-sig'))))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['target'], 'student')
        self.assertEqual(rows[0]['created_at'], '2026-11-30T00:30:00+03:00')
        self.assertEqual(rows[0]['changed_fields'], 'email')
        self.assertNotIn('do-not-export', exported.content.decode())

    def test_invalid_filter_never_falls_back_to_full_export(self):
        for filters in ({'action': 'unknown'}, {'start_date': 'bad'},
                        {'start_date': '2026-12-01', 'end_date': '2026-11-01'}):
            with self.subTest(filters=filters):
                response = self.client.get(reverse('accounts:audit_list'), filters)
                self.assertTrue(response.context['search_form'].errors)
                self.assertEqual(response.context['page_obj'].paginator.count, 0)
                self.assertEqual(self.client.get(reverse('accounts:audit_export'), filters).status_code, 400)

    def test_all_non_manager_roles_cannot_read_or_export_audit(self):
        for user in (self.student, self.head):
            self.client.force_login(user)
            for name in ('audit_list', 'audit_export'):
                self.assertEqual(self.client.get(reverse('accounts:' + name)).status_code, 403)
            self.assertFalse(audit_entries_for(user, {}).exists())
        self.client.logout()
        self.assertEqual(self.client.get(reverse('accounts:audit_export')).status_code, 302)

    def test_deleted_references_and_formula_like_usernames_export_safely(self):
        unsafe = User.objects.create_user('=formula')
        AuditLog.objects.create(actor=unsafe, target=unsafe, action='user_updated')
        AuditLog.objects.create(action='user_updated')
        response = self.client.get(reverse('accounts:audit_export'), {'action': 'user_updated'})
        rows = list(csv.DictReader(io.StringIO(response.content.decode('utf-8-sig'))))
        self.assertTrue(any(row['actor'] == "'=formula" for row in rows))
        self.assertTrue(any(row['actor'] == '' and row['target'] == '' for row in rows))

    def test_pagination_preserves_all_filters(self):
        AuditLog.objects.bulk_create([
            AuditLog(actor=self.root, target=self.student, action='user_updated',
                     created_at=self.event.created_at) for _ in range(35)
        ])
        response = self.client.get(reverse('accounts:audit_list'), {
            'target': 'student', 'actor': 'root', 'start_date': '2026-11-30',
            'end_date': '2026-11-30', 'action': 'user_updated',
        })
        self.assertContains(response, 'page=2')
        self.assertContains(response, 'start_date=2026-11-30')
        self.assertContains(response, 'target=student')
        self.assertEqual(response.context['total_entries'], 36)

    def test_department_filter_does_not_expand_heads_scope(self):
        self.client.force_login(self.head)
        response = self.client.get(reverse('accounts:user_list'), {'department': 'bme'})
        self.assertEqual(response.context['total_users'], 0)
        response = self.client.get(reverse('accounts:user_list'), {'department': 'cse'})
        self.assertEqual(list(response.context['page_obj']), [self.student])

    def test_invalid_roster_filters_do_not_export_everyone(self):
        response = self.client.get(reverse('accounts:user_list'), {'role': 'nonsense'})
        self.assertEqual(response.context['total_users'], 0)
        response = self.client.get(reverse('accounts:user_export'), {'role': 'nonsense'})
        self.assertEqual(response.status_code, 400)

    def test_role_totals_use_one_query_and_respect_scope(self):
        with self.assertNumQueries(1):
            counts = role_totals_for(self.head)
        self.assertEqual(counts, {'admin': 0, 'head': 0, 'instructor': 0, 'student': 1})
