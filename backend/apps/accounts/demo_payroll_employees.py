"""Made-up employees for the Sai Balaji payroll demo (seed_payroll_demo). Synthetic people only: invented names,
@example.com addresses, round salaries chosen to show each rule of the client's salary sheet.

Each row: (first name, last name, designation, monthly CTC, category, absent days, half days, manual TDS, VPF opt-in).
Category 'ho'   = Head Office: Basic 60 / HRA 20 / Allowances 10 / Other 10; employer PF + ESI come out of the CTC.
Category 'nt'   = Non-Technical: Basic 85 / HRA 5 / Allowances 5 / Other 5; same PF + ESI rules.
Category 'none' = no PF, no ESI: Gross = CTC (60/20/10/10), PT only.
VPF opt-in: employee PF on the full earned Basic instead of capping at 12% of 25,000.
"""
BRANCH_CODE = 'SB-PAYDEMO'
BRANCH_NAME = 'Payroll Demo - Employees'
EMAIL_SUFFIX = '.paydemo@example.com'
CYCLE_TAG = 'SAIBALAJI-PAYROLL-DEMO'

# category -> (structure name, older name to rename from, components, employer ESI taken out of the CTC)
STRUCTURES = {
    'ho': ('Head Office - Monthly CTC (PF & ESI)', 'Employees - Monthly CTC (PF & ESI)',
           [('Basic', 'earning', 60), ('HRA', 'allowance', 20), ('Allowances', 'allowance', 10), ('Other Allowances', 'allowance', 10)], True),
    'nt': ('Non-Technical - Monthly CTC (PF & ESI)', None,
           [('Basic', 'earning', 85), ('HRA', 'allowance', 5), ('Allowances', 'allowance', 5), ('Other Allowances', 'allowance', 5)], True),
    'none': ('Employees - Monthly CTC (no PF / ESI)', None,
             [('Basic', 'earning', 60), ('HRA', 'allowance', 20), ('Allowances', 'allowance', 10), ('Other Allowances', 'allowance', 10)], False),
}
BASIC_SHARE = {'ho': 60, 'nt': 85, 'none': 60}

EMPLOYEES = [
    # Head Office, ESI-covered (Gross <= 21,000): Gross = CTC / 1.1045.
    ('Arjun', 'Rao', 'Site Engineer', 12000, 'ho', 0, 0, 0, False),
    ('Kavya', 'Reddy', 'Office Assistant', 15000, 'ho', 2, 0, 0, False),           # owner's sample row 1 (with 2 LOP days)
    ('Ravi', 'Kumar', 'Site Supervisor', 18000, 'ho', 0, 1, 0, False),             # one half day = 0.5 LOP
    ('Swathi', 'Rani', 'Receptionist', 16000, 'ho', 10, 0, 0, False),             # long absence: PT nil
    ('Sneha', 'Varma', 'Accountant', 21000, 'ho', 3, 0, 0, False),
    ('Imran', 'Shaik', 'Site Engineer', 23000, 'ho', 0, 0, 0, False),             # owner's sample row 2
    # Head Office, no ESI: Gross = CTC / 1.072, then CTC - 3,000 once Basic passes 25,000.
    ('Divya', 'Nair', 'HR Executive', 25000, 'ho', 1, 0, 0, False),
    ('Kiran', 'Goud', 'Senior Site Engineer', 30000, 'ho', 5, 0, 0, False),
    ('Meera', 'Iyer', 'QS Engineer', 40000, 'ho', 0, 0, 0, False),
    ('Suresh', 'Babu', 'Project Manager', 60000, 'ho', 2, 0, 2500, False),
    ('Lakshmi', 'Prasad', 'Senior Project Manager', 88000, 'ho', 0, 0, 5000, False),  # owner's sample row 3
    ('Naveen', 'Teja', 'Electrical Engineer', 88000, 'ho', 0, 0, 0, True),          # owner's sample row 4 (VPF)
    # Non-Technical, 85% Basic.
    ('Ramesh', 'Naik', 'Site Foreman', 21355, 'nt', 0, 0, 0, False),               # owner's sample row 5: Gross 18,823
    ('Srinu', 'Babu', 'Plumbing Foreman', 16000, 'nt', 2, 0, 0, False),
    # No PF, no ESI: PT only.
    ('Anil', 'Yadav', 'Store Keeper', 14000, 'none', 0, 0, 0, False),
    ('Pooja', 'Sharma', 'CAD Draughtsman', 18000, 'none', 4, 0, 0, False),
    ('Vamsi', 'Krishna', 'Purchase Executive', 25000, 'none', 0, 0, 0, False),
    ('Farhan', 'Ali', 'Planning Engineer', 45000, 'none', 1, 0, 1500, False),
]

# Loans agreed in person, recovered as entered at each payroll run (no fixed EMI). (first, last) -> (amount given,
# recovery entered on the demo month's payroll; 0 = nothing recovered this month).
LOAN_NOTE = 'Demo loan (seed_payroll_demo)'
LOANS = {
    ('Kiran', 'Goud'): (50000, 10000),
    ('Sneha', 'Varma'): (20000, 0),
    ('Suresh', 'Babu'): (100000, 5000),
    ('Pooja', 'Sharma'): (10000, 2000),
}
