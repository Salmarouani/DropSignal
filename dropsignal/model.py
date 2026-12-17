"""Training, grouped evaluation and inference. No fault labels, severity or injected zone in features."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestClassifier, IsolationForest
from sklearn.model_selection import GroupShuffleSplit
from sklearn.metrics import classification_report, confusion_matrix, balanced_accuracy_score, f1_score, accuracy_score
from .farm import TELEMETRY, FAULTS, LABELS, ACTIONS, ZONES, reading

FEATURES = ["flow_ratio","flow_residual","planned_ratio","pressure_loss","pressure_bar",
            "valve_error","valve_command","valve_feedback","moisture_delta","temperature_c"]

def features(data):
    d = pd.DataFrame(data).copy()
    nominal = d.nominal_flow_lpm.clip(lower=.1)
    return pd.DataFrame({
        "flow_ratio": d.flow_lpm/nominal,
        "flow_residual": (d.flow_lpm-d.scheduled_flow_lpm)/nominal,
        "planned_ratio": (d.scheduled_flow_lpm-d.recommended_flow_lpm)/nominal,
        "pressure_loss": d.source_pressure_bar-d.pressure_bar,
        "pressure_bar": d.pressure_bar,
        "valve_error": d.valve_feedback-d.valve_command,
        "valve_command": d.valve_command,
        "valve_feedback": d.valve_feedback,
        "moisture_delta": d.moisture_pct-d.target_moisture_pct,
        "temperature_c": d.temperature_c,
    })[FEATURES]

def generate(episodes=600, steps=12, seed=42, weather=None):
    rng=np.random.default_rng(seed)
    rows=[]
    for e in range(episodes):
        f=FAULTS[e % len(FAULTS)]
        target=rng.choice(list(ZONES))
        severity=rng.uniform(.08,.95)
        if weather is not None:
            day=weather.iloc[int(rng.integers(len(weather)))]
            temperature=float(day.temperature_c); weather_date=str(day.date)
        else:
            temperature=rng.uniform(12,40); weather_date="synthetic"
        supply=rng.uniform(2.45,3.6)
        cap={z:rng.uniform(.83,1.17) for z in ZONES}
        offset={z:rng.uniform(-4,4) for z in ZONES}
        for t in range(steps):
            for z,zone in ZONES.items():
                actual=f if z==target else "normal"
                r=reading(zone, rng, actual, severity, temperature+rng.normal(0,.4),
                          supply+rng.normal(0,.05), command=rng.random()>.16,
                          capacity_scale=cap[z], moisture_offset=offset[z])
                rows.append({"episode_id":f"sim-{e:04d}", "step":t, "zone":z, "label":actual, "weather_date":weather_date, **r})
    return pd.DataFrame(rows)

def validate_dataset(df):
    required={"episode_id","label",*TELEMETRY}
    missing=required-set(df.columns)
    if missing: raise ValueError("Missing columns: "+", ".join(sorted(missing)))
    if df.episode_id.isna().any() or df.label.isna().any(): raise ValueError("Missing episode ID or label")
    if set(df.label)!=set(FAULTS): raise ValueError("Training requires all five classes: "+", ".join(FAULTS))
    for col in TELEMETRY: df[col]=pd.to_numeric(df[col],errors="raise")
    if not np.isfinite(df[TELEMETRY].to_numpy()).all(): raise ValueError("Telemetry must be finite.")
    ranges={"valve_command":(0,1),"valve_feedback":(0,1),"moisture_pct":(0,100),
            "target_moisture_pct":(0,100),"temperature_c":(-60,65),
            "pressure_bar":(0,30),"source_pressure_bar":(.01,30),
            "nominal_flow_lpm":(.1,1e5),"flow_lpm":(0,1e5),
            "scheduled_flow_lpm":(0,1e5),"recommended_flow_lpm":(0,1e5)}
    for col,(low,high) in ranges.items():
        if not df[col].between(low,high).all(): raise ValueError(f"Invalid units/range for {col}")
    if not df.valve_command.isin([0,1]).all(): raise ValueError("valve_command must be 0 or 1")
    if df.groupby("label").episode_id.nunique().min()<5:
        raise ValueError("Need at least five independent episodes or farm-days per class.")
    return df

def train(df, output:Path, provenance:str, seed=42):
    df=validate_dataset(df.copy())
    # entire episodes held out; never split neighboring time samples between train and test
    splitter=GroupShuffleSplit(n_splits=20,test_size=.25,random_state=seed)
    for tr,te in splitter.split(df,df.label,df.episode_id):
        if set(df.iloc[tr].label)==set(FAULTS) and set(df.iloc[te].label)==set(FAULTS): break
    else: raise ValueError("Could not make a grouped split with all labels in both sets.")
    X=features(df); y=df.label
    clf=RandomForestClassifier(n_estimators=120,max_depth=12,min_samples_leaf=4,
                               class_weight="balanced_subsample",random_state=seed,n_jobs=2)
    clf.fit(X.iloc[tr],y.iloc[tr])
    normal=tr[y.iloc[tr].to_numpy()=="normal"]
    iso=IsolationForest(n_estimators=100,contamination=.04,random_state=seed,n_jobs=2)
    iso.fit(X.iloc[normal])
    pred=clf.predict(X.iloc[te])
    anomaly=iso.predict(X.iloc[te])==-1
    actual=y.iloc[te].to_numpy()!="normal"
    baseline=np.where((X.iloc[te].flow_residual>.18)&(X.iloc[te].pressure_loss>.75),"leak","normal")
    metrics={
        "provenance":provenance, "rows":len(df), "episodes":int(df.episode_id.nunique()),
        "train_rows":len(tr),"test_rows":len(te),"train_episodes":int(df.iloc[tr].episode_id.nunique()),
        "test_episodes":int(df.iloc[te].episode_id.nunique()),"seed":seed,
        "accuracy":float(accuracy_score(y.iloc[te],pred)),
        "balanced_accuracy":float(balanced_accuracy_score(y.iloc[te],pred)),
        "macro_f1":float(f1_score(y.iloc[te],pred,average="macro")),
        "baseline_macro_f1":float(f1_score(y.iloc[te],baseline,average="macro",labels=list(FAULTS),zero_division=0)),
        "anomaly_binary_f1":float(f1_score(actual,anomaly,zero_division=0)),
        "labels":list(FAULTS),"confusion_matrix":confusion_matrix(y.iloc[te],pred,labels=FAULTS).tolist(),
        "per_class":classification_report(y.iloc[te],pred,labels=FAULTS,output_dict=True,zero_division=0),
        "feature_importance":dict(sorted(zip(FEATURES,map(float,clf.feature_importances_)),key=lambda p:-p[1])),
        "evaluation":"Holdout by full episode; scores are raw classifier output before uncertainty policy.",
    }
    output.mkdir(parents=True,exist_ok=True)
    joblib.dump({"classifier":clf,"isolation":iso,"features":FEATURES,"provenance":provenance},output/"model.joblib",compress=3)
    (output/"metrics.json").write_text(json.dumps(metrics,indent=2))
    return metrics

class Engine:
    def __init__(self, model_path):
        # Only load locally trusted model artifacts, never untrusted uploads.
        bundle=joblib.load(model_path)
        if bundle["features"]!=FEATURES: raise RuntimeError("Feature schema mismatch. Retrain model.")
        self.clf=bundle["classifier"]; self.iso=bundle["isolation"]
    def predict_many(self, readings):
        X=features(readings)
        proba=self.clf.predict_proba(X)
        scores=-self.iso.decision_function(X)
        result=[]
        for i,r in enumerate(readings):
            ranked=np.argsort(proba[i])[::-1]
            label=str(self.clf.classes_[ranked[0]])
            confidence=float(proba[i,ranked[0]])
            unusual=bool(scores[i]>0)
            if confidence<.58 or (label=="normal" and unusual and confidence<.84):
                label="uncertain"
            excess=max(0.,r["flow_lpm"]-r["recommended_flow_lpm"]) if label in ("overwatering","stuck_valve") else max(0.,r["flow_lpm"]-r["scheduled_flow_lpm"]) if label=="leak" else 0.
            shortage=max(0., r["scheduled_flow_lpm"]-r["flow_lpm"]) if label=="blockage" else 0.
            # heuristic evidence based on observed residuals (not SHAP).
            evidence=[
                f"Meter vs scheduled: {r['flow_lpm']-r['scheduled_flow_lpm']:+.1f} L/min",
                f"Supply-to-branch pressure drop: {r['source_pressure_bar']-r['pressure_bar']:.2f} bar",
                f"Valve command {r['valve_command']} / feedback {r['valve_feedback']:.0%}",
                f"Soil vs target: {r['moisture_pct']-r['target_moisture_pct']:+.1f} pp",
            ]
            result.append({"label":label,"diagnosis":LABELS[label],"confidence":round(confidence,3),
                           "anomaly":unusual,"anomaly_score":round(float(scores[i]),4),
                           "excess_lpm":round(excess,2),"shortage_lpm":round(shortage,2),
                           "action":ACTIONS[label],"evidence":evidence,
                           "probabilities":{str(c):round(float(p),3) for c,p in zip(self.clf.classes_,proba[i])}})
        return result
