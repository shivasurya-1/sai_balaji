"""The email Admin gets when a probation review opens (a week before a probation ends). Idempotent; an edited copy is kept."""
from django.db import migrations

EMAIL = {
    'name': 'review_probation_alert',
    'display_name': 'Review: probation ending — review open',
    'description': 'Sent to Admin a week before an employee\'s probation ends, when their probation review opens.',
    'template_type': 'performance',
    'subject': 'Probation ending: {employee_name} — {company_name}',
    'body': (
        '<p>Dear {admin_name},</p>'
        '<p><strong>{employee_name}</strong>\'s probation ends on <strong>{probation_end}</strong>. '
        'Their probation review ({case_number}) is open and waiting for you.</p>'
        '<p>You can ask for input first (for example from their manager), or decide straight away: confirm, extend the '
        'probation, or do not confirm. Nothing changes for the employee until you decide.</p>'
        '<p style="text-align:center;margin:24px 0;"><a href="{case_link}" style="background:#5D36FF;color:#fff;padding:12px 28px;'
        'border-radius:8px;text-decoration:none;font-weight:bold;display:inline-block;">Open the review</a></p>'
        '<p>Warm regards,<br/><strong>{company_name}</strong></p>'
    ),
    'is_active': True,
    'is_builtin': True,
    'available_variables': ['admin_name', 'employee_name', 'probation_end', 'case_number', 'case_link', 'company_name'],
}


def forward(apps, schema_editor):
    EmailTemplate = apps.get_model('accounts', 'EmailTemplate')
    EmailTemplate.objects.get_or_create(name=EMAIL['name'], defaults={key: value for key, value in EMAIL.items() if key != 'name'})


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0010_review_case_probation_outcomes'),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
