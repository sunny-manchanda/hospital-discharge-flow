"""Rebuild the public report, charts, README and executed notebook.

The analytical model needs no dependencies. This presentation script requires
ReportLab. Notebook cells are executed as ordinary Python and their real stdout
is captured; the notebook does not require an API key or proprietary data.
"""
import contextlib
import io
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.graphics import renderSVG

from model import ROOT, run, summary, simulate, REDUCTIONS

NAVY = colors.HexColor("#123044")
TEAL = colors.HexColor("#007F7A")
BLUE = colors.HexColor("#537DAD")
INK = colors.HexColor("#253849")
MUTED = colors.HexColor("#5D7180")
RED = colors.HexColor("#B54E49")
PALE = colors.HexColor("#EDF4F5")
GOLD = colors.HexColor("#D99C3D")
PAPER = colors.white


def money(value):
    return f"INR {value:,.0f}"


def lakh(value):
    return f"INR {value/100000:.2f} lakh"


def label(drawing, x, y, text, size=10, color=INK, bold=False, anchor="start"):
    drawing.add(String(x,y,text,fontName="Helvetica-Bold" if bold else "Helvetica",fontSize=size,fillColor=color,textAnchor=anchor))


def bar_chart(title, names, values, unit, color=TEAL):
    width, height = 520, 105+len(names)*36
    d = Drawing(width, height)
    d.add(Rect(0,0,width,height,fillColor=PAPER,strokeColor=None))
    label(d, 12,height-24,title,13,bold=True)
    label(d,12,height-42,"Synthetic scenario results",9,MUTED)
    left, right = 185, 450
    lo = min(0,min(values)); hi = max(1,max(values))
    span = hi-lo
    zero = left+(0-lo)/span*(right-left)
    for idx, (name, value) in enumerate(zip(names,values)):
        y=height-76-idx*36
        label(d,12,y+5,name,10)
        d.add(Rect(left,y,right-left,20,fillColor=PALE,strokeColor=None))
        pos=left+(value-lo)/span*(right-left)
        d.add(Rect(min(pos,zero),y,abs(pos-zero),20,fillColor=color if value>=0 else RED,strokeColor=None))
        label(d,510,y+5,f"{value:,.1f}",10,bold=True,anchor="end")
    d.add(Line(zero,43,zero,height-55,strokeColor=MUTED,strokeWidth=.5))
    label(d,12,18,unit,9,MUTED)
    return d


def heatmap(results):
    d=Drawing(520,270)
    d.add(Rect(0,0,520,270,fillColor=PAPER,strokeColor=None))
    label(d,12,246,"Does released time become economic value?",13,bold=True)
    label(d,12,228,"Net monthly contribution, INR thousands; base process reductions",9,MUTED)
    data=results["demand_reuse_sensitivity"]
    label(d,12,207,"Reusable capacity",9,MUTED)
    for col, demand in enumerate((0,.25,.5,1)):
        label(d,150+col*90,207,f"{demand:.0%} demand",9,bold=True,anchor="middle")
    for row,reuse in enumerate((0,.25,.5,.75)):
        y=164-row*35
        label(d,15,y+10,f"{reuse:.0%}",10,bold=True)
        for col,demand in enumerate((0,.25,.5,1)):
            value=next(v["net_monthly_contribution_inr"] for v in data if v["demand_multiplier"]==demand and v["capacity_realisation"]==reuse)
            d.add(Rect(109+col*90,y,82,29,fillColor=colors.HexColor("#F9E8E5") if value<0 else colors.HexColor("#D9EEEA"),strokeColor=None))
            label(d,150+col*90,y+10,f"{value/1000:+.1f}",11,RED if value<0 else TEAL,True,"middle")
    label(d,12,25,"Demand is a multiplier of assumed unmet demand by specialty.",9,MUTED)
    label(d,12,11,"These are assumption tests, not probabilities or confidence intervals.",9,MUTED)
    return d


STYLES=getSampleStyleSheet()
STYLES.add(ParagraphStyle("CaseTitle",fontName="Helvetica-Bold",fontSize=23,leading=27,textColor=NAVY,spaceAfter=11))
STYLES.add(ParagraphStyle("CaseH",fontName="Helvetica-Bold",fontSize=12,leading=15,textColor=NAVY,spaceBefore=11,spaceAfter=5))
STYLES.add(ParagraphStyle("CaseBody",fontName="Helvetica",fontSize=9.5,leading=13.5,textColor=INK,spaceAfter=6))
STYLES.add(ParagraphStyle("CaseSmall",fontName="Helvetica",fontSize=8,leading=10.5,textColor=MUTED,spaceAfter=4))
STYLES.add(ParagraphStyle("CaseCell",fontName="Helvetica",fontSize=8.5,leading=11,textColor=INK))


def p(text,style="CaseBody"):
    return Paragraph(text,STYLES[style])


def table(headers, rows, widths):
    data=[[p(str(v),"CaseCell") for v in headers]]+[[p(str(v),"CaseCell") for v in row] for row in rows]
    t=Table(data,colWidths=widths,hAlign="LEFT",repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),PALE), ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LINEBELOW",(0,0),(-1,0),.8,TEAL), ("LINEBELOW",(0,1),(-1,-1),.3,colors.HexColor("#D5E0E4")),
        ("LEFTPADDING",(0,0),(-1,-1),7),("RIGHTPADDING",(0,0),(-1,-1),7),
        ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6)
    ]))
    return t


def footer(canvas,doc):
    canvas.saveState()
    canvas.setStrokeColor(TEAL); canvas.setLineWidth(.6)
    canvas.line(38,39,A4[0]-38,39)
    canvas.setFillColor(MUTED); canvas.setFont("Helvetica",7.5)
    canvas.drawString(38,26,"Sunny Manchanda | Independent portfolio case | Fully synthetic data")
    canvas.drawRightString(A4[0]-38,26,f"11 December 2026  /  {doc.page}")
    canvas.restoreState()


def pdf(path,story):
    doc=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=38,leftMargin=38,topMargin=38,bottomMargin=52,
                          title="Hospital Discharge Flow - Synthetic Consulting Case",author="Sunny Manchanda")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


def build_notebook():
    cells=[]
    namespace={}
    count=0
    def md(text):
        cells.append({"cell_type":"markdown","metadata":{},"source":text.splitlines(True)})
    def code(text):
        nonlocal count
        count+=1
        buf=io.StringIO()
        with contextlib.redirect_stdout(buf):
            exec(compile(text,"Discharge_Analysis.ipynb","exec"),namespace)
        output=buf.getvalue()
        cells.append({"cell_type":"code","execution_count":count,"metadata":{},"source":text.splitlines(True),
                      "outputs":[{"output_type":"stream","name":"stdout","text":output.splitlines(True)}] if output else []})
    md("# Hospital Discharge Flow\n\n**Fully synthetic portfolio case.** Prepared for Sunny Manchanda with AI assistance. No realised hospital improvement is claimed.\n\nDecision: should a fictional private hospital pilot discharge coordination? Read the executive memo, then reproduce the evidence below. Keep this notebook next to `model.py` and `config.json`. The saved outputs were captured by executing these Python cells; a Jupyter server was not required. The core cells use only the Python standard library.")
    code("from model import load_config, generate_data, analyse, simulate, validate_data\nconfig = load_config()\nrows = generate_data(config)\nvalidate_data(rows, config)\nresults = analyse(rows, config)\nprint(f'{len(rows)} synthetic cases; {config[\"period_days\"]} days; seed {config[\"seed\"]}')\nprint('No real patient data. No network access required.')")
    md("## 1. Establish the baseline\n\nSummary and pharmacy/billing occur in parallel. The dependency graph uses the later completion time, avoiding overlap double-counting. Differences between payer groups are descriptive and created in part by the data generator.")
    code("b = results['baseline']\nprint(f'Mean clearance-to-exit: {b[\"mean_exit_hours\"]:.2f} h')\nprint(f'Median: {b[\"median_exit_hours\"]:.2f} h; P90: {b[\"p90_exit_hours\"]:.2f} h')\nfor payer, item in results['by_payer'].items():\n    print(f'{payer}: n={item[\"records\"]}, mean={item[\"mean_exit_hours\"]:.2f} h, P90={item[\"p90_exit_hours\"]:.2f} h')")
    md("![Discharge time](outputs/charts/discharge_time.svg)\n\n## 2. Identify actionable process levers\n\nEach lever below is applied alone at its base reduction. Effects must not be summed: parallel branches can change which task is binding.")
    code("for lever in results['single_interventions']:\n    print(f'{lever[\"intervention\"]}: {lever[\"released_hours_in_period\"]:.1f} bed-hours released')\nbase = results['scenarios']['Base']\nprint(f'Combined base scenario: {base[\"financial\"][\"released_hours_month\"]:.1f} bed-hours/month')")
    md("![Intervention effects](outputs/charts/intervention_effects.svg)\n\n## 3. Translate time into a constrained business case\n\nRecovered hours are discounted for reusability, divided by incremental-case length of stay and capped by demand and staffing per specialty. Fractional cases are planning equivalents. Contribution is net of incremental clinical costs and recurring program cost; it is not hospital EBITDA.")
    code("for name, item in results['scenarios'].items():\n    f = item['financial']\n    print(f'{name}: {f[\"additional_case_equivalents_month\"]:.2f} additional case equivalents/month, net INR {f[\"net_incremental_contribution_month_inr\"]:,.0f}/month, year one INR {f[\"year_one_net_benefit_inr\"]:,.0f}')\nfor item in base['financial']['detail']:\n    print(f'{item[\"specialty\"]}: {item[\"binding_constraint\"]}')")
    md("## 4. Try to disprove the recommendation\n\nNo additional demand means no capacity-driven revenue. A reduction in billed-stay contribution may outweigh incremental throughput benefits. These tests deliberately include unfavourable cases.")
    code("z = results['zero_demand']\nprint(f'Zero demand: net INR {z[\"net_incremental_contribution_month_inr\"]:,.0f}/month; year one INR {z[\"year_one_net_benefit_inr\"]:,.0f}')\nfor item in results['billing_sensitivity']:\n    print(f'Foregone contribution INR {item[\"foregone_contribution_per_hour_inr\"]}/released hour: net INR {item[\"net_monthly_contribution_inr\"]:,.0f}/month')")
    md("![Sensitivity](outputs/charts/demand_reuse_sensitivity.svg)\n\n## 5. Recommendation\n\nPilot earlier billing preparation and coordinated pharmacy reconciliation first, supported by insurer-document prechecks. Collect actual timestamps, admission demand, marginal economics and staff workload before expansion. Preserve clinical clearance and mandatory checks. The conservative scenario loses money in year one; the base case is conditional on assumed demand, capacity reuse and no foregone billed-stay contribution.\n\nSee `docs/IMPLEMENTATION_PLAN.md`, `docs/METHODOLOGY.md` and `docs/SOURCES.md`. Re-run the independent checks with `python -m unittest discover -s tests -v`.")
    notebook={"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python","version":"3.12"}},"nbformat":4,"nbformat_minor":5}
    for i,c in enumerate(cells):
        c["id"]=f"discharge-{i:02d}"
    (ROOT/"Discharge_Analysis.ipynb").write_text(json.dumps(notebook,indent=2),encoding="utf-8")


def build():
    rows,r=run()
    out=ROOT/"outputs"; charts=out/"charts"; charts.mkdir(exist_ok=True)
    b=r["baseline"]; base=r["scenarios"]["Base"]; f=base["financial"]
    reduction=(1-base["process"]["mean_exit_hours"]/b["mean_exit_hours"])*100
    charts_by_name={
        "discharge_time":bar_chart("Clearance-to-exit time",["Baseline mean","Base scenario mean","Baseline P90","Base scenario P90"],[b["mean_exit_hours"],base["process"]["mean_exit_hours"],b["p90_exit_hours"],base["process"]["p90_exit_hours"]],"Hours after clinical clearance. Modelled reductions; no clinical time removed."),
        "intervention_effects":bar_chart("Which lever releases the most time?",[{"billing_wait_reduction":"Billing queue","pharmacy_wait_reduction":"Pharmacy queue","insurance_query_reduction":"Insurer queries","housekeeping_wait_reduction":"Housekeeping queue","exit_wait_reduction":"Exit arrangements"}[v["intervention"]] for v in r["single_interventions"]],[v["released_hours_in_period"] for v in r["single_interventions"]],"Bed-hours in the 30-day cohort; individual effects are NOT additive."),
        "year_one_benefit":bar_chart("Does the business case survive ramp-up?",list(r["scenarios"]),[v["financial"]["year_one_net_benefit_inr"]/100000 for v in r["scenarios"].values()],"INR lakh, year-one net benefit after setup and recurring program cost."),
        "demand_reuse_sensitivity":heatmap(r)
    }
    for name,d in charts_by_name.items():
        renderSVG.drawToFile(d,str(charts/(name+".svg")))

    memo=[p("HOSPITAL OPERATIONS / DECISION MEMO","CaseSmall"),p("Pilot discharge coordination\nbefore scaling".replace("\n","<br/>"),"CaseTitle"),
          p("<b>Recommendation:</b> prioritise earlier billing preparation and coordinated pharmacy reconciliation, with insurer-document prechecks. Approve a bounded pilot only after confirming real admission demand and payer economics. The evidence below is a synthetic demonstration, not a forecast."),
          table(["BASE CASE","PROCESS","ECONOMICS"],[["600 synthetic cases<br/>30-day clearance cohort",f"{b['mean_exit_hours']:.2f} to {base['process']['mean_exit_hours']:.2f} hours<br/>{reduction:.1f}% modelled mean reduction",f"{lakh(f['net_incremental_contribution_month_inr'])}/month<br/>net incremental contribution"]],[157,169,193]),
          p("Why this action","CaseH"),
          p(f"Billing queue reduction alone releases {r['single_interventions'][0]['released_hours_in_period']:.0f} modelled bed-hours. The combined base scenario releases {f['released_hours_month']:.0f} hours/month; only 50% is assumed reusable. After specialty-specific length-of-stay, demand and staffing limits, this equals {f['additional_case_equivalents_month']:.1f} additional case equivalents/month."),
          p("The downside changes the decision","CaseH"),
          table(["Scenario","Net contribution / month","Year-one net benefit"],[[name,lakh(v['financial']['net_incremental_contribution_month_inr']),lakh(v['financial']['year_one_net_benefit_inr'])] for name,v in r['scenarios'].items()],[113,203,203]),
          p("Year one includes INR 90,000 setup, INR 35,000/month recurring cost and a 9.5-month equivalent benefit ramp. No added demand produces INR 35,000/month loss. Losing INR 200 of contribution per released bed-hour reverses the base case to a monthly loss. No cash savings from staff cuts are assumed.","CaseSmall"),
          p("Proposed 90-day delivery","CaseH"),
          table(["Days 1-30","Days 31-60","Days 61-90"],[["Operations lead: validate timestamps, map dependencies and confirm demand/cost inputs.","Ward, pharmacy and billing leads: test shared discharge list and coordinated preparation; review exceptions daily.","COO/CFO with clinical lead: compare matched cohorts, test economic assumptions and decide scale, revise or stop."]],[173,173,173]),
          p("Conditions for expansion","CaseH"),
          p("Demonstrate a sustained improvement in actual mean and P90 administrative time; verify reusable capacity and demand; confirm positive economics after contract-specific billing losses; obtain clinical sign-off with no concerning change in safety, instructions completion or staff workload. Numeric targets require an observed baseline."),
          p("Limitations: no bed-allocation simulation, actual demand validation or observed intervention effects. Synthetic bottlenecks are intentionally generated. Sources support workflow relevance only; all numbers are assumptions. Full method, source links and reproducible tests accompany the repository.","CaseSmall")]
    pdf(out/"Executive_Memo.pdf",memo)

    story=[p("INDEPENDENT HEALTHCARE CONSULTING CASE","CaseSmall"),p("Hospital Discharge Flow","CaseTitle"),
           p("From administrative delay to a testable capacity and financial business case"),
           p("Prepared for Sunny Manchanda, MDS, MBA | 11 December 2026","CaseSmall"),
           p("<b>Fully synthetic data.</b> No client engagement, KPMG endorsement or realised operating improvement is claimed."),
           p("The management question","CaseH"),p("Which post-clearance delays should a fictional private hospital address first, and when would faster bed availability create financial value?"),
           charts_by_name['discharge_time'],
           p("Interpretation","CaseH"),p(f"The synthetic baseline has mean clearance-to-exit time of {b['mean_exit_hours']:.2f} hours and P90 of {b['p90_exit_hours']:.2f} hours. Base assumptions reduce the mean by {reduction:.1f}%. This demonstrates the model's response to prescribed reductions; it does not estimate real intervention effectiveness."),
           table(["Payment category","Cases","Mean exit (h)","P90 exit (h)"],[[name,v['records'],f"{v['mean_exit_hours']:.2f}",f"{v['p90_exit_hours']:.2f}"] for name,v in r['by_payer'].items()],[175,85,125,134]),
           p("Data scope: 600 cases cleared during a fictional 30-day month. A clearance cohort is not a census; occupancy, utilisation and clinical length-of-stay reductions are not inferred.","CaseSmall"),
           PageBreak(),p("Diagnose the constraint","CaseTitle"),
           p("Summary preparation and pharmacy/billing work can overlap. Readiness uses the later completion, then adds insurer processing, exit arrangements and bed turnaround. This prevents double-counting simultaneous waiting."),
           charts_by_name['intervention_effects'],
           p("The intervention hypothesis","CaseH"),
           table(["Lever","Base assumed effect","Proposed owner"],[["Earlier billing preparation","40% less billing queue time","Billing lead"],["Pharmacy coordination","30% less pharmacy queue time","Pharmacy lead"],["Insurer-document prechecks","50% less query-resolution time","TPA / insurance desk"],["Exit and cleaning coordination","20% less queue time in each","Ward and housekeeping leads"]],[200,185,134]),
           p("Mandatory clinical clearance, summary work, reconciliation, insurer review and cleaning duration remain unchanged. Individual lever benefits must not be added: overlapping branches can change the binding constraint.","CaseSmall"),
           p("The analysis does not prove root causes","CaseH"),p("The data generator intentionally creates queues. In practice, process observation and staff interviews must distinguish missing documentation, demand peaks, staffing shortages, handoff failures and policy constraints before a solution is chosen."),
           PageBreak(),p("Price the opportunity carefully","CaseTitle"),
           p("Released hours are multiplied by a reuse factor, divided by incremental-case bed-hours and capped by demand and staffing in each specialty. The model does not assume all freed hours can be sold."),
           table(["Specialty","Released hours","Added case equivalents","Gross contribution"],[[v['specialty'],f"{v['released_hours_month']:.0f}",f"{v['additional_case_equivalents_month']:.2f}",lakh(v['incremental_contribution_month_inr'])] for v in f['detail']],[160,100,119,140]),
           p(f"Base monthly bridge: {money(f['gross_incremental_contribution_month_inr'])} incremental contribution before program cost - INR 35,000 recurring cost = {money(f['net_incremental_contribution_month_inr'])} net contribution. The base case assumes no foregone billed-stay contribution.","CaseBody"),
           charts_by_name['year_one_benefit'],
           p("The conservative case fails the first-year investment test","CaseH"),
           p(f"The base case reaches cumulative payback in month {f['payback_month_within_year_one']} under the stated ramp. The conservative case does not recover setup and operating costs within year one. At base process effects, INR 200 foregone contribution per recovered hour changes monthly net benefit to {money(r['billing_sensitivity'][-1]['net_monthly_contribution_inr'])}."),
           p("Not a valuation or full cash-flow model: excludes tax, financing, working capital, collections timing, inflation and wider overhead allocations. Annual steady-state contribution is distinct from first-year benefit. Fractional case equivalents are planning units.","CaseSmall"),
           PageBreak(),p("Pilot, measure, then decide","CaseTitle"),charts_by_name['demand_reuse_sensitivity'],
           p("Proposed decision gates","CaseH"),
           table(["Stage","Evidence required","Decision"],[["Baseline: days 1-30","Observed dependency map; timestamp audit; contemporaneous admission demand; specialty marginal economics.","Confirm scope and set numeric pilot targets."],["Pilot: days 31-60","Matched ward/shift/payment cohorts; weekly mean/P90; documentation completeness; staff effort; clinical exceptions.","Adapt workflow without weakening clinical checks."],["Review: days 61-90","Real capacity reuse, demand and contract-specific billing effect; implementation cost; clinical and staff feedback.","Scale only if evidence supports clinical, operational and economic criteria."]],[110,290,119]),
           p("Evidence and reproducibility","CaseH"),p("Core model and 20 unit tests run with Python's standard library. Included: synthetic CSV, editable configuration, executed notebook, numerical outputs, source register and methodology. No API key, model training or confidential data is required."),
           p("Context sources","CaseH"),
           p('KPMG India: <link href="https://kpmg.com/in/en/services/advisory/consulting/government-and-public-services/health-human-and-social-services.html" color="#007F7A">Health, Human and Social Services</link>; KPMG global: <link href="https://kpmg.com/xx/en/what-we-do/industries/healthcare/operational-excellence-in-healthcare.html" color="#007F7A">Operational excellence in healthcare</link>; MoHFW: operational guidelines on improving patient care, printed page 36. Full URLs and scope notes are in docs/SOURCES.md. These sources do not validate any numerical assumption.',"CaseSmall")]
    pdf(out/"Hospital_Discharge_Case_Study.pdf",story)
    build_notebook()

    readme=f'''# Hospital Discharge Flow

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

600 synthetic discharges across three specialties and a 30-day clearance cohort. Baseline mean clearance-to-exit is **{b['mean_exit_hours']:.2f} hours**. The base scenario is **{base['process']['mean_exit_hours']:.2f} hours**, a **{reduction:.1f}% modelled reduction**.

| Scenario | Mean clearance-to-exit | Net contribution/month | Year-one net benefit |
| --- | ---: | ---: | ---: |
'''
    for name,item in r['scenarios'].items():
        readme+=f"| {name} | {item['process']['mean_exit_hours']:.2f} h | {money(item['financial']['net_incremental_contribution_month_inr'])} | {money(item['financial']['year_one_net_benefit_inr'])} |\n"
    readme+=f'''
The base scenario releases **{f['released_hours_month']:.0f} bed-hours/month** before a 50% reuse discount. Specialty-specific length of stay, unmet demand and staffing caps reduce this to **{f['additional_case_equivalents_month']:.2f} additional case equivalents/month**. Case equivalents are a planning proxy, not a forecast of actual admitted patients.

Year-one benefit includes INR 90,000 setup, INR 35,000 recurring monthly cost and a phased benefit ramp. Contribution is net of incremental clinical costs; it is not revenue or hospital EBITDA. The base result assumes no lost billed-stay contribution.

**Stress tests:** no additional demand produces a loss of INR 35,000/month. Foregone contribution of INR 200 per released bed-hour reverses the base case to a loss of {money(abs(r['billing_sensitivity'][-1]['net_monthly_contribution_inr']))}/month. Scenario bounds are assumptions, not statistical confidence intervals.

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
'''
    (ROOT/'README.md').write_text(readme,encoding='utf-8')
    (out/'environment.json').write_text(json.dumps({"python":sys.version.split()[0],"reportlab":__import__('reportlab').Version,"core_dependencies":"Python standard library","notebook_execution":"Python cell execution with captured stdout; no Jupyter kernel required"},indent=2),encoding='utf-8')
    test=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,capture_output=True,text=True)
    (out/'validation.txt').write_text(test.stdout+test.stderr,encoding='utf-8')
    if test.returncode:
        raise RuntimeError("Validation failed; do not publish")
    print("Built executive memo, case study, four charts, notebook and README; tests passed.")


if __name__=='__main__':
    build()
