# Validation report

## Executed checks
- Python training: 28,800 observations / 600 simulated episodes with historical NASA POWER temperature context. Actual metrics in artifacts/metrics.json.
- 12 unit/integration tests passed with FastAPI TestClient and temporary SQLite, including static assets, OpenAPI, model health, four fault types, simulated repair, session isolation, persistence, grouped metrics, CSV export, input validation.
- JavaScript syntax checked using Node.
- Uvicorn service startup observed.

## Pending checks
Packaging environment lacked a working Chromium executable; downloading Chromium denied HTTP 403. Full browser layout, interaction and screenshot verification not completed. Optional Playwright test for teammates to run. Docker build and remote deployment not verified.

## Scope
Synthetic benchmark metrics not real-world accuracy. Simplified hydraulic surrogate, not WNTR/EPANET. Confidence not calibrated. Demo data only, no user authentication, physical sensor/actuation, agronomic or commercial validation. No GitHub or Devpost submission.

Additional executed checks: Node DOM/canvas-stub logic test using actual API responses for normal → leakage → repaired states, priorities, savings and model metrics; independent evaluation CLI smoke test on 400 newly generated rows (synthetic, not real-world validation). To rerun frontend test from project root:
    python tests/frontend_fixture.py fixture.json
    node tests/frontend_logic_check.cjs fixture.json
Remove fixture.json afterward.
