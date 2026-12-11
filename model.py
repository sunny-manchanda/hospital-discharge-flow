"""Transparent, standard-library-only discharge scenario model.

All input data and economic assumptions are fictional. No clinical discharge
decisions are made. The graph starts at clinical clearance (minute zero).
"""
from __future__ import annotations

import csv
import json
import math
import random
import statistics
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WAIT_FIELDS = ("summary_wait", "pharmacy_wait", "billing_wait", "insurance_wait",
               "insurance_query", "exit_wait", "housekeeping_wait")
WORK_FIELDS = ("summary_work", "pharmacy_work", "billing_work", "insurance_review",
               "exit_work", "housekeeping_work")
REDUCTIONS = ("pharmacy_wait_reduction", "billing_wait_reduction", "insurance_query_reduction",
              "exit_wait_reduction", "housekeeping_wait_reduction")


def load_config(path=ROOT / "config.json"):
    with open(path, encoding="utf-8") as stream:
        config = json.load(stream)
    validate_config(config)
    return config


def validate_config(config):
    for field in ("period_days", "records_per_day"):
        if not isinstance(config[field], int) or config[field] <= 0:
            raise ValueError(f"{field} must be a positive integer")
    if not math.isclose(sum(s["weight"] for s in config["specialties"].values()), 1):
        raise ValueError("Specialty weights must sum to 1")
    for spec in config["specialties"].values():
        for key, value in spec.items():
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"Invalid specialty assumption: {key}")
        if spec["incremental_los_days"] <= 0:
            raise ValueError("Length of stay must be positive")
    for scenario in config["scenarios"].values():
        validate_scenario(scenario)
    for key, value in config["economics"].items():
        if key == "first_year_ramp":
            if len(value) != 12 or any(not 0 <= v <= 1 for v in value):
                raise ValueError("Ramp requires 12 values between zero and one")
        elif not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid economic assumption: {key}")
    g = config["synthetic_generation"]
    for key, value in g.items():
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Invalid generation assumption: {key}")
    for key in ("insured_share", "insurance_query_probability"):
        if not 0 <= g[key] <= 1:
            raise ValueError(f"{key} must be between zero and one")


def validate_scenario(scenario):
    for key in (*REDUCTIONS, "capacity_realisation"):
        value = scenario.get(key, 0)
        if not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{key} must be between zero and one")


def generate_data(config):
    """A synthetic learning fixture, deliberately containing process bottlenecks.

    Service times are fictional uniform draws; queue times are lognormal.
    Later clearances share a congestion multiplier. These distributions are
    scenario-design choices, not estimates fitted to a hospital dataset.
    """
    rng = random.Random(config["seed"])
    g = config["synthetic_generation"]
    specialties = list(config["specialties"])
    weights = [config["specialties"][s]["weight"] for s in specialties]
    rows = []
    def queue(median, congestion=1):
        return round(min(480, rng.lognormvariate(math.log(median), g["lognormal_sigma"]) * congestion), 2)
    for day in range(config["period_days"]):
        for _ in range(config["records_per_day"]):
            cleared = datetime.fromisoformat(config["start_date"]) + timedelta(days=day, hours=rng.uniform(8, 15))
            cleared = cleared.replace(second=0, microsecond=0)
            insured = rng.random() < g["insured_share"]
            congestion = g["late_clearance_wait_multiplier"] if cleared.hour >= 12 else 1
            row = {
                "case_id": f"SYN-{len(rows)+1:04d}", "is_synthetic": True,
                "specialty": rng.choices(specialties, weights=weights, k=1)[0],
                "payer": "Insurance" if insured else "Cash",
                "clinical_clearance": cleared.isoformat(),
                "summary_wait": queue(g["summary_wait_median_min"], congestion),
                "summary_work": round(rng.uniform(15, 35), 2),
                "pharmacy_wait": queue(g["pharmacy_wait_median_min"], congestion),
                "pharmacy_work": round(rng.uniform(10, 25), 2),
                "billing_wait": queue(g["billing_wait_median_min"], congestion),
                "billing_work": round(rng.uniform(15, 30), 2),
                "insurance_wait": queue(g["insurance_wait_median_min"]) if insured else 0,
                "insurance_review": round(rng.uniform(20, 45), 2) if insured else 0,
                "insurance_query": queue(g["insurance_query_median_min"]) if insured and rng.random() < g["insurance_query_probability"] else 0,
                "exit_wait": queue(g["exit_wait_median_min"], congestion),
                "exit_work": round(rng.uniform(10, 20), 2),
                "housekeeping_wait": queue(g["housekeeping_wait_median_min"], congestion),
                "housekeeping_work": round(rng.uniform(15, 30), 2),
            }
            timeline = simulate(row)
            for name in ("summary_ready", "pharmacy_ready", "bill_ready", "documents_ready", "financial_clearance", "patient_exit", "bed_ready"):
                row[f"{name}_at"] = (cleared + timedelta(minutes=timeline[name])).isoformat(timespec="seconds")
            row["critical_readiness_branch"] = timeline["critical_branch"]
            rows.append(row)
    validate_data(rows, config)
    return rows


def simulate(row, scenario=None):
    """Schedule dependent milestones in minutes after clinical clearance.

    Summary and pharmacy start in parallel; bill finalisation follows pharmacy.
    Insurer review follows BOTH completed bill and summary. Cash skips insurer.
    Neither clinical clearance nor mandatory service/review durations is reduced.
    """
    scenario = scenario or {}
    validate_scenario(scenario)
    for key in (*WAIT_FIELDS, *WORK_FIELDS):
        if not math.isfinite(row[key]) or row[key] < 0:
            raise ValueError(f"Invalid duration: {key}")
    if row["payer"] not in ("Cash", "Insurance"):
        raise ValueError("Unsupported payment category")
    def adjusted(field):
        return row[field] * (1 - scenario.get(field + "_reduction", 0))
    summary = row["summary_wait"] + row["summary_work"]
    pharmacy = adjusted("pharmacy_wait") + row["pharmacy_work"]
    bill = pharmacy + adjusted("billing_wait") + row["billing_work"]
    ready = max(summary, bill)
    insurer = (row["insurance_wait"] + row["insurance_review"] + adjusted("insurance_query")) if row["payer"] == "Insurance" else 0
    financial = ready + insurer
    patient_exit = financial + adjusted("exit_wait") + row["exit_work"]
    bed_ready = patient_exit + adjusted("housekeeping_wait") + row["housekeeping_work"]
    return {
        "summary_ready": summary, "pharmacy_ready": pharmacy, "bill_ready": bill,
        "documents_ready": ready, "financial_clearance": financial,
        "patient_exit": patient_exit, "bed_ready": bed_ready,
        "critical_branch": "Pharmacy + billing" if bill >= summary else "Summary",
        "readiness_segment": ready, "insurer_segment": insurer,
        "exit_segment": patient_exit - financial, "turnaround_segment": bed_ready - patient_exit,
    }


def validate_data(rows, config):
    if not rows or len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("Empty dataset or duplicate case IDs")
    for row in rows:
        if row["is_synthetic"] is not True or not row["case_id"].startswith("SYN-"):
            raise ValueError("Only explicitly synthetic records are permitted")
        if row["specialty"] not in config["specialties"]:
            raise ValueError("Unknown specialty")
        t = simulate(row)
        assert t["documents_ready"] >= max(t["summary_ready"], t["bill_ready"])
        assert t["bed_ready"] >= t["patient_exit"] >= t["financial_clearance"]
        base = datetime.fromisoformat(row["clinical_clearance"])
        for key in ("summary_ready", "pharmacy_ready", "bill_ready", "documents_ready", "financial_clearance", "patient_exit", "bed_ready"):
            actual = (datetime.fromisoformat(row[f"{key}_at"]) - base).total_seconds() / 60
            if abs(actual - t[key]) > 1/60 + 1e-9:
                raise ValueError(f"Timestamp does not reconcile: {key}")


def percentile(values, p):
    values = sorted(values)
    position = (len(values)-1) * p
    low = int(position)
    high = min(low+1, len(values)-1)
    return values[low] + (values[high]-values[low]) * (position-low)


def summary(rows, scenario=None):
    runs = [simulate(row, scenario) for row in rows]
    exits = [t["patient_exit"] / 60 for t in runs]
    beds = [t["bed_ready"] / 60 for t in runs]
    return {
        "records": len(rows), "mean_exit_hours": statistics.mean(exits),
        "median_exit_hours": statistics.median(exits), "p90_exit_hours": percentile(exits, .9),
        "mean_bed_ready_hours": statistics.mean(beds), "p90_bed_ready_hours": percentile(beds, .9),
        "mean_segments_hours": {key: statistics.mean(t[key] for t in runs) / 60 for key in ("readiness_segment", "insurer_segment", "exit_segment", "turnaround_segment")},
        "critical_readiness_branch_counts": dict(Counter(t["critical_branch"] for t in runs)),
    }


def financial_case(rows, scenario, config, *, demand_multiplier=1.0, monthly_cost=None, foregone_per_hour=None):
    validate_scenario(scenario)
    if demand_multiplier < 0 or not math.isfinite(demand_multiplier):
        raise ValueError("Demand multiplier must be non-negative")
    e = config["economics"]
    program_cost = e["monthly_program_cost_inr"] if monthly_cost is None else monthly_cost
    foregone_rate = e["foregone_contribution_per_released_bed_hour_inr"] if foregone_per_hour is None else foregone_per_hour
    if program_cost < 0 or foregone_rate < 0:
        raise ValueError("Costs must be non-negative")
    detail = []
    period_to_month = 30 / config["period_days"]
    for specialty, assumptions in config["specialties"].items():
        cohort = [r for r in rows if r["specialty"] == specialty]
        hours = sum((simulate(r)["bed_ready"] - simulate(r, scenario)["bed_ready"]) / 60 for r in cohort) * period_to_month
        usable_hours = hours * scenario.get("capacity_realisation", 0)
        capacity_cases = usable_hours / (24 * assumptions["incremental_los_days"])
        demand_cap = assumptions["unmet_demand_cases_month"] * demand_multiplier
        staff_cap = assumptions["staffed_capacity_cases_month"]
        cases = min(capacity_cases, demand_cap, staff_cap)
        margin = assumptions["net_revenue_per_case_inr"] - assumptions["variable_cost_per_case_inr"]
        # Do not recommend incremental activity that destroys contribution.
        if margin <= 0:
            cases = 0
        revenue = cases * assumptions["net_revenue_per_case_inr"]
        variable_cost = cases * assumptions["variable_cost_per_case_inr"]
        detail.append({"specialty": specialty, "released_hours_month": hours,
                       "usable_hours_month": usable_hours, "bed_capacity_case_equivalents": capacity_cases,
                       "demand_cap_cases": demand_cap, "staff_cap_cases": staff_cap,
                       "additional_case_equivalents_month": cases,
                       "incremental_revenue_month_inr": revenue, "incremental_variable_cost_month_inr": variable_cost,
                       "incremental_contribution_month_inr": revenue-variable_cost,
                       "binding_constraint": "Negative unit contribution" if margin <= 0 else min((capacity_cases,"Reusable bed capacity"),(demand_cap,"Unmet demand"),(staff_cap,"Staffed capacity"))[1]})
    hours = sum(d["released_hours_month"] for d in detail)
    gross = sum(d["incremental_contribution_month_inr"] for d in detail)
    foregone = hours * foregone_rate
    net = gross - foregone - program_cost
    setup = e["one_time_setup_inr"]
    ramp = e["first_year_ramp"]
    year_one = sum((gross-foregone)*factor - program_cost for factor in ramp) - setup
    cumulative = -setup
    payback = None
    for month, factor in enumerate(ramp, 1):
        cumulative += (gross-foregone)*factor - program_cost
        if cumulative >= 0 and payback is None:
            payback = month
    return {
        "released_hours_month": hours, "additional_case_equivalents_month": sum(d["additional_case_equivalents_month"] for d in detail),
        "gross_incremental_contribution_month_inr": gross, "foregone_contribution_month_inr": foregone,
        "monthly_program_cost_inr": program_cost, "net_incremental_contribution_month_inr": net,
        "steady_state_annual_net_contribution_inr": net * 12,
        "year_one_net_benefit_inr": year_one, "payback_month_within_year_one": payback,
        "max_affordable_monthly_cost_inr": max(0, gross-foregone),
        "max_monthly_cost_for_year_one_break_even_inr": ((gross-foregone)*sum(ramp)-setup)/12,
        "detail": detail,
    }


def analyse(rows, config):
    baseline = summary(rows)
    scenarios = {}
    for name, assumptions in config["scenarios"].items():
        scenarios[name] = {"process": summary(rows, assumptions), "financial": financial_case(rows, assumptions, config)}
    base = config["scenarios"]["Base"]
    singles = []
    for reduction in REDUCTIONS:
        single = {reduction: base[reduction]}
        hours = sum((simulate(r)["bed_ready"]-simulate(r, single)["bed_ready"])/60 for r in rows)
        singles.append({"intervention": reduction, "released_hours_in_period": hours})
    sensitivity = []
    for demand in (0, .25, .5, 1):
        for reuse in (0, .25, .5, .75):
            f = financial_case(rows, dict(base, capacity_realisation=reuse), config, demand_multiplier=demand)
            sensitivity.append({"demand_multiplier": demand, "capacity_realisation": reuse,
                                "net_monthly_contribution_inr": f["net_incremental_contribution_month_inr"]})
    billing_sensitivity = []
    for rate in (0, 50, 100, 200):
        f = financial_case(rows, base, config, foregone_per_hour=rate)
        billing_sensitivity.append({"foregone_contribution_per_hour_inr": rate,
                                   "net_monthly_contribution_inr": f["net_incremental_contribution_month_inr"]})
    return {"data_status": config["data_status"], "baseline": baseline,
            "by_payer": {payer: summary([r for r in rows if r["payer"]==payer]) for payer in ("Cash","Insurance")},
            "by_specialty": {specialty: summary([r for r in rows if r["specialty"]==specialty]) for specialty in config["specialties"]},
            "scenarios": scenarios, "single_interventions": sorted(singles,key=lambda v:-v["released_hours_in_period"]),
            "demand_reuse_sensitivity": sensitivity, "billing_sensitivity": billing_sensitivity,
            "zero_demand": financial_case(rows, base, config, demand_multiplier=0)}


def write_csv(path, rows):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_data(path):
    with open(path, encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        row["is_synthetic"] = row["is_synthetic"] == "True"
        for key in (*WAIT_FIELDS, *WORK_FIELDS):
            row[key] = float(row[key])
    return rows


def run():
    config = load_config()
    rows = generate_data(config)
    results = analyse(rows, config)
    output = ROOT / "outputs"
    output.mkdir(exist_ok=True)
    write_csv(ROOT / "data" / "synthetic_discharges.csv", rows)
    (output / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    write_csv(output / "scenario_comparison.csv", [{"scenario": name,
        "mean_exit_hours": item["process"]["mean_exit_hours"],
        "p90_exit_hours": item["process"]["p90_exit_hours"],
        **{key:value for key,value in item["financial"].items() if key != "detail"}}
        for name,item in results["scenarios"].items()])
    write_csv(output / "base_specialty_economics.csv", results["scenarios"]["Base"]["financial"]["detail"])
    write_csv(output / "single_intervention_effects.csv", results["single_interventions"])
    write_csv(output / "demand_reuse_sensitivity.csv", results["demand_reuse_sensitivity"])
    write_csv(output / "foregone_billing_sensitivity.csv", results["billing_sensitivity"])
    print(f"Generated {len(rows)} synthetic records; {config['period_days']}-day period.")
    print(f"Baseline mean clearance-to-exit: {results['baseline']['mean_exit_hours']:.2f} h")
    for name, item in results["scenarios"].items():
        f = item["financial"]
        print(f"{name}: exit {item['process']['mean_exit_hours']:.2f} h; net contribution INR {f['net_incremental_contribution_month_inr']:,.0f}/month; year one INR {f['year_one_net_benefit_inr']:,.0f}")
    return rows, results


if __name__ == "__main__":
    run()
