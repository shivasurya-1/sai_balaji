"""Phase 2 tests: state-wise PT (February override, gender slabs, presets) and effective-dated statutory revisions."""
import datetime
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from apps.accounts.factories import make_role, make_user
from apps.branch.models import State
from apps.payroll.models import StatutoryConfig
from apps.payroll.models_statutory_scheme import StatutoryRate
from apps.payroll.serializers import StatutoryConfigSerializer
from apps.payroll.services_statutory import (
    list_statutory_revisions,
    record_statutory_revision,
    resolve_effective_statutory,
)
from apps.payroll.statutory_presets import PT_STATE_PRESETS
from apps.payroll.views.statutory_revisions import StatutoryPresetsView, StatutoryRevisionsView


class PtSlabComputationTests(SimpleTestCase):
    """Pure PT slab checks: backward-compatible simple slabs, Feb Rs.300 override, and Maharashtra gender slabs."""

    def test_simple_telangana_slabs_unchanged(self):
        cfg = StatutoryConfig(
            pt_applicable=True,
            pt_slabs=[
                {'min': 0, 'max': 15000, 'amount': 0},
                {'min': 15001, 'max': 20000, 'amount': 150},
                {'min': 20001, 'max': None, 'amount': 200},
            ],
        )
        self.assertEqual(cfg.compute_pt(14000), 0)
        self.assertEqual(cfg.compute_pt(18000), 150)
        self.assertEqual(cfg.compute_pt(25000), 200)
        self.assertEqual(cfg.compute_pt_for_cycle(25000, cycle_month=2, gender='female'), 200)

    def test_karnataka_february_300_override(self):
        ka = next(p for p in PT_STATE_PRESETS if p['state_code'] == 'KA')
        cfg = StatutoryConfig(pt_applicable=True, pt_slabs=ka['pt_slabs'])
        self.assertEqual(cfg.compute_pt_for_cycle(24999, cycle_month=2), 0)
        self.assertEqual(cfg.compute_pt_for_cycle(25000, cycle_month=1), 200)
        self.assertEqual(cfg.compute_pt_for_cycle(25000, cycle_month=2), 300)
        self.assertEqual(cfg.compute_pt_for_cycle(25000, cycle_month=3), 200)

    def test_maharashtra_gender_and_february_rules(self):
        mh = next(p for p in PT_STATE_PRESETS if p['state_code'] == 'MH')
        cfg = StatutoryConfig(pt_applicable=True, pt_slabs=mh['pt_slabs'])
        # Female earning Rs.22,000 is exempt (<= 25,000), male pays Rs.200 (Rs.300 in Feb).
        self.assertEqual(cfg.compute_pt_for_cycle(22000, cycle_month=1, gender='female'), 0)
        self.assertEqual(cfg.compute_pt_for_cycle(22000, cycle_month=2, gender='female'), 0)
        self.assertEqual(cfg.compute_pt_for_cycle(22000, cycle_month=1, gender='male'), 200)
        self.assertEqual(cfg.compute_pt_for_cycle(22000, cycle_month=2, gender='male'), 300)
        # Female earning Rs.30,000 pays Rs.200 normally and Rs.300 in Feb.
        self.assertEqual(cfg.compute_pt_for_cycle(30000, cycle_month=1, gender='female'), 200)
        self.assertEqual(cfg.compute_pt_for_cycle(30000, cycle_month=2, gender='female'), 300)

    def test_serializer_validates_gender_and_month_overrides(self):
        mh = next(p for p in PT_STATE_PRESETS if p['state_code'] == 'MH')
        ser = StatutoryConfigSerializer()
        # Valid Maharashtra gender + Feb slabs pass validation.
        self.assertEqual(ser.validate_pt_slabs(mh['pt_slabs']), mh['pt_slabs'])
        # Invalid month key 13 is rejected.
        with self.assertRaises(Exception):
            ser.validate_pt_slabs([{'min': 0, 'max': None, 'amount': 200, 'month_overrides': {'13': 300}}])
        # Invalid gender is rejected.
        with self.assertRaises(Exception):
            ser.validate_pt_slabs([{'min': 0, 'max': None, 'amount': 200, 'gender': 'unknown'}])


class EffectiveDatedStatutoryRevisionTests(TestCase):
    """DB-backed tests for effective-dated StatutoryRate history, future scheduling, and API endpoints."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_role = make_role('p2_admin', permissions=['payroll.view', 'payroll.edit'])
        cls.admin = make_user('p2.admin@example.com', role=cls.admin_role, is_superuser=True)
        cls.state, _ = State.objects.get_or_create(code='P2K', defaults={'name': 'P2 Karnataka Test'})
        cls.config = StatutoryConfig.objects.create(
            state=cls.state,
            pt_applicable=True,
            pt_slabs=[{'min': 0, 'max': 14999, 'amount': 0}, {'min': 15000, 'max': None, 'amount': 200}],
            esi_applicable=True,
            esi_wage_ceiling=Decimal('21000'),
        )

    def test_no_revisions_returns_base_config_unchanged(self):
        resolved = resolve_effective_statutory(self.config, datetime.date(2026, 6, 30))
        self.assertIs(resolved, self.config)

    def test_effective_dated_revisions_resolve_by_cycle_date_and_close_prior_window(self):
        # Historical revision from 2025-04-01 (old ceiling 21,000, old PT 15,000 threshold).
        record_statutory_revision(
            self.config,
            {
                'pt_slabs': [{'min': 0, 'max': 14999, 'amount': 0}, {'min': 15000, 'max': None, 'amount': 200}],
                'esi_wage_ceiling': Decimal('21000'),
            },
            effective_from=datetime.date(2025, 4, 1),
            source_citation='Old Gazette 2025',
            change_note='Baseline',
            user=self.admin,
        )
        # Future revision from 2027-04-01 (threshold raised to 25,000, Feb 300).
        record_statutory_revision(
            self.config,
            {
                'pt_slabs': [{'min': 0, 'max': 24999, 'amount': 0}, {'min': 25000, 'max': None, 'amount': 200, 'month_overrides': {'2': 300}}],
                'esi_wage_ceiling': Decimal('25000'),
            },
            effective_from=datetime.date(2027, 4, 1),
            source_citation='KA Act 33 of 2025',
            change_note='Future scheduled revision',
            user=self.admin,
        )

        # Live StatutoryConfig must NOT yet be overwritten by a future-dated 2027 revision.
        self.config.refresh_from_db()
        self.assertEqual(self.config.esi_wage_ceiling, Decimal('21000'))

        # Cycle in 2026 gets 2025 rules; cycle in Feb 2028 gets 2027 rules (Rs.300 in Feb).
        in_2026 = resolve_effective_statutory(self.config, datetime.date(2026, 5, 24))
        self.assertEqual(in_2026.compute_pt_for_cycle(20000, cycle_month=5), 200)
        self.assertEqual(in_2026.esi_wage_ceiling, Decimal('21000'))

        in_2028 = resolve_effective_statutory(self.config, datetime.date(2028, 2, 24))
        self.assertEqual(in_2028.compute_pt_for_cycle(20000, cycle_month=2), 0)
        self.assertEqual(in_2028.compute_pt_for_cycle(26000, cycle_month=2), 300)
        self.assertEqual(in_2028.esi_wage_ceiling, Decimal('25000'))

        # Prior StatutoryRate row had effective_to auto-closed to 2027-03-31.
        old_pt = StatutoryRate.objects.get(state=self.state, scheme__code='PT', effective_from=datetime.date(2025, 4, 1))
        self.assertEqual(old_pt.effective_to, datetime.date(2027, 3, 31))

        revisions = list_statutory_revisions(self.config)
        self.assertEqual(len(revisions), 2)

    def test_presets_and_revisions_api_endpoints(self):
        factory = APIRequestFactory()
        req = factory.get('/api/payroll/statutory/presets/')
        force_authenticate(req, user=self.admin)
        resp = StatutoryPresetsView.as_view()(req)
        self.assertEqual(resp.status_code, 200)
        codes = {p['state_code'] for p in resp.data['data']}
        self.assertTrue({'TS', 'KA', 'MH', 'GJ', 'WB'}.issubset(codes))

        post_req = factory.post(
            f'/api/payroll/statutory/{self.config.pk}/revisions/',
            {
                'effective_from': '2026-04-01',
                'source_citation': 'Test Gazette 2026',
                'change_note': 'Updated PT',
                'pt_applicable': True,
                'pt_slabs': [{'min': 0, 'max': 24999, 'amount': 0}, {'min': 25000, 'max': None, 'amount': 200, 'month_overrides': {'2': 300}}],
            },
            format='json',
        )
        force_authenticate(post_req, user=self.admin)
        post_resp = StatutoryRevisionsView.as_view()(post_req, pk=self.config.pk)
        self.assertEqual(post_resp.status_code, 201)
        self.assertTrue(post_resp.data['data']['applied_immediately'])
        self.assertEqual(len(post_resp.data['data']['revisions']), 1)
