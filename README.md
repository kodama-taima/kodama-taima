# KodamaTaima

**The guardian spirit of the grow** — an autonomous cultivation agent for
personal 3×3 ft (≈1×1 m) grow nodes, built for Hack-mas.

The kodama is the tree spirit that answers from the forest; *taima* is the
plant it guards. KodamaTaima listens to the tent, decides with deterministic
rules, explains with cited sources or abstains, and never takes a delicate
action without human approval.

> **Demo data is 100% synthetic and declared as such.** No real plants,
> people, locations or private corpus anywhere in this repository.

## Principles

- **Rules decide; the language model explains.** The sensor → rule → action
  loop never depends on an LLM or RAG.
- **Local-first edge.** Schedules and safety rules run in the node without
  internet; the plant does not notice if the central agent dies.
- **Human gate + kill switch.** Delicate actions wait for recorded human
  approval. The kill switch cuts governed outputs and blocks approvals.
- **Evidence ledger.** Readings, deviations, proposals, approvals,
  executions and verifications are hash-chained with SHA-512.
- **Cited or silent.** Explanations carry source, date and confidence — or
  the agent abstains and says so.
- **Manual-assisted irrigation by default.** Automatic watering is an
  opt-in module per node, with hard volume limits and a leak cutoff.

## Status

v0.2.0 — deterministic core plus the full chained demo story: node/plug
model, versioned rules, photoperiod 18/6, VPD, safe state after outage,
deviation detection for the six catalogued faults plus declared-unknown,
incident lifecycle with human approval and kill switch, SHA-512 ledger,
offline edge simulation, synthetic tent simulator with injectable
deviations, cited-knowledge layer with abstention, connector adapters with
fallbacks (Pinecone / Box / Deepgram, credentials never inside the
deployment), visual triage with declared uncertainty, assignment book with
per-member privacy, member/operator experience, activatable Ugliest Sweater
mode over the professional default, and one-command demo deployment
(see `docs/DEPLOY.md`).

## Run the tests

```sh
python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m kodamataima   # demo at http://localhost:8080
```

No third-party dependencies: Python 3.11+ standard library only, so the demo
deploys with minimal configuration.

## Layout

```
src/kodamataima/
  rules.py       versioned thresholds, VPD, photoperiod, safe state
  node.py        telemetry model and deviation detection
  supervisor.py  incidents, approval gate, kill switch, edge simulation
  ledger.py      SHA-512 hash-chained evidence ledger
  simulator.py   synthetic tent with injectable deviations
tests/           mapped to the acceptance plan (P-xx)
```
