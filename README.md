# TaskCourt — Internet Court jury for agent marketplace jobs

**Internet Court: Partner Demo Lab project.** TaskCourt combines Internet Court-style dispute resolution with the use case of **Taskmarket** (by Daydreams), the agent job marketplace where GenLayer announced Internet Court as the AI jury that decides whether delivered work is good enough to get paid.

A client posts a paid task with a brief and acceptance criteria. A worker delivers. If they agree, they settle instantly. If the client disputes the delivery, a GenLayer AI jury reads the live brief, the deliverable and evidence from both sides, rules **TRUE**, **FALSE** or **UNDETERMINED** on the statement *"the deliverable meets the acceptance criteria"*, derives the escrow split, and writes the result to the worker's reputation.

## Why this fits the mission

- **Internet Court's three-key model.** Mutual agreement (2-of-2) settles without a jury: the client can `accept`, or the worker can `concede` a dispute. The jury (resolution key) is only convened when they disagree.
- **Internet Court verdicts.** The jury returns TRUE / FALSE / UNDETERMINED, the same verdict set Internet Court uses.
- **GenLayer is central, not decorative.** The ruling depends on validators independently reading live web pages and judging natural-language criteria, which no deterministic contract can do.
- **Partner workflow.** The job lifecycle mirrors a marketplace task: brief, delivery, acceptance or dispute, evidence, ruling, settlement, reputation. The settlement split is recorded for the escrow layer (for example Taskmarket's escrow) to execute.
- **Reputation write-back.** Internet Court describes adjudication as deciding what happened and writing the verdict back as reputation. `get_reputation(worker)` keeps jobs, accepted, rejected, split and a 0–100 score per worker.
- **Reproducible.** A web interface (`web/index.html`) lets anyone browse jobs, read rulings and worker reputation, and, with a wallet on Studionet, open, deliver, dispute and convene the jury. `scripts/demo.sh` is the original builder's local demo script.

## Contract lifecycle

| Step | Method | Who |
|---|---|---|
| Open a job with brief URL, 1–8 criteria, worker, price (USDC cents, recorded not held) | `open_job` | client |
| Post the deliverable URL | `deliver` | worker |
| Accept the delivery (mutual agreement, 100% to worker) | `accept` | client |
| Dispute with a statement | `dispute` | client |
| Concede the dispute (mutual agreement, 100% refund) | `concede` | worker |
| File up to 3 public evidence URLs per side | `submit_evidence` | client or worker |
| Declare no more evidence | `close_evidence` | client or worker |
| Convene the jury, only after both parties closed evidence or 24 hours after the dispute | `convene_jury` | anyone |
| Appeal once; a fresh jury round is final | `appeal` | client or worker |
| Waive your own appeal; final once both parties have waived | `waive_appeal` | client or worker |
| Finalize: after the 24-hour appeal window anyone may finalize; before that, a party only waives its own appeal | `finalize` | anyone after the window; client or worker before it |

**Evidence window.** After a dispute, the jury cannot be convened until both parties have called `close_evidence`, or until 24 hours have passed since the dispute. This stops one side from sending the case to the jury before the other side has filed evidence.

**Appeal window.** A jury ruling stays open to appeal for 24 hours. During that time one party calling `finalize` only waives its own appeal, so the winning side cannot remove the losing side's appeal. The ruling becomes final early only if both parties waive, and after 24 hours anyone can finalize it.

Settlement derived from the verdict: TRUE → 100% worker, FALSE → 100% client refund, UNDETERMINED → 50/50.

### Consensus

Custom validator with `gl.vm.run_nondet(leader_fn, validator_fn)`. Each validator fetches the brief, deliverable and every evidence page itself. A validator accepts the leader's result only if:

- the leader returned normally;
- the verdict is TRUE / FALSE / UNDETERMINED, there is one valid finding per criterion, the verdict does not contradict the findings (TRUE requires every criterion `met`), and the split matches the verdict;
- the validator's own independent ruling gives the **same verdict** and the **same finding for every criterion**.

Safety rules: if the brief or the deliverable cannot be read, the verdict is forced to UNDETERMINED rather than punishing either side. A model verdict that contradicts its own criterion findings is downgraded to UNDETERMINED. Pages and party notes are treated as untrusted evidence (prompt-injection guard).

The contract holds no funds. It records the ruling and the settlement the escrow should execute.

## Known limitations

- **Reputation updates before a ruling is final.** In the current deployment, the worker's reputation and the recorded settlement are updated when the jury issues its first ruling, during the appeal window. An appeal corrects those records afterwards. Rely only on rulings whose status is `final`; any escrow acting on TaskCourt should check `status == "final"`.

## Hosted demo and video

- Live web app: https://2.29.111.151/taskcourt/
- Demo video, 43.5 seconds, 1080p 16:9: https://2.29.111.151/taskcourt/taskcourt-demo-16x9.mp4
- Demo video, vertical 9:16: https://2.29.111.151/taskcourt/taskcourt-demo-9x16.mp4

The video uses captures of the hosted app and the GenLayer Studio Explorer. The Internet Court, GenLayer and Taskmarket logos appear to identify the products in this independent partner demo; they belong to their respective owners.

## Web interface

`web/index.html` is a single static page using genlayer-js from a CDN. It reads jobs, rulings and reputation from Studionet without a wallet, and writes through a browser wallet connected to Studionet (chain 61999). Open it with `?contract=0x...` to point at another deployment. The parameter is accepted only if it is a 0x-prefixed 40-hex address, and it is rendered as text, never as HTML; any other value is ignored. If another contract is selected, the page shows a warning. Data returned by any contract is treated as untrusted and escaped before rendering, and links built from contract data allow only http and https URLs. The page also checks the execution result of a transaction before reporting it as successful. The job actions include closing evidence and waiving an appeal.

```bash
python3 -m http.server 8080 --directory web
```

## Tests

Direct-mode tests, 15 passing:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest tests/ -q
```

They cover opening and validation, roles and delivery, mutual acceptance, worker concession, evidence limits and side tagging, a FALSE ruling followed by an appeal that changes the settlement and corrects reputation, inconsistent TRUE downgraded to UNDETERMINED, unavailable brief forced to UNDETERMINED, malformed jury output, the evidence window (jury blocked until both parties close evidence or the window expires), the appeal window (one party finalizing early cannot block the other party's appeal, both waivers finalize early, expiry allows anyone to finalize), and validator agreement and disagreement (including inconsistent verdicts, wrong splits and leader errors). `genvm-lint lint` passes.

## Deployment and live demo

GenLayer Studionet (chain 61999), deployed from a throwaway test wallet:

- Contract: `0x69b61a4cE6f332A92450d022375742bA6bEEc5ba`
- Deploy tx: `0xbbca9171b6a3d269c6a95903167a85cb481337b6bc87b72c7d8db4145e115cda`
- Studio: https://studio.genlayer.com/?import-contract=0x69b61a4cE6f332A92450d022375742bA6bEEc5ba
- Explorer: https://explorer-studio.genlayer.com/address/0x69b61a4cE6f332A92450d022375742bA6bEEc5ba
- Previous deployment, before the evidence-window and appeal-window fixes: `0x3599aabb4543b79C02866AbD4351a4d7CE5d7369` (superseded)

Live demo, job #1 (25.00 USDC recorded price). Brief: https://github.com/psf/requests/issues/6666 (asks for certifi to be optional). Deliverable: https://github.com/psf/requests/pull/6667. Criteria: "The pull request makes the certifi dependency optional" and "The pull request includes tests for the change". The client disputed; the worker filed the PR files page as evidence. Convening the jury before either side closed evidence was rejected by the contract (`0x66ed3d4ca8ddbf0281219dee8fe6201e252e21e8edd5d121f36faa9fb06a73ce`). Both parties then closed evidence and the jury was convened.

| Step | Tx |
|---|---|
| open_job | `0xfc9dfeb1ed85210c245d163f84b2ad4c048301482b6392bcbffd87836b1af994` |
| deliver (worker) | `0x2524714eb3703846bd60ad36dae0aca5dcc3572d57c360c5e232ec97f1a20c4a` |
| dispute (client) | `0x89286e82ee09e9ed46a807a59dd49e02065e497b7a9034631fcfb0e943cd5b74` |
| submit_evidence (worker) | `0x403a8c2516ecce6c41796290236b031e2306aadcec30efb904fcbd52255f43a4` |
| close_evidence (client) | `0x44d2ded307c8b1aff4f41fe473b6c57ce5ee97815de1101393a792f2cd97b38e` |
| close_evidence (worker) | `0x4e968310a8cf4c3fb2a2a87cc41d6d76c20eb67840dcdd4895873f392d7a2d9c` |
| convene_jury | `0x4fe1ca9ff49cd3828856d7d6cb9e0504336514229446ebe2fd5413adfb6e03b5` |

Jury ruling: **FALSE**, findings `not_met`, `not_met`: "The PR addresses concurrent performance of root certificate reloading, not making certifi optional as requested in issue #6666." Settlement recorded: worker 0.00 USDC, client refund 25.00 USDC. Worker reputation: 1 job, 1 rejected, score 0. The job stays `ruled` during the appeal window. `scripts/demo.sh` (uses two test wallets, one per side) is specific to the original builder's machine (local paths, wallet files and hardcoded job ID 1) and must be adapted before it can be replayed.
