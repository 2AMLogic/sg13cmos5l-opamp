# Work Plan

Backlog snapshot from current GitHub label state, maintained by the Guide role.

The body reflects the labels at the generated timestamp. See GitHub for the latest state.

<!-- Maintained automatically by the Guide triage agent. Manual edits are fine but may be overwritten. -->

<!-- guide:plan-body:start -->
_Generated: 2026-12-30T16:56:19Z (snapshot; compare against live labels)_
## Operator Attention: Merge-Risk-Hold Pileup

Judge-approved PRs under a hold (`loom:blocked` or `loom:operator`) — a human merge decision, or the prerequisite shown, is missing.

- **#7**: spec: propose target specification, 1.2 V first *(held: champion merge-risk hold)*
- **#10**: Choose the compensation capacitor: cap_cmomi (bench, record, DR 0002 proposed) *(held: champion merge-risk hold)*
- **#11**: Choose the amplifier topology: folded cascode, with gm/ID data and 45-point DC gain (DR-0003 proposed) *(held: champion merge-risk hold)*

## Very Important

`loom:very-important` (one counts per workspace); every stage takes these first.

_None._

## Important

`loom:important`; taken before unlabelled work.

- **#1**: Take the draft target specification through EE and market review
- **#3**: Choose the compensation capacitor: metal-metal or MOS
- **#4**: Measure the transistors and choose a topology that can reach 60 dB of gain and 50 dB of rejection
- **#6**: Compensate the amplifier with margin for resistor spread, drawn fingers and layout *(held)*

## Ready

Human-approved issues (`loom:issue`) ready for implementation — excluding held (`loom:blocked`/`loom:operator`/`loom:frozen`), `loom:building`, and issues with an open linked PR (native admission `OPEN_PR`; listed under Issues with Open PRs).

_None._

## Issues with Open PRs (Not Dispatchable)

`loom:issue` issues an open linked PR already holds — native admission would refuse them (`OPEN_PR`); listed with the PR and its stage, not counted above.

_None._

## In Progress

Issues currently being built (`loom:building`).

- **#1**: Take the draft target specification through EE and market review
- **#3**: Choose the compensation capacitor: metal-metal or MOS
- **#4**: Measure the transistors and choose a topology that can reach 60 dB of gain and 50 dB of rejection

## PRs Awaiting Review

PRs waiting on Judge (`loom:review-requested`).

_None._

## Approved (Awaiting Merge)

PRs that passed review (`loom:pr`); unmarked PRs are queued for Champion auto-merge, PRs marked `*(held …)*` are not (the hold decides), and PRs marked `*(draft: not queued)*` are drafts the Champion queue skips.

- **#7**: spec: propose target specification, 1.2 V first *(held: champion merge-risk hold)*
- **#10**: Choose the compensation capacitor: cap_cmomi (bench, record, DR 0002 proposed) — closes #3 *(held: champion merge-risk hold)*
- **#11**: Choose the amplifier topology: folded cascode, with gm/ID data and 45-point DC gain (DR-0003 proposed) — closes #4 *(held: champion merge-risk hold)*

## Proposed

Issues carrying `loom:curated`.

- **#1**: Take the draft target specification through EE and market review *(curated)*
- **#3**: Choose the compensation capacitor: metal-metal or MOS *(curated)*
- **#4**: Measure the transistors and choose a topology that can reach 60 dB of gain and 50 dB of rejection *(curated)*
- **#6**: Compensate the amplifier with margin for resistor spread, drawn fingers and layout *(curated)* *(held)*

## Proposed (Architect / Hermit)

- **#17**: Remove the shared result buffer from local grid runs *(hermit)*
- **#18**: Construct the resolved PDK once after install validation *(hermit)*

## Epics

_None._

## Backlog Balance

| Bucket | Count |
|------|-------|
| Operator merge-risk holds | 3 |
| Very important | 0 |
| Important | 4 |
| Ready (`loom:issue`, net of holds/building/open-linked-PRs) | 0 |
| In Progress (`loom:building`) | 3 |
| Held, no other bucket | 0 |
| PRs awaiting review | 0 |
| Approved PRs awaiting merge | 3 |
| Curated | 4 |
| Architect / Hermit proposals | 2 |
| Active epics | 0 |
<!-- guide:plan-body:end -->
