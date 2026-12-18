"""Test runner: tests start with every optional module switched on.

An installation's module switches are data (platform_core migration 0025 switches off what Sai Balaji does not use), and
the test database is built by the same migrations. Tests exercise the code, so the runner switches the modules back on
once the test database is ready; a test that needs a module off switches it off itself (services_modules.set_module)."""
from django.test.runner import DiscoverRunner


class ModulesOnTestRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        old_config = super().setup_databases(**kwargs)
        from apps.platform_core.models import ModuleToggle
        ModuleToggle.objects.filter(enabled=False).update(enabled=True)
        return old_config
