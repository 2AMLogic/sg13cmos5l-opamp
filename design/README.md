# design

Schematics (xschem).

- `opamp_fc.sch`: folded-cascode first stage and common-source second stage
  (`spec/decision-records/0003-amplifier-topology.md`, proposed). Cc is a
  `cap_cmomi` and Rz an `rppd`
  (`spec/decision-records/0005-compensation.md`, proposed). The resistor's body
  is on `vss`: the symbol's default `sub!` would leave it on a node that nothing
  drives once the amplifier is a subcircuit.
- `netlist/opamp_fc.spice`: its export. Regenerate with `klt netlist`, never raw
  `xschem`, then rerun `sim/dc-gain/bench.py` and `sim/compensation/bench.py`:

```bash
source sim/env.sh
klt netlist design/opamp_fc.sch -o design/netlist/opamp_fc.spice \
  --rcfile design/xschemrc --block --relative-paths
```

Add `--check` to compare the committed netlist with the schematic.
