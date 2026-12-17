"""DropSignal FastAPI service: static client, simulation API and stateless telemetry inference."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID
import csv, io, json, os
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, ConfigDict
from .model import Engine
from .store import Store

ROOT=Path(__file__).resolve().parents[1]
ARTIFACTS=Path(os.getenv("DROPSIGNAL_ARTIFACTS",str(ROOT/"artifacts")))

@asynccontextmanager
async def lifespan(app):
    if not (ARTIFACTS/"model.joblib").exists(): raise RuntimeError("Run python train.py first.")
    app.state.engine=Engine(ARTIFACTS/"model.joblib")
    app.state.store=Store(os.getenv("DROPSIGNAL_DB",str(ROOT/"data"/"dropsignal.db")),app.state.engine)
    yield

app=FastAPI(title="DropSignal API",version="1.0.0",description="Farm monitoring MVP. Synthetic demonstration; not a validated field controller.",lifespan=lifespan)
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
Zone=Literal["A","B","C","D"]

class Incident(BaseModel):
    zone: Zone
    fault: Literal["leak","blockage","stuck_valve","overwatering"]
    severity: float=Field(default=.6,ge=.08,le=.95)
class Step(BaseModel):
    steps:int=Field(default=1,ge=1,le=12)
class Repair(BaseModel):
    zone:Zone
class Telemetry(BaseModel):
    model_config=ConfigDict(extra="forbid",allow_inf_nan=False)
    flow_lpm:float=Field(ge=0,le=100000)
    pressure_bar:float=Field(ge=0,le=30)
    source_pressure_bar:float=Field(gt=0,le=30)
    valve_command:Literal[0,1]
    valve_feedback:float=Field(ge=0,le=1)
    scheduled_flow_lpm:float=Field(ge=0,le=100000)
    recommended_flow_lpm:float=Field(ge=0,le=100000)
    moisture_pct:float=Field(ge=0,le=100)
    target_moisture_pct:float=Field(ge=0,le=100)
    temperature_c:float=Field(ge=-60,le=65)
    nominal_flow_lpm:float=Field(ge=.1,le=100000)

@app.get("/",include_in_schema=False)
def home():return FileResponse(ROOT/"static"/"index.html")
@app.get("/api/health")
def health():return {"status":"ok","model":"loaded","version":"1.0.0"}
@app.get("/api/model")
def model():return json.loads((ARTIFACTS/"metrics.json").read_text())
@app.get("/api/session/{sid}")
def session(sid:UUID):return app.state.store.operate(str(sid))
@app.post("/api/session/{sid}/step")
def step(sid:UUID,body:Step):return app.state.store.operate(str(sid),"step",steps=body.steps)
@app.post("/api/session/{sid}/incident")
def incident(sid:UUID,body:Incident):return app.state.store.operate(str(sid),"incident",zone=body.zone,fault=body.fault,severity=body.severity)
@app.post("/api/session/{sid}/repair")
def repair(sid:UUID,body:Repair):return app.state.store.operate(str(sid),"repair",zone=body.zone)
@app.post("/api/session/{sid}/reset")
def reset(sid:UUID):return app.state.store.operate(str(sid),"reset")
@app.get("/api/session/{sid}/export.csv")
def export(sid:UUID):
    rows=app.state.store.export(str(sid))
    if not rows: raise HTTPException(404,"No session readings")
    out=io.StringIO()
    writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return StreamingResponse(iter([out.getvalue()]),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=dropsignal-readings.csv"})
@app.post("/api/predict")
def predict(body:Telemetry):
    return {"prediction":app.state.engine.predict_many([body.model_dump()])[0],
            "warning":"Decision support only. Model provenance: see /api/model. Not field validated."}
