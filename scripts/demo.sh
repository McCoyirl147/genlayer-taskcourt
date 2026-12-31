#!/bin/bash
# Live demo on Studionet. Client = throwaway test wallet, worker = portal agent test wallet (both ours).
cd /workspace/genlayer-taskcourt
C=../genlayer-builder/.worker_test_wallet.json
W=/home/box/.genlayer-portal/agent_wallet.json
WORKER=$(python3 -c "import json;print(json.load(open('$W'))['address'])")
run() { echo "=== $*"; "$@"; }
run .venv/bin/python scripts/studionet.py --key-file $C --call open_job --args "[\"Does PR #6667 resolve issue #6666?\", \"https://github.com/psf/requests/issues/6666\", [\"The pull request makes the certifi dependency optional\", \"The pull request includes tests for the change\"], \"$WORKER\", 2500]"
run .venv/bin/python scripts/studionet.py --key-file $W --call deliver --args '[1, "https://github.com/psf/requests/pull/6667"]'
run .venv/bin/python scripts/studionet.py --key-file $C --call dispute --args '[1, "The pull request changes certificate reloading but does not make certifi optional, and I cannot see tests."]'
run .venv/bin/python scripts/studionet.py --key-file $W --call submit_evidence --args '[1, "https://github.com/psf/requests/pull/6667/files", "Files changed in the pull request"]'
run .venv/bin/python scripts/studionet.py --key-file $C --call close_evidence --args '[1]'
run .venv/bin/python scripts/studionet.py --key-file $W --call close_evidence --args '[1]'
run .venv/bin/python scripts/studionet.py --key-file $C --call convene_jury --args '[1]'
run .venv/bin/python scripts/studionet.py --key-file $C --view get_job --args '[1]'
run .venv/bin/python scripts/studionet.py --key-file $C --view get_reputation --args "[\"$WORKER\"]"
