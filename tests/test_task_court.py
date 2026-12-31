import json

BRIEF = "https://github.com/example/market/issues/12"
DELIV = "https://github.com/example/market/pull/15"
EV_W = "https://github.com/example/market/pull/15/files"
EV_C = "https://github.com/example/market/issues/12#issuecomment-1"
CLIENT = "0x" + "1a" * 20
WORKER = "0x" + "2b" * 20
PUBLIC = "0x" + "3c" * 20
CRITERIA = ["Adds a --json output flag", "Includes tests for the new flag", "Updates the README"]


def _llm(payload):
    return json.dumps(json.dumps(payload))


def _ruling(verdict, findings, reasoning="Ruled on the live pages."):
    return _llm({"verdict": verdict, "criteria": [{"finding": f, "note": "n"} for f in findings], "reasoning": reasoning})


def _pages(vm, brief_status=200):
    body = "<html><body>" + "Issue and pull request text describing the task and the delivered change. " * 3 + "</body></html>"
    vm.mock_web(r"issues/12", {"status": brief_status, "body": body if brief_status == 200 else "missing"})
    vm.mock_web(r"pull/15", {"status": 200, "body": body})


def _open(vm, c, price=2500):
    with vm.prank(CLIENT):
        return c.open_job("Add JSON output", BRIEF, CRITERIA, WORKER, price)


def _deliver(vm, c, jid):
    with vm.prank(WORKER):
        c.deliver(jid, DELIV)


def _dispute(vm, c, jid):
    with vm.prank(CLIENT):
        c.dispute(jid, "The README was not updated and tests are missing.")


def _convene(vm, c, jid):
    """Both parties close evidence so the jury may be convened inside the evidence window."""
    for who in (CLIENT, WORKER):
        with vm.prank(who):
            c.close_evidence(jid)
    return c.convene_jury(jid)


def test_open_validation(direct_vm, direct_deploy):
    direct_vm.check_pickling = True
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    j = json.loads(c.get_job(jid))
    assert j["status"] == "open" and j["client"] == CLIENT and j["worker"] == WORKER
    with direct_vm.prank(CLIENT):
        with direct_vm.expect_revert("different addresses"):
            c.open_job("x", BRIEF, CRITERIA, CLIENT, 100)
        with direct_vm.expect_revert("Invalid brief URL"):
            c.open_job("x", "http://example.org/b", CRITERIA, WORKER, 100)
        with direct_vm.expect_revert("between 1 and 8"):
            c.open_job("x", BRIEF, [], WORKER, 100)
        with direct_vm.expect_revert("price_usdc_cents"):
            c.open_job("x", BRIEF, CRITERIA, WORKER, 0)
    assert json.loads(c.list_jobs())[0]["id"] == 1


def test_roles_and_delivery(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("Only the assigned worker"):
            c.deliver(jid, DELIV)
    with direct_vm.prank(CLIENT):
        with direct_vm.expect_revert("delivered job"):
            c.accept(jid)
    _deliver(direct_vm, c, jid)
    assert json.loads(c.get_job(jid))["status"] == "delivered"


def test_mutual_acceptance_settles_without_jury(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c, 2500)
    _deliver(direct_vm, c, jid)
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("Only the client"):
            c.accept(jid)
    with direct_vm.prank(CLIENT):
        c.accept(jid)
    j = json.loads(c.get_job(jid))
    assert j["status"] == "settled_accepted" and j["settled_by"] == "mutual_agreement"
    assert j["settlement"]["worker_usdc_cents"] == 2500
    rep = json.loads(c.get_reputation(WORKER))
    assert rep["accepted"] == 1 and rep["score"] == 100
    assert c.get_total_rulings() == 0


def test_worker_concede(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("disputed job"):
            c.concede(jid)
    _dispute(direct_vm, c, jid)
    with direct_vm.prank(CLIENT):
        with direct_vm.expect_revert("Only the worker"):
            c.concede(jid)
    with direct_vm.prank(WORKER):
        c.concede(jid)
    j = json.loads(c.get_job(jid))
    assert j["status"] == "settled_rejected" and j["settlement"]["client_usdc_cents"] == 2500


def test_evidence_rules(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("while the job is disputed"):
            c.submit_evidence(jid, EV_W, "early")
    _dispute(direct_vm, c, jid)
    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("Only the client or the worker"):
            c.submit_evidence(jid, EV_W, "outsider")
    for i in range(3):
        with direct_vm.prank(WORKER):
            c.submit_evidence(jid, EV_W + str(i), "proof")
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("at most 3"):
            c.submit_evidence(jid, EV_W, "one too many")
    with direct_vm.prank(CLIENT):
        c.submit_evidence(jid, EV_C, "complaint")
    ev = json.loads(c.get_job(jid))["evidence"]
    assert [e["side"] for e in ev] == ["worker", "worker", "worker", "client"]


def test_jury_false_then_appeal_changes_reputation(direct_vm, direct_deploy):
    direct_vm.check_pickling = True
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c, 1001)
    _deliver(direct_vm, c, jid)
    with direct_vm.expect_revert("only convened for a disputed"):
        c.convene_jury(jid)
    _dispute(direct_vm, c, jid)
    with direct_vm.prank(WORKER):
        c.submit_evidence(jid, EV_W, "tests are in tests/test_json.py")
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["met", "not_met", "not_met"]))
    r = json.loads(_convene(direct_vm, c, jid))
    assert r["verdict"] == "FALSE"
    j = json.loads(c.get_job(jid))
    assert j["status"] == "ruled"
    assert j["settlement"]["client_usdc_cents"] == 1001 and j["settlement"]["worker_usdc_cents"] == 0
    assert json.loads(c.get_reputation(WORKER))["rejected"] == 1

    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("Only the client or the worker"):
            c.appeal(jid, "x")
    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"THIS IS AN APPEAL", _ruling("UNDETERMINED", ["met", "partial", "not_met"]))
    with direct_vm.prank(WORKER):
        a = json.loads(c.appeal(jid, "The tests are in a separate file linked from the PR."))
    assert a["verdict"] == "UNDETERMINED" and a["final"] is True
    j = json.loads(c.get_job(jid))
    assert j["status"] == "final"
    # 1001 cents split 50/50: worker 500, client 501
    assert j["settlement"]["worker_usdc_cents"] == 500 and j["settlement"]["client_usdc_cents"] == 501
    rep = json.loads(c.get_reputation(WORKER))
    assert rep["jobs"] == 1 and rep["rejected"] == 0 and rep["split"] == 1 and rep["score"] == 50
    with direct_vm.prank(CLIENT):
        with direct_vm.expect_revert("already been used"):
            c.appeal(jid, "again")


def test_inconsistent_true_becomes_undetermined(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("TRUE", ["met", "partial", "met"]))
    assert json.loads(_convene(direct_vm, c, jid))["verdict"] == "UNDETERMINED"


def test_unavailable_brief_is_undetermined(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm, brief_status=404)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("TRUE", ["met", "met", "met"]))
    assert json.loads(_convene(direct_vm, c, jid))["verdict"] == "UNDETERMINED"


def test_malformed_jury_output_reverts(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("MAYBE", ["met", "met", "met"]))
    with direct_vm.expect_revert("Invalid verdict"):
        _convene(direct_vm, c, jid)
    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("TRUE", ["met"]))
    with direct_vm.expect_revert("one finding per criterion"):
        _convene(direct_vm, c, jid)
    assert json.loads(c.get_job(jid))["status"] == "disputed"


def _ruled(vm, c, verdict="TRUE"):
    jid = _open(vm, c)
    _deliver(vm, c, jid)
    _dispute(vm, c, jid)
    _pages(vm)
    vm.mock_llm(r"juror in an Internet Court", _ruling(verdict, ["met", "met", "met"] if verdict == "TRUE" else ["not_met", "not_met", "not_met"]))
    _convene(vm, c, jid)
    return jid


def _later(vm, seconds):
    from datetime import datetime, timedelta, timezone
    now = datetime.fromisoformat(str(vm._datetime).replace("Z", "+00:00"))
    vm.warp((now + timedelta(seconds=seconds)).astimezone(timezone.utc).isoformat().replace("+00:00", "Z"))


def test_finalize_rules(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _ruled(direct_vm, c)
    # Inside the appeal window a public caller cannot finalize.
    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("appeal window is still open"):
            c.finalize(jid)
    # The winning client finalizing early only waives its own appeal.
    with direct_vm.prank(CLIENT):
        c.finalize(jid)
    j = json.loads(c.get_job(jid))
    assert j["status"] == "ruled" and j["appeal_waived"] == {"client": True, "worker": False}
    # The worker can still appeal.
    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"THIS IS AN APPEAL", _ruling("FALSE", ["not_met", "not_met", "not_met"]))
    with direct_vm.prank(WORKER):
        a = json.loads(c.appeal(jid, "The client waived, but I did not."))
    assert a["final"] is True
    assert json.loads(c.get_job(jid))["status"] == "final"
    with direct_vm.prank(CLIENT):
        with direct_vm.expect_revert("Only a jury ruling can be finalized"):
            c.finalize(jid)


def test_both_parties_waive_finalizes_early(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _ruled(direct_vm, c)
    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("Only the client or the worker can waive"):
            c.waive_appeal(jid)
    with direct_vm.prank(WORKER):
        c.waive_appeal(jid)
    assert json.loads(c.get_job(jid))["status"] == "ruled"
    with direct_vm.prank(CLIENT):
        c.finalize(jid)
    assert json.loads(c.get_job(jid))["status"] == "final"


def test_appeal_window_expiry_allows_finalize(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _ruled(direct_vm, c, "FALSE")
    _later(direct_vm, 24 * 3600 - 60)
    with direct_vm.prank(CLIENT):
        c.finalize(jid)
    assert json.loads(c.get_job(jid))["status"] == "ruled"
    _later(direct_vm, 120)
    with direct_vm.prank(PUBLIC):
        c.finalize(jid)
    assert json.loads(c.get_job(jid))["status"] == "final"
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("only appeal a jury ruling"):
            c.appeal(jid, "too late")


def test_evidence_window(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("only be closed while the job is disputed"):
            c.close_evidence(jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["not_met", "not_met", "not_met"]))
    # Right after the dispute nobody can convene the jury.
    with direct_vm.expect_revert("evidence window is still open"):
        c.convene_jury(jid)
    with direct_vm.prank(PUBLIC):
        with direct_vm.expect_revert("Only the client or the worker can close evidence"):
            c.close_evidence(jid)
    # One side closing is not enough.
    with direct_vm.prank(CLIENT):
        c.close_evidence(jid)
    with direct_vm.prank(WORKER):
        with direct_vm.expect_revert("evidence window is still open"):
            c.convene_jury(jid)
    # The worker can still file evidence, then closes; both closed -> jury allowed.
    with direct_vm.prank(WORKER):
        c.submit_evidence(jid, EV_W, "files")
        c.close_evidence(jid)
    assert json.loads(c.convene_jury(jid))["verdict"] == "FALSE"


def test_evidence_window_expiry_allows_jury(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["not_met", "not_met", "not_met"]))
    _later(direct_vm, 24 * 3600 - 60)
    with direct_vm.expect_revert("evidence window is still open"):
        c.convene_jury(jid)
    _later(direct_vm, 120)
    assert json.loads(c.convene_jury(jid))["verdict"] == "FALSE"


def test_validator_agreement_rules(direct_vm, direct_deploy):
    c = direct_deploy("contracts/task_court.py")
    jid = _open(direct_vm, c)
    _deliver(direct_vm, c, jid)
    _dispute(direct_vm, c, jid)
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["met", "not_met", "partial"]))
    _convene(direct_vm, c, jid)

    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["met", "not_met", "partial"], "Other words."))
    assert direct_vm.run_validator() is True

    # same verdict, different findings -> disagree
    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("FALSE", ["met", "partial", "not_met"]))
    assert direct_vm.run_validator() is False

    direct_vm.clear_mocks()
    _pages(direct_vm)
    direct_vm.mock_llm(r"juror in an Internet Court", _ruling("TRUE", ["met", "met", "met"]))
    assert direct_vm.run_validator() is False

    bad = {"verdict": "TRUE", "findings": ["met", "not_met", "met"], "worker_bps": 10000, "client_bps": 0, "reasoning": "x"}
    assert direct_vm.run_validator(leader_result=bad) is False
    bad2 = {"verdict": "FALSE", "findings": ["met", "not_met", "partial"], "worker_bps": 10000, "client_bps": 0, "reasoning": "x"}
    assert direct_vm.run_validator(leader_result=bad2) is False
    assert direct_vm.run_validator(leader_error=Exception("boom")) is False
