from django.urls import path

from apps.payroll.views.settings import PayrollSettingsView
from apps.payroll.views.salary_preview import SalaryPreviewView
from apps.payroll.views.structures import (
    CompanyAllowanceListCreateView,
    CompanyAllowanceDetailView,
    SalaryStructureListView,
    SalaryStructureDetailView,
    SalaryComponentListView,
    SalaryComponentDetailView,
    SalaryComponentReorderView,
)
from apps.payroll.views.statutory import (
    StatutoryConfigListView,
    StatutoryConfigDetailView,
    StatutoryConfigByStateView,
)
from apps.payroll.views.statutory_revisions import (
    StatutoryPresetsView,
    StatutoryRevisionsView,
)
from apps.payroll.views.branch_config import (
    BranchPayrollConfigListView,
    BranchPayrollConfigDetailView,
    BranchPayrollConfigByBranchView,
)
from apps.payroll.views.salary_setup import SalarySetupListView, SalarySetupSummaryView
from apps.payroll.views.payroll_import import (
    SalaryImportTemplateView,
    SalaryBulkImportView,
    CyclePayslipImportTemplateView,
    CyclePayslipBulkImportView,
)
from apps.payroll.views.employee_salary import (
    EmployeeSalaryConfigListView,
    EmployeeSalaryConfigDetailView,
    EmployeeSalaryHistoryView,
)
from apps.payroll.views.cycle_list_detail import (
    PayrollCycleListView,
    PayrollCycleDetailView,
    BranchPayrollStatusView,
)
from apps.payroll.views.cycle_attendance_approval import (
    AttendanceApprovalView,
    ManagerAttendanceApprovalListView,
)
from apps.payroll.views.process_actions import (
    ProcessPayrollView,
    CycleEligibleEmployeesView,
    MarkCyclePaidView,
    CancelPayrollCycleView,
)
from apps.payroll.views.attendance_approval import (
    AttendancePendingCyclesView,
    CycleAttendanceSummaryView,
    CycleEmployeeDailyView,
)
from apps.payroll.views.tax_declarations import (
    MyTaxDeclarationView,
    TaxDeclarationSchemaView,
    SubmitTaxDeclarationView,
    TaxDeclarationListView,
    ApproveTaxDeclarationView,
)
from apps.payroll.views.tax_config import (
    TaxConfigListView,
    TaxConfigDetailView,
    TaxConfigCopyYearView,
    TaxConfigPreviewView,
    TaxSectionDetailView,
)
from apps.payroll.views.payslips import (
    CyclePayslipListView,
    EmployeePayslipHistoryView,
    PayslipDetailView,
    UpdatePayslipReimbBonusView,
    DispatchPayslipsView,
    MyPayslipsView,
    AcknowledgePayslipView,
    LogPayslipDownloadView,
    MyForm16PdfView,
    MyPayslipPdfView,
    PayslipQueryListView,
    PayslipQueryResolveView,
    ExpenseSummaryForCycleView,
    ReferralBonusSummaryForCycleView,
)
from apps.payroll.views.payslip_requests import (
    MyPayslipRequestFileView, MyPayslipRequestListView, PayslipRequestFileView, PayslipRequestIssueView, PayslipRequestListView,
    PayslipRequestPdfView, PayslipRequestRejectView, RequestMyPayslipView,
)
from apps.payroll.views.loan_requests import (
    CancelMyLoanRequestView, LoanRequestApproveView, LoanRequestListView, LoanRequestRejectView, MyLoanRequestsView,
)
from apps.payroll.views.performance_holds import PerformanceHoldListView, PerformanceHoldReleaseView
from apps.payroll.views.loans import (
    LoanDetailView, LoanEmiPostponeView, LoanForecloseView, LoanListCreateView, LoanTypeListView,
)
from apps.payroll.views.loan_actions import (
    CycleLoanRecoveriesView, LoanInstalmentAmountView, LoanInstalmentPreviewView, LoanPaymentCreateView, LoanPaymentPreviewView,
    LoanPaymentVoidView, LoanPayoffView,
)
from apps.payroll.views.loan_cycle_recovery import CycleFlexibleRecoveriesView
from apps.payroll.views.loan_documents import (
    LoanDocumentView, LoanExportView, LoanPaymentProofView, LoanTransactionsView, MyLoanStatementView,
)
from apps.payroll.views.loan_extras import (
    LoanAuditLogListView, LoanDetailLogsView, LoanSummaryView, LoanTypeDetailView, MyLoansView,
)
from apps.payroll.views.adjustments import (
    PayrollAdjustmentListCreateView,
    PayrollAdjustmentDeleteView,
    PayrollAdjustmentBulkImportView,
)
from apps.payroll.views.ecr import (
    CycleECRDownloadView,
    CycleECRPdfDownloadView,
    CycleECRTextDownloadView,
    CycleECRValidateView,
)
from apps.payroll.views.esic import CycleESICDownloadView, CycleESICPortalDownloadView
from apps.payroll.views.salary_statement import CycleSalaryStatementDownloadView
from apps.payroll.views.salary_transfer import (
    SalaryTransferStatusView,
    ConfirmSalaryTransferView,
    CancelSalaryTransferView,
    SalaryTransferFileDownloadView,
)

urlpatterns = [
    # ── Payroll global settings ──────────────────────────────────────────────
    path('settings/', PayrollSettingsView.as_view(), name='payroll-settings'),

    # ── Salary structures ────────────────────────────────────────────────────
    path('allowances/', CompanyAllowanceListCreateView.as_view(), name='payroll-allowance-list'),
    path('allowances/<uuid:pk>/', CompanyAllowanceDetailView.as_view(), name='payroll-allowance-detail'),
    path('structures/', SalaryStructureListView.as_view(), name='salary-structure-list'),
    path('structures/<uuid:pk>/', SalaryStructureDetailView.as_view(), name='salary-structure-detail'),
    path('structures/<uuid:structure_pk>/components/', SalaryComponentListView.as_view(), name='salary-component-list'),
    path('structures/<uuid:structure_pk>/components/reorder/', SalaryComponentReorderView.as_view(), name='salary-component-reorder'),
    path('structures/<uuid:structure_pk>/components/<uuid:pk>/', SalaryComponentDetailView.as_view(), name='salary-component-detail'),

    # ── Statutory configs (per state) ────────────────────────────────────────
    path('statutory/', StatutoryConfigListView.as_view(), name='statutory-list'),
    path('statutory/presets/', StatutoryPresetsView.as_view(), name='statutory-presets'),
    path('statutory/<uuid:pk>/', StatutoryConfigDetailView.as_view(), name='statutory-detail'),
    path('statutory/<uuid:pk>/revisions/', StatutoryRevisionsView.as_view(), name='statutory-revisions'),
    path('statutory/by-state/<uuid:state_pk>/', StatutoryConfigByStateView.as_view(), name='statutory-by-state'),

    # ── Branch payroll config ────────────────────────────────────────────────
    path('branch-config/', BranchPayrollConfigListView.as_view(), name='branch-config-list'),
    path('branch-config/<uuid:pk>/', BranchPayrollConfigDetailView.as_view(), name='branch-config-detail'),
    path('branch-config/by-branch/<uuid:branch_pk>/', BranchPayrollConfigByBranchView.as_view(), name='branch-config-by-branch'),

    # ── Employee salary config (CTC assignment) ──────────────────────────────
    path('salary-setup/', SalarySetupListView.as_view(), name='salary-setup-list'),
    path('salary-setup/summary/', SalarySetupSummaryView.as_view(), name='salary-setup-summary'),
    path('salary-setup/import-template/', SalaryImportTemplateView.as_view(), name='salary-setup-import-template'),
    path('salary-setup/bulk-import/', SalaryBulkImportView.as_view(), name='salary-setup-bulk-import'),
    path('employee-salary/', EmployeeSalaryConfigListView.as_view(), name='employee-salary-list'),
    path('employee-salary/<uuid:pk>/', EmployeeSalaryConfigDetailView.as_view(), name='employee-salary-detail'),
    path('employee-salary/history/<str:employee_pk>/', EmployeeSalaryHistoryView.as_view(), name='employee-salary-history'),

    # ── Salary preview (Hire wizard) ──────────────────────────────────────────
    path('salary-preview/', SalaryPreviewView.as_view(), name='salary-preview'),

    # ── Attendance approval (manager + HR) ──────────────────────────────────
    path('cycles/pending-approval/', AttendancePendingCyclesView.as_view(), name='payroll-pending-approval'),
    path('cycles/<uuid:pk>/attendance-summary/', CycleAttendanceSummaryView.as_view(), name='payroll-attendance-summary'),
    path('cycles/<uuid:pk>/attendance-daily/<str:employee_pk>/', CycleEmployeeDailyView.as_view(), name='payroll-employee-daily'),

    # ── Branch payroll status overview (admin) ───────────────────────────────
    path('branch-status/', BranchPayrollStatusView.as_view(), name='payroll-branch-status'),

    # ── Payroll cycles ───────────────────────────────────────────────────────
    path('cycles/', PayrollCycleListView.as_view(), name='payroll-cycle-list'),
    path('cycles/<uuid:pk>/', PayrollCycleDetailView.as_view(), name='payroll-cycle-detail'),
    path('cycles/<uuid:pk>/approve-attendance/', AttendanceApprovalView.as_view(), name='payroll-approve-attendance'),
    path('cycles/<uuid:pk>/manager-approvals/', ManagerAttendanceApprovalListView.as_view(), name='payroll-manager-approvals'),
    path('cycles/<uuid:pk>/process/', ProcessPayrollView.as_view(), name='payroll-process'),
    path('cycles/<uuid:pk>/eligible-employees/', CycleEligibleEmployeesView.as_view(), name='payroll-cycle-eligible-employees'),
    path('cycles/<uuid:pk>/mark-paid/', MarkCyclePaidView.as_view(), name='payroll-mark-paid'),
    path('cycles/<uuid:pk>/cancel/', CancelPayrollCycleView.as_view(), name='payroll-cancel-cycle'),
    path('cycles/<uuid:cycle_pk>/ecr/', CycleECRDownloadView.as_view(), name='payroll-cycle-ecr'),
    path('cycles/<uuid:cycle_pk>/ecr/pdf/', CycleECRPdfDownloadView.as_view(), name='payroll-cycle-ecr-pdf'),
    path('cycles/<uuid:cycle_pk>/ecr-text/', CycleECRTextDownloadView.as_view(), name='payroll-cycle-ecr-text'),
    path('cycles/<uuid:cycle_pk>/ecr/validate/', CycleECRValidateView.as_view(), name='payroll-cycle-ecr-validate'),
    path('cycles/<uuid:cycle_pk>/esic/', CycleESICDownloadView.as_view(), name='payroll-cycle-esic'),
    path('cycles/<uuid:cycle_pk>/esic/portal/', CycleESICPortalDownloadView.as_view(), name='payroll-cycle-esic-portal'),
    path('cycles/<uuid:cycle_pk>/salary-statement/', CycleSalaryStatementDownloadView.as_view(), name='payroll-cycle-salary-statement'),
    path('cycles/<uuid:cycle_pk>/import-template/', CyclePayslipImportTemplateView.as_view(), name='payroll-cycle-import-template'),
    path('cycles/<uuid:cycle_pk>/import-payslips/', CyclePayslipBulkImportView.as_view(), name='payroll-cycle-import-payslips'),

    # ── Salary transfer (dual confirmation) ──────────────────────────────────
    path('cycles/<uuid:cycle_pk>/salary-transfer/status/', SalaryTransferStatusView.as_view(), name='salary-transfer-status'),
    path('cycles/<uuid:cycle_pk>/salary-transfer/confirm/', ConfirmSalaryTransferView.as_view(), name='salary-transfer-confirm'),
    path('cycles/<uuid:cycle_pk>/salary-transfer/cancel/', CancelSalaryTransferView.as_view(), name='salary-transfer-cancel'),
    path('cycles/<uuid:cycle_pk>/salary-transfer/download/', SalaryTransferFileDownloadView.as_view(), name='salary-transfer-download'),

    # ── Payslips (HR) ────────────────────────────────────────────────────────
    path('cycles/<uuid:cycle_pk>/payslips/', CyclePayslipListView.as_view(), name='cycle-payslip-list'),
    path('cycles/<uuid:cycle_pk>/payslips/dispatch/', DispatchPayslipsView.as_view(), name='payslip-dispatch'),
    path('cycles/<uuid:cycle_pk>/expense-summary/', ExpenseSummaryForCycleView.as_view(), name='cycle-expense-summary'),
    path('cycles/<uuid:cycle_pk>/referral-bonus-summary/', ReferralBonusSummaryForCycleView.as_view(), name='cycle-referral-bonus-summary'),
    path('payslips/<uuid:pk>/', PayslipDetailView.as_view(), name='payslip-detail'),
    path('payslips/<uuid:pk>/reimb-bonus/', UpdatePayslipReimbBonusView.as_view(), name='payslip-reimb-bonus'),
    path('employees/<str:employee_pk>/payslips/', EmployeePayslipHistoryView.as_view(), name='employee-payslip-history'),

    # ── Employee self-service ────────────────────────────────────────────────
    path('my-payslips/', MyPayslipsView.as_view(), name='my-payslips'),
    path('my-payslips/<uuid:pk>/acknowledge/', AcknowledgePayslipView.as_view(), name='payslip-acknowledge'),
    path('my-payslips/<uuid:pk>/log-download/', LogPayslipDownloadView.as_view(), name='payslip-log-download'),
    path('my-payslips/<uuid:pk>/pdf/', MyPayslipPdfView.as_view(), name='payslip-pdf'),
    path('my-payslips/<uuid:pk>/request/', RequestMyPayslipView.as_view(), name='payslip-request-create'),
    path('my-payslip-requests/', MyPayslipRequestListView.as_view(), name='my-payslip-requests'),
    path('my-payslip-requests/<uuid:pk>/file/', MyPayslipRequestFileView.as_view(), name='my-payslip-request-file'),
    path('payslip-requests/', PayslipRequestListView.as_view(), name='payslip-requests'),
    path('payslip-requests/<uuid:pk>/payslip-pdf/', PayslipRequestPdfView.as_view(), name='payslip-request-pdf'),
    path('payslip-requests/<uuid:pk>/file/', PayslipRequestFileView.as_view(), name='payslip-request-file'),
    path('payslip-requests/<uuid:pk>/issue/', PayslipRequestIssueView.as_view(), name='payslip-request-issue'),
    path('payslip-requests/<uuid:pk>/reject/', PayslipRequestRejectView.as_view(), name='payslip-request-reject'),
    path('my-payslips/form16/<int:fy_start_year>/pdf/', MyForm16PdfView.as_view(), name='form16-pdf'),

    # ── Payslip queries ──────────────────────────────────────────────────────
    path('queries/', PayslipQueryListView.as_view(), name='payslip-query-list'),
    path('queries/<uuid:pk>/resolve/', PayslipQueryResolveView.as_view(), name='payslip-query-resolve'),

    # ── Loans and salary advances (recovered through payroll) ────────────────
    path('loans/', LoanListCreateView.as_view(), name='payroll-loan-list'),
    path('loans/summary/', LoanSummaryView.as_view(), name='payroll-loan-summary'),
    path('loans/logs/', LoanAuditLogListView.as_view(), name='payroll-loan-logs'),
    path('loans/<uuid:pk>/', LoanDetailView.as_view(), name='payroll-loan-detail'),
    path('loans/<uuid:pk>/logs/', LoanDetailLogsView.as_view(), name='payroll-loan-detail-logs'),
    path('loans/<uuid:pk>/foreclose/', LoanForecloseView.as_view(), name='payroll-loan-foreclose'),
    path('loans/export/', LoanExportView.as_view(), name='payroll-loan-export'),
    path('loans/<uuid:pk>/payoff/', LoanPayoffView.as_view(), name='payroll-loan-payoff'),
    path('loans/<uuid:pk>/payments/', LoanPaymentCreateView.as_view(), name='payroll-loan-payments'),
    path('loans/<uuid:pk>/transactions/', LoanTransactionsView.as_view(), name='payroll-loan-transactions'),
    path('loans/<uuid:pk>/documents/<str:kind>/', LoanDocumentView.as_view(), name='payroll-loan-document'),
    path('loans/payments/<uuid:pk>/void/', LoanPaymentVoidView.as_view(), name='payroll-loan-payment-void'),
    path('loans/payments/<uuid:pk>/proof/', LoanPaymentProofView.as_view(), name='payroll-loan-payment-proof'),
    path('loans/emis/<uuid:pk>/amount/', LoanInstalmentAmountView.as_view(), name='payroll-loan-emi-amount'),
    path('loans/emis/<uuid:pk>/amount/preview/', LoanInstalmentPreviewView.as_view(), name='payroll-loan-emi-amount-preview'),
    path('loans/<uuid:pk>/payments/preview/', LoanPaymentPreviewView.as_view(), name='payroll-loan-payment-preview'),
    path('cycles/<uuid:pk>/loan-recoveries/', CycleLoanRecoveriesView.as_view(), name='payroll-cycle-loan-recoveries'),
    path('cycles/<uuid:pk>/flexible-loan-recoveries/', CycleFlexibleRecoveriesView.as_view(), name='payroll-cycle-flexible-loan-recoveries'),
    path('loans/emis/<uuid:pk>/postpone/', LoanEmiPostponeView.as_view(), name='payroll-loan-emi-postpone'),
    path('loan-types/', LoanTypeListView.as_view(), name='payroll-loan-types'),
    path('loan-types/<uuid:pk>/', LoanTypeDetailView.as_view(), name='payroll-loan-type-detail'),
    path('my-loans/', MyLoansView.as_view(), name='my-loans'),
    path('my-loans/<uuid:pk>/statement/', MyLoanStatementView.as_view(), name='my-loan-statement'),
    path('my-loan-requests/', MyLoanRequestsView.as_view(), name='my-loan-requests'),
    path('my-loan-requests/<uuid:pk>/cancel/', CancelMyLoanRequestView.as_view(), name='my-loan-request-cancel'),
    path('loan-requests/', LoanRequestListView.as_view(), name='loan-requests'),
    path('loan-requests/<uuid:pk>/approve/', LoanRequestApproveView.as_view(), name='loan-request-approve'),
    path('loan-requests/<uuid:pk>/reject/', LoanRequestRejectView.as_view(), name='loan-request-reject'),
    path('performance-holds/', PerformanceHoldListView.as_view(), name='payroll-performance-holds'),
    path('performance-holds/release/', PerformanceHoldReleaseView.as_view(), name='payroll-performance-hold-release'),
    # ── Payroll adjustments ──────────────────────────────────────────────────
    path('adjustments/', PayrollAdjustmentListCreateView.as_view(), name='payroll-adjustment-list'),
    path('adjustments/bulk-import/', PayrollAdjustmentBulkImportView.as_view(), name='payroll-adjustment-bulk-import'),
    path('adjustments/<uuid:pk>/', PayrollAdjustmentDeleteView.as_view(), name='payroll-adjustment-delete'),

    # ── Editable Income Tax (TDS) configuration ──────────────────────────────
    path('tax-config/', TaxConfigListView.as_view(), name='tax-config-list'),
    path('tax-config/copy-year/', TaxConfigCopyYearView.as_view(), name='tax-config-copy-year'),
    path('tax-config/preview/', TaxConfigPreviewView.as_view(), name='tax-config-preview'),
    path('tax-config/<uuid:pk>/', TaxConfigDetailView.as_view(), name='tax-config-detail'),
    path('tax-sections/<uuid:pk>/', TaxSectionDetailView.as_view(), name='tax-section-detail'),

    # ── Tax declarations ─────────────────────────────────────────────────────
    path('tax-declarations/', TaxDeclarationListView.as_view(), name='tax-declaration-list'),
    path('tax-declarations/schema/', TaxDeclarationSchemaView.as_view(), name='tax-declaration-schema'),
    path('tax-declarations/me/', MyTaxDeclarationView.as_view(), name='my-tax-declaration'),
    path('tax-declarations/me/submit/', SubmitTaxDeclarationView.as_view(), name='submit-tax-declaration'),
    path('tax-declarations/<uuid:pk>/approve/', ApproveTaxDeclarationView.as_view(), name='approve-tax-declaration'),
]
