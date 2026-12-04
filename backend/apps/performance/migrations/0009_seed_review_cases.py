"""
Review Cases, data:
  - performance.admin (code-defined, see accounts.permissions_registry) goes to the "Admin" permission template and to every
    seat linked to it today, so the Admin can run reviews at once. A template never changes on its own after it exists (an
    admin's edits are kept), hence this one-off. The SuperAdmin is the superuser and passes every check anyway.
  - three starter questionnaires Admin can attach to an input step (all optional);
  - the "input requested" email.
Idempotent (get_or_create everywhere); nothing an administrator already changed is overwritten.
"""
from django.db import migrations

CODENAME = 'performance.admin'

QUESTIONNAIRES = [
    {
        'name': 'Probation check',
        'description': 'Short questions for a probation confirmation.',
        'questions': [
            {'id': 'skills', 'text': 'How well does the person do the job they were hired for?', 'kind': 'rating', 'required': True},
            {'id': 'attitude', 'text': 'Attitude, discipline and teamwork', 'kind': 'rating', 'required': True},
            {'id': 'recommend', 'text': 'Your recommendation', 'kind': 'choice',
             'options': ['Confirm', 'Extend probation', 'Do not confirm'], 'required': True},
            {'id': 'why', 'text': 'Why? (a few lines)', 'kind': 'text', 'required': False},
        ],
    },
    {
        'name': 'Work performance',
        'description': 'A general view of the person\'s work in the period.',
        'questions': [
            {'id': 'quality', 'text': 'Quality of work', 'kind': 'rating', 'required': True},
            {'id': 'delivery', 'text': 'Delivers on time', 'kind': 'rating', 'required': True},
            {'id': 'strengths', 'text': 'Main strengths', 'kind': 'text', 'required': False},
            {'id': 'improve', 'text': 'What should improve', 'kind': 'text', 'required': False},
        ],
    },
    {
        'name': 'Self review',
        'description': 'The employee\'s own view of their work.',
        'questions': [
            {'id': 'proud', 'text': 'What went well, that you are proud of', 'kind': 'text', 'required': True},
            {'id': 'hard', 'text': 'What was difficult', 'kind': 'text', 'required': False},
            {'id': 'support', 'text': 'Support you would like', 'kind': 'text', 'required': False},
        ],
    },
]

EMAIL = {
    'name': 'review_input_requested',
    'display_name': 'Review: your input is requested',
    'description': 'Sent when Admin asks someone for their input on a review. It never contains anyone\'s input.',
    'template_type': 'performance',
    'subject': 'Your input is requested — {company_name}',
    'body': (
        '<p>Dear {person_name},</p>'
        '<p>Please share your view on <strong>{about}</strong> by <strong>{due_date}</strong>.</p>'
        '<p style="text-align:center;margin:24px 0;"><a href="{case_link}" style="background:#5D36FF;color:#fff;padding:12px 28px;'
        'border-radius:8px;text-decoration:none;font-weight:bold;display:inline-block;">Open the review</a></p>'
        '<p style="color:#555;font-size:13px;">It also appears under <strong>My tasks</strong> when you sign in. What you write is '
        'seen only by Admin, unless Admin decides to show it to someone else.</p>'
        '<p>Warm regards,<br/><strong>{company_name}</strong></p>'
    ),
    'is_active': True,
    'is_builtin': True,
    'available_variables': ['person_name', 'about', 'due_date', 'case_link', 'company_name'],
}


def forward(apps, schema_editor):
    Permission = apps.get_model('accounts', 'Permission')
    PermissionTemplate = apps.get_model('accounts', 'PermissionTemplate')
    Position = apps.get_model('accounts', 'Position')
    PositionPermission = apps.get_model('accounts', 'PositionPermission')
    Questionnaire = apps.get_model('performance', 'Questionnaire')
    EmailTemplate = apps.get_model('accounts', 'EmailTemplate')

    permission, _ = Permission.objects.get_or_create(codename=CODENAME, defaults={'module': 'performance', 'action': 'admin'})
    template = PermissionTemplate.objects.filter(name='Admin').first()
    if template is not None:
        template.permissions.add(permission)
        for position in Position.objects.filter(permission_template=template):
            PositionPermission.objects.get_or_create(position=position, permission=permission)
    for spec in QUESTIONNAIRES:
        Questionnaire.objects.get_or_create(name=spec['name'], defaults={'description': spec['description'],
                                                                         'questions': spec['questions']})
    EmailTemplate.objects.get_or_create(name=EMAIL['name'], defaults={key: value for key, value in EMAIL.items() if key != 'name'})


def backward(apps, schema_editor):
    """Leaves the permission and email in place (other data may refer to them); removes only the starter questionnaires."""
    Questionnaire = apps.get_model('performance', 'Questionnaire')
    Questionnaire.objects.filter(name__in=[spec['name'] for spec in QUESTIONNAIRES]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0008_review_cases'),
        ('accounts', '0233_encrypt_hire_and_edit_drafts'),
    ]

    operations = [migrations.RunPython(forward, backward)]
