import copy
import math
import unittest
from model import (load_config, generate_data, validate_data, validate_config,
                   simulate, summary, financial_case, percentile, REDUCTIONS)


def fixture():
    return dict(case_id="SYN-TEST", is_synthetic=True, specialty="General medicine", payer="Insurance",
                summary_wait=10, summary_work=20, pharmacy_wait=40, pharmacy_work=10,
                billing_wait=20, billing_work=10, insurance_wait=10, insurance_review=20,
                insurance_query=30, exit_wait=10, exit_work=5, housekeeping_wait=10, housekeeping_work=15)


class DischargeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = load_config()
        cls.rows = generate_data(cls.config)

    def test_hand_calculated_parallel_timeline(self):
        timeline = simulate(fixture())
        self.assertEqual(timeline["documents_ready"], 80)  # max(30, 50+30), not 110
        self.assertEqual(timeline["patient_exit"], 155)
        self.assertEqual(timeline["bed_ready"], 180)

    def test_cash_skips_insurer_even_with_populated_insurance_fields(self):
        timeline = simulate(dict(fixture(), payer="Cash"))
        self.assertEqual(timeline["patient_exit"], 95)
        self.assertEqual(timeline["bed_ready"], 120)

    def test_summary_can_remain_binding_after_bill_improvement(self):
        row = dict(fixture(), summary_wait=180)
        self.assertEqual(simulate(row)["bed_ready"], simulate(row, {"billing_wait_reduction":1})["bed_ready"])

    def test_hand_calculated_combined_intervention(self):
        self.assertEqual(simulate(fixture(), self.config["scenarios"]["Base"])["bed_ready"], 141)

    def test_components_reconcile_without_overlap(self):
        for row in self.rows:
            t = simulate(row)
            self.assertAlmostEqual(t["bed_ready"], sum(t[k] for k in ("readiness_segment","insurer_segment","exit_segment","turnaround_segment")))

    def test_zero_intervention_reproduces_baseline(self):
        zero = {r:0 for r in REDUCTIONS}
        for row in self.rows:
            self.assertEqual(simulate(row), simulate(row, zero))

    def test_invalid_reduction_and_negative_wait_rejected(self):
        with self.assertRaises(ValueError):
            simulate(fixture(), {"billing_wait_reduction": 1.01})
        with self.assertRaises(ValueError):
            simulate(dict(fixture(), pharmacy_wait=-1))
        with self.assertRaises(ValueError):
            simulate(fixture(), {"capacity_realisation": float("nan")})

    def test_mandatory_service_times_and_clinical_clearance_unchanged(self):
        row = fixture()
        original = copy.deepcopy(row)
        t = simulate(row, {r:1 for r in REDUCTIONS})
        self.assertEqual(row, original)
        # Mandatory max(summary 30, pharmacy+bill 20), insurer 30, exit 5, clean 15.
        self.assertEqual(t["bed_ready"], 80)

    def test_reproducibility_and_timestamp_validation(self):
        self.assertEqual(self.rows, generate_data(self.config))
        validate_data(self.rows, self.config)
        self.assertEqual(len(self.rows), 600)

    def test_duplicate_id_and_corrupt_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            validate_data([self.rows[0], self.rows[0]], self.config)
        rows = copy.deepcopy(self.rows[:1])
        rows[0]["patient_exit_at"] = rows[0]["clinical_clearance"]
        with self.assertRaises(ValueError):
            validate_data(rows, self.config)

    def test_scenarios_only_improve_modelled_time(self):
        for row in self.rows:
            baseline = simulate(row)["bed_ready"]
            previous = baseline
            for name in ("Conservative", "Base", "Upside"):
                current = simulate(row, self.config["scenarios"][name])["bed_ready"]
                self.assertLessEqual(current, previous + 1e-9)
                self.assertGreaterEqual(current, 0)
                previous = current

    def test_cash_unaffected_by_insurer_query_intervention(self):
        for row in self.rows:
            if row["payer"] == "Cash":
                self.assertEqual(simulate(row), simulate(row, {"insurance_query_reduction":1}))

    def test_zero_demand_has_no_revenue_and_retains_cost(self):
        f = financial_case(self.rows, self.config["scenarios"]["Base"], self.config, demand_multiplier=0)
        self.assertEqual(f["additional_case_equivalents_month"], 0)
        self.assertEqual(f["net_incremental_contribution_month_inr"], -35000)
        self.assertEqual(f["year_one_net_benefit_inr"], -510000)
        self.assertIsNone(f["payback_month_within_year_one"])

    def test_zero_reuse_has_no_incremental_admissions(self):
        f = financial_case(self.rows, dict(self.config["scenarios"]["Base"], capacity_realisation=0), self.config)
        self.assertEqual(f["additional_case_equivalents_month"], 0)

    def test_demand_and_staffing_caps_bind(self):
        config = copy.deepcopy(self.config)
        for spec in config["specialties"].values():
            spec["unmet_demand_cases_month"] = 0.01
            spec["staffed_capacity_cases_month"] = 0.005
        f = financial_case(self.rows, config["scenarios"]["Base"], config)
        for detail in f["detail"]:
            self.assertAlmostEqual(detail["additional_case_equivalents_month"], .005)
            self.assertEqual(detail["binding_constraint"], "Staffed capacity")

    def test_financial_reconciliation(self):
        f = financial_case(self.rows, self.config["scenarios"]["Base"], self.config)
        revenue = sum(d["incremental_revenue_month_inr"] for d in f["detail"])
        costs = sum(d["incremental_variable_cost_month_inr"] for d in f["detail"])
        self.assertAlmostEqual(f["gross_incremental_contribution_month_inr"], revenue-costs)
        self.assertAlmostEqual(f["year_one_net_benefit_inr"], (revenue-costs)*9.5-12*35000-90000)

    def test_foregone_billing_can_reverse_business_case(self):
        base = financial_case(self.rows, self.config["scenarios"]["Base"], self.config)
        adjusted = financial_case(self.rows, self.config["scenarios"]["Base"], self.config, foregone_per_hour=200)
        self.assertAlmostEqual(base["net_incremental_contribution_month_inr"] - adjusted["net_incremental_contribution_month_inr"], base["released_hours_month"] * 200)

    def test_negative_unit_margin_does_not_create_additional_activity(self):
        config = copy.deepcopy(self.config)
        for spec in config["specialties"].values():
            spec["variable_cost_per_case_inr"] = spec["net_revenue_per_case_inr"]+1
        f = financial_case(self.rows, config["scenarios"]["Base"], config)
        self.assertEqual(f["additional_case_equivalents_month"], 0)

    def test_quantiles_match_hand_example(self):
        self.assertEqual(percentile([1,2,3,4,5], .9), 4.6)

    def test_invalid_economic_assumptions_rejected(self):
        config = copy.deepcopy(self.config)
        config["specialties"]["General medicine"]["incremental_los_days"] = 0
        with self.assertRaises(ValueError):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
