"""Build a realistic API state fixture for the dependency-free JS logic smoke test."""
import tempfile,os,json,sys
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from dropsignal.api import app
with tempfile.TemporaryDirectory() as d:
    os.environ["DROPSIGNAL_DB"]=d+"/test.db"
    with TestClient(app) as client:
        base="/api/session/"+str(uuid4())
        normal=client.get(base).json()
        leak=client.post(base+"/incident",json={"zone":"B","fault":"leak","severity":.85}).json()
        repaired=client.post(base+"/repair",json={"zone":"B"}).json()
        metrics=client.get("/api/model").json()
        Path(sys.argv[1]).write_text(json.dumps({"normal":normal,"leak":leak,"repaired":repaired,"metrics":metrics}))
