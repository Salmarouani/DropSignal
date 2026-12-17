# Data strategy and model provenance

## Actually included
- **NASA POWER daily API:** raw 2024 JSON retrieved 2026-12-17 at 31.6° N, 7.1° W (representative grid point; not a surveyed farm). Header identifies MERRA2; T2M °C, PRECTOTCORR mm/day. Raw source preserved in data/nasa_power_marrakech_2024.json; data/weather_context.csv is a 366-day normalized extract. Generator samples daily temperature from this series; small illustrative demand multiplier uses it. Precipitation retained but not used by model. Satellite/reanalysis-derived climate product, not actual farm leak sensor data.
- data/simulated_training.csv.gz: 28,800 generated rows with fault labels, episode IDs, step, zone and weather date. All hydraulic, moisture, valve, schedule and fault-label columns synthetic.
- data/normalized_training_example.csv: 15 synthetic sample rows illustrating schema, not enough to train.
- artifacts/model.joblib, metrics.json: trained on default dataset. Metrics computed on 150 unseen scenario groups, not actual farms.

Official request:
https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M,PRECTOTCORR&community=AG&longitude=-7.1&latitude=31.6&start=20240101&end=20241231&format=JSON

Docs: https://power.larc.nasa.gov/docs/services/api/temporal/daily/
Acknowledgment: NASA Langley Research Center POWER Project; MERRA-2 meteorological data. Review NASA POWER citation/usage guidance before public distribution.

## Real datasets to investigate

| Source | Observation type | How DropSignal could use it | Gap |
|---|---|---|---|
| Hendrickx et al., KU Leuven RDR, Soil moisture measurements and field data from agricultural fields in Flanders (2021–2023), [10.48804/FQAAAM](https://doi.org/10.48804/FQAAAM) | Measured soil moisture across 18 cropping cycles, irrigation/crop/soil/weather | Validate soil and irrigation dynamics; contextual demand calibration | No labeled pipe, valve or blockage faults; climate differs. Metadata verified; download attempt returned HTTP 429. Not bundled. |
| Aghashahi, Sela & Banks (2022), [10.17632/xw44wv2g88.2](https://doi.org/10.17632/xw44wv2g88.2) | Physical laboratory pipe testbed, 280 30-second signals with induced leak/no-leak conditions; dynamic pressure, acoustics, acceleration | Separate binary signal-based classifier or independent benchmark with matched sensors | Different network, sampling rate and sensor types; not direct five-class schema. Not bundled. |
| [BattLeDIM 2020](https://battledim.ucy.ac.cy/?page_id=33) | L-Town simulated SCADA based on real Cyprus distribution network; flow, pressure, leak reports | Leak localization benchmark with separate train/evaluation periods | Realistic simulation, not real agricultural faults; no matched moisture/valve inputs. Not bundled. |
| Vrachimis et al., [LeakDB](https://doi.org/10.5281/zenodo.13985057) | Artificial hydraulic leakage scenarios across networks | Additional synthetic domain variations | 13.9 GB listed release; not real observations or a direct farm schema. Not bundled. |

Do not merge raw sources as if all columns and labels represented the same physical conditions. Use real climate/soil data for contextual calibration, physical pipe testbed data for separate compatible binary benchmark, and actual labeled farm telemetry for the five-class model. Review licenses/attribution requirements before redistribution.

## Normalized supervised data contract

Each row is one zone observation. Trainer requires at least five independent groups per class, with a grouped holdout containing every class. More independent farms/events recommended.

| Column | Meaning / units |
|---|---|
| episode_id | Group by incident or independent operation period; never split consecutive samples between train/test. Prefer farm/site grouping for generalization. |
| label | normal, leak, blockage, stuck_valve, overwatering, confirmed by inspection/work orders or explicit simulation |
| flow_lpm | Observed metered flow, L/min |
| pressure_bar | Branch pressure, bar |
| source_pressure_bar | Upstream pressure, bar |
| valve_command | 0/1 |
| valve_feedback | Observed opening fraction, 0–1 |
| scheduled_flow_lpm | Expected flow given irrigation plan, L/min |
| recommended_flow_lpm | Independently estimated needed flow while operating, L/min; zero when intended off |
| moisture_pct | Soil volumetric moisture, 0–100% |
| target_moisture_pct | Site-specific crop/soil target, percent |
| temperature_c | Air temperature, °C |
| nominal_flow_lpm | Calibrated branch capacity, L/min |
| zone / step / timestamp | Optional audit metadata; excluded from inference |

Convert units (1 L/s = 60 L/min; 100 kPa = 1 bar), align timestamps, check missingness, preserve labels. Scheduled/recommended flow must be available independently of fault knowledge. Never use future repair logs as features. Unlabeled measurements can calibrate normal behavior but cannot train all supervised classes.

## Real-data experiment
1. Ask a cooperative for flow, pressure, valve and moisture telemetry with permission during normal and confirmed fault periods.
2. Document sensor placement/sampling/ranges, confirm labels through independent inspection, de-identify farm IDs.
3. Use early/site-separated periods to train and reserve later/other farm data for testing.
4. Build normalized CSV and run train.py --csv ... --provenance ... --output artifacts_real. Evaluate independently with evaluate.py. For only leak/no-leak labels, use separate binary classifier; included five-class training intentionally rejects incomplete coverage.
5. Report per-class precision, recall, macro F1, false alarms per operating day, detection delay and zone localization. Calibrate confidence using measured data.

## Limitations
Synthetic classes are strongly differentiated by generator assumptions; high internal F1 potentially optimistic. Weather days may be reused across separate simulated episodes, not temporal climate validation. Real pressure dynamics and sensor noise are more complicated. No real farm fault validation, no claim of actual savings.
