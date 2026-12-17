import os,tempfile,unittest,uuid,csv,io,json
from pathlib import Path
from fastapi.testclient import TestClient
from dropsignal.api import app
from dropsignal.model import Engine,features,generate,validate_dataset
from dropsignal.farm import ZONES,reading,TELEMETRY
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]

class MVPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.old_db=os.environ.get("DROPSIGNAL_DB")
        os.environ["DROPSIGNAL_DB"]=str(Path(cls.temp.name)/"test.db")
        cls.client=TestClient(app);cls.client.__enter__()
    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None,None,None);cls.temp.cleanup()
        if cls.old_db is None: os.environ.pop("DROPSIGNAL_DB",None)
        else:os.environ["DROPSIGNAL_DB"]=cls.old_db
    def new(self):
        root="/api/session/"+str(uuid.uuid4())
        r=self.client.get(root);self.assertEqual(r.status_code,200)
        return root,r.json()
    def test_health_and_assets(self):
        self.assertEqual(self.client.get("/api/health").json()["model"],"loaded")
        self.assertIn("Farm overview",self.client.get("/").text)
        self.assertEqual(self.client.get("/static/app.js").status_code,200)
        self.assertEqual(self.client.get("/openapi.json").status_code,200)
    def test_initial_farm(self):
        _,s=self.new();self.assertEqual(len(s["zones"]),4);self.assertEqual(s["tick"],12)
        self.assertFalse(s["scenario"])
        self.assertAlmostEqual(s["total_flow_lpm"],sum(x["flow_lpm"] for x in s["zones"]),places=2)
    def test_multiple_incidents_repair_and_history(self):
        root,s=self.new()
        for zone,fault in [("B","leak"),("A","blockage"),("C","stuck_valve"),("D","overwatering")]:
            r=self.client.post(root+"/incident",json={"zone":zone,"fault":fault,"severity":.85})
            self.assertEqual(r.status_code,200);s=r.json()
            z=next(k for k in s["zones"] if k["zone"]==zone)
            self.assertEqual(z["label"],fault);self.assertIn(zone,s["scenario"])
        self.assertEqual(s["alerts"],4)
        self.assertGreater(s["total_excess_lpm"],0)
        r=self.client.post(root+"/repair",json={"zone":"B"}).json()
        self.assertNotIn("B",r["scenario"]);self.assertIn("A",r["scenario"])
        self.assertEqual(next(z for z in r["zones"] if z["zone"]=="B")["label"],"normal")
        self.assertTrue(any(e["label"]=="leak" for e in r["events"]))
        self.assertTrue(any(e["zone"]=="B" and e["label"]=="normal" for e in r["events"]))
    def test_steps_and_reset(self):
        root,s=self.new()
        next_s=self.client.post(root+"/step",json={"steps":3}).json()
        self.assertEqual(next_s["tick"],s["tick"]+3)
        s2=self.client.get(root).json();self.assertEqual(s2["tick"],next_s["tick"])
        s3=self.client.post(root+"/reset",json={}).json();self.assertEqual(s3["tick"],12)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(self.client.get(root+"/export.csv").text)))),48)
    def test_session_isolation(self):
        root,_=self.new();other,s=self.new()
        self.client.post(root+"/incident",json={"zone":"B","fault":"leak","severity":.9})
        self.assertEqual(self.client.get(other).json()["scenario"],{})
        self.assertEqual(self.client.get(other).json()["tick"],s["tick"])
    def test_export(self):
        root,s=self.new();r=self.client.get(root+"/export.csv");self.assertEqual(r.status_code,200)
        rows=list(csv.DictReader(io.StringIO(r.text)));self.assertEqual(len(rows),48)
        self.assertEqual(rows[0]["source"],"simulation");self.assertIn("simulated_truth",rows[0])
    def test_validation(self):
        root,_=self.new()
        for body in [{"zone":"Z","fault":"leak","severity":.5},{"zone":"A","fault":"leak","severity":2},{"zone":"A","fault":"magic","severity":.5}]:
            self.assertEqual(self.client.post(root+"/incident",json=body).status_code,422)
        self.assertEqual(self.client.post(root+"/step",json={"steps":1000}).status_code,422)
        self.assertEqual(self.client.get("/api/session/not-a-uuid").status_code,422)
    def test_predict_endpoint(self):
        r=reading(ZONES["B"],np.random.default_rng(8),"leak",.85,26,3)
        self.assertEqual(set(r),set(TELEMETRY))
        response=self.client.post("/api/predict",json=r)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["prediction"]["label"],"leak")
        r["simulated_truth"]="leak"
        self.assertEqual(self.client.post("/api/predict",json=r).status_code,422)
    def test_model_metadata_and_group_split(self):
        m=self.client.get("/api/model").json()
        self.assertEqual(m["train_episodes"]+m["test_episodes"],m["episodes"])
        self.assertEqual(sum(map(sum,m["confusion_matrix"])),m["test_rows"])
        self.assertGreater(m["macro_f1"],m["baseline_macro_f1"])
        self.assertIn("Synthetic",m["provenance"])
    def test_features_do_not_use_labels(self):
        r=reading(ZONES["A"],np.random.default_rng(8),"leak",.85)
        a=features([r]);b=features([{**r,"label":"normal","severity":.99,"episode_id":"secret"}])
        pd.testing.assert_frame_equal(a,b)
    def test_weather_context(self):
        df=pd.read_csv(ROOT/"data"/"weather_context.csv")
        self.assertEqual(len(df),366)
        rows=generate(episodes=8,steps=1,weather=df)
        self.assertTrue(rows.weather_date.isin(df.date).all())
    def test_training_data_contract(self):
        bad=pd.DataFrame({"label":["leak"]})
        with self.assertRaises(ValueError):validate_dataset(bad)
        rows=generate(episodes=50,steps=1)
        self.assertEqual(len(validate_dataset(rows)),200)

if __name__=="__main__":unittest.main()
