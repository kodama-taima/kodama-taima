# KodamaTaima workflow — GitHub as the single source of truth

Email is an alarm bell, not the transport. Code, evidence, observations
and verdicts live in this repository.

## Roles

- **Owner** decides scope, publication, deployment and submission.
- **Developer** implements on branches, opens pull requests with evidence.
- **Independent reviewer** verifies against specs and the acceptance plan,
  and records an explicit verdict. Silence is not approval.

## Flow

1. Work lands on a branch; a pull request references RF/RNF and P-xx cases.
2. CI runs on every push and pull request: tests on Python 3.11–3.13,
   synthetic-only and secret scans, SHA-512 manifest artifact, Docker smoke.
3. Reviewer observations are issues (`[OBS]`) or PR review comments, each
   with evidence and the acceptance check that proves the fix.
4. The verdict is recorded in the PR or a `[VERDICT]` issue:
   APPROVED / APPROVED WITH OBSERVATIONS / NOT APPROVED.
5. `main` only receives reviewed, CI-green changes. Protect it in GitHub
   settings: require pull requests, require CI checks, require review,
   block force pushes.
6. Releases are tags (`vX.Y.Z`): the release workflow re-runs tests,
   packages the ZIP, publishes SHA-512 checksums and a build-provenance
   attestation.
7. Deployment is manual (`workflow_dispatch`) behind the protected
   `production` environment, so a human approves before anything ships.
   Connector credentials live in platform secrets, never in the repo.

## Routing marker

Reviewer instructions for this project carry the marker in the issue or PR
title so they are easy to route and audit. The marker identifies origin;
authorization for high-impact actions still comes from the owner.
