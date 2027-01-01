"""All corners and temperatures of a bench as one ``klt sim`` request.

The harness's ``fleet.run_grid`` sends one request per temperature. On a
saturated fleet each request waits for admission on its own, so the issue #4
benches send the whole grid as one, and retry a capacity refusal.

The request has one deck, so only corner and temperature can vary. Supplies
belong in the deck fragment: ``points`` must carry a single supply, and neither
the fragment nor the manifest (params, options, analyses, measures) may use
``vdd_val`` or ``temp_c``, which are frozen at the first point.
"""

import json
import math
import re
from pathlib import Path

from harness import fleet

ATTEMPTS = 6
REFUSED = ("batch_no_capacity", "batch_concurrency_cap")


def run(tb, pdk, points, work: Path) -> tuple[dict, dict]:
    """``({(corner, temp): measurements}, envelope header)``; raises unless
    every point passed with every measurement."""
    if len({p.vdd for p in points}) != 1:
        raise SystemExit("onejob: one supply per request; put supplies in the deck")
    deck = Path(tb.include_path).read_text()
    code = "\n".join(line.split(";")[0] for line in deck.splitlines()
                     if not line.lstrip().startswith("*"))
    # A manifest parameter can alias a frozen one ("alias": "{temp_c}"), and the
    # fragment then names only the alias.
    manifest = [*(f"{k}={v}" for k, v in tb.params.items()), *tb.options,
                *tb.analyses, *tb.measure.values()]
    if re.search(r"\b(vdd_val|temp_c)\b", "\n".join([code, *manifest]), re.IGNORECASE):
        raise SystemExit("onejob: the deck or manifest uses vdd_val/temp_c, which one "
                         "request cannot sweep")
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    netlist = work / "grid.spice"
    netlist.write_text(fleet._netlist(tb, pdk, points[0], None))
    temps = sorted({p.temp_c for p in points})
    first = [p for p in points if p.temp_c == points[0].temp_c]
    body = fleet.build_request(tb, pdk, first, netlist)
    body["corners"]["temperature_c"] = temps
    request = work / "grid.request.json"
    request.write_text(json.dumps(body, indent=2) + "\n")
    for attempt in range(ATTEMPTS):
        envelope = fleet._submit(pdk, request, work, "grid")
        error = envelope.get("error") or {}
        text = json.dumps(error)
        if not any(code in text for code in REFUSED):
            break
        print(f"attempt {attempt + 1}: fleet has no capacity", flush=True)
    (work / "grid.envelope.json").write_text(json.dumps(envelope) + "\n")
    wanted = {(p.corner.name, p.temp_c) for p in points}
    out = parse_grid(envelope, wanted, set(tb.measure))
    header = {k: v for k, v in envelope.items()
              if k not in ("corners", "measurements", "coverage")}
    return out, header


def parse_grid(envelope: dict, wanted: set, names: set[str]) -> dict:
    """Require one converged point and every finite measurement for each key."""
    if envelope.get("status") != "pass":
        raise SystemExit(f"grid failed: {json.dumps(envelope.get('error'))[-600:]}")
    out = {}
    for c in envelope.get("corners") or []:
        key = (c["process"], float(c["temperature_c"]))
        if key not in wanted or key in out or c.get("status") != "pass":
            raise SystemExit(f"unexpected, repeated or failed point {key}")
        values = {}
        for m in c.get("measurements") or []:
            name = m["name"]
            if name in values or m.get("value") is None or m.get("status") != "pass":
                raise SystemExit(f"{key}: repeated or failed measurement {name}")
            values[name] = float(m["value"])
            if not math.isfinite(values[name]):
                raise SystemExit(f"{key}: non-finite measurement {name}")
        if names - values.keys():
            raise SystemExit(f"{key}: missing measurements {names - values.keys()}")
        out[key] = values
    if wanted - out.keys():
        raise SystemExit(f"missing points {wanted - out.keys()}")
    return out
