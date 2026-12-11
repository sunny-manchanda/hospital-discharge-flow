# Hospital Discharge Flow

**A synthetic healthcare strategy and operations case by Sunny Manchanda.**

Should a private hospital pilot discharge coordination before expanding capacity? This project links a post-clinical-clearance process diagnostic to a constrained business case and a proposed 90-day delivery plan.

> **All records, operating assumptions and financial results are synthetic.** This is an independent portfolio case, not a hospital engagement or KPMG work product. No realised improvement is claimed. Developed with AI assistance; the model and tests are transparent and reproducible.

## The recommendation

Pilot earlier billing preparation and pharmacy coordination, with insurer-document prechecks. Validate actual demand, reusable capacity and payer economics before scale-up. The conservative scenario loses money in year one, so the model does not support an unconditional rollout.

## Start here

- [One-page executive memo](outputs/Executive_Memo.pdf)
- [Four-page case study](outputs/Hospital_Discharge_Case_Study.pdf)
- [Executed analysis notebook](Discharge_Analysis.ipynb)
- [Methodology and limitations](docs/METHODOLOGY.md)
- [Proposed implementation plan](docs/IMPLEMENTATION_PLAN.md)

![Discharge turnaround comparison](outputs/charts/discharge_time.svg)

## Results under the stated assumptions

600 synthetic discharges across three specialties and a 30-day clearance cohort. Baseline mean clearance-to-exit is **6.21 hours**. The base scenario is **4.71 hours**, a **24.1% modelled reduction**.

| Scenario | Mean clearance-to-exit | Net contribution/month | Year-one net benefit |
| --- | ---: | ---: | ---: |
| Conservative | 5.46 h | INR 5,446 | INR -125,765 |
| Base | 4.71 h | INR 126,458 | INR 1,023,847 |
| Upside | 4.01 h | INR 252,204 | INR 2,218,441 |

The base scenario releases **961 bed-hours/month** before a 50% reuse discount. Specialty-specific length of stay, unmet demand and staffing caps reduce this to **5.99 additional case equivalents/month**. Case equivalents are a planning proxy, not a forecast of actual admitted patients.

Year-one benefit includes INR 90,000 setup, INR 35,000 recurring monthly cost and a phased benefit ramp. Contribution is net of incremental clinical costs; it is not revenue or hospital EBITDA. The base result assumes no lost billed-stay contribution.

**Stress tests:** no additional demand produces a loss of INR 35,000/month. Foregone contribution of INR 200 per released bed-hour reverses the base case to a loss of INR 65,737/month. Scenario bounds are assumptions, not statistical confidence intervals.

## What this demonstrates

- A structured hospital operations problem and an explicit dependency graph.
- Parallel-work handling: summary and pharmacy/billing are not double-counted.
- Financial translation with demand/staffing constraints, ramp-up and downside cases.
- An executive recommendation, owners, proposed pilot gates and limitations.
- Reproducible Python analysis with 20 meaningful unit tests.

## Run in two commands

Requires Python 3.10 or later. **The core analysis and tests have no third-party dependencies or API calls.** From the extracted repository folder:

```powershell
python model.py
python -m unittest discover -s tests -v
```

If Windows exposes Python through the launcher instead, replace `python` with `py`. To rebuild PDFs, SVG charts, README and saved notebook outputs:

```powershell
python -m pip install -r requirements.txt
python build_report.py
```

The optional report builder uses ReportLab; the tested version is recorded in `outputs/environment.json`. Use a virtual environment if preferred. The notebook can also run in Jupyter with these project files beside it. The saved notebook cells were executed as Python and actual stdout captured by the builder.

## Change an assumption

Edit `config.json`, rerun `python model.py`, then rerun the tests and `python build_report.py`. **The PDF and README numbers do not refresh until the report builder is run.** Increase/decrease capacity realisation, demand, program cost or foregone billed-stay contribution and explain how your recommendation changes.

## Repository contents

| File | Purpose |
| --- | --- |
| `model.py` | Generator, dependency model, scenario economics and CSV/JSON exports |
| `config.json` | Editable fictional assumptions |
| `data/synthetic_discharges.csv` | 600 synthetic records with derived timestamps |
| `Discharge_Analysis.ipynb` | Readable analysis with executed outputs |
| `tests/test_model.py` | Hand-calculated, boundary and reconciliation checks |
| `outputs/` | Reports, charts and exact numerical outputs |
| `docs/DATA_DICTIONARY.md` | Field definitions and units |
| `docs/METHODOLOGY.md` | Assumptions, formulas and limitations |
| `docs/IMPLEMENTATION_PLAN.md` | Proposed delivery and governance |
| `docs/SOURCES.md` | Public workflow context and provenance |

## Limits to the conclusions

The synthetic generator intentionally creates queues; the analysis does not discover a real hospital's root causes. The model starts after clinical clearance and never recommends shortening clinically necessary care. It does not infer occupancy or simulate real bed allocation. Intervention effects, hospital economics and demand must be tested with actual authorised data before investment.

KPMG and MoHFW sources informed the relevance of the problem, not the numeric assumptions. See the [source register](docs/SOURCES.md). No proprietary source documents or real patient information are included.

## Author

Sunny Manchanda, MDS, MBA (IIM Lucknow). Healthcare operations, consulting and sector research. [GitHub profile](https://github.com/sunny-manchanda).
