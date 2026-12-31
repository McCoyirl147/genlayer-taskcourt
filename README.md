# TaskCourt — Internet Court jury for agent marketplace jobs

**Internet Court: Partner Demo Lab project.** TaskCourt combines Internet Court-style dispute resolution with the use case of **Taskmarket** (by Daydreams), the agent job marketplace where GenLayer announced Internet Court as the AI jury that decides whether delivered work is good enough to get paid.

A client posts a paid task with a brief and acceptance criteria. A worker delivers. If they agree, they settle instantly. If the client disputes the delivery, a GenLayer AI jury reads the live brief, the deliverable and evidence from both sides, rules **TRUE**, **FALSE** or **UNDETERMINED** on the statement *"the deliverable meets the acceptance criteria"*, derives the escrow split, and writes the result to the worker's reputation.

## Why this fits the mission

- **Internet Court's three-key model.** Mutual agreement (2-of-2) settles without a jury: the client can `accept`, or the worker can `concede` a dispute. The jury (resolution key) is only convened when they disagree.
- **Internet Court verdicts.** The jury returns TRUE / FALSE / UNDETERMINED, the same verdict set Internet Court uses.
- **GenLayer is central, not decorative.** The ruling depends on validators independently reading live web pages and judging natural-language criteria, which no deterministic contract can do.
- **Partner workflow.** The job lifecycle mirrors a marketplace task: brief, delivery, acceptance or dispute, evidence, ruling, settlement, reputation. The settlement split is recorded for the escrow layer (for example Taskmarket's escrow) to execute.
- **Reputation write-back.** Internet Court describes adjudication as deciding what happened and writing the verdict back as reputation. `get_reputation(worker)` keeps jobs, accepted, rejected, split and a 0–100 score per worker.
- **Reproducible.** A web interface (`web/index.html`) lets anyone browse jobs, read rulings and worker reputation, and, with a wallet on Studionet, open, deliver, dispute and convene the jury. `scripts/demo.sh` replays the live demo.

## Contract lifecycle

| Step | Method | Who |
|---|---|---|
| Open a job with brief URL, 1–8 criteria, worker, price (USDC cents, recorded not held) | `open_job` | client |
| Post the deliverable URL | `deliver` | worker |
| Accept the delivery (mutual agreement, 100% to worker) | `accept` | client |
| Dispute with a statement | `dispute` | client |
| Concede the dispute (mutual agreement, 100% refund) | `concede` | worker |
| File up to 3 public evidence URLs per side | `submit_evidence` | client or worker |
| Convene the jury | `convene_jury` | anyone |
| Appeal once; a fresh jury round is final | `appeal` | client or worker |
| Accept the ruling without appeal | `finalize` | client or worker |

Settlement derived from the verdict: TRUE → 100% worker, FALSE → 100% client refund, UNDETERMINED → 50/50.

### Consensus

Custom validator with `gl.vm.run_nondet(leader_fn, validator_fn)`. Each validator fetches the brief, deliverable and every evidence page itself. A validator accepts the leader's result only if:

- the leader returned normally;
- the verdict is TRUE / FALSE / UNDETERMINED, there is one valid finding per criterion, the verdict does not contradict the findings (TRUE requires every criterion `met`), and the split matches the verdict;
- the validator's own independent ruling gives the **same verdict** and the **same finding for every criterion**.

Safety rules: if the brief or the deliverable cannot be read, the verdict is forced to UNDETERMINED rather than punishing either side. A model verdict that contradicts its own criterion findings is downgraded to UNDETERMINED. Pages and party notes are treated as untrusted evidence (prompt-injection guard).

The contract holds no funds. It records the ruling and the settlement the escrow should execute.

## Hosted demo and video

- Live web app: https://2.29.111.151/taskcourt/
- Demo video, 43.5 seconds, 1080p 16:9: https://2.29.111.151/taskcourt/taskcourt-demo-16x9.mp4
- Demo video, vertical 9:16: https://2.29.111.151/taskcourt/taskcourt-demo-9x16.mp4

The video uses captures of the hosted app and the GenLayer Studio Explorer. The Internet Court, GenLayer and Taskmarket logos appear to identify the products in this independent partner demo; they belong to their respective owners.

## Web interface

`web/index.html` is a single static page using genlayer-js from a CDN. It reads jobs, rulings and reputation from Studionet without a wallet, and writes through a browser wallet connected to Studionet (chain 61999). Open it with `?contract=0x...` to point at another deployment.

```bash
python3 -m http.server 8080 --directory web
```

## Tests

Direct-mode tests, 11 passing:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q
```

They cover opening and validation, roles and delivery, mutual acceptance, worker concession, evidence limits and side tagging, a FALSE ruling followed by an appeal that changes the settlement and corrects reputation, inconsistent TRUE downgraded to UNDETERMINED, unavailable brief forced to UNDETERMINED, malformed jury output, finalizing, and validator agreement and disagreement (including inconsistent verdicts, wrong splits and leader errors). `genvm-lint lint` passes.

## Deployment and live demo

GenLayer Studionet (chain 61999), deployed from a throwaway test wallet:

- Contract: `0x3599aabb4543b79C02866AbD4351a4d7CE5d7369`
- Deploy tx: `0x831cfe5c41c4bf6dc67bd188fb5b5299a1e66e53268a5d180d31c119c2fde6d3`
- Studio: https://studio.genlayer.com/?import-contract=0x3599aabb4543b79C02866AbD4351a4d7CE5d7369
- Explorer: https://explorer-studio.genlayer.com/address/0x3599aabb4543b79C02866AbD4351a4d7CE5d7369

Live demo, job #1 (25.00 USDC recorded price). Brief: https://github.com/psf/requests/issues/6666 (asks for certifi to be optional). Deliverable: https://github.com/psf/requests/pull/6667. Criteria: "The pull request makes the certifi dependency optional" and "The pull request includes tests for the change". The client disputed; the worker filed the PR files page as evidence.

| Step | Tx |
|---|---|
| open_job | `0x0083fc69708daca7b1198e1b9bcfe125a099d7c23ad68a82b44a1c9a90ab187b` |
| deliver (worker) | `0x62fea19e1f5fbbbfd6c085f49655779f5b4ae9de1eaa228d97f33177f7234b7e` |
| dispute (client) | `0xf2f37a5b8fa5362465a56af4ca1d82407e735a979705b4ec8a9f3d35afca57dc` |
| submit_evidence (worker) | `0x3e181671903c6f1926c1e2af650f30927ac3fcd0a27b857c766fff4332afa388` |
| convene_jury | `0xb391c9061d1631c20d01428f987c2cb19e83ba79bd4582bd90480b832eb70434` |

Jury ruling: **FALSE**, findings `not_met`, `not_met`: "The deliverable is a performance fix unrelated to making certifi optional, and there is no evidence of included tests." Settlement recorded: worker 0.00 USDC, client refund 25.00 USDC. Worker reputation: 1 job, 1 rejected, score 0. Replay with `scripts/demo.sh` (uses two test wallets, one per side).
