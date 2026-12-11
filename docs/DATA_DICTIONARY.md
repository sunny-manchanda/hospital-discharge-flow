# Data dictionary

All records are synthetic. Durations are minutes; stored milestone timestamps are local wall-clock ISO 8601 values without a timezone. The timestamps are derived from the same queue/service fields, so agreement validates consistency rather than providing independent evidence.

| Field or group | Type / units | Definition |
| --- | --- | --- |
| `case_id` | String | Unique synthetic case ID beginning SYN-. Not a medical-record number. |
| `is_synthetic` | Boolean | Always true. |
| `specialty` | Category | General medicine, general surgery or orthopaedics. |
| `payer` | Category | Cash or Insurance. No real insurer identifiers. |
| `clinical_clearance` | Timestamp | Fixed start of the administrative discharge window. |
| `summary_wait`, `summary_work` | Minutes | Queue and mandatory work to finish the discharge summary. |
| `pharmacy_wait`, `pharmacy_work` | Minutes | Queue and mandatory reconciliation work, parallel with summary. |
| `billing_wait`, `billing_work` | Minutes | Queue and bill finalisation after pharmacy reconciliation. |
| `insurance_wait`, `insurance_review` | Minutes | Insurer queue and mandatory review after summary and bill are ready. Zero for cash. |
| `insurance_query` | Minutes | Additional documentation-query resolution for insured cases, when present. |
| `exit_wait`, `exit_work` | Minutes | Queue and mandatory instructions/exit work after financial clearance. |
| `housekeeping_wait`, `housekeeping_work` | Minutes | Queue and mandatory cleaning after patient exit. |
| `summary_ready_at` | Timestamp | Clearance plus summary queue and work. |
| `pharmacy_ready_at` | Timestamp | Clearance plus pharmacy queue and work. |
| `bill_ready_at` | Timestamp | Pharmacy-ready plus bill queue and work. |
| `documents_ready_at` | Timestamp | Later of summary-ready and bill-ready. |
| `financial_clearance_at` | Timestamp | Documents-ready plus insurer processing; equal to documents-ready for cash. |
| `patient_exit_at` | Timestamp | Financial clearance plus exit queue and work. |
| `bed_ready_at` | Timestamp | Patient exit plus housekeeping queue and cleaning. |
| `critical_readiness_branch` | Category | Whether summary or pharmacy-plus-billing determines documents-ready. Not a clinically adjudicated delay reason. |

## Output measures

- Clearance-to-exit: time between clinical clearance and patient exit; mean, median and P90 are in hours.
- Clearance-to-bed-ready: includes housekeeping, so its reduction can exceed the exit-time reduction.
- Released hours: difference between baseline and scenario bed-ready durations, summed across the same cases. Financial results are normalised to a 30-day month.
- Additional case equivalents: a continuous capacity-planning quantity after reuse, length-of-stay, demand and staffing constraints; not a count of actual patients admitted.
- Net monthly incremental contribution: additional revenue minus variable costs, foregone billed-stay contribution and recurring program cost.
- Year-one net benefit: ramped contribution minus 12 recurring costs and initial setup. Not an accounting-profit or full cash-flow measure.
- P90 uses linear interpolation between adjacent ordered values, equivalent to a standard inclusive quantile convention.

`outputs/results.json` retains unrounded numerical results. Rounded PDF/README values may differ slightly when added. Scenario CSVs use INR, not lakh; charts state their units.
