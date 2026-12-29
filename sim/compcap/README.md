# compcap: compensation-capacitor candidates (issue #3)

Capacitance, series loss, model substrate path and MOS process spread of
`cap_cmomi`, `cap_cmomf`, `moscap_n` and `moscap_p` at about 1 pF. The choice it
feeds is [decision record 0002](../../spec/decision-records/0002-compensation-capacitor.md).
The drawn capacitors and their DRC / extract / LVS results are in
[`layout/compcap/`](../../layout/compcap/).

```bash
python3 sim/compcap/bench.py --dry-run   # validate the three klt sim requests
python3 sim/compcap/bench.py             # run through klt sim, write records/<id>.md
```

Needs the PDK and OSDI objects from [`sim/README.md`](../README.md). The run
goes to whatever backend `KLT_SIM_BACKEND` selects. A record is never edited; a
new run adds a new one.

`bench.py` is a bench-specific driver on `sim/harness` (PDK resolution, model
hashes, record ids). `harness.cli` has no MOS-capacitor library family and no
Monte Carlo request.
