"""
Adds "Bank Passbook (First Page)" to the onboarding documents and makes it required: HR checks the account holder, account number
and IFSC against it. It applies to the Hire wizard, HR onboarding and self-service onboarding, which all read DocumentTypeConfig.
HR can still rename, hide or make it optional in Settings → Onboarding fields.
"""
from django.db import migrations

TYPE_KEY = 'bank_passbook'


def _clear_cache() -> None:
    from core.cache_service import DocumentTypeConfigCacheService
    try:
        DocumentTypeConfigCacheService.invalidate()
    except Exception:  # the cache may be unreachable while migrating; its entries expire on their own
        pass


def seed_forward(apps, schema_editor):
    DocumentTypeConfig = apps.get_model('accounts', 'DocumentTypeConfig')
    DocumentTypeConfig.objects.get_or_create(
        type_key=TYPE_KEY,
        defaults={
            'label': 'Bank Passbook (First Page)', 'order': 12, 'visible': True, 'required': True,
            'allow_multiple': False, 'is_custom': False, 'is_locked': False,
        },
    )
    _clear_cache()


def seed_reverse(apps, schema_editor):
    """Hides it instead of deleting it: employees may already have uploaded one."""
    DocumentTypeConfig = apps.get_model('accounts', 'DocumentTypeConfig')
    DocumentTypeConfig.objects.filter(type_key=TYPE_KEY).update(visible=False, required=False)
    _clear_cache()


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0244_family_member_identity'),
    ]

    operations = [
        migrations.RunPython(seed_forward, seed_reverse),
    ]
