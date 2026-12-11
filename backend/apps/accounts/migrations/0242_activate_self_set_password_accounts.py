"""Repairs employees left at "Awaiting activation" although they had already activated their account themselves.

Bulk-imported employees get their invite without the onboarding "activation pending" flag. When the invite link failed and
they set their first password through "Forgot password" instead, nothing stamped account_activated_at, so they stayed
"Awaiting activation" after logging in and completing their details. views/auth.py now treats that reset as activation;
this stamps the accounts it already happened to.

Only accounts that clearly did it themselves are touched: their own password is set (usable, no forced change left),
they have logged in, their details are complete and no activation is pending. Reversal clears only the stamps this migration recorded.
"""
from django.db import migrations
from django.utils import timezone

AUDIT_ACTION = 'account_activated_repair'


def _stuck(User):
    return (
        User.objects.filter(
            account_activated_at__isnull=True,
            activation_pending=False,
            must_change_password=False,
            onboarding_status='complete',
            last_login_ip__isnull=False,
        )
        .exclude(password='')
        .exclude(password__startswith='!')
    )


def forwards(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    AuditLog = apps.get_model('accounts', 'AuditLog')
    now = timezone.now()
    for user in _stuck(User):
        User.objects.filter(pk=user.pk).update(account_activated_at=now)
        AuditLog.objects.create(
            user=user, action=AUDIT_ACTION, module='accounts', object_id=str(user.pk),
            changes={'account_activated_at': now.isoformat()},
        )


def backwards(apps, schema_editor):
    User = apps.get_model('accounts', 'User')
    AuditLog = apps.get_model('accounts', 'AuditLog')
    # The audit trail is append-only, so its rows stay; only the stamps they record are cleared.
    for object_id in AuditLog.objects.filter(action=AUDIT_ACTION).values_list('object_id', flat=True):
        User.objects.filter(pk=object_id).update(account_activated_at=None)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0241_saibalaji_leave_setup'),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
