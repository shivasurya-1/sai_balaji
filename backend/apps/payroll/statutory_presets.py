"""
Indian state-wise Professional Tax (PT) presets for quick configuration.

These presets give HR a 1-click starting point aligned with current state PT Acts
(including Karnataka Act 33 of 2025 and Maharashtra gender + February Rs.300 rules).
Because state governments revise slabs by notification, every preset stays fully
editable in the Statutory Config UI and carries a source citation for verification.
"""

PT_STATE_PRESETS: list[dict] = [
    {
        'state_code': 'TS',
        'aliases': ['TG', 'TS'],
        'state_name': 'Telangana',
        'pt_applicable': True,
        'citation': 'Telangana Tax on Professions, Trades, Callings and Employments Act',
        'note': 'Monthly slabs; max Rs.2,400/year.',
        'pt_slabs': [
            {'min': 0, 'max': 15000, 'amount': 0},
            {'min': 15001, 'max': 20000, 'amount': 150},
            {'min': 20001, 'max': None, 'amount': 200},
        ],
    },
    {
        'state_code': 'AP',
        'aliases': ['AP'],
        'state_name': 'Andhra Pradesh',
        'pt_applicable': True,
        'citation': 'Andhra Pradesh Tax on Professions, Trades, Callings and Employments Act',
        'note': 'Monthly slabs; max Rs.2,400/year.',
        'pt_slabs': [
            {'min': 0, 'max': 15000, 'amount': 0},
            {'min': 15001, 'max': 20000, 'amount': 150},
            {'min': 20001, 'max': None, 'amount': 200},
        ],
    },
    {
        'state_code': 'KA',
        'aliases': ['KA'],
        'state_name': 'Karnataka',
        'pt_applicable': True,
        'citation': 'Karnataka Tax on Professions (Amendment) Act 33 of 2025',
        'note': 'Rs.200/month from Rs.25,000+ gross; Rs.300 in February (Rs.2,500/year cap).',
        'pt_slabs': [
            {'min': 0, 'max': 24999, 'amount': 0},
            {'min': 25000, 'max': None, 'amount': 200, 'month_overrides': {'2': 300}},
        ],
    },
    {
        'state_code': 'MH',
        'aliases': ['MH'],
        'state_name': 'Maharashtra',
        'pt_applicable': True,
        'citation': 'Maharashtra State Tax on Professions, Trades, Callings and Employments Act',
        'note': 'Gender-specific threshold (women exempt up to Rs.25,000); Rs.300 in February.',
        'pt_slabs': [
            {'min': 0, 'max': 7500, 'amount': 0, 'gender': 'male'},
            {'min': 7501, 'max': 10000, 'amount': 175, 'gender': 'male'},
            {'min': 10001, 'max': None, 'amount': 200, 'gender': 'male', 'month_overrides': {'2': 300}},
            {'min': 0, 'max': 25000, 'amount': 0, 'gender': 'female'},
            {'min': 25001, 'max': None, 'amount': 200, 'gender': 'female', 'month_overrides': {'2': 300}},
            {'min': 0, 'max': 7500, 'amount': 0, 'gender': 'all'},
            {'min': 7501, 'max': 10000, 'amount': 175, 'gender': 'all'},
            {'min': 10001, 'max': None, 'amount': 200, 'gender': 'all', 'month_overrides': {'2': 300}},
        ],
    },
    {
        'state_code': 'GJ',
        'aliases': ['GJ'],
        'state_name': 'Gujarat',
        'pt_applicable': True,
        'citation': 'Gujarat Panchayats, Municipalities, Municipal Corporations and State Tax on Professions Act',
        'note': 'Exempt up to Rs.12,000/month; Rs.200/month above Rs.12,000.',
        'pt_slabs': [
            {'min': 0, 'max': 12000, 'amount': 0},
            {'min': 12001, 'max': None, 'amount': 200},
        ],
    },
    {
        'state_code': 'WB',
        'aliases': ['WB'],
        'state_name': 'West Bengal',
        'pt_applicable': True,
        'citation': 'West Bengal State Tax on Professions, Trades, Callings and Employments Act',
        'note': 'Graduated monthly slabs up to Rs.200/month.',
        'pt_slabs': [
            {'min': 0, 'max': 10000, 'amount': 0},
            {'min': 10001, 'max': 15000, 'amount': 110},
            {'min': 15001, 'max': 25000, 'amount': 130},
            {'min': 25001, 'max': 40000, 'amount': 150},
            {'min': 40001, 'max': None, 'amount': 200},
        ],
    },
    {
        'state_code': 'TN',
        'aliases': ['TN'],
        'state_name': 'Tamil Nadu',
        'pt_applicable': True,
        'citation': 'Tamil Nadu Urban Local Bodies (Professional Tax) Rules',
        'note': 'NOT VERIFIED - the lower slabs look like the pre-Oct-2024 half-yearly rates and the top slab the revised one; confirm with a CA before use.',
        'pt_slabs': [
            {'min': 0, 'max': 3500, 'amount': 0},
            {'min': 3501, 'max': 5000, 'amount': 23},
            {'min': 5001, 'max': 7500, 'amount': 53},
            {'min': 7501, 'max': 10000, 'amount': 115},
            {'min': 10001, 'max': 12500, 'amount': 171},
            {'min': 12501, 'max': None, 'amount': 208},
        ],
    },
    {
        'state_code': 'MP',
        'aliases': ['MP'],
        'state_name': 'Madhya Pradesh',
        'pt_applicable': True,
        'citation': 'Madhya Pradesh Vritti Kar Adhiniyam',
        'note': 'NOT VERIFIED - MP PT is graduated (lower amounts below the top slab); this preset charges Rs.208 on everything above Rs.18,750. Confirm with a CA before use.',
        'pt_slabs': [
            {'min': 0, 'max': 18750, 'amount': 0},
            {'min': 18751, 'max': None, 'amount': 208, 'month_overrides': {'3': 212}},
        ],
    },
    {
        'state_code': 'OD',
        'aliases': ['OD', 'OR'],
        'state_name': 'Odisha',
        'pt_applicable': True,
        'citation': 'Odisha State Tax on Professions, Trades, Callings and Employments Act',
        'note': 'Rs.200/month above Rs.25,000 (Rs.300 in February).',
        'pt_slabs': [
            {'min': 0, 'max': 13333, 'amount': 0},
            {'min': 13334, 'max': 25000, 'amount': 125},
            {'min': 25001, 'max': None, 'amount': 200, 'month_overrides': {'2': 300}},
        ],
    },
    {
        'state_code': 'DL',
        'aliases': ['DL', 'HR', 'UP', 'RJ', 'PB', 'UK', 'HP', 'CH', 'JK'],
        'state_name': 'No Professional Tax (Delhi / Haryana / UP / Rajasthan / Punjab)',
        'pt_applicable': False,
        'citation': 'No state Professional Tax levied',
        'note': 'NOT VERIFIED - Punjab charges a State Development Tax (about Rs.200/month) that may need handling; confirm with a CA before use.',
        'pt_slabs': [],
    },
]
