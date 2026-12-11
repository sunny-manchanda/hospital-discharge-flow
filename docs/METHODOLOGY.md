# Methodology and decision boundaries

**Fully synthetic portfolio case. No hospital data, client engagement, KPMG affiliation or realised operating improvement is claimed.**

## The decision

Should a fictional Indian private hospital pilot a discharge coordination process before committing to broader rollout? The model assesses administrative time after clinical clearance and asks when recovered capacity has economic value. It does not recommend earlier clinical discharge or make patient-level decisions.

## Data construction

`config.json` is the single source for scenario assumptions. `model.generate_data` creates 20 cleared cases per day for 30 days, beginning 1 November 2026; this is a fictional clearance cohort, not a midnight census or a complete admission/discharge register. All times are local hospital wall-clock times. Cases cleared at month-end may exit the following day; this is intentional and retained. The event volume is normalised to a 30-day month for planning; no occupied-bed percentage is calculated.

The random seed is fixed at 20261211. Specialty mix, payment mix and queue distributions are assumptions. Queue times follow capped lognormal draws; mandatory service durations follow uniform draws documented in the generator. Later clearance shares a congestion multiplier. Insurance queries are randomly introduced with an assumed probability. The synthetic data intentionally contains bottlenecks: finding them validates the analytical workflow, not a discovery about an actual hospital. The data is not calibrated to Indian hospital benchmarks.

Each case has a synthetic ID, specialty, payment category, clearance timestamp, queue/service durations and seven derived milestone timestamps. There are no patient names, diagnoses, clinician identifiers or real hospital names. No external network request or AI model is needed to run the analysis.

## Dependency graph

```mermaid
flowchart TD
  A["Clinical clearance"] --> B["Discharge summary"]
  A --> C["Pharmacy reconciliation"]
  C --> D["Final bill"]
  B --> E["Both documents ready"]
  D --> E
  E --> F{"Payment category"}
  F -->|Insurance| G["Insurer review and queries"]
  F -->|Cash| H["Exit arrangements"]
  G --> H
  H --> I["Patient exit"]
  I --> J["Bed turnaround"]
```

This is a simplified hypothetical workflow. In a real hospital the dependency map must be confirmed with staff; billing, pharmacy reconciliation and insurer processes may follow a different order.

Readiness = max(summary completion, pharmacy completion + billing queue + billing work). Insurer wait, review and query resolution follow readiness for insured cases. Cash cases skip the insurer branch. Exit and housekeeping follow their predecessors. The maximum prevents double-counting overlapping summary and pharmacy/billing time. Charts of sequential segments are additive; charts of individual interventions are counterfactual effects and must NOT be added to obtain the combined benefit.

## Interventions

The scenario changes only assumed reducible administrative waits: pharmacy queue, billing queue, insurance query resolution, exit arrangements and housekeeping queue. Mandatory reconciliation, bill processing, insurer review, instructions and cleaning time remain unchanged. Clinical clearance remains fixed. No intervention reduces clinician decision time or claims to improve clinical outcomes.

Earlier preparation is represented by a reduction in post-clearance queue time; pre-clearance workload is not separately simulated. Staff effort is not assumed to disappear. The recurring program cost is intended to cover coordination and process support. The model uses the same underlying cases across scenarios, so comparisons are paired rather than separate random samples.

## Capacity and economics

For each specialty independently:

1. Released hours = sum(baseline bed-ready time minus scenario bed-ready time) / 60.
2. Usable hours = released hours x capacity realisation factor.
3. Bed-capacity case equivalents = usable hours / (24 x assumed incremental-case length of stay).
4. Additional case equivalents = min(bed-capacity equivalents, assumed unmet demand, assumed staffed capacity).
5. Gross contribution = additional case equivalents x (net revenue per case minus variable cost per case).

Specialties are not pooled; orthopaedic bed-hours do not automatically become medicine capacity. Fractional cases are planning equivalents over repeated months, not partially admitted patients or a forecast of integer monthly throughput. Negative unit contribution blocks incremental activity.

**This is an aggregate capacity proxy, not a bed-allocation or queueing simulation.** Fragmented hours, peak-time mismatch, bed type, ICU availability, doctor availability and operating theatre constraints are represented only imperfectly by the realisation factor and explicit staffing cap. Zero realisation is tested. Before investment, timestamp-level admission demand must be matched to bed availability.

Net monthly incremental contribution = gross contribution - foregone contribution on shortened stays - recurring program cost. This is not revenue, full hospital EBITDA or free cash flow. It excludes tax, financing, working capital, payer collection delays, inflation and wider hospital cost allocations. Variable costs should include clinical consumables, clinician payouts and all volume-linked costs; these amounts are fictional.

The base assumption of zero foregone billed-stay contribution represents a package/no-extra-charge scenario. It is not true for every hospital contract. Sensitivity at INR 50, 100 and 200 per recovered bed-hour illustrates how lost contribution can reverse the decision. This loss applies to all recovered hours, not only reused hours.

Year-one net benefit includes INR 90,000 setup, INR 35,000 recurring cost each month and a 12-month benefit ramp of 0%, 25%, 50%, 75%, then 100% for the remaining eight months. This totals 9.5 full-benefit months. Payback is the first non-negative cumulative month within year one; otherwise it is reported as not reached within year one. Steady-state annual contribution is separate and excludes setup/ramp.

## Reading the findings

Mean, median and P90 time describe the synthetic cohort. They do not constitute a service-level target. Differences between cash and insurance cohorts are descriptive and partly created by the generator. No causal claim, significance test or real-world confidence interval is appropriate. Scenario ranges are assumption ranges, not statistical confidence intervals.

## Validation

Run `python -m unittest discover -s tests -v`. Tests include a manually calculated parallel timeline, a summary-dominated counterexample, cash/insurance branches, bounds, timestamp reconciliation, seed reproducibility, zero intervention, demand/staffing caps, no-demand costs, negative unit margin and first-year accounting. The model cannot validate whether assumed intervention effects will occur in practice.

## Real-world validation before adoption

Collect a baseline across wards/shifts, observe the actual dependency map, audit timestamps, interview front-line staff, record rework causes, confirm marginal economics and payer contracts, and identify contemporaneous rejected/waiting admissions. Pilot with clinical and operations oversight. Monitor readmissions, complaints, instructions completion, staff burden and exceptions using actual data; none is simulated as proof of safety here.
