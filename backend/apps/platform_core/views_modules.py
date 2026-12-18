"""
Settings > Modules: which optional modules this company uses.

GET   /api/v1/platform/modules/          every switchable module and whether it is on (any signed-in user: menus use it)
PATCH /api/v1/platform/modules/<code>/   {"enabled": true|false} (settings.edit)
"""
import logging

from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.platform_core.services_modules import UnknownModuleError, module_states, set_module
from core.permissions import has_perm
from core.responses import error, first_error, success

logger = logging.getLogger(__name__)


class ModuleSwitchSerializer(serializers.Serializer):
    enabled = serializers.BooleanField()


class ModuleListView(APIView):
    """A fixed catalogue of three modules, not a growing list, so it is returned whole (no pagination)."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return success('Modules.', {'modules': module_states(), 'can_edit': has_perm(request.user, 'settings.edit')})


class ModuleSwitchView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, code: str):
        if not has_perm(request.user, 'settings.edit'):
            return error('Only Admin can switch modules on or off.', http_status=status.HTTP_403_FORBIDDEN)
        serializer = ModuleSwitchSerializer(data=request.data)
        if not serializer.is_valid():
            return error(first_error(serializer.errors))
        try:
            row = set_module(code, serializer.validated_data['enabled'], request.user)
        except UnknownModuleError:
            return error('Unknown module.', http_status=status.HTTP_404_NOT_FOUND)
        return success(f"{row['label']} switched {'on' if row['enabled'] else 'off'}.", row)
