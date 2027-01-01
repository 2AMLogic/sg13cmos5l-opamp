# design

Schematics (xschem).

- `opamp_fc.sch`: folded-cascode first stage and common-source second stage
  (`spec/decision-records/0003-amplifier-topology.md`, proposed). Cc and Rz are
  ideal placeholders.
- `netlist/opamp_fc.spice`: its export. Regenerate with `klt netlist`, never raw
  `xschem`, then rerun `sim/dc-gain/bench.py`:

```bash
source sim/env.sh
klt netlist design/opamp_fc.sch -o design/netlist/opamp_fc.spice \
  --rcfile design/xschemrc --block --relative-paths
```

Add `--check` to compare the committed netlist with the schematic.
