"""Refuses every API call that belongs to a switched-off module with 403 and the standard envelope (the enforcement
design of services_module_enforcement: 403 tells the caller why, a 404 would look like a missing page)."""
from __future__ import annotations

from django.http import JsonResponse

from apps.platform_core.services_modules import MODULES, module_of_path, switched_off


class ModuleEnforcementMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        module = module_of_path(request.path)
        if module is not None and module in switched_off():
            message = f"{MODULES[module]['label']} is switched off for this company (Settings > Modules)."
            return JsonResponse({'success': False, 'message': message, 'data': None}, status=403)
        return self.get_response(request)
