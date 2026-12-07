"""Views for Indian state PT presets and effective-dated statutory rate history."""
import logging
from datetime import date

from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.payroll.models import StatutoryConfig
from apps.payroll.serializers import StatutoryConfigSerializer
from apps.payroll.services_statutory import list_statutory_revisions, record_statutory_revision
from apps.payroll.statutory_presets import PT_STATE_PRESETS
from core.permissions import has_perm as _has_perm
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


class StatutoryPresetsView(APIView):
    """GET /api/payroll/statutory/presets/ — built-in Indian state PT slab presets."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not _has_perm(request.user, 'payroll.view'):
            return error('You do not have permission to view statutory settings.', http_status=403)
        return success('State PT presets retrieved.', PT_STATE_PRESETS)


class StatutoryRevisionsView(APIView):
    """GET/POST /api/payroll/statutory/<pk>/revisions/ — effective-dated statutory rate history."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        if not _has_perm(request.user, 'payroll.view'):
            return error('You do not have permission to view statutory settings.', http_status=403)
        config = get_object_or_404(StatutoryConfig.objects.select_related('state'), pk=pk)
        return success('Statutory rate history retrieved.', list_statutory_revisions(config))

    def post(self, request, pk):
        if not _has_perm(request.user, 'payroll.edit'):
            return error('Only HR admin can record statutory revisions.', http_status=403)

        config = get_object_or_404(StatutoryConfig.objects.select_related('state'), pk=pk)
        raw_effective = request.data.get('effective_from')
        if not raw_effective:
            return error('effective_from date is required (YYYY-MM-DD).')
        try:
            effective_from = date.fromisoformat(str(raw_effective))
        except ValueError:
            return error('effective_from must be a valid YYYY-MM-DD date.')

        source_citation = str(request.data.get('source_citation', '') or '').strip()
        change_note = str(request.data.get('change_note', '') or '').strip()

        # Strip metadata keys before validating config fields through StatutoryConfigSerializer.
        config_payload = {
            k: v for k, v in request.data.items()
            if k not in ('effective_from', 'source_citation', 'change_note')
        }
        serializer = StatutoryConfigSerializer(config, data=config_payload, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))

        record_statutory_revision(
            config=config,
            validated_data=serializer.validated_data,
            effective_from=effective_from,
            source_citation=source_citation,
            change_note=change_note,
            user=request.user,
        )
        config.refresh_from_db()
        logger.info(
            'Statutory revision recorded for %s effective %s by %s',
            config.state.name, effective_from.isoformat(), request.user.email,
        )
        return success(
            'Statutory revision saved.',
            {
                'config': StatutoryConfigSerializer(config).data,
                'revisions': list_statutory_revisions(config),
                'applied_immediately': effective_from <= date.today(),
            },
            http_status=201,
        )
