"""The Education & Experience and CTC rules for the Hire wizard's final check, read from Settings → Onboarding fields
instead of hard-coded (QA: "no mandatory fields, still asks to fill"; CTC required-ness had no setting at all).

A row HR never typed into (the wizard always starts with one blank education and one blank experience row) is not an
entry and is ignored. A row that was started must name what it is (Level + Institution, or Employer), because a row
without those is silently dropped when the employee is created, and must fill the fields Settings marks required."""
from __future__ import annotations

from apps.accounts.models import EducationExperienceFieldConfig, OnboardingRequirementSettings

# Fields whose value shows HR actually started a row. Defaults the blank row already carries (experience
# employment_type "full_time", is_current False) deliberately don't count.
_EDUCATION_CONTENT_KEYS = ('level', 'custom_level_label', 'institution', 'specialization', 'percentage', 'start_date', 'end_date')
_EXPERIENCE_CONTENT_KEYS = ('employer_name', 'previous_employer', 'designation', 'previous_designation', 'start_date',
                            'end_date', 'responsibilities', 'reason_for_leaving', 'leaving_reason')
# The hire draft has carried older key names for some experience fields; a configured field_key reads either.
_EXPERIENCE_ALIASES = {'reason_for_leaving': ('reason_for_leaving', 'leaving_reason')}


def _text(entry: dict, *keys: str) -> str:
    for key in keys:
        value = entry.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ''


def _is_started(entry: dict, content_keys: tuple) -> bool:
    return any(_text(entry, key) for key in content_keys)


def started_education_entries(entries) -> list:
    return [entry for entry in entries or [] if isinstance(entry, dict) and _is_started(entry, _EDUCATION_CONTENT_KEYS)]


def started_experience_entries(entries) -> list:
    return [entry for entry in entries or [] if isinstance(entry, dict) and _is_started(entry, _EXPERIENCE_CONTENT_KEYS)]


def _required_labels(list_type: str) -> list[tuple[str, str]]:
    return list(EducationExperienceFieldConfig.objects.filter(
        list_type=list_type, visible=True, required=True,
    ).order_by('order').values_list('field_key', 'label'))


def _education_issues(entries: list, required: list[tuple[str, str]]) -> list[str]:
    issues = []
    for number, entry in enumerate(entries, start=1):
        if not _text(entry, 'level'):
            issues.append(f'Level for qualification {number}')
        if not _text(entry, 'institution'):
            issues.append(f'Institution for qualification {number}')
        issues += [f'{label} for qualification {number}' for key, label in required if not _text(entry, key)]
    return issues


def _experience_issues(entries: list, required: list[tuple[str, str]]) -> list[str]:
    issues = []
    for number, entry in enumerate(entries, start=1):
        if not _text(entry, 'employer_name', 'previous_employer'):
            issues.append(f'Employer for experience {number}')
        for key, label in required:
            if key == 'end_date' and entry.get('is_current'):
                continue   # a current job has no end date yet
            if not _text(entry, *_EXPERIENCE_ALIASES.get(key, (key,))):
                issues.append(f'{label} for experience {number}')
    return issues


def missing_hire_education_experience(draft: dict) -> list[str]:
    """Human-readable missing items for the Hire wizard's Education & Experience step."""
    education = started_education_entries(draft.get('education_entries'))
    experience = started_experience_entries(draft.get('experience_entries'))
    missing = []
    if not education and OnboardingRequirementSettings.get().education_entry_required:
        missing.append('At least one qualification')
    missing += _education_issues(education, _required_labels(EducationExperienceFieldConfig.LIST_EDUCATION))
    missing += _experience_issues(experience, _required_labels(EducationExperienceFieldConfig.LIST_EXPERIENCE))
    return missing


def missing_hire_ctc(draft: dict, employment_type: str = '') -> list[str]:
    """'Annual fixed CTC' when Settings requires it at hire and the draft has none; a value that was entered is checked
    separately (it must be a positive amount either way). Never required for a temporary worker, who may be outside payroll."""
    from apps.accounts.models_employee_id import CATEGORY_TEMPORARY
    from apps.accounts.services_employee_id import category_for

    if category_for(employment_type) == CATEGORY_TEMPORARY:
        return []
    has_ctc = draft.get('monthly_ctc') not in (None, '') or draft.get('annual_ctc') not in (None, '')
    if not has_ctc and OnboardingRequirementSettings.get().annual_ctc_required:
        return ['Monthly CTC']
    return []
