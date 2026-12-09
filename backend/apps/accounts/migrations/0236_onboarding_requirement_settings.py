from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0235_branch_admin_display_name_back'),
    ]

    operations = [
        migrations.CreateModel(
            name='OnboardingRequirementSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('annual_ctc_required', models.BooleanField(default=True)),
                ('education_entry_required', models.BooleanField(default=False)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('updated_by', models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                    related_name='onboarding_requirement_settings_updates', to=settings.AUTH_USER_MODEL,
                )),
            ],
            options={
                'db_table': 'hrms_onboarding_requirement_settings',
            },
        ),
    ]
