"""Generate the two static technical illustrations from the actual demo configuration."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from dropsignal.farm import ZONES
D=Path(__file__).resolve().parent
BG="#F4F6EF"; INK="#1C4233"; MUTED="#597364"; GREEN="#307354"; BLUE="#3185A1"; WHITE="#FFFFFF"
def font(size,bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)
def box(draw,coords,fill,outline=None,radius=18,width=2):draw.rounded_rectangle(coords,radius,fill,outline,width)
def txt(draw,xy,s,size=22,fill=INK,bold=False,anchor=None):draw.text(xy,s,font=font(size,bold),fill=fill,anchor=anchor)
def line(draw,coords,fill=BLUE,width=10):draw.line(coords,fill,width,joint="curve")
def dot(draw,x,y,r,color=GREEN):draw.ellipse((x-r,y-r,x+r,y+r),fill=color)
def arrow(draw,x1,y1,x2,y2,fill=GREEN):
    line(draw,[(x1,y1),(x2,y2)],fill,5)
    if y1!=y2: draw.polygon([(x2,y2),(x2-10,y2-15),(x2+10,y2-15)],fill=fill)
    else: draw.polygon([(x2,y2),(x2-15,y2-10),(x2-15,y2+10)],fill=fill)

im=Image.new("RGB",(1500,1050),BG);d=ImageDraw.Draw(im)
txt(d,(55,42),"DropSignal  /  Farm architecture",39,bold=True)
txt(d,(58,100),"Atlas Demo Farm • 2.3 ha • illustrative four-zone irrigation network",23,MUTED)
box(d,(55,160,345,302),"#D9ECED","#9CBEC4")
txt(d,(200,188),"Reservoir",26,bold=True,anchor="mt")
for i in range(5):
    y=235+i*12; line(d,[(75,y),(125,y+4),(175,y),(225,y+4),(275,y),(325,y+4)],"#81BAC5",3)
line(d,[(345,230),(425,230)]);box(d,(425,190,560,270),WHITE,"#81BAC5")
txt(d,(492,230),"Pump",24,bold=True,anchor="mm")
line(d,[(560,230),(635,230)]);box(d,(635,190,770,270),WHITE,"#81BAC5")
txt(d,(702,230),"Filter",24,bold=True,anchor="mm")
line(d,[(770,230),(800,230),(800,920)])
dot(d,800,320,14,BLUE);txt(d,(825,320),"Main manifold",22,bold=True,anchor="lm")
box(d,(1000,160,1444,280),WHITE,"#D3E0D0")
txt(d,(1022,179),"Shared supply",20,bold=True);txt(d,(1022,216),"Source pressure • temperature",20,MUTED)
plots={"A":(55,380,650,640),"B":(950,380,1445,640),"C":(55,690,650,950),"D":(950,690,1445,950)}
for z,p in plots.items():
    x,y,x2,y2=p;cfg=ZONES[z];left=x<800
    box(d,p,"#E2EBD5","#A5BC95")
    txt(d,(x+23,y+20),f"ZONE {z}  /  {cfg.crop}",27,bold=True)
    txt(d,(x+23,y+60),f"{cfg.area_ha} ha • {cfg.nominal_flow:g} L/min nominal • {cfg.length_m} m",19,MUTED)
    cy=y+145;edge=x2 if left else x
    line(d,[(800,cy),(edge,cy)],BLUE,10)
    sx=725 if left else 875;dot(d,sx,cy,16,WHITE);d.ellipse((sx-12,cy-12,sx+12,cy+12),outline=GREEN,width=3);dot(d,sx,cy,5,GREEN)
    txt(d,(sx,cy-30),"F/P",19,GREEN,True,"mm")
    txt(d,(sx,cy+30),"Valve",17,MUTED,False,"mm")
    for row in range(3):
        yy=y+113+row*34
        line(d,[(x+25,yy),(x2-25,yy)],"#8DAF7F",3)
        for xx in range(x+47,x2-24,39):
            dot(d,xx,yy,9,"#7B9D66");dot(d,xx-3,yy-3,4,"#B1C894")
    box(d,(x+18,y2-48,x2-18,y2-14),"#F4F8EF",radius=8)
    txt(d,(x+30,y2-31),f"Moisture sensor  •  illustrative target {cfg.moisture_target:g}%",18,MUTED,anchor="lm")
txt(d,(55,1007),"F/P = branch flow & pressure meters. Valve command/feedback + soil moisture on every branch.",20,MUTED)
im.save(D/"farm_architecture.png")
im=Image.new("RGB",(1500,985),BG);d=ImageDraw.Draw(im)
txt(d,(55,40),"DropSignal  /  Service architecture",39,bold=True)
txt(d,(58,98),"Python-first service • training pipeline, live inference and persistent telemetry",23,MUTED)
# Left lane (training) and main right lane (runtime)
txt(d,(55,165),"OFFLINE TRAINING",19,GREEN,True);txt(d,(755,165),"RUNTIME SERVICE",19,GREEN,True)
def card(x,y,w,h,title,sub,fill=WHITE):
    box(d,(x,y,x+w,y+h),fill,"#CADCC8")
    txt(d,(x+19,y+17),title,24,bold=True)
    for i,t in enumerate(sub):txt(d,(x+19,y+56+i*26),t,19,MUTED)
card(55,205,620,110,"Historical temperature + simulator",["NASA POWER context; synthetic labeled faults"])
arrow(d,365,315,365,350)
card(55,350,620,112,"Features & group split",["600 episodes; hold out complete episodes"])
arrow(d,365,462,365,497)
card(55,497,620,142,"scikit-learn models",["Random Forest: five operating classes","Isolation Forest: unusual patterns"])
arrow(d,365,639,365,674)
card(55,674,620,110,"Trusted artifacts",["model.joblib + metrics.json"],"#E7F1E2")
card(755,205,690,110,"Farm simulator / normalized sensor API",["Flow, pressure, schedule, valve, moisture"])
arrow(d,1100,315,1100,350)
card(755,350,690,112,"FastAPI + feature engineering",["Pydantic validation, measured residuals"])
arrow(d,1100,462,1100,497)
card(755,497,690,142,"Model inference + decision support",["Diagnosis, confidence and uncertainty","Excess flow and what-if calculations"],"#E7F1E2")
# artifact load link to model runtime
line(d,[(675,728),(710,728),(710,570),(755,570)],GREEN,4);d.polygon([(755,570),(741,561),(741,579)],fill=GREEN)
arrow(d,1100,639,1100,674)
card(755,674,690,110,"SQLite",["Session, readings, diagnosis transitions"])
arrow(d,1100,784,1100,819)
card(755,819,690,110,"Interactive browser dashboard",["Farm diagram, diagnosis, alerts, CSV export"])
txt(d,(55,837),"BOUNDARIES",18,GREEN,True)
txt(d,(55,874),"Synthetic hydraulics; no device actuation.",19,MUTED)
txt(d,(55,902),"Field validation and auth remain future work.",19,MUTED)
im.save(D/"service_architecture.png")
