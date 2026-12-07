"""
Review Case alerts: an in-app notification (pushed live to open tabs) and an email (send_template_email, which records every
send). A failed alert never undoes the action that caused it: it is logged and the case stays as saved. Emails never carry
anyone's input, only that something is waiting.
"""
from __future__ import annotations

import logging

from core.date_utils import format_date_display

logger = logging.getLogger(__name__)

NOTIFICATION_MODULE = 'performance'
TYPE_REQUEST = 'review_request'
TYPE_UPDATE = 'review_update'


def _case_link(case) -> str:
    from apps.accounts.services_frontend_url import PortalUrlNotConfigured, frontend_url
    try:
        return frontend_url(f'/dashboard/reviews/{case.pk}')
    except PortalUrlNotConfigured:
        return ''


def _company_name() -> str:
    from apps.accounts.models import Company
    company = Company.objects.first()
    return company.company_name if company else ''


def _notify(user, title: str, message: str, kind: str, case) -> None:
    try:
        from apps.notifications.models import Notification
        from apps.notifications.signals import _push_live
        notification = Notification.objects.create(user=user, title=title, message=message, notification_type=kind,
                                                   module=NOTIFICATION_MODULE, reference_id=str(case.pk))
        _push_live(notification)
    except Exception:
        logger.exception('Review alert for user %s could not be created', getattr(user, 'pk', None))


def _email(user, template: str, context: dict) -> None:
    if not getattr(user, 'email', ''):
        return
    try:
        from apps.accounts.utils import send_template_email
        send_template_email(recipient_email=user.email, template_name=template,
                            context={**context, 'company_name': _company_name()}, module='performance')
    except Exception:
        logger.exception('Review email "%s" to user %s failed', template, getattr(user, 'pk', None))


def notify_requested(request) -> None:
    """Tell the person asked that their input is waiting, with the due date."""
    case = request.case
    is_self = request.person_id == case.employee_id
    about = 'your own work' if is_self else case.employee.full_name
    due = format_date_display(request.due_date, '%d %b %Y')
    _notify(request.person, 'Your input is requested', f'Please share your view on {about} by {due}.', TYPE_REQUEST, case)
    _email(request.person, 'review_input_requested', {
        'person_name': request.person.full_name, 'about': about, 'due_date': due, 'case_link': _case_link(case),
    })


def notify_submitted(request) -> None:
    """Tell the Admin who opened the case that an input arrived and the next step is theirs."""
    case = request.case
    if case.opened_by is not None and case.opened_by.is_active:
        admins = [case.opened_by]
    else:  # opened by an automation rule: every Admin hears about it
        from apps.performance.services_case_probation import review_admins
        admins = review_admins()
    for admin in admins:
        _notify(admin, 'Input received — your next step',
                f'{request.person.full_name} sent their input on {case.employee.full_name}\'s review ({case.number}).',
                TYPE_UPDATE, case)


def notify_probation_opened(case, admins: list) -> None:
    """Alert every Admin that a probation review is open (a week before the probation ends, or when Admin starts one)."""
    end = format_date_display(case.due_date, '%d %b %Y') if case.due_date else ''
    for admin in admins:
        _notify(admin, 'Probation ending — review open',
                f'{case.employee.full_name}\'s probation ends on {end}. Their review ({case.number}) is ready for you.',
                TYPE_UPDATE, case)
        _email(admin, 'review_probation_alert', {
            'admin_name': admin.full_name, 'employee_name': case.employee.full_name, 'probation_end': end,
            'case_number': case.number, 'case_link': _case_link(case),
        })
