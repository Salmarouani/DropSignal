# GenHacks submission guide — DropSignal
**Recommended track:** Healthcare & Environmental. Python/AI is central but primary impact water conservation.

## Project page draft (edit in your own words)
**Inspiration:** When irrigation water use rises, a farmer needs to know whether a pipe leak, failing valve or schedule is responsible, and whether delaying inspection wastes significant water.

**What it does:** DropSignal displays an interactive simulated farm network, classifies abnormal branch telemetry with trained machine learning, localizes the probable affected branch and projects avoidable water volume/cost under alternative intervention delays. Independent fault injection lets judges test the service.

**How we built it:** Python, NumPy, Pandas, scikit-learn Random Forest and Isolation Forest, FastAPI, SQLite and lightweight browser UI. Synthetic fault episodes use historical NASA POWER temperature context. Episode-level split prevents neighboring time observations from leaking into holdout. Labeled pipe faults are simulated.

**What we learned:** Domain-informed features, grouped evaluation, model uncertainty, REST APIs, provenance, and why simulation performance is not field validation.

**Next:** Calibrate hydraulic simulation, evaluate on measured farm fault events, integrate sensors via authenticated gateway, pilot with cooperatives.

**Business hypothesis:** Farms and cooperatives are potential early customers. Eventually software subscription or integration with irrigation installers. Demonstrate estimated avoided water cost and validate willingness to pay with interviews. No commercial claims validated.

## Demo video (maximum 3 minutes)
| Time | Narration / action |
|---|---|
| 0:00–0:20 | Problem: farm consumption rises but farmer cannot tell whether pipe leaks or schedule is wrong. |
| 0:20–0:40 | Explain reservoir, pump, branches and sensors. Show normal readings. |
| 0:40–1:05 | Inject high-severity pipe leakage in Zone B. Show result, highlighted branch, pressure/flow evidence and separate simulator truth. |
| 1:05–1:30 | Adjust delay/tariff, compare projected volume/cost. Simulate repair and show recovery. |
| 1:30–1:50 | Inject stuck valve or restriction; show distinction and incident log. |
| 1:50–2:25 | Model lab: actual grouped holdout, confusion matrix, model features. NASA climate is environmental context; hydraulic readings and fault labels are simulated. |
| 2:25–2:50 | Explain technical feasibility, business hypothesis, limitations and pilot plan. |
| 2:50–3:00 | Closing: “Every drop has a signal. DropSignal helps farmers reason about the next intervention.” |

Use reset before filming. Use 65–85% severity. If confidence low, explain abstention.

## Submission checklist
- [ ] Confirm professor's AI-help, attribution and team-contribution rules. Explain each module.
- [ ] Public GitHub repo: source, README, docs, provenance, model, license review. No runtime DB or credentials.
- [ ] Reproduce on both teammates' computers; perform browser walkthrough; record actual demo.
- [ ] Add all teammates on Devpost.
- [ ] Project page, code URL, YouTube/Vimeo embedding enabled demo <=3 minutes, track.
- [ ] Submit before **Dec 26, 2026, 22:00 GMT+0**, according to supplied brief. Aim day before.

## Team split
Person 1: data, model, evaluation, explainability, data validation. Person 2: API, DB, dashboard, testing, deployment/video. Review each other's code and use Git. Truthfully represent contributions.
