"""Pay outcomes of a review (Admin only): the choices for the decision form, and the arrears preview before deciding."""
import logging
from datetime import date

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.responses import error, success

from ..services_case_pay import clean_ctc, current_ctc, pay_reasons, promotion_reasons
from ..services_cases import CaseError, is_review_admin
from .cases import DENIED, _admin_case

logger = logging.getLogger(__name__)


def _positions() -> list[dict]:
    from apps.accounts.models import Position
    rows = Position.objects.filter(is_active=True).select_related('org_unit').order_by('org_unit__name', 'title')[:500]
    return [{'id': str(row.pk), 'title': row.title, 'unit': row.org_unit.name if row.org_unit_id else ''} for row in rows]


class ReviewCasePayOptionsView(APIView):
    """GET — current CTC, the reasons a pay change or promotion may have, and the active positions."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        ctc = current_ctc(case.employee)
        return success('Pay options retrieved.', {
            'current_ctc': str(ctc) if ctc is not None else None,
            'current_designation': case.employee.designation or '',
            'pay_reasons': [{'value': key, 'label': label} for key, label in pay_reasons().items()],
            'promotion_reasons': [{'value': key, 'label': label} for key, label in promotion_reasons().items()],
            'positions': _positions(),
        })


class ReviewCaseArrearsPreviewView(APIView):
    """GET ?annual_ctc=&effective_from= — month by month, what a back-dated CTC would add (or recover) for months already
    paid, and the payroll month it would be paid in. Nothing is saved."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        from apps.payroll.services_revision_arrears import revision_arrears
        if not is_review_admin(request.user):
            return error(DENIED, http_status=403)
        case = _admin_case(pk, request.user)
        if case is None:
            return error('Review not found.', http_status=404)
        try:
            new_ctc = clean_ctc(request.query_params.get('annual_ctc'), required=True)
            effective = date.fromisoformat(str(request.query_params.get('effective_from') or ''))
        except CaseError as exc:
            return error(exc.message)
        except ValueError:
            return error('Choose the date the new pay starts.')
        return success('Arrears preview.', revision_arrears(case.employee, new_ctc, effective))
