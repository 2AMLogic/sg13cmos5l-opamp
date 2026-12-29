"""All corners and temperatures of a bench as one ``klt sim`` request.

The harness's ``fleet.run_grid`` sends one request per temperature. On a
saturated fleet each request waits for admission on its own, so the issue #4
benches send the whole grid as one, and retry a capacity refusal.
"""

import json
from pathlib import Path

from harness import fleet

ATTEMPTS = 6
REFUSED = ("batch_no_capacity", "batch_concurrency_cap")


def run(tb, pdk, points, work: Path) -> tuple[dict, dict]:
    """``({(corner, temp): measurements}, envelope header)``; raises unless
    every point passed with every measurement."""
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
    out = {}
    for c in envelope.get("corners") or []:
        values = {m["name"]: float(m["value"]) for m in c.get("measurements") or []
                  if m.get("value") is not None}
        if c.get("status") == "pass" and not set(tb.measure) - set(values):
            out[(c["process"], float(c["temperature_c"]))] = values
    wanted = {(p.corner.name, p.temp_c) for p in points}
    if set(out) != wanted:
        raise SystemExit(f"{len(wanted - set(out))} of {len(wanted)} points missing or "
                         f"failed: {json.dumps(envelope.get('error'))[-600:]}")
    header = {k: v for k, v in envelope.items()
              if k not in ("corners", "measurements", "coverage")}
    return out, header
