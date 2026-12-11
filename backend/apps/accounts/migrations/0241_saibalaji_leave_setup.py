"""
Sai Balaji's leave set-up (client confirmation, 10 Dec 2026):

1. Leave is approved first by the Project Manager of the site the employee works at today (requirements: "leave L1 = the
   project's PM"). The 'project_manager' approver already falls back to the reporting manager for anyone with no current
   site, so office staff are unaffected. Changed only while the rule is still on the default (reporting manager or blank),
   so a choice HR already made in Settings → Approval rules is kept.
2. The client gives only Casual Leave. The other paid leave types seeded by default (earned, sick, paternity, bereavement,
   comp-off) are switched off, not deleted, so HR can switch one back on in Settings → Leave policies and no history is
   lost. Loss of pay ('lwp') stays on because it is unpaid absence, not an entitlement, and maternity stays on because it
   is a statutory benefit; HR should confirm its length with their adviser.

Reversing switches the leave types back on and restores the reporting-manager L1.
"""
from django.db import migrations

SWITCHED_OFF = ['earned', 'sick', 'paternity', 'bereavement', 'comp_off']


def apply(apps, schema_editor):
    Rule = apps.get_model('accounts', 'ApprovalWorkflowRule')
    LeavePolicy = apps.get_model('hrms', 'LeavePolicy')
    Rule.objects.filter(workflow_type='leave', l1_approver_kind__in=['', 'reporting_manager']).update(
        l1_approver_kind='project_manager')
    LeavePolicy.objects.filter(leave_type__in=SWITCHED_OFF).update(is_active=False)


def revert(apps, schema_editor):
    Rule = apps.get_model('accounts', 'ApprovalWorkflowRule')
    LeavePolicy = apps.get_model('hrms', 'LeavePolicy')
    Rule.objects.filter(workflow_type='leave', l1_approver_kind='project_manager').update(l1_approver_kind='reporting_manager')
    LeavePolicy.objects.filter(leave_type__in=SWITCHED_OFF).update(is_active=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0240_remove_vacant_sria_demo_tree'),
        ('hrms', '0062_expense_paid_separately'),
    ]

    operations = [
        migrations.RunPython(apply, revert),
    ]
