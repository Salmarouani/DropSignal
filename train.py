"""python train.py [--csv normalized.csv --provenance '...']"""
import argparse
from pathlib import Path
import pandas as pd
from dropsignal.model import generate, train
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("--csv",type=Path)
p.add_argument("--provenance")
p.add_argument("--episodes",type=int,default=600)
p.add_argument("--weather-csv",type=Path,default=ROOT/"data"/"weather_context.csv")
p.add_argument("--synthetic-weather",action="store_true")
p.add_argument("--output",type=Path,default=ROOT/"artifacts")
a=p.parse_args()
if a.csv and not a.provenance: p.error("--provenance is required with --csv (dataset, version, source, measurements/derived)")
if a.episodes<50: p.error("--episodes must be >= 50")
if a.csv:
    df=pd.read_csv(a.csv)
    provenance=a.provenance
else:
    weather=None if a.synthetic_weather else pd.read_csv(a.weather_csv)
    if weather is not None:
        if set(["date","temperature_c"])-set(weather.columns) or weather.empty:
            p.error("Weather CSV must include date and temperature_c")
        weather["temperature_c"]=pd.to_numeric(weather.temperature_c,errors="raise")
        if not weather.temperature_c.between(-60,65).all(): p.error("Invalid temperatures")
    df=generate(episodes=a.episodes,weather=weather)
    provenance=("Synthetic hydraulic/valve/moisture telemetry and labels; synthetic weather." if weather is None else
                "Synthetic hydraulic/valve/moisture telemetry and fault labels; historical temperature context from "+a.weather_csv.name+
                (" (NASA POWER, 2024, 31.6 N / 7.1 W; satellite/reanalysis product)." if a.weather_csv.resolve()==(ROOT/"data"/"weather_context.csv").resolve() else " (user-supplied context; verify source)."))

if not a.csv:
    df.to_csv(ROOT/"data"/"simulated_training.csv.gz",index=False,compression="gzip")
m=train(df,a.output,provenance)
print(f"Rows {m['rows']:,}; held-out episodes {m['test_episodes']}; macro F1 {m['macro_f1']:.3f}; balanced accuracy {m['balanced_accuracy']:.3f}")
