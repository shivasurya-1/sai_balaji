from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):
    """Several ID ranges per employment type (add / edit / deactivate / delete in Settings → Employee ID Ranges).
    Existing rows keep their numbers and stay active; employment_type is no longer unique."""

    dependencies = [
        ('accounts', '0236_onboarding_requirement_settings'),
    ]

    operations = [
        migrations.AlterField(
            model_name='employeecodeseries',
            name='employment_type',
            field=models.CharField(choices=[
                ('Permanent', 'Permanent'), ('Contract', 'Contract'), ('Freelancer', 'Freelancer'),
                ('Consultant', 'Consultant'), ('Part-Time', 'Part-Time'), ('Temporary', 'Temporary'), ('Intern', 'Intern'),
            ], max_length=50),
        ),
        migrations.AddField(
            model_name='employeecodeseries',
            name='name',
            field=models.CharField(blank=True, help_text='Optional label, e.g. "Permanent 2027 batch".', max_length=100),
        ),
        migrations.AddField(
            model_name='employeecodeseries',
            name='is_active',
            field=models.BooleanField(default=True, help_text='Inactive ranges issue no new IDs; IDs already issued stay valid.'),
        ),
        migrations.AddField(
            model_name='employeecodeseries',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AlterModelOptions(
            name='employeecodeseries',
            options={'ordering': ['employment_type', 'range_start']},
        ),
    ]
