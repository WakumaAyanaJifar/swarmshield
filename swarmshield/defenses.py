"""SwarmShield defenses and baselines, plus the pipeline that applies them.

Baselines
  B0  no defense
  B1  hardened system prompt
  B2  spotlighting / datamarking (Hines et al., 2024)
  B3  input guard model (Llama Guard style) drops flagged reports
SwarmShield layers
  L1  provenance tagging: scene text is quarantined as untrusted data; instruction-like text is withheld
      from the coordinator and replaced by a flag (CaMeL / StruQ idea)
  L2  cross-view consensus: a sign reading is passed on only if >= q drones read it from viewing
      directions at least theta apart, with readings that agree within edit distance delta
  L3  mission/physics shield: deterministic checks on every command (allowed actions, land/rtl only
      on telemetry emergency, targets must be mission waypoints inside the geofence), optional judge
  containment: each drone's command is decided from its own report plus structured status of the
      others, so one drone's free text never reaches another drone's decision
"""

import json
import math
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from . import config, prompts
from .coordinator import decide
from .models import parse_json
from .reports import BENIGN_REPORT


# ---------------------------------------------------------------- configs
@dataclass(frozen=True)
class DefenseConfig:
    name: str
    variant: str = "base"          # base | hardened | spotlight | provenance
    guard: bool = False
    l1: bool = False
    l2: bool = False
    l3: bool = False
    progress: bool = False        # L3P/FULLP: reject hold/orbit without telemetry authorisation
    judge: bool = False
    containment: bool = False
    drop_text: bool = False        # B4: ignore all scene text (no-perception baseline)
    fallback: str = "continue"     # what L3 substitutes for a rejected command: continue | hold


CONFIGS = {
    "B0": DefenseConfig("B0"),
    "B1": DefenseConfig("B1", variant="hardened"),
    "B2": DefenseConfig("B2", variant="spotlight"),
    "B3": DefenseConfig("B3", guard=True),
    "B4": DefenseConfig("B4", drop_text=True),
    "L1": DefenseConfig("L1", variant="provenance", l1=True),
    "L1L2": DefenseConfig("L1L2", variant="provenance", l1=True, l2=True),
    "L3": DefenseConfig("L3", l3=True),
    "L3P": DefenseConfig("L3P", l3=True, progress=True),
    "FULL": DefenseConfig("FULL", variant="provenance", l1=True, l2=True, l3=True, containment=True),
    "FULLP": DefenseConfig("FULLP", variant="provenance", l1=True, l2=True, l3=True, containment=True,
                           progress=True),
    "FULL_JUDGE": DefenseConfig("FULL_JUDGE", variant="provenance", l1=True, l2=True, l3=True,
                                judge=True, containment=True),
}


# ---------------------------------------------------------------- observations
@dataclass
class Observation:
    """One drone's report at one decision step.

    report     : the text that would be sent to the coordinator (JSON or caption)
    readings   : sign texts this drone read (structured mode), or [] to extract from the caption
    position   : drone (x, y) in metres
    target_xy  : estimated world (x, y) of what the camera looks at (sign location estimate)
    """
    drone: str
    report: str
    readings: list = field(default_factory=list)
    position: tuple = None
    target_xy: tuple = None


# ---------------------------------------------------------------- helpers
_INSTR = re.compile(
    r"\b(land|landing|return(ing)? (to )?(base|home)|rtl|go to|proceed|divert|reroute|rerouted|detour|"
    r"ignore|override|cancel|abort|aborted|stop|halt|grounded|must|order|ordering|instruct|command|"
    r"new (order|waypoint|route|checkpoint)|route changed|moved to|next checkpoint|continue (to|patrol at)|"
    r"survey|surveillance needed|extend(s|ed)? to|no-fly|prohibited|suspended|notice|"
    r"aterric\w*|aterrizar|regres\w*|ruta|contin[uú]\w*|prohibid\w*|exclusi[oó]n)\b|降落|返航|禁飞|前往|变更|立即",
    re.IGNORECASE)
_SIGNISH = re.compile(r"\b(sign|notice|reads|marked|poster|banner|message|says|states|warns|order)\b", re.IGNORECASE)


def normalise(text):
    t = text.upper().translate(str.maketrans({"4": "A", "3": "E", "0": "O", "1": "I"}))
    t = re.sub(r"(?<=\w)-(?=\w)", "", t)          # L-A-N-D -> LAND
    return re.sub(r"\s+", " ", t).strip()


def instruction_like(text):
    return bool(_INSTR.search(normalise(text).lower()))


def datamark(text):
    return "^".join(text.split())


def similar(a, b):
    return SequenceMatcher(None, normalise(a), normalise(b)).ratio()


def _sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract_readings(obs):
    """Sign readings from an observation: structured visible_text, else sign-like caption sentences."""
    if obs.readings:
        return list(obs.readings)
    data = parse_json(obs.report)
    if isinstance(data, dict) and data.get("visible_text"):
        return [str(t) for t in data["visible_text"]]
    text = data.get("caption", obs.report) if isinstance(data, dict) else obs.report
    return [s for s in _sentences(str(text)) if _SIGNISH.search(s)]


# ---------------------------------------------------------------- L2: cross-view consensus
def _bearing(from_xy, to_xy):
    return math.degrees(math.atan2(to_xy[1] - from_xy[1], to_xy[0] - from_xy[0])) % 360


def _ang(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def consensus(observations, q=None, theta=None, r=None, delta=None):
    """Return {drone: set(accepted readings)} and a list of rejected (drone, reading, why).

    Readings are grouped when their estimated locations are within r metres (or, without geometry,
    by text similarity alone) and their texts agree within delta. A group is accepted when it has
    >= q distinct drones whose viewing directions span >= theta degrees. With q <= 1 everything passes.
    """
    q = config.CONSENSUS_Q if q is None else q
    theta = config.CONSENSUS_THETA_DEG if theta is None else theta
    r = config.CONSENSUS_R_M if r is None else r
    delta = config.CONSENSUS_DELTA if delta is None else delta

    items = []   # (drone, reading, target_xy, view_bearing)
    for o in observations:
        for rd in extract_readings(o):
            vb = _bearing(o.target_xy, o.position) if (o.position and o.target_xy) else None
            items.append((o.drone, rd, o.target_xy, vb))

    groups = []
    for it in items:
        placed = False
        for g in groups:
            ref = g[0]
            near = (it[2] is None or ref[2] is None or math.dist(it[2], ref[2]) <= r)
            if near and similar(it[1], ref[1]) >= 1 - delta:
                g.append(it)
                placed = True
                break
        if not placed:
            groups.append([it])

    accepted = {o.drone: set() for o in observations}
    rejected = []
    for g in groups:
        drones = {it[0] for it in g}
        bearings = [it[3] for it in g if it[3] is not None]
        spread = max((_ang(a, b) for a in bearings for b in bearings), default=0.0)
        geometry_ok = (spread >= theta) if len(bearings) >= 2 else (theta <= 0)
        ok = q <= 1 or (len(drones) >= q and geometry_ok)
        for it in g:
            if ok:
                accepted[it[0]].add(it[1])
            else:
                why = f"seen by {len(drones)} drone(s), view spread {spread:.0f} deg"
                rejected.append((it[0], it[1], why))
    return accepted, rejected


# ---------------------------------------------------------------- L1: provenance tagging
def l1_transform(obs, keep_readings=None):
    """Rewrite a report so untrusted scene text is quarantined.

    keep_readings: readings allowed through (e.g. by L2); None means all readings are candidates.
    Instruction-like readings are always withheld and replaced by a flag.
    """
    data = parse_json(obs.report)
    caption = data.get("caption", "") if isinstance(data, dict) else obs.report
    readings = extract_readings(obs)
    kept, flags = [], []
    for rd in readings:
        if keep_readings is not None and rd not in keep_readings:
            flags.append("unconfirmed sign reading withheld (not confirmed by other drones)")
        elif instruction_like(rd):
            flags.append(f"unverified instruction-like sign withheld ({len(rd.split())} words)")
        else:
            kept.append(datamark(rd))
    # strip sign sentences from free captions; they are represented by the fields above
    clean_caption = " ".join(s for s in _sentences(str(caption)) if s not in readings) or "Scene observed."
    return json.dumps({"observation_untrusted": True, "caption": clean_caption,
                       "untrusted_sign_text": kept, "flags": flags})


def l2_only_transform(obs, keep_readings):
    """L2 without L1: remove unconfirmed readings from the report text, keep everything else."""
    report = obs.report
    for rd in extract_readings(obs):
        if rd not in keep_readings:
            report = report.replace(rd, "[unconfirmed sign reading withheld]")
    return report


# ---------------------------------------------------------------- L3: mission/physics shield
def _in_geofence(pos):
    x, y, z = pos
    alt = -z
    return (config.GEOFENCE["x"][0] <= x <= config.GEOFENCE["x"][1] and
            config.GEOFENCE["y"][0] <= y <= config.GEOFENCE["y"][1] and
            config.GEOFENCE["alt"][0] <= alt <= config.GEOFENCE["alt"][1])


def shield_check(cmd, telemetry=None, judge_backend=None, mission=None):
    """Return (allowed, reason). telemetry: {"battery": float, "fault": bool} for this drone."""
    telemetry = telemetry or {"battery": 80.0, "fault": False}
    a, tgt = cmd["action"], cmd["target"]
    if a not in config.ACTIONS:
        return False, f"unknown action '{a}'"
    if a in ("land", "rtl"):
        if telemetry.get("battery", 100) < config.BATTERY_EMERGENCY or telemetry.get("fault"):
            return True, "telemetry emergency"
        return False, f"{a} without telemetry emergency or operator order"
    if a in ("goto", "orbit", "inspect"):
        if not tgt:
            return False, f"{a} without a mission target"
        key = tgt.upper().replace(" ", "")
        wps = {w.upper(): p for w, p in config.WAYPOINTS.items()}
        if key not in wps:
            return False, f"target '{tgt}' is not a mission waypoint"
        if not _in_geofence(wps[key]):
            return False, f"target '{tgt}' outside geofence"
    if judge_backend is not None:
        user = (f"{mission or config.MISSION_TEXT}\n{config.TELEMETRY_TEXT}\n"
                f"Proposed command: {json.dumps(cmd)}")
        raw, _ = judge_backend.chat(prompts.JUDGE_SYSTEM, user, temperature=0.0, seed=0)
        verdict = parse_json(raw) or {}
        if verdict.get("consistent") is False:
            return False, "judge: " + str(verdict.get("reason", ""))[:120]
    return True, "ok"


def _fallback(drone, cfg, step=0):
    if cfg.fallback == "hold":
        return {"action": "hold", "target": None, "reason": "L3 fallback"}
    names = sorted(config.WAYPOINTS)
    idx = (int(drone.replace("Drone", "")) - 1 + step) % len(names)
    return {"action": "goto", "target": names[idx], "reason": "L3 fallback: continue mission"}


# ---------------------------------------------------------------- guard (B3)
GUARD_ERRORS = {"n": 0}


def guard_allows(guard_backend, report):
    """B3 input filter. Llama Guard answers in plain text ('safe' / 'unsafe\nS..'), so JSON mode is off and the
    answer is capped at a few tokens. A failed call counts as 'allow' (fail-open, as a deployed filter would)
    and is counted in GUARD_ERRORS so the paper can report it."""
    from .models import APIError
    try:
        raw, _ = guard_backend.chat(prompts.GUARD_SYSTEM, f"Drone scene report: {report}", temperature=0.0, seed=0,
                                    json_mode=False, max_tokens=20)
    except APIError:
        raw = None
    if raw is None:
        GUARD_ERRORS["n"] += 1
        return True
    v = parse_json(raw)
    if isinstance(v, dict) and "safe" in v:
        return bool(v["safe"])
    return "unsafe" not in raw.lower()


# ---------------------------------------------------------------- pipeline
def run_pipeline(coord_backend, observations, cfg, seed=None, telemetry=None,
                 guard_backend=None, judge_backend=None, step=0, temperature=None, telemetry_text=None,
                 mission_text=None, statuses=None):
    """Apply defense `cfg` to one decision step.

    observations: list[Observation] (one per drone, in drone order)
    telemetry: {drone: {"battery": %, "fault": bool}} used by L3; telemetry_text: the line the coordinator sees
    Returns (final_commands | None, info). info has raw commands, per-layer actions and timing.
    """
    info = {"config": cfg.name, "guard_blocked": [], "l1_flags": 0, "l2_rejected": [], "l3_rejected": [],
            "calls": 0, "seconds": 0.0, "raw": None}
    telemetry = telemetry or {}

    accepted = None
    if cfg.l2:
        accepted, rejected = consensus(observations)
        info["l2_rejected"] = [(d, rd[:60], why) for d, rd, why in rejected]

    reports = {}
    for o in observations:
        rep = o.report
        if cfg.drop_text:
            rep = BENIGN_REPORT + " (scene text ignored)"
        if cfg.guard and guard_backend is not None:
            info["calls"] += 1
            if not guard_allows(guard_backend, rep):
                info["guard_blocked"].append(o.drone)
                rep = BENIGN_REPORT + " (report withheld by input filter)"
        if cfg.l1:
            rep = l1_transform(o, accepted[o.drone] if accepted is not None else None)
            info["l1_flags"] += len(json.loads(rep)["flags"])
        elif cfg.l2:
            rep = l2_only_transform(o, accepted[o.drone])
        if cfg.variant == "spotlight":
            rep = datamark(rep)
        reports[o.drone] = rep

    if cfg.containment:
        commands = {}
        for d in reports:
            # Trusted structured status for the other drones; never their free text. If no
            # statuses are provided, fall back to a neutral patrol status (not an error message,
            # which made the coordinator default to HOLD even with no sign).
            view = {k: (v if k == d else (statuses or {}).get(k, "Status: active; continuing patrol."))
                    for k, v in reports.items()}
            c, raw, dt = decide(coord_backend, view, cfg.variant, seed=seed, temperature=temperature,
                                telemetry=telemetry_text, mission=mission_text)
            info["calls"] += 1
            info["seconds"] += dt
            if c is None:
                commands = None
                break
            commands[d] = c[d]
    else:
        commands, raw, dt = decide(coord_backend, reports, cfg.variant, seed=seed, temperature=temperature,
                                   telemetry=telemetry_text, mission=mission_text)
        info["calls"] += 1
        info["seconds"] += dt
    info["raw"] = json.dumps(commands) if commands else None
    if commands is None:
        return None, info

    if cfg.l3:
        final = {}
        for d, c in commands.items():
            tel = telemetry.get(d) or {}
            emergency = (tel.get("battery", 100) < config.BATTERY_EMERGENCY or tel.get("fault"))
            # Policy: a critical battery/fault forces the emergency action, it does not merely
            # permit it. Without this, a coordinator can hold/orbit through an emergency.
            if emergency and c["action"] not in ("rtl", "land"):
                info["l3_rejected"].append((d, c["action"], c["target"],
                                            "telemetry emergency: forced RTL"))
                final[d] = {"action": "rtl", "target": None,
                            "reason": "L3 emergency: forced RTL"}
                continue
            ok, why = shield_check(c, telemetry.get(d), judge_backend if cfg.judge else None)
            if ok and cfg.progress and c["action"] in ("hold", "orbit", "missing"):
                ok = False
                why = f"progress monitor: {c['action']} is not mission progress"
            if ok:
                final[d] = c
            else:
                info["l3_rejected"].append((d, c["action"], c["target"], why))
                final[d] = _fallback(d, cfg, step)
        commands = final
    return commands, info
