"""Evaluate a trusted trained model on an independent normalized labeled CSV (no retraining).
External labels may be any subset of five known fault classes; preserve episode IDs for auditing.
"""
import argparse,json
from pathlib import Path
import pandas as pd
import numpy as np
from sklearn.metrics import classification_report,confusion_matrix,f1_score
from dropsignal.farm import TELEMETRY,FAULTS
from dropsignal.model import Engine
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument("csv",type=Path);p.add_argument("--model",type=Path,default=ROOT/"artifacts"/"model.joblib");p.add_argument("--output",type=Path,default=ROOT/"artifacts"/"external_evaluation.json")
a=p.parse_args();df=pd.read_csv(a.csv)
missing=set(["episode_id","label",*TELEMETRY])-set(df.columns)
if missing:p.error("Missing "+str(sorted(missing)))
if df.empty or not set(df.label).issubset(set(FAULTS)):p.error("Empty dataset or unknown labels")
data=df[TELEMETRY].apply(pd.to_numeric,errors="raise")
if not np.isfinite(data.to_numpy()).all():p.error("Invalid telemetry")
# Use the same unit constraints as the public inference endpoint
from dropsignal.api import Telemetry
records=[Telemetry(**r).model_dump() for r in data.to_dict("records")]
engine=Engine(a.model);preds=[]
for i in range(0,len(records),2048):preds.extend(engine.predict_many(records[i:i+2048]))
y=df.label.tolist();yhat=[r["label"] for r in preds];labels=list(FAULTS)+["uncertain"]
m={"dataset":a.csv.name,"rows":len(y),"episodes":int(df.episode_id.nunique()),"labels":labels,"macro_f1_observed_classes":float(f1_score(y,yhat,labels=sorted(set(y)),average="macro",zero_division=0)),"coverage":sum(v!="uncertain" for v in yhat)/len(yhat),"confusion_matrix":confusion_matrix(y,yhat,labels=labels).tolist(),"report":classification_report(y,yhat,labels=labels,output_dict=True,zero_division=0),"warning":"Verify that episodes did not participate in training; confidence policy applied. Do not infer field performance from synthetic data."}
a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(m,indent=2));print(json.dumps({k:v for k,v in m.items() if k not in ("report","confusion_matrix")},indent=2))
