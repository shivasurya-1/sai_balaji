"""
The optional salary change that comes with a Branch transfer: a new dated salary through payroll's designated
create_compensation() (it writes the EmployeeSalaryConfig payroll reads), keeping the employee's PF / ESI / hold choices,
exactly as saving a new salary on the Basic pay screen does. Undone by switching the new record off and the old one back on:
nothing is deleted.
"""
from __future__ import annotations

from decimal import Decimal


def record_transfer_salary(action, branch) -> dict:
    from apps.payroll.models import EmployeeSalaryConfig
    from apps.payroll.services_compensation import create_compensation

    employee = action.employee
    previous = (EmployeeSalaryConfig.objects.filter(employee=employee, is_active=True)
                .order_by('-effective_from', '-created_at').first())
    _, config = create_compensation(
        employee, Decimal(action.payload['annual_ctc']), action.effective_date,
        legacy_salary_structure=previous.salary_structure if previous else None,
        reason=EmployeeSalaryConfig.REASON_OTHER, reason_note=f'Branch transfer to {branch.branch_name}'[:255],
    )
    if previous is not None:
        config.pf_mode, config.esi_mode, config.performance_hold = previous.pf_mode, previous.esi_mode, previous.performance_hold
        config.save(update_fields=['pf_mode', 'esi_mode', 'performance_hold'])
        EmployeeSalaryConfig.objects.filter(pk=previous.pk).update(is_active=False)
    return {'new_config_id': str(config.pk), 'previous_config_id': str(previous.pk) if previous else None}


def undo_transfer_salary(saved: dict) -> None:
    from apps.payroll.models import EmployeeSalaryConfig

    EmployeeSalaryConfig.objects.filter(pk=saved.get('new_config_id')).update(is_active=False)
    if saved.get('previous_config_id'):
        EmployeeSalaryConfig.objects.filter(pk=saved['previous_config_id']).update(is_active=True)
