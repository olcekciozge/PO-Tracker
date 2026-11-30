"""Regression coverage for stale forms and service authorization boundaries."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections, connections
from django.test import TestCase, TransactionTestCase, skipUnlessDBFeature

from accounts.forms import AccountUpdateForm
from accounts.models import AuditLog, User
from accounts.services import set_account_active, update_account


class MutationSafetyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.root = User.objects.create_superuser('root')
        cls.manager = User.objects.create_user('manager', role='admin', is_staff=True)
        cls.student = User.objects.create_user('student', role='student')
        cls.other = User.objects.create_user('other', role='student')

    def form(self, target=None, actor=None, **changes):
        data = dict(first_name='Updated', last_name='', email='', role='student',
                    student_number='', department_code='CSE')
        data.update(changes)
        form = AccountUpdateForm(data, instance=target or self.student,
                                 actor=actor or self.manager)
        self.assertTrue(form.is_valid(), form.errors)
        return form

    def test_form_for_different_account_is_rejected(self):
        form = self.form(target=self.other)
        with self.assertRaises(PermissionDenied):
            update_account(actor=self.manager, target=self.student, form=form)
        self.other.refresh_from_db()
        self.assertEqual(self.other.first_name, '')

    def test_prevalidated_demotion_cannot_hide_an_admin(self):
        admin = User.objects.create_user('admin2', role='admin', is_staff=True)
        form = self.form(target=admin)
        # ModelForm validation has already changed the in-memory role.
        self.assertEqual(admin.role, 'student')
        with self.assertRaises(PermissionDenied):
            update_account(actor=self.manager, target=admin, form=form)
        admin.refresh_from_db()
        self.assertEqual(admin.role, 'admin')

    def test_stale_form_keeps_new_password_and_username(self):
        form = self.form()
        fresh = User.objects.get(pk=self.student.pk)
        fresh.set_password('Updated-password-826!')
        fresh.username = 'renamed-student'
        fresh.save(update_fields=['password', 'username'])
        update_account(actor=self.manager, target=self.student, form=form)
        fresh.refresh_from_db()
        self.assertTrue(fresh.check_password('Updated-password-826!'))
        self.assertEqual(fresh.username, 'renamed-student')

    def test_revoked_manager_cannot_use_a_stale_identity(self):
        form = self.form()
        User.objects.filter(pk=self.manager.pk).update(is_active=False)
        with self.assertRaises(PermissionDenied):
            update_account(actor=self.manager, target=self.student, form=form)

    def test_promoted_target_is_protected_on_status_change(self):
        User.objects.filter(pk=self.student.pk).update(role='admin', is_staff=True)
        with self.assertRaises(PermissionDenied):
            set_account_active(actor=self.manager, target=self.student, active=False)

    def test_status_service_requires_boolean(self):
        with self.assertRaises(ValidationError):
            set_account_active(actor=self.manager, target=self.student, active='0')

    def test_noop_does_not_emit_an_update(self):
        form = self.form(first_name='', department_code='')
        update_account(actor=self.manager, target=self.student, form=form)
        self.assertFalse(AuditLog.objects.exists())

    def test_audit_failure_rolls_back_the_account_change(self):
        form = self.form()
        with patch('accounts.services.log_event', side_effect=RuntimeError('storage failure')):
            with self.assertRaises(RuntimeError):
                update_account(actor=self.manager, target=self.student, form=form)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, '')


class ConcurrentAdministratorTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_two_administrators_cannot_deactivate_each_other_simultaneously(self):
        first = User.objects.create_superuser('first-root')
        second = User.objects.create_superuser('second-root')
        ready = Barrier(2)

        def deactivate(actor_id, target_id):
            close_old_connections()
            try:
                actor = User.objects.get(pk=actor_id)
                target = User.objects.get(pk=target_id)
                ready.wait(timeout=10)
                try:
                    set_account_active(actor=actor, target=target, active=False)
                    return 'changed'
                except PermissionDenied:
                    return 'denied'
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(deactivate, first.pk, second.pk),
                       pool.submit(deactivate, second.pk, first.pk)]
            results = [future.result(timeout=20) for future in futures]
        self.assertCountEqual(results, ['changed', 'denied'])
        self.assertEqual(User.objects.filter(is_superuser=True, is_active=True).count(), 1)
