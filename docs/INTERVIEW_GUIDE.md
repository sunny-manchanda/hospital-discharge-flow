# Explain and defend the case

This guide is for preparation. Discuss the case as a synthetic analytical project, not a delivered hospital transformation. Review the code and assumptions yourself before claiming mastery.

## A 60-second explanation

"I developed an AI-assisted Python case study to examine administrative discharge delays in a fictional private hospital. I used 600 clearly labelled synthetic cases and modelled the dependency between summary preparation, pharmacy reconciliation, billing, insurance and bed turnaround. The key modelling choice was to avoid adding tasks that happen in parallel. I then translated released hours into additional case equivalents, constrained by specialty demand, staffing and length of stay. The base scenario reduced mean clearance-to-exit time from 6.21 to 4.71 hours, but those are modelled effects, not observed improvements. The conservative case lost money in year one, so my recommendation was a bounded pilot with economic and clinical decision gates."

## Questions a consulting interviewer may ask

**Why did you choose this problem?**

It connects patient experience, operational flow and hospital economics. It also lets me apply my healthcare delivery and consulting background to a concrete management decision. Public KPMG and MoHFW material supports the relevance of discharge coordination; it does not supply the numerical assumptions.

**What was the most important modelling decision?**

Summary and pharmacy/billing happen partly in parallel. Documents become ready at the later completion time. Summing every wait would overstate baseline delay and the potential benefit.

**Why not build another AI model?**

This question needs transparent process and business-case calculations. A language model is not needed to calculate time or contribution. AI assistance supported development; the analysis itself is deterministic and requires no model API.

**Is a 24.1% reduction credible?**

It is an internally consistent response to specified synthetic assumptions. It is not evidence of achievable real-world performance. A pilot would test whether the assumed queue reductions actually occur.

**Why are 961 released hours only about six additional cases?**

Only half are assumed usable; remaining hours are divided by each specialty's full bed-hours per additional case, then constrained by unmet demand and staffed capacity. These are planning equivalents, not actual patient counts.

**What could invalidate the financial case?**

No additional demand, hours released at the wrong times, unavailable staff or equipment, lower margins, higher coordination cost or lost bed-day billing. The model explicitly tests demand, reuse and foregone contribution. It does not simulate timestamp-level bed matching.

**Why is the conservative year-one result negative despite positive monthly contribution?**

Monthly contribution is a steady-state measure. Year one includes setup spending, recurring costs throughout the year and a gradual benefit ramp. This difference is why a pilot recommendation is more defensible than immediate scale-up.

**How would you validate the project at a real hospital?**

Observe workflows, audit event timestamps, interview staff, segment actual queues, confirm payer contracts and marginal costs, and match freed beds to real admission demand. Compare matched ward/shift/payment cohorts in the pilot. Clinical leadership must retain discharge authority.

**What is your personal contribution?**

Describe only the parts you actually reviewed, changed and can explain. It is appropriate to say the project was developed with AI coding assistance. Demonstrate ownership by modifying an assumption, explaining the decision impact and reproducing the checks.

## A 20-minute ownership exercise

1. Read the one-page memo and the dependency graph (5 minutes).
2. Run `python model.py` and the test command (3 minutes).
3. Explain the max(summary, pharmacy + billing) operation using the hand-calculated test fixture (4 minutes).
4. Set the base `capacity_realisation` to 0.25, rerun the model, and explain why contribution changes. Restore it to 0.5 before rebuilding the published report (4 minutes).
5. Explain a case where a faster process is worthwhile for experience but does not create revenue (4 minutes).

If you change the saved assumptions, rerun the report builder and tests before publishing updated results.
