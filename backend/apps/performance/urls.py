from django.urls import path

from .views import (
    AcknowledgeReviewView,
    AppraisalBannerSummaryView,
    CalibrateReviewView,
    FeedbackColleaguesView,
    FeedbackRequestListCreateView,
    FeedbackRequestRespondView,
    HRReviewQueueView,
    ManagerReviewDetailView,
    MyGoalDetailView,
    MyGoalsView,
    MyReviewView,
    PublishReviewView,
    ReturnReviewView,
    ReviewGoalsView,
    ReviewCycleDetailView,
    ReviewCycleListCreateView,
    SubmitManagerReviewView,
    SubmitMyReviewView,
    TeamReviewListView,
)

urlpatterns = [
    path('cycles/',                ReviewCycleListCreateView.as_view(), name='review-cycle-list'),
    path('cycles/<uuid:pk>/',      ReviewCycleDetailView.as_view(),     name='review-cycle-detail'),

    path('goals/me/',              MyGoalsView.as_view(),               name='my-goals'),
    path('goals/me/<uuid:pk>/',    MyGoalDetailView.as_view(),          name='my-goal-detail'),

    path('reviews/me/',            MyReviewView.as_view(),              name='my-review'),
    path('reviews/me/submit/',     SubmitMyReviewView.as_view(),        name='submit-my-review'),

    path('reviews/team/',                  TeamReviewListView.as_view(),        name='team-review-list'),
    path('reviews/<uuid:pk>/',              ManagerReviewDetailView.as_view(),   name='manager-review-detail'),
    path('reviews/<uuid:pk>/submit/',       SubmitManagerReviewView.as_view(),   name='submit-manager-review'),
    path('reviews/<uuid:pk>/goals/',         ReviewGoalsView.as_view(),           name='review-goals'),
    path('reviews/<uuid:pk>/return/',        ReturnReviewView.as_view(),          name='return-review'),
    path('reviews/<uuid:pk>/calibrate/',    CalibrateReviewView.as_view(),       name='calibrate-review'),
    path('reviews/<uuid:pk>/publish/',      PublishReviewView.as_view(),         name='publish-review'),
    path('reviews/<uuid:pk>/acknowledge/',  AcknowledgeReviewView.as_view(),     name='acknowledge-review'),

    path('reviews/hr-queue/',      HRReviewQueueView.as_view(),         name='hr-review-queue'),
    path('feedback-requests/',                 FeedbackRequestListCreateView.as_view(), name='feedback-request-list'),
    path('feedback-requests/colleagues/',      FeedbackColleaguesView.as_view(),        name='feedback-colleagues'),
    path('feedback-requests/<uuid:pk>/respond/', FeedbackRequestRespondView.as_view(),  name='feedback-request-respond'),
    path('banner-summary/',        AppraisalBannerSummaryView.as_view(), name='appraisal-banner-summary'),
]

# ── Review Cases (docs/PERFORMANCE_REVIEW_PLAN.md): one review per person, directed by Admin. Additive: no route above changes.
from .views.case_inputs import InputRequestView, InputSubmitView, ReviewCaseStepsView  # noqa: E402
from .views.case_tasks import MyReviewTasksView, QuestionnaireListView  # noqa: E402
from .views.cases import (  # noqa: E402
    ReviewCaseCloseView, ReviewCaseDecideView, ReviewCaseDetailView, ReviewCaseEvidenceView, ReviewCaseListCreateView,
    ReviewCasePeopleView,
)

urlpatterns += [
    path('cases/',                            ReviewCaseListCreateView.as_view(), name='review-case-list'),
    path('cases/tasks/',                      MyReviewTasksView.as_view(),        name='review-case-tasks'),
    path('cases/questionnaires/',             QuestionnaireListView.as_view(),    name='review-case-questionnaires'),
    path('cases/<uuid:pk>/',                  ReviewCaseDetailView.as_view(),     name='review-case-detail'),
    path('cases/<uuid:pk>/steps/',            ReviewCaseStepsView.as_view(),      name='review-case-steps'),
    path('cases/<uuid:pk>/decide/',           ReviewCaseDecideView.as_view(),     name='review-case-decide'),
    path('cases/<uuid:pk>/close/',            ReviewCaseCloseView.as_view(),      name='review-case-close'),
    path('cases/<uuid:pk>/people/',           ReviewCasePeopleView.as_view(),     name='review-case-people'),
    path('cases/<uuid:pk>/evidence/',         ReviewCaseEvidenceView.as_view(),   name='review-case-evidence'),
    path('cases/requests/<uuid:pk>/',         InputRequestView.as_view(),         name='review-case-request'),
    path('cases/requests/<uuid:pk>/submit/',  InputSubmitView.as_view(),          name='review-case-request-submit'),
]

# ── Probation reviews (Admin only) ──
from .views.case_probation import ProbationPipelineView, ProbationStartView, ReviewAutomationRunView  # noqa: E402

urlpatterns += [
    path('cases/probation/',          ProbationPipelineView.as_view(),   name='review-probation-pipeline'),
    path('cases/probation/start/',    ProbationStartView.as_view(),      name='review-probation-start'),
    path('cases/automation/run/',     ReviewAutomationRunView.as_view(), name='review-automation-run'),
]

# ── Pay outcomes of a review (Admin only) ──
from .views.case_pay import ReviewCaseArrearsPreviewView, ReviewCasePayOptionsView  # noqa: E402

urlpatterns += [
    path('cases/<uuid:pk>/pay-options/',      ReviewCasePayOptionsView.as_view(),     name='review-case-pay-options'),
    path('cases/<uuid:pk>/arrears-preview/',  ReviewCaseArrearsPreviewView.as_view(), name='review-case-arrears-preview'),
]

# ── Settings, cycles, results and PDFs (Phases 5-10) ──
from .views.case_cycles import (  # noqa: E402
    CycleActionView, CycleBoardView, CycleDetailView, CycleListCreateView, CycleRulesView,
)
from .views.case_results import MyReviewResultsView, ReviewAcknowledgeView, ReviewPdfView, ReviewShareView  # noqa: E402
from .views.case_settings import QuestionnaireCreateView, QuestionnaireDetailView, ReviewSettingsView  # noqa: E402

urlpatterns += [
    path('cases/settings/',                         ReviewSettingsView.as_view(),       name='review-settings'),
    path('cases/questionnaires/new/',               QuestionnaireCreateView.as_view(),  name='review-questionnaire-create'),
    path('cases/questionnaires/<uuid:pk>/',         QuestionnaireDetailView.as_view(),  name='review-questionnaire-detail'),
    path('cases/cycles/',                           CycleListCreateView.as_view(),      name='review-cycles'),
    path('cases/cycles/<uuid:pk>/',                 CycleDetailView.as_view(),          name='review-case-cycle-detail'),
    path('cases/cycles/<uuid:pk>/rules/',           CycleRulesView.as_view(),           name='review-cycle-rules'),
    path('cases/cycles/<uuid:pk>/action/',          CycleActionView.as_view(),          name='review-cycle-action'),
    path('cases/cycles/<uuid:pk>/board/',           CycleBoardView.as_view(),           name='review-cycle-board'),
    path('cases/my-results/',                       MyReviewResultsView.as_view(),      name='review-my-results'),
    path('cases/<uuid:pk>/share/',                  ReviewShareView.as_view(),          name='review-case-share'),
    path('cases/<uuid:pk>/acknowledge/',            ReviewAcknowledgeView.as_view(),    name='review-case-acknowledge'),
    path('cases/<uuid:pk>/pdf/',                    ReviewPdfView.as_view(),            name='review-case-pdf'),
]
