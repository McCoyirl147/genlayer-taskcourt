#!/usr/bin/env python3
"""Deploy or interact with TaskCourt on GenLayer Studionet (free test network).

The signing key is read from GENLAYER_PRIVATE_KEY, or from the portal agent wallet
file when --agent-wallet is passed. The key is never printed.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from genlayer_py import create_account, create_client
from genlayer_py.chains import studionet
from genlayer_py.contracts import actions

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "contracts" / "task_court.py"
RECORD = ROOT / "deployment.json"


def account_from_args(args):
    key = os.environ.get("GENLAYER_PRIVATE_KEY", "")
    if args.key_file:
        key = json.load(open(args.key_file))["private_key"]
    elif args.agent_wallet:
        key = json.load(open("/home/box/.genlayer-portal/agent_wallet.json"))["private_key"]
    if not key:
        sys.exit("No key: set GENLAYER_PRIVATE_KEY or pass --agent-wallet")
    return create_account(key)


def build_fees(client):
    pol = actions.get_current_fee_policy(client)
    if not pol.get("enabled"):
        return None
    return {"distribution": {
        "leaderTimeunitsAllocation": 300,
        "validatorTimeunitsAllocation": 300,
        "appealRounds": 0,
        "executionBudgetPerRound": int(pol["executionBudgetFloor"]) * 2,
        "executionConsumed": 0,
        "totalMessageFees": 0,
        "rotations": [3],
        "maxPriceGenPerTimeUnit": max(1, int(pol["genPerTimeUnit"]) * 2),
        "storageFeeMaxGasPrice": max(1, int(pol["storageUnitPrice"]) * 2),
        "receiptFeeMaxGasPrice": max(1, int(pol["receiptGasPrice"]) * 2),
    }}


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--agent-wallet", action="store_true")
    p.add_argument("--key-file", default="")
    p.add_argument("--deploy", action="store_true")
    p.add_argument("--call", help="write method name")
    p.add_argument("--view", help="view method name")
    p.add_argument("--args", default="[]", help="JSON list of arguments")
    p.add_argument("--address", default="")
    a = p.parse_args()

    acct = account_from_args(a)
    client = create_client(chain=studionet, account=acct)
    print("sender", acct.address)

    fees = build_fees(client)

    address = a.address or (json.load(open(RECORD))["contract_address"] if RECORD.exists() else "")

    if a.deploy:
        tx = client.deploy_contract(code=CONTRACT.read_text(), args=[], fees=fees)
        print("deploy tx", tx)
        rcpt = client.wait_for_transaction_receipt(transaction_hash=tx, retries=100, interval=3000)
        addr = None
        if isinstance(rcpt, dict):
            addr = rcpt.get("contract_address") or (rcpt.get("data") or {}).get("contract_address")
            print("status", rcpt.get("status_name") or rcpt.get("status"), "result", rcpt.get("result_name"))
        print("contract", addr)
        RECORD.write_text(json.dumps({"network": "studionet", "chain_id": 61999, "deploy_tx": tx if isinstance(tx, str) else tx.hex(), "contract_address": addr, "deployer": acct.address}, indent=2))
        return 0

    if a.view:
        print(json.dumps(client.read_contract(address=address, function_name=a.view, args=json.loads(a.args)), default=str))
        return 0

    if a.call:
        tx = client.write_contract(address=address, function_name=a.call, args=json.loads(a.args), fees=fees)
        print("tx", tx)
        rcpt = client.wait_for_transaction_receipt(transaction_hash=tx, retries=150, interval=4000)
        if isinstance(rcpt, dict):
            keep = {k: rcpt.get(k) for k in ("status_name", "result_name", "tx_execution_result_name") if k in rcpt}
            print(json.dumps(keep, default=str))
            cd = rcpt.get("consensus_data") or {}
            lr = cd.get("leader_receipt") if isinstance(cd, dict) else None
            if isinstance(lr, list) and lr:
                print("leader", json.dumps({k: lr[0].get(k) for k in ("execution_result", "result") if isinstance(lr[0], dict) and k in lr[0]}, default=str)[:1500])
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
