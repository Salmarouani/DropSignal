# DropSignal — Farm intelligence
**Every drop has a signal.** Python-first environmental hackathon MVP.

DropSignal models a representative four-zone farm, reads virtual irrigation telemetry, classifies likely faults, localizes the affected branch and estimates potential water savings from timely intervention. Inject failures, observe model predictions independently of the simulator's ground truth, compare repair scenarios and export telemetry. No IoT hardware, paid API, cloud account or GPU required.

**Important:** this is a simulated decision-support prototype, not an engineering-grade hydraulic solver, verified water savings calculator or connected/agronomic control system. Do not use to automate real farm valves. Training uses synthetic fault telemetry/labels plus public historical NASA POWER temperature context. No actual farm fault measurements have been used.

## Quickstart — Windows (PowerShell)

1. Extract the ZIP, open the folder containing run.py in a terminal, PyCharm or VS Code.
2. Use **Python 3.12**. You do not need Docker.
3. Run:

    py -3.12 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\.venv\Scripts\python.exe run.py

Open **http://127.0.0.1:8000**. Leave the terminal running; Ctrl+C stops the service. Alternatively, double-click start_windows.bat (uses the same commands). The explicit virtual environment interpreter path avoids PowerShell execution-policy problems. If py -3.12 is unavailable, install Python 3.12 or use the full path to an installed 3.12 executable.

### macOS / Linux

    python3.12 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python run.py

### Docker
With Docker running, from the project root:

    docker compose up --build

Open http://127.0.0.1:8000. Stop with docker compose down. A Docker named volume persists the runtime's SQLite database. The image was not built/tested in the packaging environment.

## Run the demo
1. Overview starts with a healthy simulated farm. Click **Zone B** to inspect flow, pressure, moisture and valve telemetry.
2. Select **Test a fault**. Choose Zone B, pipe leakage, 65–85% severity. Select **Inject fault**. A virtual sample is generated, an actual trained Python model classifies it and the map highlights the affected zone.
3. Examine diagnostics and evidence, then adjust the what-if delay, water tariff and operating hours. These are adjustable illustrative inputs, not actual Moroccan tariffs.
4. Select **Simulate intervention in selected zone**; it clears the injected fault and draws a new reading.
5. Open **Incident log** to see ML state changes. **Model lab** shows actual held-out evaluation, confusion matrix and features. Export CSV for analysis in Pandas.
6. Inject restricted flow, stuck-open valves or excess irrigation too, even across different zones. Run simulation continuously or click +5 min. **Reset demo** clears your session's history and faults.

Fault labels aren't passed to the classifier. A low-confidence diagnosis or unusual model output may be flagged for inspection.

## Architecture

![Farm architecture](docs/farm_architecture.png)

![Service architecture](docs/service_architecture.png)

| Layer | Implementation |
|---|---|
| Virtual network | Python, NumPy; physics-inspired scenario generator |
| Sensor inputs / API | FastAPI, Pydantic, Uvicorn; REST JSON, OpenAPI |
| ML | Pandas + scikit-learn Random Forest (5 classes) & Isolation Forest (normal patterns) |
| Storage | SQLite: sessions, readings, events |
| Web UI | HTML/CSS/JavaScript, Canvas network and flow graph |
| Deployment | Local Python server or supplied Docker and Compose files |

[Architecture](docs/ARCHITECTURE.md) · [Data contract](docs/DATA.md) · [Hackathon demo](docs/HACKATHON.md) · [Validation](docs/VALIDATION.md)

## Training and data
A real trained model and its metrics are bundled in artifacts/. **No training is required before running the app.** All default training files are bundled, so retraining works offline after installing packages.

    python train.py

This regenerates 28,800 hydraulic observations (600 episodes; four zones, 12 steps each) using bundled 2024 NASA POWER temperature context, trains the classifier and anomaly model, and stores a compressed CSV, models and evaluation metrics. The exact dataset and results are included. Weather date is metadata, not an inference feature. Sensor readings and fault labels are synthetic.

For fully synthetic weather: python train.py --synthetic-weather

For **compatible actual recorded and labeled data**:

    python train.py --csv my_labeled_telemetry.csv --provenance "Dataset name/version; source; measured/derived columns" --output artifacts_real
    python evaluate.py independent_labeled_telemetry.csv --model artifacts_real/model.joblib

This separate model folder prevents overwriting the demo model. To serve it, set DROPSIGNAL_ARTIFACTS to its directory before running run.py. Follow [DATA.md](docs/DATA.md). Raw public benchmarks require adaptation and may not contain all sensor fields or classes.

Optional weather download (network required):

    python normalize_weather.py --fetch --lat 31.6 --lon -7.1 --start 20240101 --end 20241231

This overwrites the named source/output locations by default; specify --source and --output to preserve the bundled data when choosing different coordinates.

## API
Visit http://127.0.0.1:8000/docs to interact with the OpenAPI explorer. POST /api/predict accepts one normalized observation and returns diagnosis, independent anomaly score, estimated excess/shortage, probabilities, evidence and action.

Sample JSON:

    {
      "flow_lpm": 44, "pressure_bar": 1.9, "source_pressure_bar": 3.1,
      "valve_command": 1, "valve_feedback": 0.98,
      "scheduled_flow_lpm": 26, "recommended_flow_lpm": 26,
      "moisture_pct": 30, "target_moisture_pct": 32,
      "temperature_c": 26, "nominal_flow_lpm": 26
    }

## Tests

    python -m pip install -r requirements-dev.txt
    python -m unittest discover -s tests -p 'test_*.py' -v
    node --check static/app.js

Optional browser check: install Playwright's browser (python -m playwright install chromium), start the service locally, then run python tests/browser_check.py from project root. It saves screenshots under docs/.

Optional frontend logic smoke test (requires Node.js):

    python tests/frontend_fixture.py fixture.json
    node tests/frontend_logic_check.cjs fixture.json

This uses real API JSON and a DOM/canvas stub, not browser rendering. Remove fixture.json afterward.

## Project layout

    dropsignal/
    ├── dropsignal/
    │   ├── farm.py             # topology + virtual sensor readings
    │   ├── model.py            # features, training, grouped split, inference
    │   ├── store.py            # SQLite + scenario orchestration
    │   └── api.py              # REST service and frontend serving
    ├── static/                 # browser dashboard
    ├── data/                   # raw climate JSON, normalized CSV, synthetic training data
    ├── artifacts/              # trained model (trusted local file), actual metrics
    ├── docs/                   # architecture, data, validation and pitch
    ├── tests/                  # backend and optional browser tests
    ├── train.py                # synthetic or compatible labeled CSV training
    ├── evaluate.py             # independent labeled CSV evaluation
    ├── normalize_weather.py    # weather adapter
    ├── run.py                  # server entry
    ├── Dockerfile, compose.yaml
    └── start_windows.bat

SQLite creates data/dropsignal.db at runtime (not bundled); override with DROPSIGNAL_DB. Sessions are random browser IDs, not authenticated accounts. This is a local MVP. For public hosting use a single worker, persistent storage, HTTPS, authentication, rate limiting, retention and authorization before exposing real data. Do not upload untrusted Joblib artifacts. No public deployment, GitHub push or Devpost submission has been made.
