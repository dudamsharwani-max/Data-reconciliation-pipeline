# Demo Walkthrough Script (~2.5 minutes)

Record this as a screen-share walkthrough: terminal for the pipeline run, browser for the dashboard and review tool.

---

**[0:00–0:20] The problem**

"Companies often run three systems that describe the same customers and orders but were never designed to agree with each other — an ERP system, a CRM, and a manual spreadsheet ops team keeps. Different IDs, inconsistent name spelling, and even different words for the same order status. I built a pipeline that reconciles all three into one trusted dataset — and instead of just claiming it works, I scored it against hidden ground truth."

**[0:20–0:50] Run the pipeline (terminal)**

"Here's the whole thing running end to end." *(run `generate_data.py`, `reconcile.py`, `score.py`)*

"It generates the messy synthetic data, matches customers first by exact email, then falls back to fuzzy name matching for the roughly 7% of records with no shared identifier, and merges everything with documented source-precedence rules — ERP wins on contact fields because it's the audited finance system of record. 98.8% of records resolve automatically. Everything else — instead of guessing — gets routed to a review queue."

**[0:50–1:20] The dashboard (browser: dashboard/index.html)**

"This is the trust dashboard — one static HTML file, no server. Up top, the core numbers: 595 canonical customers, 1,424 reconciled orders. This banner is the important part — it states exactly how many records were flagged rather than silently resolved. And here's the fuzzy-match precision and recall, scored against ground truth I generated but hid from the pipeline itself — 98.5 to 100% depending on the source."

**[1:20–1:50] The review tool — a concrete near-miss (browser: review_tool/index.html)**

"This is the human-in-the-loop step. Here's a real example from this run: a CRM contact named 'Steven Spencer' fuzzy-matched to an ERP customer named 'Steven Decker' at an 81.5% similarity score — same first name, completely different last name. My auto-accept threshold is 90, so this correctly did NOT get linked automatically — it landed here, in review, where a human decides. That's the threshold doing exactly its job."

**[1:50–2:15] Did it generalize, or did I get lucky?**

"I didn't just trust the numbers from one run. I stress-tested the whole pipeline against 5 more random seeds — auto-resolution rate stayed in a tight 97–98% band, fuzzy precision stayed 98.5–100%. Also caught and fixed a bug in my own scoring logic along the way — my first pass at precision measurement was wrong, and I documented that too, because that's a more honest story than a clean number with no process behind it."

**[2:15–2:30] Close**

"Everything here — the generator, the pipeline, the scoring, the dashboard, the review tool — is in this repo and reruns from scratch in about 30 seconds. Links to the code and the full write-up are below."

---

**Recording notes:** keep the terminal font large enough to read on a recorded video; pause 1–2 seconds on the dashboard's trust banner and the Steven Spencer/Decker card specifically — those two moments are what make this demo different from "I built a script that cleans data."
