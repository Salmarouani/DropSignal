# Architecture

## Farm design
**Atlas Demo Farm** is fictional and represents a Moroccan small agricultural operation, approximately 2.3 hectares. Values are illustrative, not professionally designed.

| Branch | Crop | Area | Nominal flow | Target moisture | Branch length |
| --- | --- | ---: | ---: | ---: | ---: |
| A | Olives | 0.8 ha | 32 L/min | 24% | 95 m |
| B | Tomatoes | 0.5 ha | 26 L/min | 32% | 70 m |
| C | Citrus | 0.7 ha | 30 L/min | 27% | 85 m |
| D | Greenhouse | 0.3 ha | 18 L/min | 35% | 55 m |

Reservoir -> pump -> filter -> main manifold -> separate branches -> valves and drip lines. Source pressure is measured upstream; metered branch flow includes downstream leaks; the branch pressure sensor is upstream of downstream restrictions. Each branch also has valve command, valve-position feedback, moisture target, soil moisture and schedule. The topology is displayed graphically on the dashboard. Pump/filter are schematic; the simulator does not solve pump curves, full conservation equations, reservoir levels or coupled network pressure. One independent surrogate per branch plus shared supply pressure demonstrates the approach, not hydraulic design.

![Topology](farm_architecture.png)

## Runtime

![Architecture](service_architecture.png)

1. Browser requests UUID demo session. API initializes SQLite and 12 prior 5-minute virtual samples.
2. User injects one fault per zone; different zones may have simultaneous incidents. Injection affects simulator output only.
3. At each step Python samples shared source pressure, temperature and branch readings. Simplified thermal demand proxy and pressure scaling affect scheduled/recommended flow; Gaussian noise is added.
4. Pandas computes relative flow, residual, excess schedule ratio, pressure loss, valve mismatch, soil moisture delta and temperature. No label, zone ID, fault severity or weather date is included.
5. Random Forest predicts normal, leak, blockage, stuck valve or overwatering. Isolation Forest trained only on normal records generates independent unusual-pattern score. Confidence policy may abstain.
6. Python estimates avoidable excess for leak, stuck valve, excess irrigation, or unmet scheduled flow for blockage. Evidence strings are measured residuals, not causal proofs or SHAP.
7. SQLite stores observations, predictions and simulated truth for audit and model state changes. Browser renders latest readings and last 48 ticks, zone colors, and what-if estimate.
8. Simulated repair clears the injected fault and generates a new sample; no actual equipment is controlled.

## Data model

| Table | Key | Fields |
| --- | --- | --- |
| sessions | id | JSON state: tick, RNG seed, injected faults, previous diagnoses |
| readings | session_id + tick + zone | Observed telemetry JSON, prediction JSON, simulated truth |
| events | autoincrement id | session_id, tick, zone, label, message |

Foreign keys, per-operation transactions and process lock ensure consistent local simulation mutations. Sessions remain until reset. Reset deletes session with cascaded records and creates a fresh state. No multi-tenant authentication or retention policy.

## API routes

| Method | Route | Purpose |
| --- | --- | --- |
| GET | / | Browser dashboard |
| GET | /api/health | Model health |
| GET | /api/model | Provenance and evaluation |
| GET | /api/session/{uuid} | Initialize or get virtual farm |
| POST | /api/session/{uuid}/step | Advance 1–12 virtual steps |
| POST | /api/session/{uuid}/incident | Inject zone, type, severity |
| POST | /api/session/{uuid}/repair | Clear selected fault, step |
| POST | /api/session/{uuid}/reset | Reset session |
| GET | /api/session/{uuid}/export.csv | Export observation history |
| POST | /api/predict | Stateless normalized measurement prediction |
| GET | /docs | Interactive OpenAPI |

## Training vs serving
A grouped episode split fits models on 450 episodes and evaluates on 150 unseen simulated episodes. Avoids overlapping neighboring samples but not domain shift: all episodes share simulation equations. A trusted trained local model loads once at server startup. No automatic retraining. Measured telemetry needs sensor placement and units mapping, schedule/target estimation, training/calibration and independent test farms. POST /api/predict allows a future gateway to use model without simulator; no live gateway exists.

## Intervention formula
Leak prediction: max(0, metered flow − scheduled flow).
Stuck valve/excess irrigation: max(0, metered flow − recommended flow).
Blockage: unmet flow = max(0, scheduled flow − metered flow), not savings.
Normal or uncertain: zero estimated avoidable flow (unknown loss is not proven zero).

Avoidable volume (m³) = sum of predicted excess L/min × 60 × operating hours/day × days / 1,000.
Avoidable water cost (MAD) = volume × user-entered tariff.
Estimates assume constant excess flow during operation, successful intervention and no repair costs; not field-validated forecasts.

## Production roadmap
Calibrated hydraulic model (e.g., EPANET/WNTR where suitable), gateway ingest/replay, sensor-quality checks, validated weather/crop-demand model, alert deduplication, authenticated organizations/farms and RBAC, message queue, PostgreSQL/time-series storage, observability, backups/retention, HTTPS/rate limits and measured evaluation. Do not remotely operate valves using prototype output.
