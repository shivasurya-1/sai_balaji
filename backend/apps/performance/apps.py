from django.apps import AppConfig


class PerformanceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.performance'

    def ready(self):
        # A pay change or promotion decided in a review is applied through a Personnel Action; follow it to the review.
        from apps.performance.services_case_pay import connect_signals
        connect_signals()
