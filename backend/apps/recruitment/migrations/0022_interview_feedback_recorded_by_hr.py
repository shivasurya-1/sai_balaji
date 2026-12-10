from django.db import migrations, models


class Migration(migrations.Migration):
    """HR's remarks at selection count as feedback when no interviewer has submitted any: saved without a rating."""

    dependencies = [
        ('recruitment', '0021_seed_onboarding_link_and_interviewer_templates'),
    ]

    operations = [
        migrations.AlterField(
            model_name='interviewfeedback',
            name='rating',
            field=models.PositiveSmallIntegerField(blank=True, choices=[(1, '1'), (2, '2'), (3, '3'), (4, '4'), (5, '5')], null=True),
        ),
        migrations.AddField(
            model_name='interviewfeedback',
            name='recorded_by_hr',
            field=models.BooleanField(default=False),
        ),
    ]
