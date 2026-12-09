"""Settings → Onboarding fields: the onboarding rules that are switches rather than per-field toggles
(Annual CTC required at hire, at least one qualification required). See OnboardingRequirementSettings."""
import logging

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.accounts.models import OnboardingRequirementSettings
from apps.accounts.serializers import OnboardingRequirementSettingsSerializer
from core.permissions import HasSettingsPermission
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


class OnboardingRequirementSettingsView(APIView):
    """GET is open to any signed-in user (the hire wizard and both onboarding forms need it to know what to demand,
    same as EducationExperienceFieldConfigView); PATCH is for whoever may edit settings."""

    def get_permissions(self):
        if self.request.method == 'PATCH':
            return [HasSettingsPermission()]
        return [IsAuthenticated()]

    def get(self, request):
        settings_obj = OnboardingRequirementSettings.get()
        return success('Onboarding requirements retrieved.', OnboardingRequirementSettingsSerializer(settings_obj).data)

    def patch(self, request):
        settings_obj = OnboardingRequirementSettings.get()
        serializer = OnboardingRequirementSettingsSerializer(settings_obj, data=request.data, partial=True)
        if not serializer.is_valid():
            return error(first_error(serializer.errors), data=serializer.errors)
        serializer.save(updated_by=request.user)
        logger.info(
            'Onboarding requirements updated (annual_ctc_required=%s, education_entry_required=%s) by user %s',
            settings_obj.annual_ctc_required, settings_obj.education_entry_required, request.user.pk,
        )
        return success('Onboarding requirements updated.', OnboardingRequirementSettingsSerializer(settings_obj).data)
