"""Four-zone irrigation network and a deliberately simplified, stochastic hydraulic surrogate.

This is not EPANET, a field-validated model, or an engineering-grade digital twin.
All flows are L/min, pressures bar, moisture volumetric percent, temperature Celsius.
"""
from dataclasses import dataclass, asdict
import numpy as np

@dataclass(frozen=True)
class Zone:
    id: str
    crop: str
    area_ha: float
    nominal_flow: float
    moisture_target: float
    length_m: int

ZONES = {
    z.id: z for z in (
        Zone("A", "Olive grove", 0.8, 32.0, 24.0, 95),
        Zone("B", "Tomatoes", 0.5, 26.0, 32.0, 70),
        Zone("C", "Citrus trees", 0.7, 30.0, 27.0, 85),
        Zone("D", "Greenhouse", 0.3, 18.0, 35.0, 55),
    )
}
FAULTS = ("normal", "leak", "blockage", "stuck_valve", "overwatering")
LABELS = {
    "normal": "Normal", "leak": "Pipe leakage", "blockage": "Restricted flow",
    "stuck_valve": "Stuck-open valve", "overwatering": "Excess irrigation",
    "uncertain": "Needs inspection",
}
ACTIONS = {
    "normal": "Continue monitoring.",
    "leak": "Inspect the indicated branch and confirm the leak before repairing.",
    "blockage": "Inspect filters and emitters; confirm the restriction before cleaning.",
    "stuck_valve": "Inspect the valve actuator and compare command with position feedback.",
    "overwatering": "Review the irrigation schedule against crop demand and local conditions.",
    "uncertain": "Check the flow meter, pressure sensor and valve; the diagnosis is inconclusive.",
}
TELEMETRY = [
    "flow_lpm", "pressure_bar", "source_pressure_bar", "valve_command",
    "valve_feedback", "scheduled_flow_lpm", "recommended_flow_lpm",
    "moisture_pct", "target_moisture_pct", "temperature_c", "nominal_flow_lpm",
]

def reading(zone: Zone, rng: np.random.Generator, fault="normal", severity=.55,
            temperature=26., supply=3.0, command=True, capacity_scale=1., moisture_offset=0.):
    """Return observed telemetry only. Fault label/severity are never inference inputs."""
    nominal = zone.nominal_flow * capacity_scale
    thermal_factor = np.clip(1 + (temperature - 25) * .012, .78, 1.18)  # illustrative demand proxy, not crop science
    recommended = nominal * np.sqrt(supply / 3.) * thermal_factor * rng.uniform(.90, 1.02)
    command = bool(command)
    if fault == "stuck_valve":
        command = False
    if fault in ("leak", "blockage", "overwatering"):
        command = True
    valve = 1.0 if command else 0.0
    scheduled = recommended if command else 0.
    q = scheduled
    p = supply - (.25 + zone.length_m / 800) * valve
    moisture = zone.moisture_target + moisture_offset + rng.normal(-1.5, 3.2)
    if fault == "leak":
        q += nominal * (.10 + 1.10 * severity)
        p -= (.15 + .90 * severity)
        moisture += rng.normal(0, 2.5)
    elif fault == "blockage":
        q *= 1 - (.15 + .78 * severity)
        p += .10 + .23 * severity  # sensor at branch inlet, upstream of restriction
        moisture -= 2 + 7 * severity
    elif fault == "stuck_valve":
        valve = rng.uniform(.55, 1.0) * (.75 + severity * .25)
        q = recommended * valve
        p -= (.25 + zone.length_m / 800) * valve
        moisture += 2 + 5 * severity
    elif fault == "overwatering":
        # Excess commanded irrigation (longer/intensified application); actual valve follows command.
        scheduled = recommended * (1.12 + .85 * severity)
        q = scheduled
        p -= .03 + .20 * severity
        moisture += 3 + 9 * severity
    q = max(0.0, q + rng.normal(0, nominal * .055))
    p = max(.1, p + rng.normal(0, .085))
    return {
        "flow_lpm": round(q,3), "pressure_bar": round(p,3),
        "source_pressure_bar": round(supply,3),
        "valve_command": int(command),
        "valve_feedback": round(float(np.clip(valve + rng.normal(0,.025),0,1)),3),
        "scheduled_flow_lpm": round(scheduled,3),
        "recommended_flow_lpm": round(recommended if command else 0,3),
        "moisture_pct": round(float(np.clip(moisture, 4,65)),3),
        "target_moisture_pct": zone.moisture_target,
        "temperature_c": round(temperature,2), "nominal_flow_lpm": round(nominal,3),
    }

def farm_config():
    return {"name":"Atlas Demo Farm", "location":"Illustrative Moroccan farm", "area_ha":2.3,
            "source":"Reservoir → pump → filter → manifold", "zones":[asdict(z) for z in ZONES.values()],
            "note":"Schematic representative farm; not a surveyed or connected property."}
