# sg13cmos5l-opamp — agent instructions

Open-source canary block: an operational amplifier on the IHP SG13CMOS5L PDK,
designed and verified by AI agents — an **analog** block.

- **PDK**: IHP SG13CMOS5L (open PDK).
  Schematics in xschem, simulation in ngspice.
  Layout, DRC, and LVS go through klayout-tools (`klt`).
- **Friction protocol (the canary's job)**: every time klayout-tools is
  awkward, missing a capability, or wrong for what you need, file an issue at
  `2AMLogic/klayout-tools` describing the tool gap generically — that tracker is
  scoped to the tool, so keep design-specific detail (spec values, this repo's
  content) out of it and describe the gap, not the design.
- **Verification is the product**: no claim without a testbench. Recorded
  results are append-only evidence; a result is not superseded by deletion, it
  is superseded by a later record that says why.
- Spec changes go through `spec/` with a decision record. Agents do not relax
  the ratified spec to make a result pass.
- **Ratification is a merged PR, and the status line merges with it.**
  Open the record's PR with `Status: proposed`. When ready, set
  `Status: RATIFIED` or mark only the ratified rows for a partial ratification.
  Push the status change in the ratifying PR before requesting any review.
  A change to a spec row or bound needs an EE review and a market review; a
  process record (no spec row or bound) needs only the EE review (the market
  key records `not-applicable`, with no market assessment), and a record
  whose classification is unclear gets both. The reviewers must be distinct,
  and neither may have authored the PR or the design. They follow
  centrally pinned instructions and record their reviews against that head.
  Those current-head reviews are the ratification (2AMLogic/loom#16708);
  no operator sign-off is needed. Before merging, require `GATE: PASS` from
  `loom-daemon ratification-lane status <PR>`. Read the output: the command
  also exits successfully on `GATE: HOLD`. Other merge gates still apply.
  The operator can veto within 24 hours of the forge merge timestamp. If you
  push again, repeat the reviews that apply on the new head. Keep reviewer
  files out of this repo.
- **Scope discipline: do not port the SG13G2 circuit unchanged.** Its MIM
  compensation capacitor does not exist here, and
  `2AMLogic/sg13g2-opamp#332` replaces its topology for low gain, common-mode
  rejection and supply rejection. Read that issue before drawing anything. If a
  new topology record has landed there, take it by a pinned commit instead of
  deciding a second one here.
- **Targets come before measurements.** The sibling ratified bounds equal to
  what its first circuit achieved, rounded. Four of them then failed
  by a rounding error. Never set a bound from a result.
- **Keep to one supply.** The draft is 1.2 V with low-voltage devices only.
  Do not mix in 3.3 V devices. A 3.3 V version needs its own decision record.
- **This is not a drop-in error amplifier.** Do not claim that this block
  replaces the amplifiers inside the bandgap or regulator on this process. They
  run from 3.3 V.
- **No SiGe HBT, no MIM capacitor, no isolated NMOS.** The metal-metal (MoM)
  capacitor models return one nominal value at every corner and have no
  mismatch. Sweep the value explicitly and say so in the record.

## Harness bootstrap

Copy the environment half from `2AMLogic/sg13cmos5l-bandgap`: `sim/pdk.json`
(the pinned PDK commit), `sim/env.sh`, `sim/smoke/` and the way its runner
stages model files. Copy the bench half from `2AMLogic/sg13g2-opamp`: its
`sim/open-loop-ac/`, `sim/slew-rate/`, `sim/input-noise/`, `sim/input-offset/`,
`sim/cmrr-mismatch/` and `sim/output-swing/`. Do not start a third harness. See
issue #2.

Known before the first run:

- `sim/harness` loads one model library file per run. This block needs MOS,
  resistor and capacitor libraries, which are separate files on this PDK.
- `sim/harness` does not load the compiled (OSDI) device models. Without
  `psp103.osdi` every transistor is an unknown model.
- Break the feedback loop with the inverting input at AC ground. The sibling
  left it floating, and had to replace its gain and supply-rejection records.
- Transistor mismatch is off by default at the pinned PDK commit. Set `mm_ok=1`
  on each transistor card, or a Monte Carlo run shows zero spread.

<!-- BEGIN LOOM ORCHESTRATION -->
This repository uses [Loom](https://github.com/2AMLogic/loom) for AI-powered development orchestration — see the Loom repository for the full guide (roles, labels, worktrees, configuration). When installed, Loom also writes a locally-substituted copy of that guide to `.loom/CLAUDE.md`.

Work is coordinated through `loom:` labels on issues and pull requests, and the same roles run either under `loom-daemon` or by hand in an attended session — daemon mode is optional. Create the labels once with `.loom/scripts/sync-labels.sh` (an install ships `.github/labels.yml` but does not create the labels on the forge). A pull request ready for review carries `loom:review-requested`; Judge reviews it and applies `loom:pr` (approved) or `loom:changes-requested`; Doctor fixes a `loom:changes-requested` pull request and returns it to `loom:review-requested`. Only a `loom:pr` pull request gets merged, and always via this repo's merge script (`.loom/scripts/merge-pr.sh`) — never a raw forge merge command such as `gh pr merge`. Full state machine: `.loom/docs/label-state-machine.md`.
<!-- END LOOM ORCHESTRATION -->

<!-- BEGIN REPO-SKILLS -->
This repository has [Repo Skills](https://github.com/2AMLogic/repo) v0.31.17 installed —
general repository hygiene and environment commands invoked as `/repo:<command>`. Run
`/repo:help` for the command list, or see `.claude/skills/repo/SKILL.md` for the full
guide. Hygiene commands apply safe, reversible fixes by default and report each
change; run with `--ask` to review first, and `--prune` to allow irreversible
removals. Managed by `install.sh` — edit outside the markers only.
<!-- END REPO-SKILLS -->
