"""Normalize the bundled NASA POWER JSON or fetch another historical agricultural point.
No external API is required for the default training or runtime.
"""
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import argparse,json,csv,datetime

ROOT=Path(__file__).resolve().parent
def normalize(source, output):
    data=json.loads(Path(source).read_text())
    params=data["properties"]["parameter"]; temps=params["T2M"]; rain=params.get("PRECTOTCORR",{})
    with Path(output).open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["date","temperature_c","precipitation_mm_day"]);w.writeheader()
        for raw,t in sorted(temps.items()):
            if not -60<float(t)<65: continue
            precip=rain.get(raw)
            w.writerow({"date":datetime.datetime.strptime(raw,"%Y%m%d").date().isoformat(),
                         "temperature_c":t,"precipitation_mm_day":precip if precip is not None and precip>=0 else ""})
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,default=ROOT/"data"/"nasa_power_marrakech_2024.json")
    p.add_argument("--output",type=Path,default=ROOT/"data"/"weather_context.csv")
    p.add_argument("--fetch",action="store_true",help="Optionally download from NASA POWER (requires internet).")
    p.add_argument("--lat",type=float,default=31.6);p.add_argument("--lon",type=float,default=-7.1)
    p.add_argument("--start",default="20240101");p.add_argument("--end",default="20241231")
    a=p.parse_args()
    if a.fetch:
        params=dict(parameters="T2M,PRECTOTCORR",community="AG",latitude=a.lat,longitude=a.lon,start=a.start,end=a.end,format="JSON")
        url="https://power.larc.nasa.gov/api/temporal/daily/point?"+urlencode(params)
        with urlopen(url,timeout=45) as response: payload=response.read()
        json.loads(payload)["properties"]["parameter"]["T2M"]
        a.source.write_bytes(payload)
        print("Retrieved",url)
    normalize(a.source,a.output)
    print("Saved",a.output)
