"""My tasks (what is waiting for me on Review Cases) and the questionnaires Admin can attach to a step."""
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from core.pagination import paginate, paginated_data
from core.responses import error, success

from ..models_cases import CASE_OPEN, REQ_WAITING, InputRequest, Questionnaire, ReviewCase
from ..services_cases import is_review_admin, scope_cases


def _days_left(due) -> int | None:
    return (due - timezone.localdate()).days if due else None


def _input_task(step) -> dict:
    case = step.case
    is_self = step.person_id == case.employee_id
    return {
        'kind': 'input', 'id': str(step.pk), 'case_id': str(case.pk), 'number': case.number,
        'title': 'Share your view of your own work' if is_self else f'Share your view on {case.employee.full_name}',
        'due_date': step.due_date.isoformat(), 'days_left': _days_left(step.due_date),
    }


def _admin_tasks(user) -> list[dict]:
    """Open cases whose next step is Admin's (nothing waiting on anyone), and requests that are overdue."""
    tasks = []
    open_cases = scope_cases(user, ReviewCase.objects.filter(status=CASE_OPEN)).select_related('employee').prefetch_related('requests')
    for case in open_cases:
        waiting = [step for step in case.requests.all() if step.status == REQ_WAITING]
        if not waiting:
            received = sum(1 for step in case.requests.all() if step.status == 'submitted')
            tasks.append({'kind': 'next_step', 'id': str(case.pk), 'case_id': str(case.pk), 'number': case.number,
                          'title': f'Decide or ask next: {case.employee.full_name}',
                          'detail': f'{received} input(s) received' if received else 'No one asked yet',
                          'due_date': case.due_date.isoformat() if case.due_date else None, 'days_left': _days_left(case.due_date)})
        overdue = [step for step in waiting if step.due_date < timezone.localdate()]
        if overdue:
            tasks.append({'kind': 'overdue', 'id': f'{case.pk}-overdue', 'case_id': str(case.pk), 'number': case.number,
                          'title': f'Overdue input on {case.employee.full_name}',
                          'detail': f'{len(overdue)} request(s) past their due date', 'due_date': None, 'days_left': None})
    return tasks


class MyReviewTasksView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        steps = (InputRequest.objects.filter(person=request.user, status=REQ_WAITING, case__status=CASE_OPEN)
                 .select_related('case__employee').order_by('due_date'))
        tasks = [_input_task(step) for step in steps]
        is_admin = is_review_admin(request.user)
        if is_admin:
            tasks += _admin_tasks(request.user)
        page, paginator = paginate(tasks, request, default_page_size=20)
        data = paginated_data(paginator, page, list(page))
        data['is_review_admin'] = is_admin
        return success('Tasks retrieved.', data)


class QuestionnaireListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        if not is_review_admin(request.user):
            return error('Only Admin can do this.', http_status=403)
        questionnaires = Questionnaire.objects.filter(is_active=True)
        page, paginator = paginate(questionnaires, request, default_page_size=50)
        results = [{'id': str(item.pk), 'name': item.name, 'description': item.description,
                    'question_count': len(item.questions), 'questions': item.questions} for item in page]
        return success('Questionnaires retrieved.', paginated_data(paginator, page, results))
