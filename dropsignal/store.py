"""SQLite persistence and simulation orchestration, isolated by random demo session ID."""
import os, sqlite3, json, threading
from pathlib import Path
from datetime import datetime, timedelta
import numpy as np
from .farm import ZONES, reading, farm_config, LABELS
ROOT=Path(__file__).resolve().parents[1]
START=datetime(2026,12,17,6,0)
LOCK=threading.RLock()

class Store:
    def __init__(self, path, engine):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.engine=engine
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, state TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS readings (
                session_id TEXT NOT NULL, tick INTEGER NOT NULL, zone TEXT NOT NULL,
                observed TEXT NOT NULL, prediction TEXT NOT NULL, truth TEXT NOT NULL,
                PRIMARY KEY(session_id,tick,zone), FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, tick INTEGER NOT NULL,
                zone TEXT NOT NULL, label TEXT NOT NULL, message TEXT NOT NULL,
                FOREIGN KEY(session_id) REFERENCES sessions(id) ON DELETE CASCADE);
            """)
    def connect(self):
        db=sqlite3.connect(self.path,timeout=10)
        db.row_factory=sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db
    @staticmethod
    def clock(tick): return (START+timedelta(minutes=5*tick)).isoformat(timespec="minutes")
    def create(self, db, sid):
        state={"tick":0,"seed":int.from_bytes(os.urandom(4),"little"),"faults":{}, "previous":{}}
        db.execute("INSERT INTO sessions VALUES (?,?)",(sid,json.dumps(state)))
        for _ in range(12): self.advance(db,sid,state)
        return state
    def get(self,db,sid):
        row=db.execute("SELECT state FROM sessions WHERE id=?",(sid,)).fetchone()
        return json.loads(row["state"]) if row else self.create(db,sid)
    def event(self,db,sid,state,zone,label,message):
        db.execute("INSERT INTO events(session_id,tick,zone,label,message) VALUES(?,?,?,?,?)",
                   (sid,state["tick"],zone,label,message))
    def advance(self,db,sid,state):
        state["tick"]+=1
        tick=state["tick"]
        rng=np.random.default_rng(np.random.SeedSequence([state["seed"],tick]))
        temperature=26+4*np.sin(tick/30)+rng.normal(0,.35)
        supply=3.05+.10*np.sin(tick/11)+rng.normal(0,.04)
        readings=[]; truths=[]
        for z,zone in ZONES.items():
            injected=state["faults"].get(z,{"fault":"normal","severity":.5})
            r=reading(zone,rng,injected["fault"],injected["severity"],temperature,supply,
                      command=True,moisture_offset=0.)
            readings.append(r); truths.append(injected["fault"])
        predictions=self.engine.predict_many(readings)
        for z,r,p,truth in zip(ZONES,readings,predictions,truths):
            old=state["previous"].get(z,"normal")
            if p["label"]!=old:
                msg=(f"{LABELS[p['label']]} • {p['confidence']:.0%} model confidence"
                     if p["label"]!="normal" else "Telemetry returned to normal classification")
                self.event(db,sid,state,z,p["label"],msg)
            state["previous"][z]=p["label"]
            db.execute("INSERT INTO readings VALUES (?,?,?,?,?,?)",
                       (sid,tick,z,json.dumps(r),json.dumps(p),truth))
        db.execute("UPDATE sessions SET state=? WHERE id=?",(json.dumps(state),sid))
    def snapshot(self,db,sid,state):
        rows=db.execute("SELECT * FROM readings WHERE session_id=? AND tick>=? ORDER BY tick,zone",(sid,max(0,state["tick"]-47))).fetchall()
        latest=[]; history={}
        for row in rows:
            r=json.loads(row["observed"]); p=json.loads(row["prediction"]); z=row["zone"]; t=row["tick"]
            h=history.setdefault(t,{"tick":t,"time":self.clock(t),"flow_lpm":0,"scheduled_lpm":0,"excess_lpm":0,"zones":{}})
            h["flow_lpm"]+=r["flow_lpm"]; h["scheduled_lpm"]+=r["scheduled_flow_lpm"];h["excess_lpm"]+=p["excess_lpm"]
            h["zones"][z]={"flow_lpm":r["flow_lpm"],"pressure_bar":r["pressure_bar"],"scheduled_lpm":r["scheduled_flow_lpm"]}
            if t==state["tick"]: latest.append({"zone":z,**r,**p})
        events=[dict(r) for r in db.execute("SELECT tick,zone,label,message FROM events WHERE session_id=? ORDER BY id DESC LIMIT 40",(sid,))]
        for e in events: e["time"]=self.clock(e["tick"])
        return {"farm":farm_config(),"tick":state["tick"],"time":self.clock(state["tick"]),
                "zones":latest,"history":list(history.values()),"events":events,
                "scenario":state["faults"],"data_source":"Simulated telemetry • 5-minute virtual steps",
                "total_flow_lpm":round(sum(r["flow_lpm"] for r in latest),2),
                "total_excess_lpm":round(sum(r["excess_lpm"] for r in latest),2),
                "alerts":sum(r["label"]!="normal" for r in latest)}
    def operate(self,sid,action="get",zone=None,fault=None,severity=.5,steps=1):
        with LOCK,self.connect() as db:
            if action=="reset":
                db.execute("DELETE FROM sessions WHERE id=?",(sid,))
            state=self.get(db,sid)
            if action=="incident":
                state["faults"][zone]={"fault":fault,"severity":severity}
                self.advance(db,sid,state)
            elif action=="repair":
                state["faults"].pop(zone,None); self.advance(db,sid,state)
            elif action=="step":
                for _ in range(steps): self.advance(db,sid,state)
            return self.snapshot(db,sid,state)
    def export(self,sid):
        with LOCK,self.connect() as db:
            rows=db.execute("SELECT * FROM readings WHERE session_id=? ORDER BY tick,zone",(sid,)).fetchall()
        return [{"timestamp":self.clock(r["tick"]),"tick":r["tick"],"zone":r["zone"],
                 **json.loads(r["observed"]),"simulated_truth":r["truth"],
                 "prediction":json.loads(r["prediction"])["label"],
                 "confidence":json.loads(r["prediction"])["confidence"],
                 "source":"simulation"} for r in rows]
