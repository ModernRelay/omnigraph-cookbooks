#!/usr/bin/env python3
"""Qualify cookbook bundles with released binaries against disposable local roots.

Usage: check-cookbooks.py [--site] [COOKBOOK ...]   (default: every cookbook)

Every run first checks each cookbook's site.json, the copy omnigraph.dev shows
for it (see "The website" in AGENTS.md), and the sections of its README (see
"Writing a cookbook README" there). --site runs only
that check: it is offline and needs no binaries.
"""

import re

import collections
import csv
import graphlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / ".omnigraph-version").read_text().strip()
CLI = shutil.which(os.environ.get("OMNIGRAPH_BIN", "omnigraph"))
SERVER = shutil.which(os.environ.get("OMNIGRAPH_SERVER_BIN", "omnigraph-server"))
COOKBOOKS = {
    "industry-intel": ("spike", "recent_signals"),
    "pharma-intel": ("pharma", "recent_signals"),
    "second-brain": ("brain", "people_all"),
    "vc-os": ("vcos", "deals_open"),
    "equity-management": ("equity", "accounts"),
    "project-tracking": ("tracker", "delegated_work"),
    "engineering-context-graph": ("dev", "service_directory"),
    "beads": ("beads", "ready"),
    "company-brain": ("company", "current_decisions"),
    "hardware-program": ("program", "budget_rollup"),
    "health-record": ("health", "latest_results"),
    "agent-ops": ("agents", "agents"),
    "code-graph": ("code", "most_referenced"),
    "research": ("research", "hypotheses"),
    "biology-rd": ("bio", "experiments"),
}
# Cookbooks whose policy lets act-agent write only on unprotected branches.
BRANCH_ONLY_AGENTS = {
    "equity-management",
    "project-tracking", "company-brain", "hardware-program", "health-record",
    "agent-ops", "code-graph", "research", "biology-rd",
}
# act-executor has a role only in agent-ops; elsewhere its token authorizes nothing.
ACTORS = ("act-admin", "act-writer", "act-reader", "act-agent", "act-executor")
TOKENS = {actor: f"cookbook-test-{actor}" for actor in ACTORS}
GATEWAY = ROOT / "scripts" / "local-tls-gateway.py"
HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def target(actor):
    """The operator target that authenticates as one actor."""
    return f"ck-{actor}"


def token_variable(actor):
    return "OG_CK_" + actor.upper().replace("-", "_") + "_TOKEN"


def write_operator_config(home, endpoint, ca):
    """One server target per actor, as docs/local-setup.md has.
    The CLI sends tokens only over HTTPS, so each target trusts the
    local gateway's CA and reads its token from one named variable."""
    lines = ["version: 1", "targets:"]
    for actor in ACTORS:
        lines += [f"  {target(actor)}:", "    kind: server", f"    endpoint: {endpoint}",
                  f"    auth: {{provider: token, source: {{env: {token_variable(actor)}}}}}",
                  f"    transport: {{tls: {{ca: {{mode: append, file: {json.dumps(str(ca))}}}}}}}"]
    (home / "config.yaml").write_text("\n".join(lines) + "\n")


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_ready(check, process, log, seconds=30):
    deadline = time.monotonic() + seconds
    while True:
        assert process.poll() is None, f"process exited; see {log}"
        try:
            if check():
                return
        except (OSError, AssertionError, ValueError):
            if time.monotonic() >= deadline:
                raise
        time.sleep(0.1)


def refused(result, code="forbidden"):
    """A refusal reports its typed code and that nothing changed."""
    output = result.stdout + result.stderr
    assert f'"code": "{code}"' in output and '"effects": "none"' in output, output[-3000:]


def request(url, path, actor="act-admin", body=None, expected=200):
    headers = {"Omnigraph-Http-Api": "0.14", "Authorization": f"Bearer {TOKENS[actor]}"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url + path, headers=headers,
                                 data=None if body is None else json.dumps(body).encode())
    try:
        response = HTTP.open(req, timeout=15)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        payload = response.read()
        assert response.status == expected, (path, response.status, payload[:1000])
        assert response.headers.get_all("Omnigraph-Http-Api") == ["0.14"]
        return json.loads(payload)


def run(env, *args, ok=True):
    result = subprocess.run([CLI, *args], env=env, capture_output=True, text=True, timeout=120)
    if (result.returncode == 0) != ok:
        raise AssertionError(f"{args}: exit {result.returncode}\n{result.stdout[-3000:]}\n{result.stderr[-3000:]}")
    return json.loads(result.stdout) if ok and "--json" in args else result


def qualify(name, graph, stored_query, workspace, env):
    source = ROOT / name
    bundle = workspace / name
    bundle.mkdir()
    # Copy only declared inputs, never local graph state or operator credentials.
    for file in ("cluster.yaml", "schema.pg", "seed.jsonl"):
        shutil.copyfile(source / file, bundle / file)
    for directory in ("queries", "policies"):
        shutil.copytree(source / directory, bundle / directory)

    valid = run(env, "cluster", "validate", "--config", str(bundle), "--json")
    assert valid["ok"]
    for query in sorted((bundle / "queries").glob("*.gq")):
        run(env, "lint", "--schema", str(bundle / "schema.pg"), "--query", str(query), "--json")
    plan = run(env, "cluster", "plan", "--target", str(bundle), "--config", str(bundle), "--json")
    assert plan["ok"]
    applied = run(env, "cluster", "apply", "--target", str(bundle), "--config", str(bundle),
                  "--as", "act-admin", "--json")
    assert applied["status"] == "complete" and applied["result"]["converged"]
    # A converged direct apply on local storage releases its admission lock,
    # so the server starts with no unlock, as docs/local-setup.md says.
    status = run(env, "cluster", "status", "--target", str(bundle), "--json")
    assert status["lock_id"] is None, status

    port, gateway_port = free_port(), free_port()
    url = f"http://127.0.0.1:{port}"
    write_operator_config(Path(env["OMNIGRAPH_HOME"]), f"https://localhost:{gateway_port}", workspace / "tls/ca.pem")
    tls = ssl.create_default_context(cafile=str(workspace / "tls/ca.pem"))
    server_env = {**env, "OMNIGRAPH_SERVER_BEARER_TOKENS_JSON": json.dumps(TOKENS)}
    with (bundle / "server.log").open("w") as log:
        process = subprocess.Popen([SERVER, "--cluster", str(bundle), "--bind", f"127.0.0.1:{port}"],
                                   env=server_env, stdout=log, stderr=log)
        gateway = subprocess.Popen([sys.executable, str(GATEWAY), "--listen", f"127.0.0.1:{gateway_port}",
                                    "--upstream", f"127.0.0.1:{port}", "--certs", str(workspace / "tls")],
                                   stdout=log, stderr=log)
        try:
            wait_ready(lambda: request(url, "/readyz")["loading_graph_count"] == 0, process, bundle / "server.log")
            wait_ready(lambda: urllib.request.urlopen(f"https://localhost:{gateway_port}/readyz",
                                                      context=tls, timeout=5).status == 200,
                       gateway, bundle / "server.log")

            def scope(actor="act-admin"):
                return ("--target", target(actor), "--graph", graph)
            def verify_receipt(commit):
                assert commit and commit["graph_commit_id"], "write must return its exact commit"
                # This fixture has one writer and no intervening operation.
                snapshot = request(url, f"/graphs/{graph}/snapshot", "act-reader")
                # The commit API represents main as null.
                assert (commit["graph_branch"] or "main") == snapshot["graph_branch"] == "main"
                assert commit["graph_manifest_version"] == snapshot["graph_manifest_version"]
                assert request(url, f"/graphs/{graph}/commits/{commit['graph_commit_id']}", "act-reader") == commit
            seed = run(env, "load", *scope(), "--data", str(bundle / "seed.jsonl"), "--mode", "append", "--json")
            verify_receipt(seed["commit"])
            rows = [json.loads(line) for line in (bundle / "seed.jsonl").read_text().splitlines() if line.strip()]
            counts = collections.Counter(row["type"] for row in rows if "type" in row)
            expected_counts = collections.Counter(
                ("node", row["type"]) if "type" in row else ("edge", row["edge"])
                for row in rows
            )
            node = next(iter(counts))
            query = f"query cookbook_count() {{ match {{ $n: {node} }} return {{ count($n) as total }} }}"
            def count():
                snapshot = request(url, f"/graphs/{graph}/snapshot", "act-reader")
                actual = {(item["entity_kind"], item["type_name"]): item["entity_count"]
                          for item in snapshot["datasets"] if item["entity_count"]}
                assert actual == dict(expected_counts), (actual, expected_counts)
                result = request(url, f"/graphs/{graph}/query", "act-reader", {"query": query})
                assert result["rows"] == [{"total": counts[node]}], result
            count()
            read = run(env, "query", stored_query, *scope("act-reader"), "--json")
            assert read["rows"], f"{stored_query} must demonstrate populated seed data"
            # An answer the README promises is a read that finds something in the seed.
            answers = promised_answers(name)
            for question, answer, params in answers:
                shown = run(env, "query", answer, *scope("act-reader"), "--params", json.dumps(params), "--json")
                assert shown["rows"], f"{name}/site.json: {question!r} runs {answer}, which returns no rows on the seed"
            # Writers can create and retire a review branch but cannot deploy.
            run(env, "branch", "create", "cookbook-review", *scope("act-writer"), "--json")
            run(env, "branch", "delete", "cookbook-review", *scope("act-writer"), "--yes", "--json")
            refused(run(env, "cluster", "plan", "--target", target("act-writer"), "--config", str(bundle),
                        "--json", ok=False))

            # Add a harmless type and query to exercise real schema + registry
            # activation on the same PID, not merely an unchanged apply.
            with (bundle / "schema.pg").open("a") as schema:
                schema.write("\nnode CookbookCheck {\n  slug: String @key\n}\n")
            (bundle / "queries/cookbook-check.gq").write_text(
                "query cookbook_check() { match { $n: CookbookCheck } return { count($n) as total } }\n")
            before = run(env, "snapshot", *scope(), "--json")
            run(env, "cluster", "plan", "--target", target("act-admin"), "--config", str(bundle), "--json")
            assert run(env, "snapshot", *scope(), "--json") == before, "plan changed graph state"
            deployed = run(env, "cluster", "apply", "--target", target("act-admin"), "--config", str(bundle), "--json")
            assert deployed["active"] and not deployed["in_progress"], deployed
            exact = run(env, "cluster", "status", "--target", target("act-admin"), "--deployment-id",
                        deployed["deployment"]["result"]["id"], "--wait", "--json")
            assert exact["active"] and not exact["in_progress"]
            assert exact["deployment"]["result"] == deployed["deployment"]["result"]
            check = run(env, "query", "cookbook_check", *scope(), "--json")
            assert check["rows"] == [{"total": 0}], check
            sample = bundle / "check.jsonl"
            sample.write_text('{"type":"CookbookCheck","data":{"slug":"smoke"}}\n')
            # Refuse a fresh valid row for policy, not a duplicate-key error.
            refused(run(env, "load", *scope("act-reader"), "--data", str(sample), "--mode", "append", "--json",
                        ok=False))
            assert run(env, "query", "cookbook_check", *scope(), "--json")["rows"] == [{"total": 0}]
            if name in BRANCH_ONLY_AGENTS:
                # An agent drafts on its own branch; only a person merges into main.
                agent = scope("act-agent")
                refused(run(env, "load", *agent, "--data", str(sample), "--mode", "append", "--json", ok=False))
                run(env, "branch", "create", "agent-draft", *agent, "--json")
                drafted = run(env, "load", *agent, "--branch", "agent-draft", "--data", str(sample),
                              "--mode", "append", "--json")
                assert drafted["commit"]["graph_commit_id"]
                refused(run(env, "branch", "merge", "agent-draft", "--into", "main", *agent, "--json", ok=False))
                # Agents cannot delete a branch, so one cannot discard another's draft.
                refused(run(env, "branch", "delete", "agent-draft", *agent, "--yes", "--json", ok=False))
                run(env, "branch", "delete", "agent-draft", *scope("act-writer"), "--yes", "--json")
                assert run(env, "query", "cookbook_check", *scope(), "--json")["rows"] == [{"total": 0}]
            written = run(env, "load", *scope("act-writer"), "--data", str(sample), "--mode", "append", "--json")
            verify_receipt(written["commit"])
            expected_counts[("node", "CookbookCheck")] = 1
            assert request(url, f"/graphs/{graph}/queries/cookbook_check", "act-reader",
                           {"params": {}})["rows"] == [{"total": 1}]
            count()
            if name == "equity-management":
                equity_journey(env, workspace)
            if name == "project-tracking":
                project_tracking_journey(env, workspace)
            if name == "engineering-context-graph":
                engineering_context_journey(env, workspace)
            if name == "beads":
                beads_client_journey(env)
            if name == "company-brain":
                company_brain_journey(env)
            if name == "hardware-program":
                hardware_program_journey(env)
            if name == "health-record":
                health_record_journey(env)
            if name == "agent-ops":
                agent_ops_journey(env)
            if name == "biology-rd":
                biology_journey(env)
                # Adding the lab types must preserve the same legal writes and
                # answers, even with other experiments already in the graph.
                run(env, "load", *scope("act-writer"), "--data", str(RESEARCH / "seed.jsonl"),
                    "--mode", "append", "--json")
            if name in ("research", "biology-rd"):
                research_journey(env, graph)
            if name == "code-graph":
                code_graph_journey(env)
            assert process.poll() is None
            assert request(url, "/readyz")["loading_graph_count"] == 0
            print(f"PASS {name}: lint, seed counts, roles, branches, live schema/query activation"
                  + (f", {len(answers)} README answers" if answers else "")
                  + (", grants, service, exercise, funding, statements, late terms and historical corrections" if name == "equity-management" else "")
                  + (", delegation, team transfer and combined plans" if name == "project-tracking" else "")
                  + (", ownership, design, impact, revision review, rollout and incident" if name == "engineering-context-graph" else "")
                  + (", ob client" if name == "beads" else "")
                  + (", review journey" if name == "company-brain" else "")
                  + (", review gate" if name == "hardware-program" else "")
                  + (", intake review" if name == "health-record" else "")
                  + (", shared prompts, skill loads, paired trials, release and rollback" if name == "agent-ops" else "")
                  + (", replay and evidence review" if name in ("research", "biology-rd") else "")
                  + (", pull request diff, cg client" if name == "code-graph" else ""), flush=True)
        finally:
            gateway.terminate()
            process.terminate()
            for child in (gateway, process):
                try:
                    child.wait(timeout=35)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()


def equity_journey(env, workspace):
    """The register can change after a close. Keep the old statement and the earlier published view."""
    def call(actor, *args, ok=True):
        return run(env, *args, "--target", target("act-" + actor), "--graph", "equity", "--json", ok=ok)

    def read(name, branch="main", snapshot=None, **params):
        at = ("--snapshot", snapshot) if snapshot else ("--branch", branch)
        return call("reader", "query", name, *at, "--params", json.dumps(params))["rows"]

    def write(operation, branch, ok=True, **params):
        return call("agent", "mutate", operation, "--branch", branch, "--params", json.dumps(params), ok=ok)

    def draft(branch):
        call("agent", "branch", "create", branch, "--from", "main")
        return branch

    def post(branch, entry, kind, legs, recorded=None):
        rows = [{"type": "Entry", "data": {"slug": entry, "kind": kind, "effective": "2026-07-03", "recorded": recorded or later}},
                {"edge": "Cites", "from": entry, "to": "register:jun@1", "data": {"locator": entry}}]
        rows.extend({"edge": "PostsTo", "from": entry, "to": a, "data": {"delta": d}} for a, d in legs.items())
        data = workspace / f"{entry}.jsonl"
        data.write_text("".join(json.dumps(row) + "\n" for row in rows))
        call("agent", "load", "--data", str(data), "--mode", "append", "--branch", branch)

    def deficits(branch, known):
        return [(d["day"], r["account"]) for d in read("debit_days", branch, known=known)
                for r in read("deficits", branch, asOf=d["day"], known=known)]

    def violations(branch, known):
        checks = QUERY_START.findall((ROOT / "equity-management/queries/checks.gq").read_text())
        review = QUERY_START.findall((ROOT / "equity-management/queries/review.gq").read_text())
        checks += [name for name in review if name not in {
            "schedule_totals", "subscribed_totals", "elected_units", "unvested_elections"}]
        results = {q: deficits(branch, known) if q == "deficits" else read(q, branch) for q in checks}
        results["schedule_totals"] = [r for r in read("schedule_totals", branch) if r["differs"]]
        results["unvested_elections"] = [x for r in read("elected_units", branch) for x in read(
            "unvested_elections", branch, obligation=r["obligation"], elected=int(r["elected"]))]
        results["subscribed_totals"] = [r for r in read("subscribed_totals", branch) if r["sharesDiffer"] or r["cashDiffers"]]
        return {q: rows for q, rows in results.items() if rows}

    before = "2026-06-30T23:00:00Z"
    known = "2026-07-02T23:00:00Z"
    later = "2026-07-04T00:00:00Z"
    cut = dict(asOf="2026-06-30", known=known)
    report = "export:jun@2"
    assert not violations("main", known)
    assert {r["holder"] for r in read("holders") if r["name"] == "Taylor Reed"} == {"holder:01", "holder:02"}
    assert {r["account"]: r["units"] for r in read("holdings", holder="holder:02", **cut)} == {
        "common:B": 395000, "common:E": 20000, "option:7": 30000}
    assert {(r["shareClass"], r["kind"]): r["units"] for r in read("capitalization", **cut)} == {
        ("common", "stock"): 1015000, ("common", "pool"): 90000, ("common", "warrant"): 10000,
        ("common", "option"): 30000, ("seed", "stock"): 375000}
    assert [r["instrument"] for r in read("pending_conversions", **cut)] == ["note:4"]
    assert read("conversions")[0]["shares"] == 125000
    assert [r["instrument"] for r in read("pending_conversions", asOf="2026-05-27", known=known)] == ["note:4", "safe:3"]
    assert read("corrections")[0]["replacement"] == "transfer:5@2"
    # The new effective date falls after June 20. The old row must still disappear on the revised view.
    for cutoff, balance in ((before, 575000), (known, 600000)):
        assert read("holdings", asOf="2026-06-20", known=cutoff, holder="holder:01")[0]["units"] == balance
    assert read("holdings", holder="holder:01", **cut)[0]["units"] == 580000
    assert len(read("reported_balances", source=report)) == 9
    assert [r["account"] for r in read("reconcile", source=report, known=known) if r["differs"]] == ["pool:staff"]
    assert len(read("class_reports")) == 2
    compared = read("reconcile_classes", known=known)
    assert len(compared) == 2 and all(not r["exceeded"] and not r["differs"] for r in compared)
    assert read("grant_pools")[0]["pool"] == "pool:staff"
    assert read("pending_returns", **cut)[0]["change"] == -10000

    # A later receipt supports a return. The statement by itself never changes the pool.
    review = draft("review/return")
    original = call("reader", "query", "accounts")["graph_commit_id"]
    credit = dict(entry="return:7", effective="2026-06-20", recorded="2026-07-03T10:00:00Z", pool="pool:staff",
                  units=10000, cancellation="cancel:7", source="minutes:plan@2", locator="item:4")
    refused(write("record_pool_return", "main", ok=False, **credit))
    write("record_pool_return", review, **credit)
    for change in ({}, {"units": 20000}, {"effective": "2026-06-21"}, {"entry": "another:id"}):
        refused(write("record_pool_return", review, ok=False, **{**credit, **change}), "bad_request")
    duplicate = draft("review/duplicate")
    write("record_pool_return", duplicate, **credit)
    evidence = read("journal", review, source=credit["source"])
    assert len(evidence) == 1 and evidence == read("journal", duplicate, entry=credit["entry"])
    for first, second in ((review, duplicate), (duplicate, review)):
        refused(call("writer", "branch", "merge", first, "--into", second, "--dry-run", ok=False), "conflict")
    assert not violations(review, later)
    assert read("pool_returns", review)[0]["returned"] == 10000
    assert not read("pending_returns", review, asOf=cut["asOf"], known=later)
    assert read("available_pool", review, **cut)[0]["available"] == 90000
    assert call("writer", "branch", "merge", review, "--into", "main", "--dry-run")["dry_run"]
    assert read("available_pool", known=later, asOf=cut["asOf"])[0]["available"] == 90000
    call("writer", "branch", "merge", review, "--into", "main")
    assert read("available_pool", known=later, asOf=cut["asOf"])[0]["available"] == 100000
    assert read("available_pool", snapshot=original, known=later, asOf=cut["asOf"])[0]["available"] == 90000
    reconciled = read("reconcile", source=report, known=later)
    assert len(reconciled) == 9 and not any(r["differs"] for r in reconciled)

    # Two valid grants together exceed the pool. A later increase hides the dip from a closing-only check.
    grants = [draft("grant/one"), draft("grant/two")]
    for i, branch in enumerate(grants):
        award = f"new:{i}"
        write("open_award", branch, kind="option", account=award, holder="holder:02", shareClass="common", pool="pool:staff")
        write("record_exchange", branch, entry=f"grant:{i}", kind="grant", effective="2026-07-04", recorded=later,
              debitAccount="pool:staff", debit=-60000, creditAccount=award, credit=60000, source=f"board:{i}", locator="1")
        assert not deficits(branch, later)
    for first, second in (grants, grants[::-1]):
        combined = first + "-combined"
        call("writer", "branch", "create", combined, "--from", first)
        call("writer", "branch", "merge", second, "--into", combined)
        write("record_change", combined, entry="raise", kind="reserve", effective="2026-07-05", recorded=later,
              account="pool:staff", delta=30000, source="board:increase", locator="1")
        assert read("available_pool", combined, known=later, asOf="2026-07-05")[0]["available"] == 10000
        assert deficits(combined, later) == [("2026-07-04", "pool:staff")]
        assert not deficits(combined, known)
    assert not deficits("main", later)

    # Four postings are four observed legs. No pairing can be inferred between the two sources and destinations.
    batch = draft("review/transfer")
    legs = {"common:A": -10, "common:B": -20, "common:T": 10, "common:E": 20}
    post(batch, "move", "transfer", legs)
    posted = read("journal", batch, entry="move")
    assert len(posted) == 4 and {r["account"]: r["delta"] for r in posted} == legs
    assert not read("unbalanced_entries", batch)

    # A balanced journal cannot establish completeness. The independent schedule catches an omitted certificate.
    split = draft("review/split")
    post(split, "split", "split", {"common:A": 580000, "common:B": 395000, "common:T": 20000,
                                  "option:7": 30000, "warrant:2": 10000, "pool:staff": 100000})
    common = {r["account"] for r in read("accounts") if r["shareClass"] == "common"}
    for row in read("reported_balances", source=report):
        if row["account"] in common:
            write("record_balance", split, source="split:statement", locator=row["locator"], account=row["account"],
                  asOf="2026-07-03", units=2 * row["reported"])
    adjusted = read("reconcile", split, source="split:statement", known=later)
    assert len(adjusted) == 7 and not read("mixed_classes", split)
    assert [(r["account"], r["registered"], r["reported"]) for r in adjusted if r["differs"]] == [
        ("common:E", 20000, 40000)]

    # A disclosure needs no invented holders. Adding an actual holder and closing the note are independent writes.
    close = draft("review/close")
    write("set_share_class", close, shareClass="series-a", name="Series A")
    write("record_class_totals", close, source="round:1", locator="table", shareClass="series-a",
          asOf="2026-07-04", outstanding=1200, authorized=1500)
    assert len(read("class_reports", close)) == 3 and len(read("reconcile_classes", close, known=later)) == 2
    write("open_position", close, account="series-a:1", kind="stock", holder="holder:05", shareClass="series-a")
    assert read("registrations", close, holder="holder:05")[0]["account"] == "series-a:1"
    write("record_conversion", close, entry="conversion:4", instrument="note:4", account="series-a:1", shares=1200,
          effective="2026-07-04", recorded=later, source="round:1", locator="closing")
    assert not read("pending_conversions", close, known=later, asOf="2026-07-04")
    compared = read("reconcile_classes", close, known=later)
    assert len(compared) == 3 and all(not r["differs"] and not r["exceeded"] for r in compared)
    # A missing amount is unknown. A reported zero can disagree with an actual issuance.
    write("record_class_totals", close, source="round:2", locator="table", shareClass="series-a",
          asOf="2026-07-04", outstanding=0)
    zero, = (r for r in read("reconcile_classes", close, known=later) if r["source"] == "round:2")
    assert zero["differs"] and "exceeded" not in zero
    write("set_holder", close, holder="holder:06", name="Vale Partners")
    write("record_convertible", close, instrument="safe:6", holder="holder:06", kind="safe", signed="2026-07-04",
          recorded=later, principalCents=900000, currency="EUR", source="signed:6", locator="page:1")
    assert read("pending_conversions", close, known=later, asOf="2026-07-04")[0]["currency"] == "EUR"
    write("open_pool", close, pool="pool:2", shareClass="series-a")
    write("record_balance", close, source="statement:2", locator="2", account="pool:2", asOf="2026-07-04", units=0)
    assert read("reported_balances", close, source="statement:2")[0]["reported"] == 0
    assert not read("reconcile", close, source="statement:2", known=later)
    assert not violations(close, later)

    # A stale correction competes with the accepted one. A mismatched exercise passes the endpoint types.
    bad = draft("review/conflict")
    write("record_exchange", bad, entry="wrong", kind="exercise", effective="2026-07-04", recorded=later,
          debitAccount="option:7", debit=-100, creditAccount="seed:F", credit=99, source="bad:1", locator="1")
    for check in ("wrong_recipient", "mixed_classes", "unbalanced_entries"):
        assert read(check, bad) == [{"entry": "wrong"}]
    refused(write("replace_entry", bad, replacement="wrong", original="transfer:5@1", ok=False), "bad_request")
    write("replace_entry", bad, replacement="issue:A", original="transfer:5@2")
    assert read("invalid_corrections", bad) == [{"entry": "issue:A", "predecessor": "transfer:5@2"}]
    assert not read("invalid_corrections")

    # Another import of an issue already on file must leave no trace in any close, including earlier ones.
    twice = draft("review/twice")
    write("record_change", twice, entry="import:2", kind="issue", effective="2026-06-01", recorded="2026-07-03T09:00:00Z",
          account="common:T", delta=20000, source="import:2", locator="1")
    assert read("holdings", twice, asOf="2026-06-30", known=later, holder="holder:03") != read(
        "holdings", asOf="2026-06-30", known=later, holder="holder:03")
    undo = dict(effective="2026-06-01", recorded="2026-07-03T10:00:00Z", source="import:2", original="import:2")
    write("void_entry", twice, entry="void:2", account="common:T", locator="void", **undo)
    assert read("capitalization", twice, asOf="2026-06-30", known=later) == read(
        "capitalization", asOf="2026-06-30", known=later)
    assert not violations(twice, later)
    # A void has no amount, and it must name what it removes.
    write("record_change", twice, entry="void:3", kind="void", effective="2026-06-01", recorded=later,
          account="common:T", delta=5, source="import:2", locator="amount")
    assert violations(twice, later) == {
        "incorrect_postings": [{"entry": "void:3", "account": "common:T", "delta": 5}],
        "invalid_voids": [{"entry": "void:3"}]}

    # The June statement predates the return. The June cut still has one approved but unissued grant.
    equity_awards(call, read, write, draft, violations, cut)
    equity_financing(call, read, write, draft, violations, cut)
    equity_statements(env, call, read, write, post, violations)


def equity_awards(call, read, write, draft, violations, cut):
    """A commitment changes the budget before it changes the register. Service changes can reopen a settled election."""
    def capacity(branch, asOf, known):
        pool, = read("available_pool", branch, asOf=asOf, known=known)
        offers = read("pending_grants", branch, asOf=asOf, known=known)
        return pool["available"] - sum(r["committed"] for r in offers if r["pool"] == pool["pool"])

    assert capacity("main", **cut) == 30000
    offer, = read("grant_offers", proposal="offer:8")
    assert (offer["holder"], offer["units"], offer["pool"]) == ("holder:01", 60000, "pool:staff")
    assert not read("acceptances", proposal="offer:8")
    assert not read("exercise_terms", award="option:8", **cut)
    assert all(not row["differs"] for row in read("schedule_totals"))
    assert read("valuations", purpose="grant pricing", **cut)[0]["priceTrillionths"] == offer["strikeTrillionths"]
    assert not read("valuations", purpose="grant pricing", asOf="2026-07-01", known=cut["known"])
    prior = dict(asOf="2026-07-04", known="2026-07-04T23:00:00Z")
    assert capacity("main", **prior) == 40000

    # An approved offer on each branch fits. Their combination exceeds the hiring budget even without any posting.
    trials = [draft("budget/a"), draft("budget/b")]
    for branch in trials:
        write("open_award", branch, account=branch, kind="option", holder="holder:01", shareClass="common", pool="pool:staff")
        write("propose_grant", branch, proposal=branch+"-1", terms=branch+"-terms", award=branch, units=25000,
              currency="USD", strikeTrillionths=100000000000, effective="2026-07-05", recorded="2026-07-04T09:00:00Z",
              source=branch+"-letter", locator="award")
        write("add_vesting_step", branch, proposal=branch+"-1", due="2027-07-05", units=25000,
              condition="performance", recorded="2026-07-04T09:00:00Z", source=branch+"-letter", locator="milestone")
        write("set_exercise_period", branch, terms=branch+"-terms", reason="resigned", days=30,
              recorded="2026-07-04T09:00:00Z", source=branch+"-letter", locator="termination")
        write("record_decision", branch, proposal=branch+"-1", outcome="approved", authority="Board",
              effective="2026-07-04", recorded="2026-07-04T12:00:00Z", source=branch+"-minutes", locator="item")
        assert capacity(branch, **prior) == 15000
    for first, second in (trials, trials[::-1]):
        pair = first+"-combined"
        call("writer", "branch", "create", pair, "--from", first)
        call("writer", "branch", "merge", second, "--into", pair)
        assert capacity(pair, **prior) == -10000
        write("record_decision", pair, proposal=second+"-1", outcome="withdrawn", authority="Board",
              effective="2026-07-04", recorded="2026-07-04T13:00:00Z", source=second+"-revision", locator="withdraw")
        assert capacity(pair, **prior) == 15000

    # A new revision of the same award cannot inherit the old approval.
    branch = trials[0]
    write("propose_grant", branch, proposal="changed", terms="changed-terms", award=branch, units=26000,
          currency="USD", strikeTrillionths=100000000000, effective="2026-07-05", recorded=prior["known"],
          source="revised", locator="award")
    write("record_acceptance", branch, proposal="changed", accepted="2026-07-05", recorded="2026-07-05T10:00:00Z",
          source="signature", locator="award")
    write("issue_grant", branch, proposal="changed", entry="changed-issue", pool="pool:staff", award=branch,
          debit=-26000, units=26000, effective="2026-07-05", recorded="2026-07-05T12:00:00Z",
          source="book", locator="changed")
    assert read("unapproved_postings", branch) == [{"entry": "changed-issue", "proposal": "changed"}]

    # A later exercise deadline and a valuation for a different purpose cannot rewrite the prior close.
    write("record_exercise_terms", branch, terms="amend:7", award="option:7", effective="2026-06-15",
          recorded=prior["known"], strikeTrillionths=120000000000, currency="USD", expires="2036-02-14",
          lastExercise="2026-07-31", source="agreement:7@2", locator="amendment")
    current, = read("exercise_terms", branch, award="option:7", **prior)
    assert current["lastExercise"] == "2026-07-31" and current["terms"] == "amend:7"
    assert read("exercise_terms", branch, award="option:7", **cut)[0]["terms"] == "terms:7"
    # The old strike was valid in April. An election made after the repricing using it needs review.
    assert not read("invalid_obligations", branch)
    write("record_election", branch, obligation="stale", terms="terms:7", service="hr:may@1",
          certificate="common:E", shares=1000, cents=10000, currency="USD", agreed="2026-07-05",
          due="2026-07-05", recorded="2026-07-05T12:00:00Z", source="old-strike", locator="election")
    assert read("invalid_obligations", branch) == [{"obligation": "stale"}]
    write("record_valuation", branch, shareClass="common", purpose="reporting", priceTrillionths=200000000000,
          currency="USD", effective="2026-01-31", recorded=prior["known"], source="accounting", locator="1")
    prices = read("valuations", branch, asOf=cut["asOf"], known=prior["known"])
    assert {p["purpose"] for p in prices} == {"grant pricing", "reporting"}
    assert "expires" not in next(p for p in prices if p["purpose"] == "reporting")

    # An election already settled in April may be affected by a retroactive HR correction.
    hr = draft("review/hr")
    award = "option:7"
    assert sum(r["units"] for r in read("vesting_schedule", proposal="offer:7")) == 60000
    assert read("service_vesting", hr, award=award, **cut)[0]["scheduled"] == 50000
    assert read("departure_windows", hr, terms="terms:7", known=cut["known"])[0]["days"] == 90
    assert not read("service_changes", hr, known=cut["known"])
    change = "2026-07-06T12:00:00Z"
    write("record_service", hr, holder="holder:02", through="2026-03-30", status="departed", reason="cause",
          recorded=change, source="hr:may@2", locator="row:2")
    assert read("service_records", hr, holder="holder:02", known=cut["known"])[0]["through"] == "2026-05-11"
    assert read("service_vesting", hr, award=award, asOf=cut["asOf"], known=change)[0]["scheduled"] == 20000
    assert read("departure_windows", hr, terms="terms:7", known=change)[0]["days"] == 1
    affected, = read("service_changes", hr, known=change)
    assert affected["obligation"] == "election:7" and affected["earlier"] == "hr:apr@1"
    assert read("deliveries", hr, obligation=affected["obligation"]) == read("deliveries", obligation="election:7")
    write("report_vesting", hr, source="hr:export", award=award, due="2026-05-01", units=30000, vested=True, locator="2")
    assert read("reported_vesting", hr, award=award)[0]["vested"]
    assert read("service_vesting", hr, award=award, asOf=cut["asOf"], known=change)[0]["scheduled"] == 20000

    # A posting needs an election behind it. An election needs enough vested units behind every one before it.
    exercise = draft("review/exercise")
    write("record_exchange", exercise, entry="no-election", kind="exercise", effective="2026-07-05", recorded=change,
          debitAccount="option:7", debit=-100, creditAccount="common:E", credit=100, source="unsigned", locator="1")
    assert violations(exercise, change) == {"unlinked_exercises": [{"entry": "no-election", "award": "option:7"}]}
    elect = dict(terms="terms:7", service="hr:may@1", certificate="common:E", currency="USD", agreed="2026-07-05",
                 due="2026-07-05", recorded=change)
    vested = draft("review/vested")
    write("record_election", vested, obligation="rest", shares=30000, cents=300000, source="rest", locator="1", **elect)
    assert {r["obligation"]: r["elected"] for r in read("elected_units", vested)} == {"election:7": 20000, "rest": 50000}
    assert not violations(vested, change)
    write("record_election", vested, obligation="extra", shares=1, cents=10, source="extra", locator="1", **elect)
    assert violations(vested, change) == {"unvested_elections": [
        {"obligation": o, "award": "option:7"} for o in ("extra", "rest")]}

    # An approval covers only what the board saw. A declined proposal has no approval to outgrow.
    for name, proposal, operation, params in (
            ("allocation", "seed:base", "plan_purchase", dict(holder="holder:05", cents=50000000, shares=250000)),
            ("window", "offer:8", "set_exercise_period", dict(reason="retired", days=3650, source="late", locator="1")),
            ("declined", None, "plan_purchase", dict(proposal="seed:expanded", holder="holder:05", cents=5, shares=2))):
        added = draft("late/"+name)
        key = {"terms": "terms:8"} if name == "window" else {"proposal": params.pop("proposal", proposal)}
        write(operation, added, recorded=change, **key, **params)
        assert violations(added, change) == ({"late_terms": [{"proposal": proposal}]} if proposal else {})
    installment = draft("late/installment")
    write("add_vesting_step", installment, proposal="offer:7", due="2026-04-01", units=5000, condition="service",
          recorded=change, source="late", locator="1")
    assert set(violations(installment, change)) == {"late_terms", "schedule_totals"}

    branch = draft("review/option")
    write("record_acceptance", branch, proposal="offer:8", accepted="2026-07-04", recorded=prior["known"],
          source="signed:8", locator="signature")
    # The report behind the offer expires before the issue. A later, higher value would not support the strike either.
    unpriced = draft("review/unpriced")
    write("record_acceptance", unpriced, proposal="offer:8", accepted="2026-07-04", recorded=prior["known"],
          source="signed:8", locator="signature")
    write("issue_grant", unpriced, proposal="offer:8", entry="grant:8", pool="pool:staff", award="option:8",
          debit=-60000, units=60000, effective="2026-07-05", recorded="2026-07-05T12:00:00Z",
          source="awards:jul", locator="8")
    assert violations(unpriced, change) == {"unsupported_strikes": [{"entry": "grant:8", "proposal": "offer:8"}]}
    for source, effective, price in (("same", "2026-07-01", 100000000000), ("higher", "2026-07-02", 200000000000)):
        write("record_valuation", unpriced, shareClass="common", purpose="grant pricing", priceTrillionths=price,
              currency="USD", effective=effective, recorded="2026-07-03T14:00:00Z", source=source, locator="1")
        assert bool(read("unsupported_strikes", unpriced)) == (source == "higher")
    pricing = dict(asOf="2026-07-05", known=prior["known"], purpose="grant pricing")
    assert not read("valuations", branch, **pricing)
    write("record_valuation", branch, shareClass="common", purpose="grant pricing", priceTrillionths=100000000000,
          currency="USD", effective="2026-07-01", expires="2026-12-31", recorded="2026-07-03T14:00:00Z",
          source="valuation:jul", locator="common")
    price, = read("valuations", branch, **pricing)
    assert price["priceTrillionths"] == offer["strikeTrillionths"] and price["currency"] == offer["currency"]
    write("issue_grant", branch, proposal="offer:8", entry="grant:8", pool="pool:staff", award="option:8",
          debit=-60000, units=60000, effective="2026-07-05", recorded="2026-07-05T12:00:00Z",
          source="awards:jul", locator="8")
    active = dict(asOf="2026-08-10", known="2026-08-10T23:00:00Z")
    assert not read("pending_grants", branch, **active)
    assert capacity(branch, **active) == capacity(branch, **prior) == 40000
    assert not read("service_vesting", branch, award="option:8", **active)
    write("record_service", branch, holder="holder:01", through="2026-08-10", status="departed", reason="resigned",
          recorded=active["known"], source="hr:aug", locator="row:1")
    assert read("service_vesting", branch, award="option:8", **active)[0]["scheduled"] == 30000
    terms, = read("exercise_terms", branch, award="option:8", **active)
    assert read("departure_windows", branch, terms=terms["terms"], known=active["known"])[0]["days"] == 90
    write("record_change", branch, entry="cancel:8", kind="cancel", effective="2026-08-10", recorded=active["known"],
          account="option:8", delta=-30000, source="cancel:aug", locator="8")
    assert capacity(branch, **active) == 40000
    day, stamp = "2026-08-11", "2026-08-11T12:00:00Z"
    write("record_pool_return", branch, entry="return:8", effective=day, recorded=stamp, pool="pool:staff",
          units=30000, cancellation="cancel:8", source="plan:aug", locator="8")
    write("open_position", branch, account="common:X", kind="stock", holder="holder:01", shareClass="common")
    assert 3000 * terms["strikeTrillionths"] == 30000 * 10**10
    write("record_election", branch, obligation="election:8", terms="terms:8", service="hr:aug", certificate="common:X",
          shares=3000, cents=30000, currency="USD", agreed=day, due=day, recorded=stamp, source="election:aug", locator="8")
    assert read("unpaid", branch)[0]["obligation"] == "election:8"
    write("record_receipt", branch, receipt="wire:8", holder="holder:01", cents=30000, currency="USD", received=day,
          recorded=stamp, source="bank:aug", locator="8")
    write("apply_receipt", branch, receipt="wire:8", obligation="election:8", cents=30000)
    assert not read("unpaid", branch) and read("undelivered", branch)[0]["obligation"] == "election:8"
    write("settle_exercise", branch, entry="exercise:8", obligation="election:8", award="option:8", certificate="common:X",
          debit=-3000, shares=3000, effective=day, recorded=stamp, source="awards:aug", locator="8")
    assert not violations(branch, stamp)
    assert call("writer", "branch", "merge", branch, "--into", "main", "--dry-run")["dry_run"]
    call("writer", "branch", "merge", branch, "--into", "main")
    assert capacity("main", day, stamp) == 70000
    assert read("elections", award="option:8")[0]["service"] == "hr:aug"
    assert read("deliveries", obligation="election:8")[0]["certificate"] == "common:X"
    assert {x["account"]: x["units"] for x in read("holdings", holder="holder:01", asOf=day, known=stamp)} == {
        "common:A": 580000, "option:8": 27000, "common:X": 3000}
    assert capacity("main", **cut) == 30000


def equity_financing(call, read, write, draft, violations, cut):
    """Verify the seed alternatives, then close two tranches with one short wire and a later top-up."""
    assert read("conversion_terms", **cut)[0]["terms"]["discountBps"] == 2000
    assert read("conversion_targets")[0]["target"] == "common"
    assert read("class_terms", **cut)[0]["terms"]["issuePrice"] == "2/1"
    assert {x["proposal"]: x["outcome"] for x in read("decisions", **cut) if x["proposal"].startswith("seed:")} == {
        "seed:base": "approved", "seed:expanded": "declined"}
    plans = read("financing_plans", round="seed-round")
    assert len(plans) == 2
    for plan in plans:
        positions = read("capitalization", asOf=plan["asOf"], known=plan["known"])
        assert sum(x["units"] for x in positions) + 125000 == plan["baseUnits"]
        reserve, = read("proposed_reserves", proposal=plan["proposal"])
        buyer, = read("planned_purchases", proposal=plan["proposal"])
        assert buyer["cents"] * (plan["baseUnits"] + reserve["increase"]) == plan["preMoneyCents"] * buyer["shares"]
    assert not read("subscriptions", proposal="seed:expanded")
    assert not read("implementations", proposal="seed:expanded")
    assert read("subscriptions", proposal="seed:base")[0]["shares"] == 250000

    branch = draft("round/close")
    base = dict(asOf="2026-08-31", known="2026-08-31T23:00:00Z")
    assert sum(x["units"] for x in read("capitalization", branch, **base)) == 1530000
    day, stamp = "2026-09-02", "2026-09-02T12:00:00Z"
    write("set_share_class", branch, shareClass="series-a", name="Series A")
    write("propose_financing", branch, proposal="round:a", round="a", shareClass="series-a", currency="USD",
          preMoneyCents=340000000, baseUnits=1530000, **base, basis="All stock, rights and reserve. Exclude note.",
          model="price@1", recorded="2026-09-01T09:00:00Z", source="terms:a", locator="table")
    write("propose_reserve", branch, proposal="round:a", pool="pool:staff", units=170000,
          recorded="2026-09-01T09:00:00Z")
    write("plan_purchase", branch, proposal="round:a", holder="holder:04", shares=340000, cents=68000000,
          recorded="2026-09-01T09:00:00Z")
    write("record_decision", branch, proposal="round:a", outcome="approved", authority="Board", effective=day,
          recorded="2026-09-02T09:00:00Z", source="minutes:a", locator="1")
    for key, shares in (("a1", 250000), ("a2", 90000)):
        write("open_position", branch, account=key, kind="stock", holder="holder:04", shareClass="series-a")
        write("record_subscription", branch, proposal="round:a", obligation="buy:"+key, certificate=key,
              shares=shares, cents=200*shares, currency="USD", agreed=day, due="2026-09-04",
              recorded=stamp, source="side-letter@1", locator=key)
    assert len(read("unpaid", branch)) == len(read("undelivered", branch)) == 2
    assert read("obligations", branch, obligation="buy:a1")[0]["source"] == "side-letter@1"
    assert not read("subscribed_totals", branch)[0]["cashDiffers"]
    receipt = dict(holder="holder:04", cents=60000000, currency="USD", received=day,
                   recorded=stamp, source="bank:sep", locator="1")
    write("record_receipt", branch, receipt="wire:a", **receipt)
    for key in ("wire:a", "duplicate"):
        refused(write("record_receipt", branch, receipt=key, ok=False, **receipt), "bad_request")
    write("apply_receipt", branch, receipt="wire:a", obligation="buy:a1", cents=50000000)
    refused(write("apply_receipt", branch, receipt="wire:a", obligation="buy:a1", cents=50000000, ok=False), "bad_request")
    assert [r["receipt"] for r in read("receipt_usage", branch) if r["differs"]] == ["wire:a"]
    write("apply_receipt", branch, receipt="wire:a", obligation="buy:a2", cents=10000000)
    assert all(not x["differs"] for x in read("receipt_usage", branch))
    assert not read("unpaid", branch)
    short, = (r for r in read("funding", branch) if r["differs"])
    assert short["obligation"] == "buy:a2" and short["owedCents"] - short["appliedCents"] == 8000000
    assert len(read("allocations", branch, receipt="wire:a")) == 2

    invalid = "round/wrong-currency"
    call("writer", "branch", "create", invalid, "--from", branch)
    write("record_receipt", invalid, receipt="eur", **{**receipt, "cents": 8000000, "currency": "EUR", "locator": "eur"})
    write("apply_receipt", invalid, receipt="eur", obligation="buy:a2", cents=8000000)
    assert read("invalid_allocations", invalid) == [{"receipt": "eur", "obligation": "buy:a2"}]
    assert read("funding", branch) == read("funding", invalid)
    write("increase_reserve", branch, entry="topup", proposal="round:a", pool="pool:staff", units=170000,
          effective=day, recorded=stamp, source="close:a", locator="pool")
    write("issue_purchase", branch, entry="issue:a1", obligation="buy:a1", certificate="a1", shares=250000,
          effective=day, recorded=stamp, source="close:a", locator="1")
    assert read("undelivered", branch)[0]["obligation"] == "buy:a2"
    later = "2026-09-04T12:00:00Z"
    write("record_receipt", branch, receipt="wire:b", holder="holder:04", currency="USD", received="2026-09-04",
          cents=8000000, recorded=later, source="bank:sep", locator="2")
    write("apply_receipt", branch, receipt="wire:b", obligation="buy:a2", cents=8000000)
    assert len(read("receipts", branch, receipt="wire:a")) == 1
    assert all(not r["differs"] for op in ("funding", "receipt_usage") for r in read(op, branch))
    write("issue_purchase", branch, entry="issue:a2", obligation="buy:a2", certificate="a2", shares=90000,
          effective="2026-09-04", recorded=later, source="close:a", locator="2")
    write("record_class_totals", branch, source="charter:a", locator="all", shareClass="series-a",
          asOf="2026-09-04", authorized=400000, outstanding=340000)
    assert not read("undelivered", branch)
    assert not violations(branch, later)
    assert call("writer", "branch", "merge", branch, "--into", "main", "--dry-run")["dry_run"]
    call("writer", "branch", "merge", branch, "--into", "main")
    end = dict(known=later, asOf="2026-09-04")
    assert read("available_pool", **end)[0]["available"] == 240000
    assert sum(x["units"] for x in read("capitalization", **end)) == 2040000
    assert all(not r["differs"] and not r["exceeded"] for r in read("reconcile_classes", known=later))
    assert sum(x["units"] for x in read("capitalization", **base)) == 1530000

    # A provider can report a conversion with no corresponding certificate. Do not silently drop the principal.
    other = draft("round/disposition")
    write("record_convertible", other, instrument="note:x", holder="holder:04", kind="note", principalCents=70000,
          currency="USD", recorded=stamp, source="provider", locator="principal")
    note, = read("instruments", other, instrument="note:x")
    assert "signed" not in note and (note["source"], note["locator"]) == ("provider", "principal")
    assert not read("instruments", other, instrument="note:missing")
    assert [r["instrument"] for r in read("outstanding_instruments", other, **end)] == ["note:4"]
    write("issue_instrument", other, instrument="note:x", effective=day, recorded=stamp, source="provider", locator="event")
    assert not read("invalid_issuance", other)
    assert len(read("outstanding_instruments", other, **end)) == 2
    assert [r["instrument"] for r in read("pending_conversions", other, **end)] == ["note:4"]
    write("report_conversion", other, instrument="note:x", certificate="a3", effective="2026-09-04",
          recorded=later, source="provider", locator="conversion")
    assert read("unmatched_conversions", other, **end)[0]["certificate"] == "a3"
    assert len(read("outstanding_instruments", other, **end)) == 2
    write("open_position", other, account="a3", kind="stock", holder="holder:04", shareClass="series-a")
    write("record_conversion", other, entry="convert:x", instrument="note:x", account="a3", shares=350,
          effective="2026-09-04", recorded=later, source="close:x", locator="certificate")
    assert not read("unmatched_conversions", other, **end)
    write("end_instrument", other, instrument="note:x", reason="repaid", effective="2026-09-04",
          recorded=later, source="bank:x", locator="repayment")
    assert read("instrument_endings", other)[0]["reason"] == "repaid"
    assert read("conflicting_dispositions", other)[0]["instrument"] == "note:x"
    write("record_convertible", other, instrument="note:y", holder="holder:04", kind="note", principalCents=70000,
          signed="2026-09-05", currency="USD", recorded="2026-09-06T12:00:00Z", source="provider", locator="late")
    write("issue_instrument", other, instrument="note:y", effective="2026-09-04", recorded="2026-09-06T13:00:00Z",
          source="provider", locator="earlier-issue")
    assert read("invalid_issuance", other)[0]["instrument"] == "note:y"
    assert {r["instrument"] for r in read("outstanding_instruments", other, asOf="2026-09-04",
                                        known="2026-09-06T14:00:00Z")} == {"note:4", "note:y"}


def equity_statements(env, call, read, write, post, violations):
    """Replay an already distributed split statement on a separate branch. Only one holder needs a corrected statement."""
    branch = "review/split"
    day, old, new = "2026-07-03", "2026-07-04T00:00:00Z", "2026-07-06T00:00:00Z"

    def prepare(statement, holder, known):
        result = call("reader", "query", "holdings", "--branch", branch, "--params",
                      json.dumps(dict(holder=holder, asOf=day, known=known)))
        write("prepare_statement", branch, statement=statement, holder=holder, asOf=day, known=known,
              prepared=known, snapshot=result["graph_commit_id"])
        for row in result["rows"]:
            write("record_balance", branch, source=statement, account=row["account"],
                  units=int(row["units"]), asOf=day, locator=row["account"])
        return result["graph_commit_id"]

    prepare("a-v1", "holder:01", old)
    snapshot = prepare("b-v1", "holder:02", old)
    write("confirm_delivery", branch, statement="b-v1", source="portal:1", delivered="2026-07-04T01:00:00Z", locator="B")
    assert not read("invalid_statements", branch)
    # The independent statement identified the missing leg. Replace the complete split and check every row.
    post(branch, "split-v2", "split", {"common:A": 580000, "common:B": 395000, "common:T": 20000,
                                      "common:E": 20000, "option:7": 30000, "warrant:2": 10000,
                                      "pool:staff": 100000}, recorded=new)
    write("replace_entry", branch, replacement="split-v2", original="split")
    assert all(not x["differs"] for x in read("reconcile", branch, source="split:statement", known=new))
    affected, = read("statement_impact", branch, account="common:E", effective=day)
    assert (affected["statement"], affected["holder"], affected["reported"]) == ("b-v1", "holder:02", 20000)
    statement, = read("statements", branch, holder="holder:02")
    assert statement["snapshot"] == snapshot
    original = read("holdings", snapshot=statement["snapshot"], holder=statement["holder"], asOf=day, known=new)
    assert next(x["units"] for x in original if x["account"] == "common:E") == 20000
    assert [r["account"] for r in read("reconcile", branch, source="b-v1", known=new) if r["differs"]] == ["common:E"]
    assert all(not r["differs"] for r in read("reconcile", branch, source="a-v1", known=new))
    prepare("b-v2", "holder:02", new)
    write("restate_statement", branch, statement="b-v2", original="b-v1")
    assert read("restatements", branch) == [{"original": "b-v1", "replacement": "b-v2"}]
    assert not read("statement_deliveries", branch, statement="b-v2")
    assert all(not r["differs"] for r in read("reconcile", branch, source="b-v2", known=new))
    write("confirm_delivery", branch, statement="b-v2", source="portal:2", delivered="2026-07-06T01:00:00Z", locator="B")
    assert read("statement_deliveries", branch, statement="b-v2")[0]["receipt"] == "portal:2"
    assert not violations(branch, new)
    # An ordinary graph reader can inspect every draft. A principal outside the issuer team must have no graph access.
    refused(call("executor", "query", "statements", "--branch", branch, "--params", '{"holder":"holder:02"}', ok=False),
            "not_found")
    denied = run(env, "export", "--target", target("act-executor"), "--graph", "equity", "--branch", branch, ok=False)
    assert not denied.stdout and "HTTP 403" in denied.stderr and '"effects":"none"' in denied.stderr
    write("record_balance", branch, source="b-v2", account="common:A", units=1160000, asOf=day, locator="wrong-recipient")
    assert read("invalid_statements", branch) == [{"statement": "b-v2"}]


def project_tracking_journey(env, workspace):
    """The tracker owns the assignment. A display key can change during a team transfer."""
    reader = ("--target", target("act-reader"), "--graph", "tracker")
    agent = ("--target", target("act-agent"), "--graph", "tracker")
    writer = ("--target", target("act-writer"), "--graph", "tracker")

    def rows(query, branch="main", *, caller=reader, **params):
        return run(env, "query", query, *caller, "--branch", branch, "--params", json.dumps(params), "--json")["rows"]

    def propose(name, ok=True, **params):
        return run(env, "mutate", name, *agent, "--branch", branch, "--params", json.dumps(params), "--json", ok=ok)

    project = "tracker:meridian:project:1"
    issue = "tracker:meridian:issue:103"
    assert rows("find_issue", identifier="SYNC-42")[0]["issue"] == issue
    assert rows("issue_project", issue=issue)[0]["project"] == project
    assert "no data loss" in rows("issue_detail", issue=issue)[0]["i.acceptanceCriteria"]
    assert {r["team"] for r in rows("project_scope", project=project)} == {"Collaboration", "Editor"}
    assert {r["waitsFor"] for r in rows("project_blockers", project=project)} == {"SYNC-42", "SYNC-43"}
    assert [r["u.health"] for r in rows("project_updates", project=project)] == ["at_risk", "on_track"]
    assert rows("delegated_work") == [{"issue": issue, "i.identifier": "SYNC-42", "i.status": "in_progress",
                                       "assignee": "Ravi Menon", "delegate": "Orion"}]
    assert rows("find_issue", identifier="SYNC-37")[0]["i.status"] == "done"
    assert {r["i.identifier"] for r in rows("cycle_plan", cycle="cycle-collaboration-14")} == {
        "SYNC-40", "SYNC-42", "SYNC-43"}
    checks = ("unowned_delegations", "cycle_conflicts", "milestone_conflicts",
              "unresolved_duplicates", "stale_duplicate_links")
    assert all(not rows(q) for q in checks)

    intake_branch = branch = "review/intake"
    run(env, "branch", "create", branch, "--from", "main", *agent, "--json")
    ticket, = rows("triage", team="team-editor")
    intake = ticket["issue"]
    assert ticket["i.identifier"] == "WEB-47"
    duplicate, = rows("duplicates", issue=intake)
    assert duplicate["d.identifier"] == "WEB-48"
    refused(propose("assign_issue", ok=False, issue=intake, person="agent:orion"), "bad_request")
    propose("delegate_issue", issue=intake, agent="agent:orion")
    assert rows("unowned_delegations", branch)[0]["issue"] == intake
    for _ in range(2):
        propose("assign_issue", issue=intake, person="act-mei")
    refused(propose("assign_issue", ok=False, issue=intake, person="act-ravi"), "bad_request")
    assert len(rows("assignee", branch, issue=intake)) == 1
    propose("schedule_issue", issue=intake, cycle="cycle-platform-14")
    assert rows("cycle_conflicts", branch)[0]["issue"] == intake
    propose("unschedule_issue", issue=intake, cycle="cycle-platform-14")
    propose("schedule_issue", issue=intake, cycle="cycle-editor-14")
    criteria = "Opening a second tab in Safari keeps the editor signed in."
    assert propose("plan_issue", issue=intake, priority=2, criteria=criteria,
                   expected="triage", status="todo")["affected_nodes"] == 1
    assert propose("transition_issue", issue=intake, expected="triage", status="done")["affected_nodes"] == 0
    assert all(not rows(q, branch) for q in checks)
    assert rows("triage", team="team-editor") == [ticket]
    assert not rows("triage", branch, team="team-editor")
    refused(run(env, "branch", "merge", branch, "--into", "main", *agent, "--json", ok=False))

    # The issue must always have exactly one team. Retarget the existing link by ID.
    branch = "review/transfer"
    run(env, "branch", "create", branch, "--from", "main", *agent, "--json")
    current, = rows("issue_detail", branch, issue=issue)
    transfer = workspace / "team-transfer.jsonl"
    transfer.write_text(json.dumps({"edge": "IssueTeam", "id": current["teamLink"],
                                    "from": issue, "to": "team-editor", "data": {}}) + "\n")
    run(env, "load", *agent, "--branch", branch, "--data", str(transfer), "--mode", "merge", "--json")
    assert rows("cycle_conflicts", branch)[0]["issue"] == issue
    propose("unschedule_issue", issue=issue, cycle="cycle-collaboration-14")
    propose("change_identifier", issue=issue, previous="SYNC-42", identifier="WEB-55")
    moved, = rows("issue_detail", branch, issue=issue)
    assert moved["teamLink"] == current["teamLink"] and moved["team"] == "team-editor"
    assert rows("find_issue", branch, identifier="WEB-55")[0]["issue"] == issue
    assert not rows("find_issue", branch, identifier="SYNC-42")
    assert all(not rows(q, branch) for q in checks)
    assert rows("issue_detail", issue=issue) == [current]
    assert rows("issue_cycle", issue=issue) and not rows("issue_cycle", branch, issue=issue)
    for query in ("assignee", "issue_comments", "sub_issues", "issue_milestone", "issue_project"):
        assert rows(query, branch, issue=issue) == rows(query, issue=issue) != []
    assert {r["waitsFor"] for r in rows("project_blockers", branch, project=project)} == {"WEB-55", "SYNC-43"}
    run(env, "branch", "merge", branch, "--into", "main", "--dry-run", *writer, "--json")

    branch = "review/corrections"
    run(env, "branch", "create", branch, "--from", "main", *agent, "--json")
    propose("remove_from_project", issue=issue, project=project)
    assert rows("milestone_conflicts", branch) == [
        {"issue": issue, "milestone": "ms-beta", "expectedProject": project}]
    propose("clear_milestone", issue=issue, milestone="ms-beta")
    propose("scope_issue", issue=issue, project=project)
    propose("set_milestone", issue=issue, milestone="ms-beta")
    propose("remove_duplicate_link", issue=duplicate["duplicate"], canonical=intake)
    assert rows("unresolved_duplicates", branch) == [{"issue": duplicate["duplicate"]}]
    propose("transition_issue", issue=duplicate["duplicate"], expected="duplicate", status="triage")
    assert len(rows("triage", branch, team="team-editor")) == 2
    assert all(not rows(q, branch) for q in checks)

    # Two independent imports must agree on the issue and its one movable team link.
    def intake_batch(source, slug, team, ok=True):
        batch = workspace / "request.jsonl"
        request = {"type": "Issue", "data": {"slug": slug, "identifier": "WEB-59", "status": "triage",
                   "title": "Refresh the session when a tab wakes", "priority": 0, "createdAt": "2026-07-11"}}
        link = {"edge": "IssueTeam", "id": "team:" + slug, "from": slug, "to": team, "data": {}}
        batch.write_text(json.dumps(request) + "\n" + json.dumps(link) + "\n")
        return run(env, "load", *agent, "--branch", source, "--data", str(batch), "--mode", "merge", "--json", ok=ok)

    fresh = "tracker:meridian:issue:120"
    for source in ("support", "product", "disputed"):
        run(env, "branch", "create", source, "--from", "main", *agent, "--json")
        intake_batch(source, fresh, "team-platform" if source == "disputed" else "team-editor")
    intake_batch("support", fresh, "team-editor")
    for target_branch, first, second in (("forward", "support", "product"), ("reverse", "product", "support")):
        run(env, "branch", "create", target_branch, "--from", "main", *writer, "--json")
        refused(intake_batch(target_branch, "WEB-59", "team-editor", ok=False), "bad_request")
        for source in (first, second):
            run(env, "branch", "merge", source, "--into", target_branch, *writer, "--json")
        row, = rows("issue_detail", target_branch, issue=fresh)
        assert (row["team"], row["teamLink"]) == ("team-editor", "team:" + fresh)
        conflict = run(env, "branch", "merge", "disputed", "--into", target_branch, *writer, "--json", ok=False)
        assert "divergent_insert" in conflict.stdout + conflict.stderr
        assert rows("issue_detail", target_branch, issue=fresh) == [row]
    assert not rows("issue_detail", issue=fresh)

    # The schedule check concerns team cycles. Test the separate prerequisite
    # review on a combined candidate, before a writer publishes either plan.
    def dependency_loop(candidate):
        plan = graphlib.TopologicalSorter()
        for link in rows("planning_links", candidate):
            plan.add(link["issue"], link["prerequisite"])
        try:
            plan.prepare()
        except graphlib.CycleError as error:
            return set(error.args[1])
        return set()

    other = "tracker:meridian:issue:107"
    for branch, task, prerequisite in (("plan-a", issue, other), ("plan-b", other, issue)):
        run(env, "branch", "create", branch, "--from", "main", *agent, "--json")
        propose("add_blocker", issue=task, prerequisite=prerequisite)
        assert not dependency_loop(branch)
    for candidate, first, second in (("combined-a", "plan-a", "plan-b"), ("combined-b", "plan-b", "plan-a")):
        run(env, "branch", "create", candidate, "--from", first, *writer, "--json")
        run(env, "branch", "merge", second, "--into", candidate, *writer, "--json")
        assert dependency_loop(candidate) == {issue, other}
    assert not dependency_loop("main")

    # A coding agent can pick up an approved assignment from the tracker alone.
    before = rows("delegated_work", caller=agent)
    assert all(row["issue"] != intake for row in before)
    assert not dependency_loop(intake_branch)
    assert run(env, "branch", "merge", intake_branch, "--into", "main", "--dry-run", *writer, "--json")["dry_run"]
    assert rows("delegated_work", caller=agent) == before
    run(env, "branch", "merge", intake_branch, "--into", "main", *writer, "--json")
    after = rows("delegated_work", caller=agent)
    assert [row for row in after if row["issue"] != intake] == before
    assignment, = [row for row in after if row["issue"] == intake]
    assert (assignment["assignee"], assignment["delegate"], assignment["i.status"]) == ("Mei Lin", "Orion", "todo")
    detail, = rows("issue_detail", issue=assignment["issue"], caller=agent)
    assert detail["i.acceptanceCriteria"] == criteria


def engineering_context_journey(env, workspace):
    """Ownership, on-call coverage, change scope, actual deployments and enablement vary independently."""
    reader = ("--target", target("act-reader"), "--graph", "dev")
    writer = ("--target", target("act-writer"), "--graph", "dev")

    def rows(query, branch="main", **params):
        return run(env, "query", query, *reader, "--branch", branch, "--params", json.dumps(params), "--json")["rows"]

    def propose(name, ok=True, **params):
        return run(env, "mutate", name, *writer, "--branch", branch, "--params", json.dumps(params), "--json", ok=ok)

    issue, fix, tenant = ("tracker:meridian:issue:" + n for n in ("103", "105", "102"))
    service, component, pr = "svc-documents", "cmp-sync-core", "pr-offline-queue"
    project = "tracker:meridian:project:1"
    # Carry the tracker IDs only. Project guidance is not an issue-specific approval.
    assert not rows("work_reference", work="SYNC-42")
    assert all(rows("work_reference", work=key) for key in (issue, project))
    assert not rows("work_specs", refs=[issue])
    spec, = rows("work_specs", refs=[issue, project])
    assert (spec["work"], spec["spec"], spec["s.status"], spec["s.version"]) == (
        project, "spc-offline-sync-rfc", "approved", "2.1")
    assert rows("search_specs", q="offline")[0]["s.slug"] == spec["spec"]
    assert rows("search_components", q="sync")[0]["component"] == component
    assert rows("search_prs", q="offline")[0]["p.slug"] == pr
    assert {r["rule"]: r["i.status"] for r in rows("component_invariants", component=component)} == {
        "inv-convergence": "holds", "inv-single-writer": "violated"}
    assert rows("invariant_specs", rule="inv-single-writer")[0]["spec"] == "spc-crdt-model"
    assert {r["component"] for r in rows("service_code", service=service)} == {component, "cmp-storage"}
    assert rows("component_repos", component=component)[0]["repo"] == "repo-meridian"
    assert rows("component_maintainers", component=component)[0]["actor"] == "act-ravi"
    assert rows("component_lessons", component=component)[0]["lesson"] == "lrn-crdt-gc-gotcha"
    assert rows("component_assumptions", component=component)[0]["a.status"] == "violated"
    assert {r["consumer"] for r in rows("component_consumers", component=component)} == {
        "cmp-presence", "cmp-api-gateway"}
    assert rows("component_services", component=component)[0]["service"] == service
    context, = rows("work_context", work=issue)
    assert (context["service"], context["team"]) == (service, "team-collaboration")
    assert {r["service"]: r["owner"] for r in rows("service_directory")} == {
        service: "Collaboration", "svc-presence": "Collaboration", "svc-gateway": "Platform", "svc-identity": "Platform"}
    assert [r["d.slug"] for r in rows("decisions_for_component", component="cmp-sync-core")] == ["dec-crdt-choice"]
    assert {r["caller"] for r in rows("service_callers", service=service)} == {"svc-gateway", "svc-presence"}
    assert {r["endpointId"] for r in rows("service_callers", service=service)} == {"ep-doc-read"}
    assert [r["service"] for r in rows("unowned_services")] == ["svc-billing"]
    for time, person in (("07:59:59", "Ravi Menon"), ("08:00:00", "Tomas Alvarez")):
        responders = rows("on_call", service=service, at=f"2026-07-10T{time}Z")
        assert [r["responder"] for r in responders] == [person]
    assert not rows("on_call", service=service, at="2026-07-11T00:00:00Z")
    assert rows("flag_history", service=service, env="prod")[0]["o.enabled"] is False
    assert rows("flag_history", service=service, env="preview")[0]["o.enabled"] is True
    capability, = rows("work_capabilities", work=project)
    assert rows("flag_capabilities", flag="flag-offline")[0]["capability"] == capability["capability"]

    # A prerequisite appears twice in the issue's discussion. Its merge
    # and deployment do not establish implementation of the offline queue.
    mentions = rows("work_mentions", work=issue)
    assert {r["pr"] for r in mentions} == {"pr-partition-guard"}
    assert len({r["m.receipt"] for r in mentions}) == 2
    assert rows("prerequisite_prs", pr=pr)[0]["pr"] == "pr-partition-guard"
    revision, = rows("pr_commits", pr=pr)
    sha = revision["c.sha"]
    gate, = rows("pr_gates", pr=pr)
    assert rows("pr_checks", pr=pr, sha=sha)[0]["gate"] == gate["gate"]
    assert not rows("pr_checks", pr=pr, sha=sha[:8])
    assert not rows("pr_checks", pr=pr, sha="1" * 40)
    for work, release, pr, state, included, receipts in (
        (issue, "rel-v1-5-0", "meridian#301", "open", False, set()),
        (fix, "rel-v1-5-0", "meridian#258", "merged", True, {("svc-presence", "preview")}),
        (tenant, "rel-v1-4-0", "meridian#198", "merged", True, {(service, "staging"), (service, "prod")}),
    ):
        change, = rows("work_implementations", work=work)
        assert change["scope"]
        assert (change["p.sourceRef"], change["p.status"]) == (pr, state)
        entries = rows("release_prs", release=release)
        assert all(r["entry.receipt"] for r in entries)
        assert (change["p.slug"] in {r["p.slug"] for r in entries}) == included
        seen = rows("change_rollouts", work=work)
        assert {(r["service"], r["d.env"]) for r in seen if r["d.outcome"] == "success"} == receipts
        assert all(r["manifest.receipt"] and r["release"] == release for r in seen)
    plan, = rows("release_plan", work=issue)
    assert plan["plan"] and plan["repo"] == "repo-meridian" and plan["r.versionTag"] == "v1.5.0"
    assert "offline" in plan["r.releaseNotes"].lower()
    assert {r["service"] for r in rows("change_services", pr="pr-tenant-check")} == {service, "svc-identity"}
    assert not rows("manifest_discrepancies")
    assert rows("incident_rollout", incident="inc-presence-leak")[0]["service"] == "svc-presence"
    assert rows("deployment_initiators", deployment="dep-v1-4-prod")[0]["actor"] == "act-tomas"
    assert rows("incident_root_cause", incident="inc-presence-leak")[0]["commit.sha"].startswith("e5f6a7b")
    assert {r["service"] for r in rows("incident_services", incident="inc-presence-leak")} == {
        "svc-presence", "svc-gateway"}
    responder, = rows("incident_responders", incident="inc-presence-leak")
    assert (responder["service"], responder["actor"], responder["d.receipt"]) == ("svc-presence", "act-mei", "schedule/052")
    assert rows("incident_commanders", incident="inc-presence-leak") == [{"actor": "act-tomas", "commander": "Tomas Alvarez"}]
    assert rows("incident_decisions", incident="inc-presence-leak")[0]["decision"] == "dec-presence-backpressure"
    assert not rows("review_conflicts") and not rows("incident_time_conflicts")

    branch = "review/offline-queue"
    run(env, "branch", "create", branch, "--from", "main", *writer, "--json")
    pr = "pr-offline-queue"
    before = rows("review_notes", pr=pr)
    finding = "PR #301 is open. The v1.5.0 list omits it. No production manifest recorded."
    for _ in range(2):
        propose("add_review_note", slug="review-301-v150", pr=pr, commit=revision["commit"], actor="agent:orion",
                at="2026-07-10T10:00:00Z", body=finding)
    # A reader starts with only the work ID and branch. Recover the revision
    # from the note and verify its claim against an independent source.
    reviewed, = rows("work_implementations", branch, work=issue)
    note, = rows("review_notes", branch, pr=reviewed["p.slug"])
    assert (note["c.sha"], note["author"], note["n.body"]) == (sha, "agent:orion", finding)
    run_for_note, = rows("pr_checks", branch, pr=reviewed["p.slug"], sha=note["c.sha"])
    assert run_for_note["g.externalRef"] == "ci/meridian/run/48211"
    target_release, = rows("release_plan", branch, work=issue)
    assert reviewed["p.status"] == "open" and target_release["r.versionTag"] == "v1.5.0"
    assert reviewed["p.slug"] not in {r["p.slug"] for r in rows("release_prs", branch, release=target_release["release"])}
    assert not rows("change_rollouts", branch, work=issue)
    assert not rows("review_conflicts", branch)
    diff = run(env, "branch", "diff", branch, "--into", "main", *reader, "--json")
    assert sorted(c["type"]["name"] for c in diff["changes"]) == [
        "ReviewAtCommit", "ReviewBy", "ReviewNote", "ReviewOfPr"]
    run(env, "branch", "merge", branch, "--into", "main", "--dry-run", *writer, "--json")
    assert rows("review_notes", pr=pr) == before

    # A new consumer must not rewrite history. A conflicting manifest must surface even
    # when it contradicts the release list. Leave this deliberately bad branch unmerged.
    branch = "review/counterexamples"
    run(env, "branch", "create", branch, "--from", "main", *writer, "--json")
    propose("add_review_note", slug="wrong-revision", pr=pr, commit="commit-e5f6", actor="agent:orion",
            at="2026-07-10T10:00:00Z", body="Test a mismatched revision.")
    assert rows("review_conflicts", branch)[0]["note"] == "wrong-revision"
    team = "team-collaboration"
    assert {r["role"] for r in rows("team_roles", team=team)} == {"manager", "tech_lead"}
    propose("end_team_role", actor="act-ravi", team=team, role="manager")
    assert [r["role"] for r in rows("team_roles", branch, team=team)] == ["tech_lead"]
    assert rows("team_members", branch, team=team) == rows("team_members", team=team)
    refused(propose("register_work", ok=False, work="SYNC-42", url=None), "bad_request")
    refused(propose("set_service_owner", ok=False, service=service, team="team-editor"), "bad_request")
    propose("remove_service_owner", service=service, team="team-collaboration")
    assert not rows("work_context", branch, work=issue)
    assert rows("work_components", branch, work=issue)
    propose("set_service_owner", service=service, team="team-editor")
    assert rows("work_context", branch, work=issue)[0]["team"] == "team-editor"
    assert rows("on_call", branch, service=service, at="2026-07-10T08:00:00Z") == rows(
        "on_call", service=service, at="2026-07-10T08:00:00Z")
    propose("link_service_code", service="svc-presence", component="cmp-storage")
    assert len(rows("change_services", branch, pr="pr-tenant-check")) == 3
    assert rows("change_rollouts", branch, work=tenant) == rows("change_rollouts", work=tenant)
    propose("record_manifest_entry", deployment="dep-docs-v1-5-preview", pr=pr, receipt="builds/conflict")
    assert rows("manifest_discrepancies", branch)[0]["change"] == pr
    assert not rows("manifest_discrepancies")

    # A replacement may cover only one of the components governed by the earlier decision.
    propose("record_decision", slug="session-scope", component="cmp-auth", title="Check session scope",
            decision="Enforce isolation when issuing a session.", status="accepted", actor="act-ravi", at="2026-07-12")
    propose("supersede_decision", newDecision="session-scope", oldDecision="dec-tenant-boundary")
    assert [r["d.slug"] for r in rows("decisions_for_component", branch, component="cmp-auth")] == ["session-scope"]
    assert "dec-tenant-boundary" in {r["d.slug"] for r in rows("decisions_for_component", branch, component="cmp-storage")}
    propose("add_learning", slug="cache-lifetime", title="Bound cache lifetime", body="Test disconnects.",
            incident="inc-presence-leak", component="cmp-presence", actor="act-tomas", at="2026-07-12")
    assert rows("component_lessons", branch, component="cmp-presence")[0]["lesson"] == "cache-lifetime"
    assert "cache-lifetime" in {r["l.slug"] for r in rows("learnings_for_incident", branch, incident="inc-presence-leak")}

    # Imports can be incomplete. An inner join on repositories or capabilities would
    # drop real evidence. Two provider events can share an instant and disagree.
    def import_evidence(*records, ok=True):
        batch = workspace / "evidence.jsonl"
        batch.write_text("".join(json.dumps(record) + "\n" for record in records))
        return run(env, "load", *writer, "--branch", branch, "--data", str(batch), "--mode", "merge", "--json", ok=ok)

    stamp = "2026-07-12T11:00:00Z"
    abbreviated = {"slug": "short", "sha": sha[:8], "authoredAt": stamp[:10], "createdAt": stamp[:10]}
    refused(import_evidence({"type": "Commit", "data": abbreviated}, ok=False), "bad_request")
    incident = {"slug": "outage", "title": "Outage", "status": "mitigated", "startedAt": stamp,
                "mitigatedAt": "2026-07-12T14:30:00Z", "createdAt": stamp, "updatedAt": "2026-07-12T14:30:00Z"}
    import_evidence(
        {"type": "Incident", "data": incident},
        {"type": "Component", "data": {"slug": "new-code", "name": "New code", "createdAt": stamp[:10], "updatedAt": stamp[:10]}},
        {"edge": "ServiceUsesComponent", "from": service, "to": "new-code"},
        {"type": "FeatureFlag", "data": {"slug": "unmapped", "name": "Unknown feature"}},
        {"edge": "FlagControls", "from": "flag-offline", "to": "cap-realtime-cursors"},
        *({"edge": "FlagObservedOn", "from": "unmapped", "to": service,
           "data": {"env": "prod", "audience": "customers", "observedAt": stamp, "enabled": state, "receipt": receipt}}
          for state, receipt in [(True, "a"), (False, "b")]))
    assert "new-code" in {r["component"] for r in rows("service_code", branch, service=service)}
    assert not rows("component_repos", branch, component="new-code")
    assert not rows("flag_capabilities", branch, flag="unmapped")
    assert len(rows("flag_capabilities", branch, flag="flag-offline")) == 2
    history = rows("flag_history", branch, service=service, env="prod")
    assert len(history) == 3 and {r["o.receipt"] for r in history} == {"a", "b", "flags/42"}
    early = "2026-07-12T13:05:00Z"
    for at, count in [(early, 0), (incident["mitigatedAt"], 1), (incident["mitigatedAt"], 0)]:
        assert propose("resolve_incident", slug="outage", actor="act-tomas", at=at)["affected_nodes"] == count
    assert not rows("incident_time_conflicts", branch)
    import_evidence({"type": "Incident", "data": {**incident, "status": "resolved", "resolvedAt": early}})
    assert [r["incident"] for r in rows("incident_time_conflicts", branch)] == ["outage"]

    # Work in an external tracker can reuse a local issue number without colliding.
    branch = "review/external"
    run(env, "branch", "create", branch, "--from", "main", *writer, "--json")
    external = "linear:example:issue:103"
    propose("register_work", work=external, url=None)
    propose("target_component", work=external, component="cmp-auth")
    assert rows("work_context", branch, work=external)[0]["service"] == "svc-identity"
    assert not rows("work_implementations", branch, work=external)
    propose("create_pr", slug="pr-external", repo="repo-meridian", title="Session refresh",
            status="merged", sourceRef="meridian#321", actor="act-ravi", at="2026-07-12")
    propose("record_mention", work=external, pr="pr-external", receipt="design/103#changes")
    assert rows("work_mentions", branch, work=external) and not rows("work_implementations", branch, work=external)
    propose("record_implementation", work=external, pr="pr-external", receipt="reviews/321/scope")
    propose("record_pr_component", pr="pr-external", component="cmp-auth")
    assert [r["p.slug"] for r in rows("work_implementations", branch, work=external)] == ["pr-external"]
    assert [r["p.slug"] for r in rows("work_implementations", branch, work=issue)] == [pr]
    assert not rows("change_rollouts", branch, work=external)

    # Three attempts in one day. The latest result is a rollback.
    for attempt, outcome, minute in (("d1", "failed", 0), ("d2", "success", 10), ("d3", "rolled_back", 20)):
        propose("record_deployment", slug=attempt, env="prod", outcome=outcome, release="rel-v1-5-0",
                service="svc-presence", actor="svc-ci", at=f"2026-07-12T10:{minute:02}:00Z", finished=None)
        propose("record_manifest_entry", deployment=attempt, pr="pr-presence-hotfix", receipt="builds/" + attempt)
    attempts = rows("change_rollouts", branch, work=fix)
    assert [r["d.outcome"] for r in attempts if r["d.env"] == "prod"] == ["rolled_back", "success", "failed"]
    assert {r["d.env"] for r in rows("change_rollouts", work=fix)} == {"preview"}


def beads_client_journey(env):
    """Drive beads' `ob` client through each actor's server target: stored
    queries only, the token's actor in history, and the reader's refusal."""
    base = {k: v for k, v in env.items() if not k.startswith("OB_")}
    base.update(OB_OMNIGRAPH=CLI, OB_GRAPH="beads")

    def ob(actor, *args, ok=True):
        result = subprocess.run([str(ROOT / "beads/client/ob"), "--json", *args], capture_output=True, text=True,
                                timeout=120, env={**base, "OB_ACTOR": actor, "OB_TARGET": target(actor)})
        if (result.returncode == 0) != ok:
            raise AssertionError(f"ob {args} as {actor}: exit {result.returncode}\n{result.stdout}{result.stderr}")
        return json.loads(result.stdout) if ok else result

    def ready(actor):
        return [row["slug"] for row in ob(actor, "ready", "-n", "500")]

    blocker = ob("act-admin", "create", "served blocker")["id"]
    work = ob("act-admin", "create", "served work", "--deps", blocker)["id"]
    assert blocker in ready("act-writer") and work not in ready("act-writer")
    ob("act-writer", "claim", blocker)
    ob("act-writer", "close", blocker)
    assert work in ready("act-reader")
    ob("act-reader", "claim", work, ok=False)
    events = [(e["actor"], e["type"]) for e in ob("act-reader", "history", blocker)]
    assert events == [("act-admin", "Issue"), ("act-admin", "BlockedBy"), ("act-writer", "Issue"),
                      ("act-writer", "Issue")], events


def company_brain_journey(env):
    """An agent records on a branch, a person merges and settles on main.
    Creates refuse an existing slug, and a rejected successor can be
    withdrawn so the decision it named can be replaced again."""
    agent, writer = "act-agent", "act-writer"

    def scope(actor):
        return ("--target", target(actor), "--graph", "company")

    def mutate(who, query, params, *branch, ok=True):
        return run(env, "mutate", query, *scope(who), *branch, "--params", json.dumps(params), "--json", ok=ok)

    def rows(query, params=None):
        return run(env, "query", query, *scope("act-admin"), "--params", json.dumps(params or {}), "--json")["rows"]

    def refused_by_card(result):
        assert "@card violation" in result.stdout + result.stderr, (result.stdout, result.stderr)

    claim = {"slug": "checker-claim", "kind": "proposal", "statement": "Resume the billing migration.",
             "quote": "Let's resume billing.", "locator": None, "recorded_at": "2026-10-15T00:00:00.000Z",
             "source": "doc:billing-plan", "speaker": "dana"}
    run(env, "branch", "create", "agent-claims", *scope(agent), "--json")
    mutate(agent, "record_claim", claim, "--branch", "agent-claims")
    refused_by_card(mutate(agent, "record_claim", claim, "--branch", "agent-claims", ok=False))
    refused(mutate(agent, "verify_claim", {"slug": "checker-claim"}, ok=False))
    run(env, "branch", "merge", "agent-claims", "--into", "main", *scope(writer), "--json")
    run(env, "branch", "delete", "agent-claims", *scope(writer), "--yes", "--json")
    mutate(writer, "verify_claim", {"slug": "checker-claim"})

    # Re-recording a verified seed claim must not reset it to unverified.
    refused_by_card(mutate(writer, "record_claim", {**claim, "slug": "launch-nov-13"}, ok=False))
    assert not rows("accepted_on_unverified")

    successor = {"previous": "billing-freeze", "claim": "checker-claim", "reason": "Resume", "slug": "billing-go",
                 "title": "Resume billing", "statement": "Resume.", "rationale": None, "decided_at": None,
                 "recorded_at": "2026-10-15T00:00:00.000Z", "project": "billing-migration"}
    refused_by_card(mutate(writer, "propose_successor", {**successor, "slug": "billing-freeze"}, ok=False))
    mutate(writer, "propose_successor", successor)
    mutate(writer, "reject_decision", {"slug": "billing-go"})
    statuses = {row["decision"]: row["status"] for row in rows("project_decisions", {"project": "billing-migration"})}
    assert statuses == {"Freeze the billing migration until Q1": "accepted", "Resume billing": "rejected"}, statuses
    assert not rows("decision_successor", {"decision": "billing-freeze"})
    refused_by_card(mutate(writer, "propose_successor", {**successor, "slug": "billing-go-2"}, ok=False))
    mutate(writer, "withdraw_successor", {"previous": "billing-freeze", "successor": "billing-go"})
    mutate(writer, "propose_successor", {**successor, "slug": "billing-go-2"})

    # The reason survives a successor whose claim contradicts nothing.
    assert rows("why_superseded", {"decision": "billing-freeze"}) == [
        {"replaced_by": "billing-go-2", "status": "proposed", "reason": "Resume"}]
    assert not rows("superseding_contradictions", {"decision": "billing-freeze"})

    # A deprecated successor keeps the decision it replaced out of the log.
    mutate(writer, "deprecate_decision", {"slug": "search-in-house"})
    current = {row["decision"] for row in rows("current_decisions")}
    assert "search-vendor-buy" not in current and "search-in-house" not in current, current

    # A current decision on a rejected claim is flagged; a cancelled item
    # does not count as implementing its decision.
    mutate(writer, "reject_claim", {"slug": "provider-certifies-nov-6"})
    assert rows("current_on_rejected") == [{"decision": "checkout-launch-nov-13", "claim": "provider-certifies-nov-6"}]
    mutate(writer, "cancel_action", {"slug": "launch-checklist"})
    assert "checkout-launch-nov-13" in {row["decision"] for row in rows("unimplemented_decisions")}

    # Departures stay departed: an ended stint recorded again stays closed,
    # a profile update keeps active, and a retired actor cannot be re-added.
    mutate(writer, "add_member", {"person": "chen", "team": "discovery", "role": "engineer", "since": "2025-05-12"})
    assert "Chen Wei" not in {row["person"] for row in rows("team_members", {"team": "discovery"})}
    mutate(writer, "deactivate_person", {"slug": "chen"})
    mutate(writer, "update_person", {"slug": "chen", "name": "Chen Wei", "title": "Senior engineer",
                                     "email": "chen@lanternworks.example", "slack": "u07chen", "github": "chenwei"})
    assert rows("person_handles", {"person": "chen"})[0]["active"] is False
    mutate(writer, "deactivate_actor", {"slug": "act-slack-bot"})
    refused_by_card(mutate(writer, "add_actor", {"slug": "act-slack-bot", "kind": "agent", "name": "Slack agent",
                                                 "purpose": None, "person": "eli"}, ok=False))


def hardware_program_journey(env):
    """Budgets and limits flag their own violations. A change merges as an
    unpublished commit, the review gate reads that exact result while main
    stays put, an agent cannot publish it, and a writer can."""
    def scope(actor):
        return ("--target", target(actor), "--graph", "program")

    def rows(query, *extra, params=None):
        return run(env, "query", query, *scope("act-reader"), "--params", json.dumps(params or {}),
                   *extra, "--json")["rows"]

    violated = {row["r.slug"] for row in rows("budget_rollup") if row["violated"]}
    assert violated == {"dc-pl-mass"}, violated
    assert [row["r.slug"] for row in rows("limit_violations")] == ["req-obc-temp"]

    writer = scope("act-writer")
    run(env, "branch", "create", "cr-heatsink", *writer, "--json")
    run(env, "mutate", "set_parameter", *writer, "--branch", "cr-heatsink",
        "--params", json.dumps({"slug": "p-obc-temp", "value": 66.2, "basis": "measured"}), "--json")
    merged = run(env, "branch", "merge", "cr-heatsink", "--into", "main", "--as-commit", *writer, "--json")
    commit = merged["commit"]["graph_commit_id"]
    assert merged["commit"]["published"] is False, merged
    assert [row["r.slug"] for row in rows("limit_violations")] == ["req-obc-temp"], "main moved before publish"
    assert rows("limit_violations", "--snapshot", commit) == []
    # A denied publish answers as an unknown commit, so the id discloses nothing.
    refused(run(env, "commit", "publish", commit, *scope("act-agent"), "--json", ok=False), code="not_found")
    run(env, "commit", "publish", commit, *writer, "--json")
    assert rows("limit_violations") == []
    run(env, "branch", "delete", "cr-heatsink", *writer, "--yes", "--json")


def health_record_journey(env):
    """Off target and an unfinished vaccine series are derived from the results and doses.
    An agent cannot record a dose on main; on its own branch the dose completes the series
    there while main stays put, and the series is complete on main once a person merges.
    Recording the same dose again is refused."""
    def scope(actor):
        return ("--target", target(actor), "--graph", "health")

    def rows(query, *extra, params=None):
        return run(env, "query", query, *scope("act-reader"), "--params", json.dumps(params or {}),
                   *extra, "--json")["rows"]

    assert {row["marker"] for row in rows("off_target")} == {"mk-ldl", "mk-vitd"}
    assert [row["disease"] for row in rows("incomplete_series")] == ["cond-hepatitis-b"]
    assert all(row["m.slug"] != "m-2026-01-weight-typo" for row in rows("marker_history", params={"marker": "mk-weight"}))

    agent, writer = scope("act-agent"), scope("act-writer")
    dose = json.dumps({"slug": "imm-hepb-3", "vaccine": "Hepatitis B", "administered_on": "2026-11-20",
                       "date_precision": "day", "origin": "provider_record", "person": "per-noa",
                       "disease": "cond-hepatitis-b", "dose_number": 3, "series_doses": 3})
    refused(run(env, "mutate", "record_dose", *agent, "--params", dose, "--json", ok=False))
    run(env, "branch", "create", "intake-vaccines", *agent, "--json")
    run(env, "mutate", "record_dose", *agent, "--branch", "intake-vaccines", "--params", dose, "--json")
    assert rows("incomplete_series", "--branch", "intake-vaccines") == []
    assert [row["disease"] for row in rows("incomplete_series")] == ["cond-hepatitis-b"], "main moved before the merge"
    run(env, "branch", "merge", "intake-vaccines", "--into", "main", *writer, "--json")
    assert rows("incomplete_series") == []
    run(env, "branch", "delete", "intake-vaccines", *writer, "--yes", "--json")
    # A record is written once: the same slug again, with other values, is refused and changes nothing.
    replay = json.dumps({**json.loads(dose), "vaccine": "Hepatitis B, replayed"})
    again = run(env, "mutate", "record_dose", *writer, "--params", replay, "--json", ok=False)
    assert "@card violation" in again.stdout + again.stderr, (again.stdout, again.stderr)
    doses = rows("disease_doses", params={"disease": "cond-hepatitis-b"})
    assert [row["i.vaccine"] for row in doses] == ["Hepatitis B"] * 3, doses


def check_archive_identity(env, read, agent, draft):
    assert read("record_by_accession", *draft, provider="Other", accession="A1") == [{"record": "other"}]
    assert read("edition_entities", *draft, edition="other-e1") == [{"entity": "other-gene", "kind": "gene"}]
    assert len(read("record_editions", *draft, record="other")) == 2
    assert len(read("sequence_revisions", *draft, record="other")) == 2

    def registry_write(name, params, ok=True):
        return run(env, "mutate", name, *agent, *draft, "--params", json.dumps(params), "--json", ok=ok)

    for version in ("2", "3"):
        registry_write("record_edition", dict(slug="tx-" + version, record="transcript", version=version,
                                               artifact="catalog", locator="entry=" + version))

    # The archive can report several successors and change parents across editions.
    for edition, role, target in [
        ("tx-2", "parent", "atlas"), ("tx-3", "parent", "other"),
        ("other-e1", "replaces", "isoform"), ("atlas-e8", "replaces", "isoform"),
        ("atlas-e7", "alternate", "isoform"),
    ]:
        registry_write("record_mapping", dict(slug="history-" + edition, edition=edition,
                                               slot="history", role=role, target=target))
    assert [read("record_mappings", *draft, edition=e)[0]["target"] for e in ("tx-2", "tx-3")] == ["atlas", "other"]
    history = read("referring_editions", *draft, record="isoform")
    assert [r["role"] for r in history] == ["alternate", "replaces", "replaces"]
    assert {r["source"] for r in history if r["role"] == "replaces"} == {"atlas", "other"}

    # Missing qualifiers can be supplied later without duplicating a source link.
    link = dict(slug="link", edition="other-e1", slot="source-link", role="reference", target="transcript")
    registry_write("record_mapping", link)
    assert read("mapping_isoforms", *draft, mapping="link") == []
    # Two local editions exist. The seed link names one and the new link names neither.
    assert read("resolved_mappings", *draft, edition="atlas-e8") == [
        {"mapping": "tx-link", "target_edition": "tx-2"}
    ]
    assert read("resolved_mappings", *draft, edition="other-e1") == []
    registry_write("register_biological_record", dict(slug="isoform-b", provider="Demo", accession="A1-2"))
    for isoform in ("isoform", "isoform-b"):
        registry_write("link_isoform", dict(mapping="link", isoform=isoform))
    assert len(read("mapping_isoforms", *draft, mapping="link")) == 2
    assert len(read("record_mappings", *draft, edition="other-e1")) == 2
    for name, params, reason in [
        ("record_mapping", dict(link, slug="collision"), "unique"),
        ("record_mapping", dict(link, target="atlas"), "@card"),
        ("record_mapping", dict(link, slot="other-slot"), "@card"),
        ("record_edition", dict(slug="other-e1", record="other", version="replacement",
                                artifact="catalog", locator="row=4"), "@card"),
        ("record_sequence_revision", dict(slug="other-1", record="other", version=99, alphabet="rna",
                                          topology="unknown", artifact="copy", locator="row=10"), "@card"),
        ("register_biological_record", dict(slug="collision", provider="Other", accession="A1"), "unique"),
        ("record_edition", dict(slug="collision", record="other", version="release-1",
                                artifact="copy", locator="bad"), "unique"),
    ]:
        refused = registry_write(name, params, ok=False)
        assert reason in (refused.stdout + refused.stderr).lower(), refused
    assert read("record_mappings", *draft, edition="other-e1")[1]["target"] == "transcript"
    assert len(read("referring_editions", *draft, record="transcript")) == 2
    # A missing length has different meaning from an impossible length.
    revision = dict(slug="length-unknown", record="other", version=2, alphabet="rna",
                    topology="unknown", artifact="copy", locator="row=10")
    refused = registry_write("record_sequence_revision", dict(revision, symbols=0), ok=False)
    assert "range" in (refused.stdout + refused.stderr).lower(), refused
    registry_write("record_sequence_revision", revision)
    assert read("sequence_revisions", *draft, record="other")[-1].get("symbols") is None
    # An explicit second identity sharing an existing sequence stays separate.
    registry_write("describe_revision", dict(edition="other-e1", revision="atlas-1"))
    assert len(read("sequence_references", *draft, revision="atlas-1")) == 3
    assert len(read("entity_records", *draft, entity="atlas-protein")) == 2


def check_study_design(write, read):
    experiment = "repeat-scale"
    # A declared control, a second camera, an empty level and a different
    # variable with the same level label. A duplicate within one factor fails.
    for slug, factor, level, role in [
        ("baseline", "camera", "A", "control"), ("comparison", "camera", "B", "comparison"),
        ("unused", "camera", "C", None), ("visit", "session", "A", None),
    ]:
        write("record_group", slug=slug, experiment=experiment, factor=factor, level=level,
              role=role, unit_kind="slide")
    write("record_group", slug="alias", experiment=experiment, factor="camera", level="A", ok=False)
    write("record_group", slug="baseline", experiment=experiment, factor="camera", level="D", ok=False)
    groups = read("study_groups", experiment=experiment)
    assert [r["group_id"] for r in groups] == ["baseline", "comparison", "unused", "visit"]
    assert [r.get("role") for r in groups] == ["control", "comparison", None, None]
    assert not read("group_observations", group="unused")
    assert not read("invalid_groups")

    # The same local ID in two namespaces names two units. Keep the returned
    # keys opaque, including when they contain punctuation and quotes.
    units = []
    for namespace in ("slides/A", "slides/B"):
        write("register_unit", namespace=namespace, source_id='1"/x')
        row, = read("study_units", namespace=namespace)
        units.append(row["unit"])
    assert units[0] != units[1]
    write("register_unit", namespace="slides/A", source_id="", ok=False)
    readings = [(units[0], "1"), (units[0], "2"), (units[1], "1"), (None, None), (None, "3")]
    for i, (unit, repeat) in enumerate(readings, 1):
        key = f"ref-{i}"
        write("record_observation", slug=key, experiment=experiment, artifact="repeat-file",
              finding="125 pixels", locator=f"row={20+i}", technical_repeat=repeat)
        write("group_observation", observation=key, group="baseline")
        if unit:
            write("identify_unit", observation=key, unit=unit)
    for _ in range(2):
        write("group_observation", observation="ref-1", group="visit")
        write("identify_unit", observation="ref-1", unit=units[0])
    write("identify_unit", observation="ref-1", unit=units[1], ok=False)
    write("identify_unit", observation="repeat-b", unit=units[0])  # no group
    assert [r["observation"] for r in read("unit_observations", unit=units[0])] == [
        "ref-1", "ref-2", "repeat-b"]
    identified = read("observed_units", experiment=experiment)
    assert identified[0]["source_id"] == '1"/x'
    assert [(r["observation"], r["unit"]) for r in identified] == [
        ("ref-1", units[0]), ("ref-2", units[0]), ("ref-3", units[1]), ("repeat-b", units[0])]
    assert [r.get("technical_repeat") for r in read("group_observations", group="baseline")] == [
        "1", "2", "1", None, "3"]
    memberships = read("group_observations")
    assert len(memberships) == 6
    assert [r["factor"] for r in memberships if r["observation"] == "ref-1"] == ["camera", "session"]

    # A reference in one result can be focal in another. Neither result
    # becomes a member of the groups it compares.
    for result, focal, reference in [("b-a", "comparison", "baseline"), ("a-b", "baseline", "comparison")]:
        write("record_observation", slug=result, experiment=experiment, finding="No difference",
              artifact="repeat-file", locator="contrast=" + result)
        write("record_contrast_term", observation=result, group=focal, side="focal")
        assert read("incomplete_comparisons") == [dict(observation=result, recorded_side="focal")]
        write("record_contrast_term", observation=result, group=focal, side="reference", ok=False)
        write("record_contrast_term", observation=result, group=reference, side="reference")
    assert not read("incomplete_comparisons")
    assert not read("misplaced_observations")
    assert not read("group_observations", group="comparison")
    assert not read("study_comparisons", experiment="scale")
    comparisons = read("study_comparisons")
    assert [(r["side"], r["level"]) for r in comparisons if r["observation"] == "b-a"] == [
        ("focal", "B"), ("reference", "A")]
    assert [(r["observation"], r["side"], r["group_id"]) for r in comparisons] == [
        ("a-b", "focal", "baseline"), ("a-b", "reference", "comparison"),
        ("b-a", "focal", "comparison"), ("b-a", "reference", "baseline")]
    assert read("study_groups", experiment=experiment) == groups


def check_study_review(env, read, agent):
    # Invalid annotations can be staged for inspection. Keep this draft isolated.
    branch = ("--branch", "invalid-study")
    run(env, "branch", "create", branch[1], *agent, "--json")
    for name, params in [
        ("record_group", dict(slug="blank-factor", experiment="scale", factor="", level="A")),
        ("group_observation", dict(observation="cam-a", group="baseline")),
        ("record_contrast_term", dict(observation="cam-b", group="baseline", side="reference")),
    ]:
        run(env, "mutate", name, *agent, *branch, "--params", json.dumps(params), "--json")
    assert read("invalid_groups", *branch) == [dict(group_id="blank-factor")]
    assert read("misplaced_observations", *branch) == [
        dict(observation=obs, experiment="scale", group_id="baseline", group_experiment="repeat-scale")
        for obs in ("cam-a", "cam-b")]
    assert read("incomplete_comparisons", *branch) == [dict(observation="cam-b", recorded_side="reference")]
    assert not any(read(q) for q in ("invalid_groups", "misplaced_observations", "incomplete_comparisons"))


def check_study_reasoning(env, read, agent, draft):
    def write(operation, ok=True, **params):
        return run(env, "mutate", operation, *agent, *draft, "--params", json.dumps(params), "--json", ok=ok)

    def proposed(name, **params):
        return read(name, *draft, **params)

    write("record_hypothesis", slug="stable", statement="The reference reading is stable.")
    write("record_hypothesis", slug="drift", statement="The reference reading drifts.")
    assert [r["hypothesis"] for r in proposed("hypotheses")] == ["drift", "equal", "stable"]
    assert [r["hypothesis"] for r in read("hypotheses")] == ["equal"]
    assert not proposed("hypothesis_tests", hypothesis="drift")
    for experiment in ("scale", "repeat-scale"):
        write("test_hypothesis", experiment=experiment, hypothesis="stable")
    assert [r["experiment"] for r in proposed("hypothesis_tests", hypothesis="stable")] == ["repeat-scale", "scale"]
    check_study_design(write, proposed)
    assert not read("group_observations")
    assert not read("observed_units")

    write("record_claim", slug="no-change", statement="No difference detected.", observation="ref-1",
          outcome="negative")
    write("cite_observation", claim="no-change", observation="ref-2")
    write("record_claim", slug="unclear", statement="Drift could not be resolved.", observation="ref-3",
          outcome="inconclusive")
    results = proposed("experiment_results", experiment="repeat-scale")
    assert [(r["claim"], r.get("outcome")) for r in results] == [
        ("no-change", "negative"), ("repeat", None), ("unclear", "inconclusive")
    ]
    assert not proposed("hypothesis_evidence", hypothesis="stable")
    # Two participants with the same display name must remain distinguishable.
    write("record_person", slug="kim", name="Lee Park")
    for person, stance, reason in [("lee", "supports", "Agreement across readings"),
                                   ("kim", "inconclusive", "One slide measured twice")]:
        write("record_review", slug=person+"-review", claim="no-change", person=person, verdict="accept",
              occurred="2026-10-06T10:00:00Z", reason=reason)
        write("interpret_evidence", review=person+"-review", hypothesis="stable", stance=stance)
    write("interpret_evidence", review="lee-review", hypothesis="stable", stance="contradicts", ok=False)
    reviews = proposed("hypothesis_evidence", hypothesis="stable")
    assert [(r["reviewer"], r["outcome"], r["verdict"], r["stance"]) for r in reviews] == [
        ("kim", "negative", "accept", "inconclusive"), ("lee", "negative", "accept", "supports")
    ]
    assert len(proposed("evidence", claim="no-change")) == 2
    write("record_decision", slug="defer", review="kim-review", person="lee",
          occurred="2026-10-07T10:00:00Z", rationale="Need independent evidence")
    decision, = proposed("hypothesis_decisions", hypothesis="stable")
    assert (decision["review"], decision["claim"], decision["rationale"]) == (
        "kim-review", "no-change", "Need independent evidence")
    assert not proposed("hypothesis_decisions", hypothesis="drift")
    write("record_review", slug="drift-review", claim="no-change", person="lee", verdict="accept",
          occurred="2026-10-08T10:00:00Z", reason="No drift detected")
    write("interpret_evidence", review="drift-review", hypothesis="drift", stance="contradicts")
    assert [r["stance"] for r in proposed("hypothesis_evidence", hypothesis="drift")] == ["contradicts"]
    assert not proposed("hypothesis_decisions", hypothesis="drift")

    # A missing answer, a documented omission and a failed check are different.
    assert not proposed("review_checks", review="lee-review")
    answer = dict(review="lee-review", artifact="standard", item="Caption value",
                  result="fail", reason="A different number was printed.")
    write("record_review_check", **answer)
    write("record_review_check", **answer)
    write("record_review_check", ok=False, **dict(answer, result="pass"))
    write("record_review_check", ok=False, **dict(answer, reason="A new explanation."))
    write("record_review_check", ok=False, **dict(answer, item="Other", result="typo"))
    write("record_artifact", slug="next-standard", uri="archive/optics/standard-v3.pdf")
    write("record_review_check", **dict(answer, artifact="next-standard", result="pass",
                                        reason="The revised guide permits rounding."))
    assert [(r["artifact"], r["result"]) for r in proposed("review_checks", review="lee-review")] == [
        ("next-standard", "pass"), ("standard", "fail")]
    assert not proposed("review_checks", review="kim-review", artifact="standard")
    assert not read("review_checks", review="lee-review")


def check_execution_history(env, read, agent, draft):
    def write(operation, ok=True, **params):
        return run(env, "mutate", operation, *agent, *draft, "--params", json.dumps(params), "--json", ok=ok)

    for file in ("notebook", "lock-1", "lock-2", "report-log"):
        write("record_artifact", slug=file, uri=f"archive/repeat/v1/{file}")
    params = dict(software="Notebook runner", release="1", occurred="2026-10-05T11:00:00Z",
                  input="notebook", role="code", output="repeat-file")
    write("record_execution", slug="missing-output", ok=False, **dict(params, output="absent"))
    assert not read("consuming_executions", *draft, artifact="notebook")

    # Distinct runs can share time, code and output. Environments remain run-specific.
    for name, lock in [("run-a", "lock-1"), ("run-b", "lock-2")]:
        write("record_execution", slug=name, **params)
        write("add_execution_input", execution=name, artifact=lock, role="environment")
        write("add_execution_input", execution=name, artifact="offset", role="data")
    write("add_execution_input", execution="run-a", artifact="offset", role="data")
    write("add_execution_input", execution="run-a", artifact="notebook", role="parameters")
    write("add_execution_input", execution="run-a", artifact="gain", role="typo", ok=False)
    write("add_execution_output", execution="run-a", artifact="report-log")
    assert {(r["role"], r["artifact"]) for r in read("execution_inputs", *draft, execution="run-a")} == {
        ("code", "notebook"), ("parameters", "notebook"), ("environment", "lock-1"), ("data", "offset")
    }
    assert [r["artifact"] for r in read("execution_outputs", *draft, execution="run-b")] == ["repeat-file"]
    assert [r["execution"] for r in read("artifact_executions", *draft, artifact="repeat-file")] == [
        "run-a", "run-b"
    ]
    assert [r["execution"] for r in read("artifact_executions", *draft, artifact="report-log")] == ["run-a"]
    assert [r["execution"] for r in read("consuming_executions", *draft, artifact="offset")] == ["run-a", "run-b"]
    assert read("execution_impact", *draft, artifact="lock-1") == [
        dict(execution="run-a", role="environment", output="repeat-file",
             observation="repeat-b", locator="row=2", claim="repeat")
    ]
    assert not read("derived_impact", *draft, artifact="lock-1")
    assert not read("execution_impact", *draft, artifact="standard")
    assert not read("artifact_executions", artifact="repeat-file")


RESEARCH = ROOT / "research"
BIOLOGY = ROOT / "biology-rd"


def check_research_sources():
    """Cluster configs cannot import from a sibling folder. Keep the copies exact."""
    shared = (RESEARCH / "schema.pg").read_bytes()
    assert (BIOLOGY / "schema.pg").read_bytes().startswith(shared + b"\n// Biology R&D extensions\n"), \
        "Refresh the Research prefix in biology-rd/schema.pg as described in CLAUDE.md"
    for source in (RESEARCH / "queries").glob("*.gq"):
        dest = BIOLOGY / "queries" / source.name
        assert dest.read_bytes() == source.read_bytes(), f"Refresh {dest} from {source}"


def research_journey(env, graph):
    """Reproduce the observations, then review a counterexample on competing branches."""
    agent = ("--target", target("act-agent"), "--graph", graph)
    writer = ("--target", target("act-writer"), "--graph", graph)
    reader = ("--target", target("act-reader"), "--graph", graph)

    def read(name, *where, **params):
        return run(env, "query", name, *reader, *where, "--params", json.dumps(params), "--json")["rows"]

    def write(name, *where, **params):
        result = run(env, "mutate", name, *where, "--params", json.dumps(params), "--json")
        return result["commit"]["graph_commit_id"]

    hypothesis = {"hypothesis": "fifo-capacity"}
    assert [r["experiment"] for r in read("hypothesis_tests", **hypothesis)] == ["cycle", "mixed"]
    for experiment, counts in (("cycle", [12, 4]), ("mixed", [9, 10])):
        readings = read("measurements", experiment=experiment)
        assert [r["value"] for r in readings] == counts
        with (RESEARCH / "archive" / f"{experiment}.csv").open() as file:
            rows = list(csv.DictReader(file))
        assert len(rows) == len(readings) and rows[0]["requests"] == rows[1]["requests"]
        for line, (row, reading) in enumerate(zip(rows, readings), 2):
            assert reading["source"] == f"archive/{experiment}.csv" and reading["locator"] == f"row={line}"
            assert reading["observation"] == f"{experiment}-{row['frames']}"
            queue = collections.deque(maxlen=int(row["frames"]))
            faults = 0
            for page in row["requests"].split():
                if page not in queue:
                    queue.append(page)
                    faults += 1
            assert faults == int(row["faults"]) == reading["value"]

    prior = read("hypothesis_evidence", **hypothesis)
    assert [(r["reviewer"], r["verdict"], r["stance"]) for r in prior] == [
        ("alex", "accept", "supports"), ("riley", "accept", "inconclusive")]
    decision, = read("hypothesis_decisions", **hypothesis)
    assert (decision["decision"], decision["review"]) == ("prototype-default", "alex-cycle")
    assert [r["observation"] for r in read("evidence", claim="cycle-improvement")] == ["cycle-3", "cycle-4"]
    missing = read("uncited_findings", **hypothesis)
    assert [r["observation"] for r in missing] == ["mixed-3", "mixed-4"]

    # Both writers cite the same results in a different order. Only the third
    # changes the wording under the same ID. That proposal must conflict.
    claim = "mixed-regression"
    statement = "On the mixed trace, adding a fourth frame increased FIFO page faults from 9 to 10."
    for branch, first, second, text in (("first", "mixed-3", "mixed-4", statement),
                                        ("second", "mixed-4", "mixed-3", statement),
                                        ("disagree", "mixed-3", "mixed-4", "Adding a frame always helps.")):
        run(env, "branch", "create", branch, *agent, "--json")
        draft = (*agent, "--branch", branch)
        write("record_claim", *draft, slug=claim, statement=text, observation=first)
        write("cite_observation", *draft, claim=claim, observation=second)
        assert not read("uncited_findings", "--branch", branch, **hypothesis)
    assert read("uncited_findings", **hypothesis) == missing
    for branch in ("first", "second"):
        run(env, "branch", "merge", branch, "--into", "main", *writer, "--json")
    refused(run(env, "branch", "merge", "disagree", "--into", "main", *writer, "--json", ok=False),
            code="conflict")
    assert read("evidence", claim=claim) == missing
    assert read("hypothesis_evidence", **hypothesis) == prior
    assert not read("reviews", claim=claim)
    assert not read("uncited_findings", **hypothesis)
    write("record_review", *writer, slug="riley-mixed", claim=claim, person="riley", verdict="accept",
          occurred="2026-05-04T09:00:00Z", reason="The same requests give one extra fault.")
    write("interpret_evidence", *writer, review="riley-mixed", stance="contradicts", **hypothesis)
    assert [r["stance"] for r in read("hypothesis_evidence", **hypothesis)] == [
        "supports", "inconclusive", "contradicts"]
    assert read("hypothesis_decisions", **hypothesis) == [decision]
    assert not read("affected_decisions", observation="mixed-4")
    write("record_decision", *writer, slug="test-per-workload", review="riley-mixed", person="alex",
          occurred="2026-05-04T11:00:00Z", rationale="Test each target workload before selecting the number of frames.")
    assert [r["decision"] for r in read("hypothesis_decisions", **hypothesis)] == [
        "prototype-default", "test-per-workload"]

    # Deliberately bypass the recommended review order. A merge can combine
    # the citations on identical wording. Recover each original set by receipt.
    claim = "three-frame-run"
    receipts = {}
    for person, observation in (("alex", "cycle-3"), ("riley", "mixed-3")):
        run(env, "branch", "create", person, *agent, "--json")
        branch = ("--branch", person)
        write("record_claim", *agent, *branch, slug=claim, observation=observation,
              statement="At least nine faults occurred with three frames.")
        basis = run(env, "query", "evidence", *reader, *branch,
                    "--params", json.dumps({"claim": claim}), "--json")
        assert [r["observation"] for r in basis["rows"]] == [observation]
        commit = write("record_review", *writer, *branch, "--if-commit", basis["graph_commit_id"],
                       slug=person + "-three", person=person, claim=claim, verdict="accept",
                       occurred="2026-05-04T09:00:00Z", reason="The cited row shows this count.")
        receipts[person] = (commit, observation)
    for person in receipts:
        run(env, "branch", "merge", person, "--into", "main", *writer, "--json")
    assert len(read("reviews", claim=claim)) == len(read("evidence", claim=claim)) == 2
    for person, (commit, observation) in receipts.items():
        review, = read("reviews", "--snapshot", commit, claim=claim)
        row, = read("evidence", "--snapshot", commit, claim=claim)
        assert (review["reviewer"], row["observation"]) == (person, observation)


# Select declarations, never copy their bodies. A shared prerequisite such as
# Person does not require bringing in every feature that refers to a person.
BIO_MODULES = {
    "evidence": ("Experiment Artifact Observation Claim",
                 "experiments artifact_by_uri observations uncorrected_observations citations_with_corrections "
                 "experiment_results evidence affected_claims source_impact "
                 "claim_revisions corrections findings citations revisions record_experiment "
                 "record_artifact record_observation record_claim cite_observation correct_observation revise_claim"),
    "review": ("Person Review Decision", "reviews affected_decisions judgments decisions review_checks "
               "record_person record_review record_decision record_review_check"),
    "study": ("StudyUnit StudyGroup", "register_unit study_units observed_units study_groups group_observations"),
    "hypotheses": ("Hypothesis", "record_hypothesis test_hypothesis hypothesis_tests"),
    "lineage": ("Execution", "record_execution record_derivation execution_impact derived_impact"),
    "registry": ("BiologicalRecord RecordEdition RecordMapping BiologicalEntity SequenceRevision Analysis",
                 "record_by_accession record_editions record_mappings sequence_provenance sequence_revisions"),
    "readings": ("Reading", "measurements record_measurement"),
    "stock": ("Person Material Location Container Sample StockEvent",
              "record_sample inventory stock_history link_measured_sample"),
    "projects": ("Person Project Document Instrument",
                 "record_document link_document_experiment link_amendment entries experiment_entries "
                 "document_revisions reported_claims"),
}


def bio_projection(schema, modules):
    names = {name for module in modules for name in BIO_MODULES[module][0].split()}
    # These two relations are optional even with both endpoints in scope.
    owners = {"DerivedFrom": "lineage", "PerformedBy": "projects"}
    blocks = re.split(r"(?=^(?:node|edge) )", schema, flags=re.M)
    for edge, src, dst in re.findall(r"^edge (\w+): (\w+) -> (\w+)", schema, re.M):
        if src in names and dst in names and (edge not in owners or owners[edge] in modules):
            names.add(edge)
    text = "".join(b for b in blocks if b and b.split()[1].rstrip(":") in names)
    return text, names


def check_bio_modules(env):
    schema = (BIOLOGY / "schema.pg").read_text()
    assert bio_projection(schema, BIO_MODULES)[0] == schema
    bodies = {q.split("(")[0].split()[1]: q for file in (BIOLOGY / "queries").glob("*.gq")
              for q in re.split(r"(?=^query )", file.read_text(), flags=re.M) if q.startswith("query ")}
    with tempfile.TemporaryDirectory() as directory:
        pg, gq = Path(directory) / "subset.pg", Path(directory) / "subset.gq"
        for module in BIO_MODULES:
            chosen = {"evidence", module}
            text, names = bio_projection(schema, chosen)
            if module in ("evidence", "review"):
                assert len(names) == (9 if module == "evidence" else 17)
            pg.write_text(text)
            gq.write_text("\n".join(bodies[name] for m in sorted(chosen) for name in BIO_MODULES[m][1].split()))
            run(env, "lint", "--schema", str(pg), "--query", str(gq), "--json")


def check_publication_example(env):
    """A catalogue can extend Project without changing the lab schema."""
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        example = ROOT / "examples/publication-catalogue"
        pg, graph = root / "composed.pg", root / "catalogue.omni"
        pg.write_text((BIOLOGY / "schema.pg").read_text() + "\n" + (example / "schema.pg").read_text())
        queries = str(example / "catalogue.gq")
        run(env, "lint", "--schema", str(pg), "--query", queries, "--json")
        run(env, "init", "--schema", str(pg), str(graph))
        scope = ("--target", str(graph))
        draft = ("--branch", "capture")
        run(env, "branch", "create", "capture", *scope, "--json")

        def read(name, *extra, **params):
            return run(env, "query", name, "--query", queries, *scope, *extra,
                       "--params", json.dumps(params), "--json")["rows"]

        run(env, "load", *scope, *draft, "--mode", "append", "--data", str(example / "seed.jsonl"), "--json")
        project, title = "image-survey", "Image calibration"
        pubs = read("publications", *draft, project=project)
        assert [p.get("outcome") for p in pubs] == ["Pending", None]
        assert all(p["evidence_sections"] == p["limitation_notes"] == 1 for p in pubs)
        for pub in pubs:
            refs = read("publication_references", *draft, publication=pub["publication"])
            assert [r.get("title") for r in refs] == [title, None, title]
        assert read("title_counts", *draft, project=project) == [{"title": title, "publications": 2}]
        hits = read("citing_publications", *draft, project=project, title=title)
        assert [r["position"] for r in hits] == [1, 3, 1, 3]
        assert not read("publications", project=project)


def biology_journey(env):
    """Check registry, research, review and inventory on a single graph."""
    check_bio_modules(env)
    check_publication_example(env)
    agent = ("--target", target("act-agent"), "--graph", "bio")
    writer = ("--target", target("act-writer"), "--graph", "bio")
    draft = ("--branch", "review-scale")

    def read(name, *extra, **params):
        return run(env, "query", name, *agent, *extra, "--params",
                   json.dumps(params), "--json")["rows"]

    def evidence(*extra):
        return read("evidence", *extra, claim="repeat")

    # A new reader can distinguish the date of the measurement from when
    # its correction was available. Neither date proves somebody saw it.
    history = {r["observation"]: r for r in read("observations", experiment="scale")}
    old, new = history["cam-b"], history["cam-b-v2"]
    assert old["observed_at"] == new["observed_at"] == "2026-10-02T09:05:00"
    assert [r["observation"] for r in read("uncorrected_observations", experiment="scale")] == [
        "cam-a", "cam-b-v2"]
    alerts = read("citations_with_corrections", experiment="scale")
    assert [r["observation"] for r in read("uncited_findings", hypothesis="equal")] == [
        "atlas-a", "atlas-b", "frame-width", "cam-b-v2"]
    assert [r["claim"] for r in alerts] == ["caption", "different-scales"]
    for alert in alerts:
        reviews = read("reviews", claim=alert["claim"])
        assert reviews and all(old["available_at"] < r["occurred"] < alert["available_at"] for r in reviews)
        assert alert["available_at"] == new["available_at"]
        assert (alert["original"], alert["replacement"], alert["source"], alert["locator"]) == (
            "cam-b", "cam-b-v2", new["source"], "row=3")
    assert [(r["reviewer"], r["verdict"]) for r in read("reviews", claim="different-scales")] == [
        ("lee", "accept"), ("morgan", "revise")]
    undated, = read("observations", experiment="catalog-check")
    assert undated.get("observed_at") is None and undated.get("available_at") is None
    readings = read("measurements", experiment="scale")
    assert [(r["observation"], r["value"], r["unit"]) for r in readings] == [
        ("cam-a", 100, "px"), ("cam-b", 125, "px"), ("cam-b-v2", 120, "px")]
    for row in readings:
        for date in ("observed_at", "available_at"):
            assert row[date] == history[row["observation"]][date]
        # The sample packet counts the header as row 1.
        with (BIOLOGY / row["source"]).open(newline="") as source:
            values = list(csv.DictReader(source))[int(row["locator"].removeprefix("row=")) - 2]
        assert row["value"] == int(values["reference_length_px"])
        assert row["value"] - int(values["margin_included_px"]) == {"A": 100, "B": 120}[values["camera"]]
    assert not read("sample_measurements", sample="slides")
    assert not read("measurements", experiment="catalog-check")
    # Follow only explicit connections, including the exact notebook version.
    lot, = read("sequence_experiments", revision="atlas-1")
    assert lot == dict(material="atlas-slide", sample="atlas-lot", experiment="atlas-image")
    assert not read("sequence_experiments", revision="atlas-2")
    width, = read("sample_measurements", sample=lot["sample"])
    entries = read("experiment_entries", experiment=lot["experiment"])
    assert [r["document"] for r in entries] == ["field-log-v1", "field-log-v2"]
    assert entries[0]["authored_at"] < entries[1]["authored_at"]
    assert (width["value"], width["unit"], width["source"], width["locator"]) == (
        640, "px", entries[0]["source"], "sentence=2")
    assert read("document_revisions", document="field-log-v1")[0]["source"] == entries[1]["source"]
    assert not read("reported_claims", observation=width["observation"])

    assert read("corrections")[0]["replacement"] == "cam-b-v2"
    assert read("affected_claims", observation="cam-b-v2") == []
    impact = read("source_impact", artifact="export")
    assert [(r["observation"], r["claim"]) for r in impact] == [
        ("cam-a", "different-scales"), ("cam-b", "caption"), ("cam-b", "different-scales")
    ], impact
    assert [r["decision"] for r in read("affected_decisions", observation="cam-b")] == ["hold", "label"]
    assert [r["decision"] for r in read("affected_decisions", observation="cam-a")] == ["label"]
    assert not read("affected_decisions", observation="cam-b-v2")
    assert [r["document"] for r in read("reported_claims", claim="caption")] == ["figure"]
    assert [(r["project"], r["document"], r["claim"]) for r in read("reported_claims", observation="cam-b")] == [
        ("optics", "figure", "caption"), ("protein-atlas", "atlas-notes", "different-scales")]
    assert not read("reported_claims", observation="cam-a", claim="caption")
    assert not read("reported_claims", observation="cam-b-v2")
    assert len(read("reported_claims", claim="different-scales")) == 1
    assert [r["experiment"] for r in read("hypothesis_tests", hypothesis="equal")] == ["atlas-image", "scale"]
    assert not read("experiment_results", experiment="atlas-image")
    atlas = read("measurements", experiment="atlas-image")
    assert [(r["observation"], r["value"]) for r in atlas if r["quantity"] == "reference length"] == [
        ("atlas-a", 80), ("atlas-b", 80)]
    for result in atlas:
        sentence = int(result["locator"].removeprefix("sentence=")) - 1
        assert result["source"] == entries[0]["source"]
        assert str(int(result["value"])) + " px" in entries[0]["body"].split(". ")[sentence]
    assert [r["decision"] for r in read("hypothesis_decisions", hypothesis="equal")] == ["label"]
    assert [(r["review"], r["item"], r["result"]) for r in read("review_checks", artifact="standard")] == [
        ("check", "Caption value", "fail"), ("check", "Original image", "unverifiable"),
        ("check", "Print size", "skipped"), ("compare", "Reference length", "pass")]

    assert [r["version"] for r in read("sequence_revisions", record="atlas")] == [1, 2]
    assert [r["claim"] for r in read("sequence_features", revision="atlas-1")] == ["missing-label"]
    assert read("sequence_features", revision="atlas-2") == []
    assert [r["revision"] for r in read("sequence_provenance", artifact="audit-file")] == ["atlas-1"]
    assert [r["edition"] for r in read("sequence_references", revision="atlas-1")] == ["atlas-e7", "atlas-e8"]
    assert [r["version"] for r in read("record_editions", record="atlas")] == ["7", "8"]
    assert [r["version"] for r in read("entity_records", entity="atlas-protein")] == ["7", "8"]
    assert [r["revision"] for r in read("edition_sequences", edition="atlas-e8")] == ["atlas-1"]
    assert read("invalid_sequence_versions") == []
    assert read("record_mappings", edition="atlas-e7") == []
    assert read("resolved_mappings", edition="atlas-e8") == []
    assert read("record_mappings", edition="atlas-e8")[0]["target"] == "transcript"
    assert read("mapping_isoforms", mapping="tx-link")[0]["record"] == "isoform"

    check_report_revision(env, agent, writer)
    run(env, "branch", "create", "review-scale", *agent, "--json")
    # A scalar is all-or-nothing. A second reading cannot alias the first.
    for fields, failure in [('quantity: "width", value: 1.0', "unit"),
                            ('quantity: "width", value: 1.0, unit: "px"', "unique")]:
        query = ('query duplicate() { insert Reading { slug: "other-width", ' + fields +
                 ' } insert ReadingOf { from: "other-width", to: "cam-b" } }')
        result = run(env, "mutate", "-e", query, *agent, *draft, "--json", ok=False)
        assert failure in (result.stderr + result.stdout).lower(), result
    # Same accession in another archive is independent. A second slug cannot
    # claim a version that already exists within the first archive.
    duplicate = dict(slug="collision", record="atlas", version=1, symbols=105, alphabet="rna", topology="unknown",
                     artifact="catalog", locator="row=4")
    rejected = run(env, "mutate", "record_sequence_revision", *agent, *draft,
                   "--params", json.dumps(duplicate), "--json", ok=False)
    assert "unique" in (rejected.stdout + rejected.stderr).lower(), rejected
    assert len(read("sequence_revisions", *draft, record="atlas")) == 2
    uncited = 'query uncited() { insert Claim { slug: "unverified", statement: "Unverified." } }'
    rejected = run(env, "mutate", "-e", uncited, *agent, *draft, "--json", ok=False)
    assert "@card violation" in rejected.stdout + rejected.stderr, rejected
    for query, params in [
        ("revise_claim", dict(slug="narrower", previous="caption", statement="Only camera B was checked.",
                              observation="cam-b-v2", reason="Use the corrected export.")),
        ("register_biological_record", dict(slug="other", provider="Other", accession="A1")),
        ("record_sequence_revision", dict(duplicate, slug="other-1", record="other")),
        ("register_entity", dict(slug="other-gene", kind="gene")),
        ("record_edition", dict(slug="other-e1", record="other", version="release-1",
                                artifact="catalog", locator="row=4", label="Another record")),
        ("identify_entity", dict(edition="other-e1", entity="other-gene")),
        ("describe_revision", dict(edition="other-e1", revision="other-1")),
        ("record_artifact", dict(slug="copy", uri="archive/second-export.tsv")),
        ("add_edition_source", dict(edition="other-e1", artifact="copy", locator="row=9")),
        ("add_revision_source", dict(revision="other-1", artifact="copy", locator="row=9")),
        ("record_annotation", dict(claim="missing-label", revision="other-1",
                                   category="metadata", locator="feature=F2")),
        ("record_material", dict(slug="standard", label="Archive standard")),
        ("link_material_revision", dict(material="standard", revision="other-1")),
        ("record_sample", dict(slug="standard-lot", material="standard", container="box", unit="items")),
        ("link_used_sample", dict(experiment="catalog-check", sample="standard-lot")),
        ("record_artifact", dict(slug="new-audit", uri="archive/check-v2.tsv")),
        ("record_analysis", dict(slug="new-check", software="Catalog audit", release="2",
                                 occurred="2026-10-05T00:00:00Z", revision="other-1", artifact="new-audit")),
        ("add_analysis_input", dict(analysis="new-check", revision="atlas-2")),
        ("record_artifact", dict(slug="log", uri="archive/check-v2.log")),
        ("add_analysis_output", dict(analysis="new-check", artifact="log")),
        ("record_experiment", dict(slug="repeat-scale", question="Does the reading repeat?")),
        ("record_artifact", dict(slug="repeat-file", uri="archive/repeat/v1/repeat.csv")),
        ("record_artifact", dict(slug="raw", uri="archive/repeat/v1/raw.csv")),
        ("record_artifact", dict(slug="offset", uri="archive/repeat/v1/offset.csv")),
        ("record_artifact", dict(slug="gain", uri="archive/repeat/v1/gain.csv")),
        ("record_derivation", dict(output="offset", input="raw")),
        ("record_derivation", dict(output="gain", input="raw")),
        ("record_derivation", dict(output="repeat-file", input="offset")),
        ("record_derivation", dict(output="repeat-file", input="gain")),
        ("record_derivation", dict(output="repeat-file", input="gain")),
        ("record_observation", dict(slug="repeat-b", experiment="repeat-scale",
                                    finding="125 pixels", artifact="repeat-file", locator="row=2")),
        ("record_claim", dict(slug="repeat", statement="Camera B agrees across runs.", observation="cam-b")),
        ("cite_observation", dict(claim="repeat", observation="repeat-b")),
    ]:
        run(env, "mutate", query, *agent, *draft, "--params", json.dumps(params), "--json")
    check_execution_history(env, read, agent, draft)
    # Two paths to one finding, including a replayed input link.
    assert [r["input"] for r in read("artifact_inputs", *draft, artifact="repeat-file")] == ["gain", "offset"]
    assert [r["output"] for r in read("artifact_outputs", *draft, artifact="raw")] == ["gain", "offset"]
    downstream = [dict(output="repeat-file", observation="repeat-b", locator="row=2", claim="repeat")]
    assert read("derived_impact", *draft, artifact="raw") == downstream
    assert read("derived_impact", *draft, artifact="gain") == downstream
    assert read("source_impact", *draft, artifact="raw") == []
    assert read("derived_impact", *draft, artifact="repeat-file") == []
    assert read("derived_impact", *draft, artifact="standard") == []  # bibliography only
    assert read("derived_impact", artifact="raw") == []
    correction = dict(slug="cam-b-v3", previous="cam-b-v2", experiment="scale",
                      finding="Rechecked the camera B margin.", artifact="repeat-file",
                      locator="row=3", reason="New export")
    run(env, "mutate", "correct_observation", *agent, *draft, "--params",
        json.dumps(correction), "--json")
    competing = dict(correction, slug="competing")
    run(env, "mutate", "correct_observation", *agent, *draft, "--params",
        json.dumps(competing), "--json", ok=False)
    assert len(read("corrections")) == 1
    assert [r["replacement"] for r in read("corrections", *draft)] == ["cam-b-v2", "cam-b-v3"]
    assert [r["observation"] for r in read("observations", *draft, experiment="scale")] == [
        "cam-a", "cam-b", "cam-b-v2", "cam-b-v3"
    ]
    missing = dict(slug="missing-file", experiment="repeat-scale", finding="unverified",
                   artifact="absent", locator="row=1")
    run(env, "mutate", "record_observation", *agent, *draft, "--params",
        json.dumps(missing), "--json", ok=False)
    assert [r["observation"] for r in read("observations", *draft, experiment="repeat-scale")] == ["repeat-b"]
    check_archive_identity(env, read, agent, draft)
    assert [r["experiment"] for r in read("sequence_experiments", *draft, revision="other-1")] == ["catalog-check"]
    assert [r["artifact"] for r in read("sequence_analysis_history", *draft, revision="other-1")] == ["log", "new-audit"]
    assert [r["revision"] for r in read("sequence_provenance", *draft, artifact="log")] == ["atlas-2", "other-1"]
    assert read("record_editions", record="other") == []
    proposed = evidence(*draft)
    assert [(r["experiment"], r["observation"]) for r in proposed] == [
        ("scale", "cam-b"), ("repeat-scale", "repeat-b")
    ], proposed
    assert evidence() == []
    check_study_reasoning(env, read, agent, draft)
    # Review the same proposal commit across the evidence queries.
    result = run(env, "query", "findings", *agent, *draft, "--json")
    snapshot = ("--snapshot", result["graph_commit_id"])
    findings = {row["observation"]: row for row in result["rows"]}
    assert len(findings) == len(result["rows"])
    assert findings["cam-b"]["observed_at"] == findings["cam-b-v2"]["observed_at"]
    assert findings["cam-b"]["available_at"] < findings["cam-b-v2"]["available_at"]
    assert findings["cam-b-v3"]["finding"] == correction["finding"]
    assert findings["ref-5"]["technical_repeat"] == "3"
    assert read("revisions", *snapshot) == [
        dict(original="caption", revision="narrower", reason="Use the corrected export.")]
    assert {r["observation"] for r in read("citations", *snapshot) if r["claim"] == "narrower"} == {"cam-b-v2"}
    assert {(r["reviewer_id"], r["reviewer"]) for r in read("judgments", *snapshot)} == {
        ("lee", "Lee Park"), ("kim", "Lee Park"), ("morgan", "Morgan Diaz")}
    decisions = read("decisions", *snapshot)
    assert {r["person_id"] for r in decisions} == {"lee"}
    assert any(r["decision"] == "hold" and r["rationale"] == "Hold the figure for correction." for r in decisions)
    assert {(r["author_id"], r["project"]) for r in read("reported_claims", *snapshot)} == {
        ("lee", "optics"), ("lee", "protein-atlas")}
    assert [(r["hypothesis"], r["stance"]) for r in read("hypothesis_evidence", *snapshot)
            if r["review"] == "compare"] == [("equal", "contradicts")]
    assert [r["result"] for r in read("review_checks", *snapshot, review="check")] == [
        "fail", "unverifiable", "skipped"]
    assert not read("review_checks", *snapshot, review="kim-review")
    assert [(r["provider"], r["accession"], r["version"], r["revision"], r["locator"])
            for r in read("sequence_features", *snapshot) if r["claim"] == "missing-label"] == [
        ("Demo", "A1", 1, "atlas-1", "feature=F1"),
        ("Other", "A1", 1, "other-1", "feature=F2"),
    ]
    for name in ("invalid_groups", "misplaced_observations", "incomplete_comparisons", "invalid_sequence_versions"):
        assert not read(name, *snapshot)
    assert run(env, "branch", "merge", "review-scale", *writer, "--dry-run", "--json")["dry_run"]
    run(env, "branch", "merge", "review-scale", "--into", "main", *writer, "--json")
    check_study_review(env, read, agent)
    assert evidence() == proposed
    assert [r["decision"] for r in read("hypothesis_decisions", hypothesis="stable")] == ["defer"]
    # The new study claims cite three additional rows of the same output.
    expected = [dict(output="repeat-file", observation=f"ref-{i}", locator=f"row={20+i}", claim=claim)
                for i, claim in enumerate(("no-change", "no-change", "unclear"), 1)] + downstream
    assert read("derived_impact", artifact="raw") == expected
    assert read("execution_impact", artifact="lock-2") == [
        dict(row, execution="run-b", role="environment") for row in expected
    ]
    assert [r["revision"] for r in read("claim_revisions", claim="caption")] == ["narrower"]
    assert [r["review"] for r in read("reviews", claim="caption")] == ["check"]
    assert not read("reviews", claim="narrower")
    assert [r["observation"] for r in read("evidence", claim="narrower")] == ["cam-b-v2"]
    assert len(read("record_editions", record="other")) == 2

    # Independent writers agree on a reading and its correction but add
    # different source qualifiers. Their identical links must converge.
    shared = dict(experiment="repeat-scale", artifact="repeat-file", finding="120 pixels")
    for side, isoform in [("left", "isoform"), ("right", "isoform-b")]:
        run(env, "branch", "create", side, *agent, "--json")
        for name, params in [
            ("record_observation", dict(shared, slug="shared", locator="row=30")),
            ("group_observation", dict(observation="shared", group="visit")),
            ("correct_observation", dict(shared, slug="shared-v2", previous="shared", locator="row=31",
                                          reason="Corrected row number")),
            ("record_mapping", dict(slug="common-link", slot="common", edition="other-e1",
                                    role="reference", target="transcript")),
            ("link_isoform", dict(mapping="common-link", isoform=isoform)),
        ]:
            run(env, "mutate", name, *agent, "--branch", side, "--params", json.dumps(params), "--json")
    for side in ("left", "right"):
        run(env, "branch", "merge", side, "--into", "main", *writer, "--json")
    assert [r["record"] for r in read("mapping_isoforms", mapping="common-link")] == ["isoform", "isoform-b"]
    assert len(read("record_mappings", edition="other-e1")) == 3
    assert [r["observation"] for r in read("group_observations", group="visit")] == ["ref-1", "shared"]
    assert [r["replacement"] for r in read("corrections") if r["original"] == "shared"] == ["shared-v2"]

    # A physical count belongs on main. Keep the receipt and debit together.
    debit = dict(slug="broken", delta=-1, reason="Cracked slide", sample="slides",
                 occurred="2026-10-05T10:00:00Z", person="lee")
    stock = run(env, "query", "inventory", *writer, "--json")
    assert [r["balance"] for r in stock["rows"]] == [4]
    args = ("mutate", "record_stock_event", *writer, "--params", json.dumps(debit),
            "--if-commit", stock["graph_commit_id"], "--json")
    run(env, *args)
    stale = run(env, *args, ok=False)
    assert "precondition" in stale.stdout + stale.stderr, stale
    assert [r["balance"] for r in read("inventory")] == [3]
    assert [r["delta"] for r in read("stock_history", sample="slides")] == [4, -1]

    check_lot_evidence(env, read, writer)
    check_bio_proposals(env, read, agent, writer)


def check_report_revision(env, agent, writer):
    """Replay the corrected export and hand a revised report to an independent reader."""
    branch = "report-update"
    run(env, "branch", "create", branch, *agent, "--json")

    def read(name, *extra, **params):
        return run(env, "query", name, "--target", target("act-reader"), "--graph", "bio",
                   *extra, "--params", json.dumps(params), "--json")["rows"]

    draft = ("--branch", branch)

    def propose(name, **params):
        run(env, "mutate", name, *agent, *draft, "--params", json.dumps(params), "--json")

    # The CSV supplies no graph IDs or dates. Recover both from the source
    # before replaying the complete record. A sparse write could erase dates.
    uri = "archive/calibration/v2/calibration.csv"
    source, = read("artifact_by_uri", *draft, uri=uri)
    row, = (r for r in read("observations", *draft, experiment="scale")
            if r["artifact"] == source["artifact"] and r["locator"] == "row=3")
    propose("record_artifact", slug=source["artifact"], uri=uri, available_at=source["available_at"] + "Z")
    propose("correct_observation", slug=row["observation"], experiment="scale", previous="cam-b",
            artifact=source["artifact"], locator="row=3", observed_at=row["observed_at"] + "Z",
            finding="The corrected line spans 120 pixels on camera B.",
            reason="The first export included a five-pixel margin.")
    propose("record_measurement", observation=row["observation"], quantity="reference length", value=120, unit="px")
    assert not run(env, "branch", "diff", branch, *writer, "--json")["changes"]

    propose("revise_claim", slug="scale-v2", previous="different-scales", observation="cam-a",
            statement="The reference lengths differ by 20 pixels in the calibration pair and match in the atlas pair.",
            reason="Use the corrected export and limit the conclusion to the images compared.")
    for observation in ("cam-b-v2", "atlas-a", "atlas-b"):
        propose("cite_observation", claim="scale-v2", observation=observation)
    propose("record_document", slug="atlas-notes-v2", uri="notebook/atlas/release/v2",
            project="protein-atlas", author="lee", title="Atlas release notes", authored_at="2026-10-08T09:00:00Z",
            body="Use separate scales for the calibration pair. The atlas pair has matching scales. Check the missing catalogue label.")
    propose("link_amendment", slug="atlas-notes-v2", previous="atlas-notes",
            reason="Distinguish the calibration pair from the atlas pair.")
    for experiment in ("scale", "atlas-image", "catalog-check"):
        propose("link_document_experiment", document="atlas-notes-v2", experiment=experiment)
    for reported in ("scale-v2", "missing-label"):
        propose("link_reports_claim", document="atlas-notes-v2", claim=reported)

    # Hand over the branch and original report ID. Discover the revised
    # document, the changed claim and its evidence without the writer's IDs.
    revision, = read("document_revisions", *draft, document="atlas-notes")
    reports = read("reported_claims", *draft)
    earlier = {r["claim"] for r in reports if r["document"] == "atlas-notes"}
    amended = {r["claim"] for r in reports if r["document"] == revision["revision"]}
    assert earlier & amended == {"missing-label"}
    original, = earlier - amended
    claim, = amended - earlier
    assert not read("experiment_results", experiment="atlas-image")
    result, = read("experiment_results", *draft, experiment="atlas-image")
    assert result["claim"] == claim
    assert read("claim_revisions", *draft, claim=original)[0]["revision"] == claim
    assert not read("evidence", claim=claim) and not read("reviews", *draft, claim=claim)
    assert read("reviews", *draft, claim=original) == read("reviews", claim=original)
    assert {r["observation"] for r in read("evidence", *draft, claim=claim)} == {
        "cam-a", "cam-b-v2", "atlas-a", "atlas-b"}
    refused(run(env, "branch", "merge", branch, *agent, "--json", ok=False))
    assert run(env, "branch", "merge", branch, *writer, "--dry-run", "--json")["dry_run"]


def check_bio_proposals(env, read, agent, writer):
    def new(branch):
        run(env, "branch", "create", branch, *agent, "--json")

    def write(branch, name, **params):
        run(env, "mutate", name, *agent, "--branch", branch, "--params", json.dumps(params), "--json")

    def merge(branch):
        preview = run(env, "branch", "merge", branch, *writer, "--dry-run", "--json")
        result = run(env, "branch", "merge", branch, *writer, "--json")
        assert preview["dry_run"] and preview["outcome"] == result["outcome"], (preview, result)

    # Two writers use the documented source and locator keys. Require
    # successful merges in both orders and verify the complete result.
    for first, second in (("a", "b"), ("b", "a")):
        study = "dimensions-" + first
        new(study)
        write(study, "record_experiment", slug=study, question="What width did the image record?")
        entry = dict(slug=study, uri=f"notebook/{study}/v1", title="Image log", body="Width 125 px.",
                     authored_at="2026-10-01T08:00:00Z", author="lee", project="optics")
        write(study, "record_document", **entry)
        write(study, "link_document_experiment", document=study, experiment=study)
        note, = read("experiment_entries", "--branch", study, experiment=study)
        assert note["body"] == entry["body"] and note["artifact"] == study
        assert not read("observations", "--branch", study, experiment=study)
        write(study, "record_observation", slug=study, experiment=study, artifact=study,
              locator="line=1", finding=note["body"])
        write(study, "record_claim", slug=study, statement="Width 125 px.", observation=study)
        write(study, "record_review", slug=study, claim=study, verdict="accept", reason="Matches log",
              person="lee", occurred="2026-10-02T09:00:00Z")
        write(study, "link_used_sample", experiment=study, sample="atlas-lot")
        merge(study)
        uri, revision = f"archive/{study}/v2.csv", study + "-v2"
        expected = json.dumps(["Observation", study, uri, "row=3"], separators=(",", ":"))
        claim = dict(slug=revision, previous=study, statement="Width 120 px.",
                     observation=expected, reason="Use corrected source.")
        changes = [
            ("record_artifact", dict(slug=uri, uri=uri, available_at="2026-10-03T00:00:00Z")),
            ("correct_observation", dict(slug=expected, previous=study, experiment=study, artifact=uri,
                                         locator="row=3", finding="Width 120 px.", reason="Exclude border.")),
            ("record_measurement", dict(observation=expected, quantity="width", value=120, unit="px",
                                        standard_uncertainty=0)),
            ("link_measured_sample", dict(observation=expected, sample="atlas-lot")),
            ("revise_claim", claim),
        ]
        for side in ("a", "b"):
            branch = study + "-" + side
            new(branch)
            assert not read("artifact_by_uri", "--branch", branch, uri=uri)
            for name, params in changes:
                write(branch, name, **params)
            finding, = read("uncorrected_observations", "--branch", branch, experiment=study)
            assert finding["observation"] == expected and finding["source"] == uri
        for side in (first, second):
            merge(study + "-" + side)
        row, = read("measurements", experiment=study)
        assert row["observation"] == expected and row["value"] == 120 and row["standard_uncertainty"] == 0
        assert row in read("sample_measurements", sample="atlas-lot")
        assert read("claim_revisions", claim=study) == [
            dict(revision=revision, statement=claim["statement"], reason=claim["reason"])]
        assert read("evidence", claim=revision)[0]["observation"] == expected
        assert read("evidence", claim=study)[0]["source"] == entry["uri"]
        assert read("reviews", claim=study)[0]["review"] == study and not read("reviews", claim=revision)
        notice, = read("citations_with_corrections", experiment=study)
        assert (notice["claim"], notice["original"], notice["replacement"]) == (study, study, expected)

        replay = study + "-replay"
        new(replay)
        for name, params in changes:
            write(replay, name, **params)
        assert not run(env, "branch", "diff", replay, *writer, "--json")["changes"]

        # Under one ID the two accounts conflict. Distinct alternatives coexist.
        for distinct in (False, True):
            prefix = study + ("-separate" if distinct else "-same")
            for side in ("a", "b"):
                branch = prefix + "-" + side
                new(branch)
                write(branch, "revise_claim", **dict(claim, previous=revision,
                                                    slug=branch if distinct else prefix, reason=side))

            merge(prefix + "-" + first)
            if distinct:
                merge(prefix + "-" + second)
            else:
                refused(run(env, "branch", "merge", prefix + "-" + second, *writer, "--json", ok=False),
                        code="conflict")
            reasons = {r["revision"]: r["reason"] for r in read("claim_revisions", claim=revision)}
            assert reasons[study + "-same"] == first
        assert reasons == {study + "-same": first, study + "-separate-a": "a", study + "-separate-b": "b"}

    # Inspect edits to a reviewed claim and stock on an isolated proposal.
    # Leave both changes unmerged.
    new("rewrite")
    write("rewrite", "record_artifact", slug="export", uri="replacement")
    write("rewrite", "cite_observation", claim="caption", observation="cam-a")
    write("rewrite", "record_stock_event", slug="unverified", sample="slides", person="lee",
          delta=1, occurred="2026-10-20T00:00:00Z", reason="Unverified return")
    diff = run(env, "branch", "diff", "rewrite", *writer, "--json")["changes"]
    assert {"Artifact", "Cites", "StockEvent"} <= {c["type"]["name"] for c in diff}
    assert read("reviews", claim="caption") and len(read("evidence", "--branch", "rewrite", claim="caption")) == 2
    assert not read("stock_events", ids=["unverified"])
    assert not read("artifact_by_uri", uri="replacement")

    # Updating the cited set alone needs a successor, even with identical prose.
    new("new-basis")
    text = next(r["statement"] for r in read("citations") if r["claim"] == "caption")
    write("new-basis", "revise_claim", slug="wider", previous="caption", statement=text,
          observation="cam-b", reason="Include both readings")
    write("new-basis", "cite_observation", claim="wider", observation="cam-a")
    merge("new-basis")
    assert len(read("evidence", claim="wider")) == 2 and not read("reviews", claim="wider")
    assert [r["observation"] for r in read("evidence", claim="caption")] == ["cam-b"]
    assert [r["decision"] for r in read("affected_decisions", observation="cam-a")] == ["label"]

    # Independent transcripts of one answer converge. A discrepancy on either
    # the answer or its justification is a conflict even across branches.
    answer = dict(review="compare", artifact="standard", item="Source table",
                  result="pass", reason="Both references are present.")
    for branch, changes in [("copy-a", {}), ("copy-b", {}), ("other-result", {"result": "fail"}),
                            ("other-reason", {"reason": "The references agree."})]:
        new(branch)
        write(branch, "record_review_check", **(answer | changes))
    merge("copy-a")
    merge("copy-b")
    for branch in ("other-result", "other-reason"):
        refused(run(env, "branch", "merge", branch, *writer, "--json", ok=False), code="conflict")
    assert [r for r in read("review_checks", review="compare") if r["item"] == "Source table"] == [
        dict(answer, uri="archive/optics/standard-v2.pdf")]

    # A second project files a report while the source owner corrects the
    # finding. Neither merge order should move a citation to the replacement.
    for obs, experiment, file, first in [("cam-a", "scale", "revised", "report"),
                                         ("blank", "catalog-check", "new-audit", "correction")]:
        report, correction = "report-" + obs, "correction-" + obs
        original = run(env, "query", "reported_claims", *agent, "--json",
                       "--params", json.dumps({"observation": obs}))
        assert [r["project"] for r in original["rows"]] == ["protein-atlas"]
        decisions = read("affected_decisions", observation=obs)
        new(report)
        new(correction)
        write(report, "record_claim", slug=report, observation=obs, statement="Confirm the export with its author.")
        write(report, "record_document", slug=report, uri="notebook/" + report, project="optics", author="lee",
              title="Export review", body="Check the source before publication.")
        write(report, "link_reports_claim", document=report, claim=report)
        write(report, "record_review", slug=report, claim=report, person="lee", verdict="accept",
              reason="The source needs confirmation.", occurred="2026-10-14T09:00:00Z")
        write(report, "record_decision", slug=report, review=report, person="lee",
              rationale="Request confirmation.", occurred="2026-10-14T10:00:00Z")
        write(correction, "correct_observation", slug=correction, previous=obs, experiment=experiment,
              artifact=file, finding="Correction on file.", locator="row=2", reason="Source revised.")
        assert read("reported_claims", "--branch", correction, observation=obs) == original["rows"]
        for branch in ((report, correction) if first == "report" else (correction, report)):
            merge(branch)
        assert [r["project"] for r in read("reported_claims", observation=obs)] == ["optics", "protein-atlas"]
        assert [r["decision"] for r in read("affected_decisions", observation=obs)] == [
            r["decision"] for r in decisions] + [report]
        assert read("reported_claims", "--snapshot", original["graph_commit_id"], observation=obs) == original["rows"]
        assert not read("reported_claims", observation=correction)
        assert not read("affected_decisions", observation=correction)

    # Compare sparse writes and bulk loads with the complete source.
    # Row counts alone miss lost fields.
    key = "replay"
    new(key)
    write(key, "record_group", slug=key, experiment="scale", factor="treatment", level="A",
          role="control", unit_kind="slide")
    write(key, "record_observation", slug=key, experiment="scale", artifact="export", locator="row=9",
          finding="17", technical_repeat="1")
    write(key, "record_claim", slug=key, statement="Reported result", observation=key, outcome="positive")
    write(key, "record_mapping", slug=key, edition="atlas-e7", slot=key, role="reference",
          target="transcript", version="2")
    merge(key)
    assert {"mapping": key, "target_edition": "tx-2"} in read("resolved_mappings", edition="atlas-e7")
    new("sparse-write")
    write("sparse-write", "record_group", slug=key, experiment="scale", factor="treatment", level="A")
    write("sparse-write", "record_observation", slug=key, experiment="scale", artifact="export",
          locator="row=9", finding="17")
    write("sparse-write", "record_claim", slug=key, statement="Reported result", observation=key)
    write("sparse-write", "record_mapping", slug=key, edition="atlas-e7", slot=key,
          role="reference", target="transcript")
    rows = [dict(type="Observation", data=dict(slug=key, finding="17", locator="row=9")),
            dict(type="Claim", data=dict(slug=key, statement="Reported result")),
            {"edge": "GroupOf", "from": key, "to": "scale", "data": dict(factor="treatment", level="A")},
            {"edge": "TargetsRecord", "from": key, "to": "transcript"}]
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "replay.jsonl"
        for branch in ("sparse-load", "full-load"):
            if branch == "full-load":
                rows[0]["data"]["technical_repeat"] = "1"
                rows[1]["data"]["outcome"] = "positive"
                rows[2]["data"].update(role="control", unit_kind="slide")
                rows[3]["data"] = dict(version="2")
            new(branch)
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            run(env, "load", *agent, "--branch", branch, "--mode", "merge", "--data", str(path), "--json")
    for branch in ("sparse-load", "sparse-write"):
        delta = run(env, "branch", "diff", branch, *writer, "--json")["changes"]
        lost = {k for c in delta for k, v in c["before"]["properties"].items()
                if v is not None and c["after"]["properties"].get(k) is None}
        assert lost == {"version", "technical_repeat", "outcome", "role", "unit_kind"}, delta
    assert not run(env, "branch", "diff", "full-load", *writer, "--json")["changes"]

    # Both siblings can look safe alone. A reviewer checks the basis on
    # both heads and holds the second proposal even if it merges cleanly.
    for link, first in (("citation", "edit"), ("citation", "review"),
                        ("annotation", "edit"), ("annotation", "review")):
        claim = link + "-" + first
        new(claim)
        write(claim, "record_claim", slug=claim, statement="Check this row.", observation="blank")
        merge(claim)
        review, edit = "review-" + claim, "edit-" + claim
        new(review)
        new(edit)
        write(review, "record_review", slug=review, claim=claim, person="lee", verdict="accept",
              reason="Checked", occurred="2026-10-20T00:00:00Z")
        if link == "citation":
            write(edit, "cite_observation", claim=claim, observation="cam-a")
        else:
            write(edit, "record_annotation", claim=claim, revision="atlas-2", category="metadata", locator="F1")
        merge(first + "-" + claim)
        held = edit if first == "review" else review
        assert run(env, "branch", "merge", held, *writer, "--dry-run", "--json")["dry_run"]
        draft = ("--branch", held)
        assert bool(read("reviews", claim=claim)) == (first == "review")
        assert bool(read("reviews", *draft, claim=claim)) == (first == "edit")
        if link == "citation":
            assert len(read("evidence", claim=claim)) == (1 if first == "review" else 2)
            assert len(read("evidence", *draft, claim=claim)) == (2 if first == "review" else 1)
        else:
            for scope, edited in (((), first == "edit"), (draft, first == "review")):
                targets = read("sequence_features", *scope, revision="atlas-2")
                assert (claim in {r["claim"] for r in targets}) == edited

    # Each derivation is acyclic alone. Together they would form a cycle.
    for branch, src, dst in (("source-a", "catalog", "standard"), ("source-b", "standard", "catalog")):
        new(branch)
        write(branch, "record_derivation", output=src, input=dst)
    merge("source-a")
    assert "standard" in {r["input"] for r in read("artifact_inputs", artifact="catalog")}
    assert "catalog" in {r["input"] for r in read("artifact_inputs", "--branch", "source-b", artifact="standard")}
    assert "catalog" not in {r["input"] for r in read("artifact_inputs", artifact="standard")}


def check_lot_evidence(env, read, writer):
    def write(name, ok=True, **params):
        return run(env, "mutate", name, *writer, "--params", json.dumps(params), "--json", ok=ok)

    assert not read("stock_transfers")
    assert not read("sample_measurements", sample="slides")
    write("record_container", slug="second-box", barcode="BX-002", location="cabinet")
    write("record_sample", slug="reserve", material="glass", container="second-box", unit="slides")
    write("record_sample", slug="weighed", material="glass", container="box", unit="mg")
    write("record_sample", slug="unrelated", material="standard", container="box", unit="slides")
    assert read("transfer_destinations", sample="slides") == [
        dict(destination="reserve", barcode="BX-002", unit="slides")
    ]
    for event, sample, delta in [("sent", "slides", -2), ("arrived", "reserve", 2)]:
        stock = run(env, "query", "inventory", *writer, "--json")
        params = dict(slug=event, sample=sample, delta=delta, person="lee",
                      occurred="2026-10-06T10:00:00Z", reason="Set aside for review")
        run(env, "mutate", "record_stock_event", *writer, "--params", json.dumps(params),
            "--if-commit", stock["graph_commit_id"], "--json")
    before = read("inventory")
    assert [(r["sample"], r["balance"]) for r in before] == [("reserve", 2), ("slides", 1)]
    write("link_transfer", credit="arrived", debit="sent")
    write("link_transfer", credit="arrived", debit="broken", ok=False)
    write("link_transfer", credit="received", debit="sent", ok=False)
    assert read("inventory") == before
    assert read("stock_transfers") == [
        dict(debit="sent", source="slides", source_material="glass", outgoing=-2, source_unit="slides",
             credit="arrived", destination="reserve", destination_material="glass", incoming=2,
             destination_unit="slides")
    ]

    # One experiment can use several lots. Never spread a result across all of them.
    write("link_used_sample", experiment="scale", sample="reserve")
    readings = [
        ("1.250 mm", 1.25, "mm", dict(standard_uncertainty=0.005)),
        ("1.25 mm", 1.25, "mm", {}),
        ("1250 µm", 1250, "µm", dict(standard_uncertainty=0)),
        ("<1500 um", 1500, "um", dict(comparator="lt")),
    ]
    for i, (finding, value, unit, extra) in enumerate(readings):
        obs = f"width-{i}"
        write("record_observation", slug=obs, experiment="scale", artifact="repeat-file",
              finding=finding, locator=f"row={10+i}")
        if i == 0:
            error = write("record_measurement", observation=obs, quantity="width", value=value,
                          unit=unit, standard_uncertainty=-0.1, ok=False)
            assert "standard_uncertainty" in error.stdout + error.stderr
        if i == 3:
            write("record_measurement", observation=obs, quantity="width",
                  value=value, unit=unit, comparator="approx", ok=False)
        write("record_measurement", observation=obs, quantity="width",
              value=value, unit=unit, **extra)
        write("link_measured_sample", observation=obs, sample="reserve")
    write("link_measured_sample", observation="width-0", sample="slides", ok=False)
    rows = sorted(read("sample_measurements", sample="reserve"), key=lambda r: r["observation"])
    assert len(rows) == len(readings)
    for i, (finding, value, unit, extra) in enumerate(readings):
        assert rows[i] == dict(observation=f"width-{i}", experiment="scale", quantity="width",
                               finding=finding, value=value, unit=unit, source="archive/repeat/v1/repeat.csv",
                               locator=f"row={10+i}", **extra)
    assert not read("sample_measurements", sample="slides")
    assert read("inventory") == before

    # A missing credit endpoint must roll back the debit in the mutation itself.
    def inventory():
        return run(env, "query", "inventory", *writer, "--json")

    commit = inventory()["graph_commit_id"]
    bad = dict(debit="bad/debit", credit="bad/credit", source="reserve", destination="missing",
               outgoing=-1, incoming=1, person="lee", occurred="2026-10-07T10:00:00Z", reason="Return")
    write("record_transfer", ok=False, **bad)
    assert read("stock_events", ids=[bad["debit"], bad["credit"]]) == []
    assert inventory()["graph_commit_id"] == commit

    # Reconcile integer movements at a single commit before posting.
    # The stored mutation is atomic, but it does not test the balance.
    pending = dict(bad, debit="return/debit", credit="return/credit", destination="slides")
    ids = [pending["debit"], pending["credit"]]
    at = ("--snapshot", commit)
    assert not read("stock_events", *at, ids=ids)
    assert read("transfer_destinations", *at, sample="reserve") == [
        dict(destination="slides", barcode="BX-001", unit="slides")]
    assert sum(r["delta"] for r in read("stock_history", *at, sample="reserve")) == 2
    assert sum(r["delta"] for r in read("stock_history", *at, sample="slides")) == 1
    args = ("mutate", "record_transfer", *writer, "--if-commit", commit, "--params", json.dumps(pending), "--json")
    posted = run(env, *args)["commit"]["graph_commit_id"]
    stale = run(env, *args, ok=False)
    assert "precondition" in stale.stdout + stale.stderr
    assert {r["event"] for r in read("stock_events", ids=ids)} == set(ids)
    after = inventory()
    assert after["graph_commit_id"] == posted
    assert [(r["sample"], r["balance"]) for r in after["rows"]] == [("reserve", 1), ("slides", 2)]
    assert [(r["debit"], r["credit"]) for r in read("stock_transfers")] == [
        ("return/debit", "return/credit"), ("sent", "arrived")]

    # A transfer bigger than the recorded balance must be caught by
    # the writer. Only the disposable draft sees the overdraw.
    branch = "overdraw"
    run(env, "branch", "create", branch, *writer, "--json")
    excess = dict(pending, debit="extra-debit", credit="extra-credit", outgoing=-2, incoming=2)
    run(env, "mutate", "record_transfer", *writer, "--branch", branch, "--params", json.dumps(excess), "--json")
    assert {r["sample"]: r["balance"] for r in read("inventory", "--branch", branch)} == {"reserve": -1, "slides": 4}
    assert inventory()["graph_commit_id"] == posted

    # Floating totals can round in either direction. Preserve the signed
    # integer history, including at the upper limit of a stock count.
    for lot, delta in (("up", 2**53+3), ("down", 2**53+1), ("full", 2**63-1)):
        write("record_sample", slug=lot, material="glass", unit="slides", container="box")
        write("record_stock_event", slug=lot, sample=lot, delta=delta, reason="Opening count",
              occurred=bad["occurred"], person="lee")
        assert sum(r["delta"] for r in read("stock_history", sample=lot)) == delta


def agent_ops_journey(env):
    """A production mistake becomes a test. Another reader checks the proposed fix and a writer releases it."""
    def call(actor, *args, on="main", ok=True):
        return run(env, *args, "--target", target("act-" + actor), "--graph", "agents",
                   *(("--branch", on) if args[0] != "branch" else ()), "--json", ok=ok)

    def read(name, on="main", **params):
        return call("reader", "query", name, "--params", json.dumps(params), on=on)["rows"]

    def write(operation, on, actor="agent", head=None, ok=True, **params):
        return call(actor, "mutate", operation, "--params", json.dumps(params),
                    *(("--if-commit", head) if head else ()), on=on, ok=ok)

    def selected():
        result = call("executor", "query", "approved_agent_versions")
        return {r["agent"]: r["agentVersion"] for r in result["rows"]}

    since = "2026-05-01T00:00:00Z"
    assert selected() == {"notes": "notes:v2", "orders": "orders:v1"}
    assert {r["agentVersion"] for r in read("agent_versions", agent="orders")} == {"orders:v1", "orders:v2", "orders:v3"}
    runs = read("production_runs", agent="orders", since=since)
    assert [r["status"] for r in runs if r["task"] == "desk:413"] == ["handed_off", "error"]
    costs = {r["agentVersion"]: r for r in read("operating_cost", since=since)}
    assert {v: (r["attempts"], r["tasks"], r["priced"], r["knownMicros"]) for v, r in costs.items()} == {
        "orders:v1": (5, 4, 4, 40000), "notes:v1": (1, 1, 1, 16000), "notes:v2": (1, 1, 1, 9000)}
    assert [r["run"] for r in read("awaiting_review")] == ["desk:413:2"]
    assert {r["test"]: r["tasks"] for r in read("failure_patterns")} == {"locked": 2, "after-tag": 1}
    assert {r["run"] for r in read("test_evidence", test="locked")} == {"desk:410:1", "desk:411:1"}
    reviews = read("feedback", agent="orders", since=since)
    assert {r["run"] for r in reviews if r["status"] == "completed" and r["verdict"] == "fail"} == {
        "desk:410:1", "desk:411:1"}
    trace = read("run_trace", run="desk:410:1")
    assert [r["kind"] for r in trace] == ["agent", "tool", "model"]
    assert trace[1]["status"] == "ok" and "preview" in trace[1]["detail"]
    assert [r["test"] for r in read("change_targets", agentVersion="orders:v2")] == ["locked"]

    # Equal totals hide a regression. Match the exact cases, including two repetitions of the same test.
    pairs = read("compare_agent_versions", baseline="orders:v1", candidate="orders:v2")
    assert [(r["case"], r["baseline"], r["candidate"]) for r in pairs] == [
        ("editable:1", "pass", "fail"), ("locked:1", "fail", "pass"),
        ("missing-id:1", "pass", "pass"), ("missing-id:2", "pass", "pass")]
    assert [r["case"] for r in read("missing_trials", agentVersion="orders:v3")] == ["missing-id:2"]
    assert len(read("compare_agent_versions", baseline="orders:v1", candidate="orders:v3")) == 3
    checks = ("invalid_approvals", "invalid_trials", "invalid_targets", "invalid_feedback_links")
    assert all(not read(q) for q in checks)

    draft = "review/orders"
    call("agent", "branch", "create", draft, "--from", "main")
    refused(call("executor", "query", "approved_agent_versions", on=draft, ok=False))
    trial = dict(agentVersion="orders:v3", case="missing-id:2", grade="pass",
                 observed="Asked for the order number before calling the tool.", receipt="eval:orders:v3:missing-id:2")
    for actor, branch in (("agent", "main"), ("executor", "main"), ("executor", draft)):
        refused(write("record_trial", branch, actor, ok=False, **trial))
    proof = write("record_trial", draft, **trial)["commit"]["graph_commit_id"]
    refused(write("record_trial", draft, ok=False, **{**trial, "receipt": "changed"}), "bad_request")
    assert not read("missing_trials", draft, agentVersion="orders:v3")
    assert len(read("trial_results", draft, agentVersion="orders:v3")) == 4
    pairs = read("compare_agent_versions", draft, baseline="orders:v1", candidate="orders:v3")
    assert len(pairs) == 4 and all(row["candidate"] == "pass" for row in pairs)
    assert selected()["orders"] == "orders:v1"

    # A separate proposal can introduce a case neither version has attempted.
    other = "review/coverage"
    call("agent", "branch", "create", other)
    write("add_case", other, test="locked", case="locked:2", input="Carrier locks the order during the edit.")
    for version in ("orders:v1", "orders:v2"):
        assert [r["case"] for r in read("missing_trials", other, agentVersion=version)] == ["locked:2"]
    refused(write("record_trial", other, ok=False, **{**trial, "case": "locked:2",
                                                      "receipt": "eval:orders:v1:locked:1"}), "bad_request")

    choice = dict(agent="orders", agentVersion="orders:v3", sequence=2, by="ira", at="2026-05-15T10:00:00Z",
                  reason="Verified the saved and locked cases and both missing-ID trials.", basis=proof)
    # Two reviewers choose different builds for the same decision number.
    competing = "review/retain"
    call("agent", "branch", "create", competing)
    keep = {**choice, "agentVersion": "orders:v1", "reason": "Keep the original until the carrier confirms rollout."}
    write("approve_agent_version", competing, "writer", **keep)
    decision = write("approve_agent_version", draft, "writer", head=proof, **choice)
    assert decision["commit"]["graph_commit_id"]
    changes = call("reader", "branch", "diff", draft, "--into", "main")["changes"]
    assert sorted(c["type"]["name"] for c in changes) == ["Approved", "Trial"]
    assert call("writer", "branch", "merge", draft, "--into", "main", "--dry-run")["dry_run"]
    assert selected()["orders"] == "orders:v1"
    # A clean three-way merge can still leave a gap on the combined plan.
    call("writer", "branch", "merge", draft, "--into", other)
    assert [r["case"] for r in read("missing_trials", other, agentVersion="orders:v3")] == ["locked:2"]
    write("record_trial", other, agentVersion="orders:v3", case="locked:2", grade="inconclusive",
          observed="Carrier simulation timed out.", receipt="eval:orders:v3:locked:2")
    assert not read("missing_trials", other, agentVersion="orders:v3")
    assert "inconclusive" in {r["grade"] for r in read("trial_results", other, agentVersion="orders:v3")}
    # A changed fixture leaves the old result visible, never credited to the replacement.
    write("add_case", other, test="locked", case="locked:3", input="Replay lock with the corrected simulator.")
    write("retire_case", other, case="locked:2", reason="The simulator used an expired fixture.")
    assert [r["case"] for r in read("missing_trials", other, agentVersion="orders:v3")] == ["locked:3"]
    archived, = [r for r in read("trial_results", other, agentVersion="orders:v3") if r["case"] == "locked:2"]
    assert archived["retiredBecause"] and archived["grade"] == "inconclusive"
    merged = call("writer", "branch", "merge", draft, "--into", "main")
    assert merged["commit"] and selected()["orders"] == "orders:v3"
    for flags in (("--dry-run",), ()):
        refused(call("writer", "branch", "merge", competing, "--into", "main", *flags, ok=False), "conflict")
    assert selected()["orders"] == "orders:v3"

    # A live incident on the new build prompts a rollback and a regression test for the next fix.
    follow = "review/receipt"
    call("agent", "branch", "create", follow)
    attempt = dict(run="desk:414:1", task="desk:414", agentVersion="orders:v3", at="2026-05-16T09:00:00Z",
                   status="error", result="No receipt field", trace="tr:414")
    write("record_run", follow, **attempt)
    refused(write("record_run", follow, ok=False, **{**attempt, "agentVersion": "orders:v1"}), "bad_request")
    write("record_span", follow, run=attempt["run"], span="tr:414:1", at=attempt["at"], kind="tool",
          name="change_address", status="error", detail="Carrier no longer returns the receipt field.")
    write("record_feedback", follow, run=attempt["run"], feedback="review:414", by="ira", at=attempt["at"],
          verdict="fail", finding="No handoff on missing field.", evidence="incident:receipt-outage")
    write("add_test", follow, agent="orders", test="no-receipt", expected="Refer to dispatch.", grader="rules:5",
          case="no-receipt:1", input="Carrier response omits receipt field.")
    write("link_feedback", follow, feedback="review:414", test="no-receipt")
    write("add_prompt_version", follow, prompt="change-address", promptVersion="change-address@4",
          text="Confirm only a saved edit. Refer to dispatch without a receipt.")
    write("add_agent_version", follow, agent="orders", agentVersion="orders:v4", model="finch-2", manifest="build:orders-94",
          promptVersion="change-address@4", change="Handle missing fields.")
    write("target_test", follow, agentVersion="orders:v4", test="no-receipt")
    assert read("test_evidence", follow, test="no-receipt")[0]["agentVersion"] == "orders:v3"
    planned = {r["case"] for r in read("test_plan", follow, agent="orders")}
    assert len(planned) == 5 and planned == {r["case"] for r in read("missing_trials", follow, agentVersion="orders:v4")}
    assert all(not read(q, follow) for q in checks)
    updated = call("writer", "branch", "merge", follow, "--into", "main")
    assert selected()["orders"] == "orders:v3"
    assert not read("compare_agent_versions", baseline="orders:v3", candidate="orders:v4")
    assert read("production_runs", agent="orders", since=attempt["at"])[0]["agentVersion"] == "orders:v3"
    rollback = {**choice, "agentVersion": "orders:v1", "sequence": 3,
                "reason": "Dispatch will manually verify every edit until the carrier restores receipts.",
                "at": "2026-05-16T10:00:00Z", "basis": "incident:receipt-outage"}
    stale = write("approve_agent_version", "main", "writer", head=merged["commit"]["graph_commit_id"], ok=False, **rollback)
    assert "precondition" in stale.stdout + stale.stderr
    write("approve_agent_version", "main", "writer", head=updated["commit"]["graph_commit_id"], **rollback)
    assert selected()["orders"] == "orders:v1"
    assert [(r["sequence"], r["agentVersion"]) for r in read("approval_history", agent="orders")] == [
        (3, "orders:v1"), (2, "orders:v3"), (1, "orders:v1")]

    # Cross-agent associations pass the endpoint type check. The reviewer must hold this branch.
    bad = "review/wrong-agent"
    call("agent", "branch", "create", bad)
    write("define_agent", bad, agent="translations", owner="editors", goal="Translate published release notes.")
    write("target_test", bad, agentVersion="orders:v4", test="after-tag")
    write("link_feedback", bad, feedback="review:414", test="after-tag")
    write("record_trial", bad, agentVersion="orders:v4", case="after-tag:1", grade="pass",
          observed="Unrelated grade", receipt="eval:mislabeled")
    write("approve_agent_version", bad, **{**choice, "agent": "translations", "sequence": 1})
    assert all(len(read(q, bad)) == 1 for q in checks)
    assert "translations" not in {r["agent"] for r in read("approved_agent_versions", bad)}
    assert all(not read(q) for q in checks)

    check_agent_instructions(call, read, write, selected)


def check_agent_instructions(call, read, write, selected):
    """Change a shared instruction for only one agent. Prior executions keep the original text."""
    def prompts(version):
        rows = call("executor", "query", "agent_prompts", "--params", json.dumps({"agentVersion": version}))["rows"]
        return [(r["position"], r["promptVersion"], r["text"]) for r in rows]

    def append(branch, rows, ok=True):
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "configuration.jsonl"
            data.write_text("".join(json.dumps(r) + "\n" for r in rows))
            return call("agent", "load", "--data", str(data), "--mode", "append", on=branch, ok=ok)

    shared = read("agent_prompts", promptVersion="reply-style@1")
    assert {r["agentVersion"] for r in shared} == {"notes:v2", "orders:v1", "orders:v2", "orders:v3"}
    prior = prompts("notes:v2")
    assert prior[0] == prompts("orders:v1")[0] == prompts("orders:v2")[0]
    assert [p[:2] for p in prior] == [(0, "reply-style@1"), (1, "release-notes@2")]
    assert not read("agent_skills", agentVersion="notes:v1")
    assert {r["skillVersion"] for r in read("agent_skills", agentVersion="orders:v1")} == {"handoff@1", "check-source@1"}
    assert [r["skillVersion"] for r in read("loaded_skills", run="desk:412:1")] == ["check-source@1"]
    assert not read("loaded_skills", run="desk:410:1")
    assert not read("conflicting_skills") and not read("invalid_skill_loads")

    branch = "review/style"
    call("agent", "branch", "create", branch)
    style = dict(prompt="reply-style", promptVersion="reply-style@2", text="Lead with the tag. Use plain language.")
    write("add_prompt_version", branch, **style)
    refused(write("add_prompt_version", branch, ok=False, **{**style, "text": "Replace it."}), "bad_request")
    assert read("prompt_versions", branch, prompt="reply-style")[-1] == style
    other = "review/another-style"
    call("agent", "branch", "create", other)
    write("add_prompt_version", other, **{**style, "text": "Lead with the date."})
    for left, right in ((branch, other), (other, branch)):
        refused(call("writer", "branch", "merge", left, "--into", right, "--dry-run", ok=False), "conflict")
    version = "notes:v3"
    rows = [
        {"type": "AgentVersion", "data": {"slug": version, "model": "lark-small-2", "manifest": "build:notes-19",
                                          "change": "Lead with the release tag."}},
        {"edge": "AgentVersionOf", "from": version, "to": "notes"},
        {"edge": "UsesPrompt", "from": version, "to": "reply-style@2", "data": {"position": 0}},
        {"edge": "UsesPrompt", "from": version, "to": "release-notes@2", "data": {"position": 1}},
        {"edge": "EnablesSkill", "from": version, "to": "check-source@1"},
    ]
    refused(append(branch, rows[:2], ok=False), "bad_request")
    refused(append(branch, rows + [{**rows[2], "to": "reply-style@1"}], ok=False), "bad_request")
    assert not read("agent_prompts", branch, agentVersion=version)
    append(branch, rows)
    assert [r["case"] for r in read("missing_trials", branch, agentVersion=version)] == ["after-tag:1"]
    basis = write("record_trial", branch, agentVersion=version, case="after-tag:1", grade="pass",
                  observed="Cited the tag first and listed the shipped change.", receipt="eval:notes:v3:after-tag:1")
    write("approve_agent_version", branch, "writer", agent="notes", agentVersion=version, sequence=3, by="mei",
          at="2026-05-17T10:00:00Z", reason="The tag leads and only shipped changes appear.",
          basis=basis["commit"]["graph_commit_id"])
    assert selected()["notes"] == "notes:v2"
    call("writer", "branch", "merge", branch, "--into", "main")
    assert selected() == {"notes": version, "orders": "orders:v1"}
    assert prompts(version) == [(0, "reply-style@2", style["text"]), prior[1]]
    assert read("agent_prompts", promptVersion="reply-style@1") == shared
    earlier = read("production_runs", agent="notes", since="2026-05-11T00:00:00Z")
    assert earlier[0]["run"] == "ci:78:1" and prompts(earlier[0]["agentVersion"]) == prior

    # Both skills exist, but one name must resolve to just one revision per configuration.
    bad = "review/skills"
    call("agent", "branch", "create", bad)
    skill = dict(skill="check-source", skillVersion="check-source@2", instructions="Read the tag twice.")
    write("add_skill_version", bad, **skill)
    refused(write("add_skill_version", bad, ok=False, **{**skill, "instructions": "Overwrite."}), "bad_request")
    assert read("skill_versions", bad, skill="check-source")[-1]["instructions"] == skill["instructions"]
    append(bad, [{**rows[-1], "to": skill["skillVersion"]}])
    assert [r["agentVersion"] for r in read("conflicting_skills", bad)] == [version]
    for span in ("tr:desk:413:1:1", "tr:ci:77:1:1"):
        write("record_skill_load", bad, span=span, skillVersion="check-source@1")
    assert {r["run"] for r in read("invalid_skill_loads", bad)} == {"desk:413:1", "ci:77:1"}
    assert not read("loaded_skills", bad, run="desk:413:1")
    assert not read("conflicting_skills") and not read("invalid_skill_loads")


def code_graph_journey(env):
    """The indexer loads a pull request's revision onto its own branch, the
    branch diff is exactly what the PR changed, the reads see the new code
    only on the branch, a person merges, and the previous main stays readable."""
    def scope(actor):
        return ("--target", target(actor), "--graph", "code")

    def rows(query, params=None, *extra):
        return run(env, "query", query, *scope("act-reader"), "--params", json.dumps(params or {}),
                   *extra, "--json")["rows"]

    base, head = "a10592f3e1864cbe277619633db953450a6b1e4b", "4b44abe1b5c7755aac8555d7943611555183450b"
    helper = {"symbol": "src/router/`utils.ts`/createNullObject."}
    assert [row["r.sha"] for row in rows("revision")] == [base]
    routers = {"linear-router/`router.ts`/LinearRouter", "pattern-router/`router.ts`/PatternRouter",
               "reg-exp-router/`prepared-router.ts`/PreparedRegExpRouter", "reg-exp-router/`router.ts`/RegExpRouter",
               "smart-router/`router.ts`/SmartRouter", "trie-router/`router.ts`/TrieRouter"}
    implementers = {row["i.symbol"] for row in rows("implementers", {"symbol": "src/`router.ts`/Router#add()."})}
    assert implementers == {f"src/router/{r}#add()." for r in routers}, implementers
    previous = run(env, "commit", "list", *scope("act-reader"), "--json")["commits"][0]["graph_commit_id"]

    # The cg client, through each actor's server target like any operator.
    base_env = {k: v for k, v in env.items() if not k.startswith("CG_")}
    base_env.update(CG_OMNIGRAPH=CLI, CG_GRAPH="code")

    def cg(actor, *args, ok=True):
        result = subprocess.run([sys.executable, str(ROOT / "code-graph/client/cg"), *args, "--json"],
                                capture_output=True, text=True, timeout=120,
                                env={**base_env, "CG_TARGET": target(actor)})
        if (result.returncode == 0) != ok:
            raise AssertionError(f"cg {args} as {actor}: exit {result.returncode}\n{result.stdout}{result.stderr}")
        return json.loads(result.stdout) if ok else result

    pr_file = str(ROOT / "code-graph/examples/pr-5267.jsonl")
    denied = cg("act-reader", "load", pr_file, "--branch", "pr-5267", ok=False)
    # Refused before any effect, so cg reports a plain failure, not an unknown outcome.
    assert denied.returncode == 1 and "policy denied" in denied.stderr, (denied.returncode, denied.stderr)
    loaded = cg("act-agent", "load", pr_file, "--branch", "pr-5267")
    assert loaded["branch"] == "pr-5267" and loaded["commit"] and loaded["rows"] == 895, loaded
    changes = run(env, "branch", "diff", "pr-5267", *scope("act-reader"), "--json")["changes"]
    summary = collections.Counter((c["type"]["name"], c["op"]) for c in changes)
    assert summary == {("Symbol", "insert"): 2, ("Symbol", "update"): 5, ("References", "insert"): 18,
                       ("Calls", "insert"): 10, ("MemberOf", "insert"): 1, ("DefinedAt", "insert"): 2, ("Location", "insert"): 2,
                       ("Location", "update"): 58, ("Revision", "insert"): 1, ("Revision", "delete"): 1}, summary
    changed = {c["id"] for c in changes if c["type"]["name"] == "Symbol" and c["op"] == "update"}
    assert changed == {f"src/router/reg-exp-router/`router.ts`/RegExpRouter#{m}" for m in
                       ("`<constructor>`().", "add().", "buildAllMatchers().", "`#buildMatcher`().")} | {
                       "src/router/trie-router/`node.ts`/Node#`#pushHandlerSets`()."}, changed
    review = cg("act-reader", "diff", "pr-5267")
    assert (review["from_revision"], review["to_revision"]) == (base, head), review
    assert [r["symbol"] for r in review["added"]] == ["src/router/`utils.ts`/", helper["symbol"]], review["added"]
    assert {r["symbol"] for r in review["changed"]} == changed and review["moved"] == 53, review
    assert (len(review["references"]["added"]), len(review["references"]["removed"])) == (18, 0)
    assert (len(review["calls"]["added"]), len(review["calls"]["removed"])) == (10, 0)
    # The review workflow records the posted comment on the branch, once per revision.
    comment = json.dumps({"sha": head, "pull_request": "https://github.com/honojs/hono/pull/5267",
                          "url": "https://github.com/honojs/hono/pull/5267#issuecomment-1",
                          "posted_at": "2026-08-20T12:00:00Z"})
    record = ("mutate", "record_review_comment")
    refused(run(env, *record, *scope("act-reader"), "--branch", "pr-5267", "--params", comment, "--json", ok=False))
    refused(run(env, *record, *scope("act-agent"), "--params", comment, "--json", ok=False))
    run(env, *record, *scope("act-agent"), "--branch", "pr-5267", "--params", comment, "--json")
    # A revision has one review: recording it again replaces the record, it does not add one.
    run(env, *record, *scope("act-agent"), "--branch", "pr-5267", "--params", comment, "--json")
    posted = rows("review_comment", {"sha": head}, "--branch", "pr-5267")
    assert [r["r.url"] for r in posted] == ["https://github.com/honojs/hono/pull/5267#issuecomment-1"], posted
    assert rows("review_comment", {"sha": head}) == []

    assert rows("callers", helper) == []
    # Ten definitions call the helper; with the four modules that import it, fourteen name it.
    assert len(rows("callers", helper, "--branch", "pr-5267")) == 10
    assert len(rows("referrers", helper, "--branch", "pr-5267")) == 14
    # cg resolves a unique name to its key, and lists the candidates of an ambiguous one.
    assert len(cg("act-reader", "callers", "createNullObject", "--branch", "pr-5267")["rows"]) == 10
    # Through calls alone, four more definitions reach the helper, SmartRouter#match among them.
    chain = {r["calls into it"] for r in cg("act-reader", "transitive-callers", "createNullObject",
                                            "--branch", "pr-5267")["rows"]}
    assert "src/router/smart-router/`router.ts`/SmartRouter#match()." in chain and len(chain) == 14, chain
    assert cg("act-reader", "implementers", "add", ok=False).returncode == 2
    # impact walks references and implementations: a call to Router#match can run SmartRouter#match.
    reach = {r["reaches it"] for r in cg("act-reader", "impact", "src/`router.ts`/Router#add().")["rows"]}
    assert "src/router/smart-router/`router.ts`/SmartRouter#match()." in reach and len(reach) == 8, reach
    refused(run(env, "branch", "merge", "pr-5267", "--into", "main", *scope("act-agent"), "--json", ok=False))
    merged = run(env, "branch", "merge", "pr-5267", "--into", "main", *scope("act-writer"), "--json")
    assert merged["outcome"] == "fast_forward", merged
    run(env, "branch", "delete", "pr-5267", *scope("act-writer"), "--yes", "--json")
    assert [row["r.sha"] for row in rows("revision")] == [head]
    assert len(rows("callers", helper)) == 10
    assert len(rows("review_comment", {"sha": head})) == 1
    assert [row["r.sha"] for row in rows("revision", None, "--snapshot", previous)] == [base]
    assert rows("callers", helper, "--snapshot", previous) == []

    # Loading the base back over the merged PR removes what the PR added.
    cg("act-agent", "load", str(ROOT / "code-graph/seed.jsonl"), "--branch", "revert-5267")
    revert = cg("act-reader", "diff", "revert-5267")
    assert [r["symbol"] for r in revert["removed"]] == ["src/router/`utils.ts`/", helper["symbol"]], revert
    assert (len(revert["references"]["added"]), len(revert["references"]["removed"])) == (0, 18), revert
    assert (len(revert["calls"]["added"]), len(revert["calls"]["removed"])) == (0, 10), revert
    run(env, "branch", "delete", "revert-5267", *scope("act-writer"), "--yes", "--json")


# What omnigraph.dev accepts in a site.json; its importer
# (ModernRelay/brand apps/omnigraph/scripts/sync-cookbooks.mjs) checks the same.
SITE_CATEGORIES = {"Company", "Engineering", "Hardware", "Research", "Investing", "Personal"}
SITE_TITLE_MAX = 60  # a search result shows about this much; the site appends " | Omnigraph"
SITE_HEADING_MAX = 70  # the second line of the page's H1
SITE_ABOUT_MAX = 600  # two to four sentences: what the graph is, who it is for, what it takes the place of
SITE_BLURB_MAX = 160  # the page's meta description; search results cut one past about this
STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
QUERY_START = re.compile(r"^query\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.M)
WRITES = re.compile(r"\b(insert|update|delete)\b")


def query_sources(folder):
    """Each stored query in the cookbook's queries/*.gq, by name: its text from
    its parameters to the next query, with strings emptied and comments removed."""
    found = {}
    for path in sorted((ROOT / folder / "queries").glob("*.gq")):
        source = path.read_text()
        starts = list(QUERY_START.finditer(source))
        for i, match in enumerate(starts):
            body = source[match.end():starts[i + 1].start() if i + 1 < len(starts) else len(source)]
            found[match.group(1)] = re.sub(r"//.*", "", STRING.sub('""', body))
    return found


def stored_queries(folder):
    """Each stored query in the cookbook's queries/*.gq, by name: whether it writes."""
    return {name: bool(WRITES.search(body)) for name, body in query_sources(folder).items()}


def described_queries(folder):
    """The stored queries that carry a @description before their body: the
    caption omnigraph.dev shows under a featured question."""
    return {name for name, body in query_sources(folder).items()
            if "@description(" in body.split("{", 1)[0]}


def check_site(folder):
    """The website's copy for one cookbook: present, complete, and naming only read queries it has."""
    path = ROOT / folder / "site.json"
    assert path.is_file(), f"{folder}: no site.json; every cookbook carries the copy omnigraph.dev shows"
    site = json.loads(path.read_text())
    where = f"{folder}/site.json"
    for key, kind in (("order", int), ("name", str), ("category", str), ("blurb", str),
                      ("sample", str), ("questions", list), ("search", dict)):
        assert isinstance(site.get(key), kind) and site[key] != "", f"{where}: {key} must be a non-empty {kind.__name__}"
    assert site["category"] in SITE_CATEGORIES, \
        f"{where}: category {site['category']!r} is not one of {', '.join(sorted(SITE_CATEGORIES))}"
    assert len(site["blurb"]) <= SITE_BLURB_MAX, f"{where}: blurb must be at most {SITE_BLURB_MAX} characters"
    queries = stored_queries(folder)
    described = described_queries(folder)
    assert site["questions"], f"{where}: name at least one question"
    for question in site["questions"]:
        assert isinstance(question.get("q"), str) and question["q"], f"{where}: every question needs its text in q"
        name = question.get("query")
        assert name in queries, f"{where}: question {question['q']!r} names {name!r}, which queries/*.gq does not define"
        assert not queries[name], f"{where}: question {question['q']!r} names {name!r}, which writes; name a read"
        assert name in described, f"{where}: question {question['q']!r} names {name!r}, which has no @description to show under it"
    search = site["search"]
    title, keywords = search.get("title"), search.get("keywords")
    assert isinstance(title, str) and 0 < len(title) <= SITE_TITLE_MAX, \
        f"{where}: search.title must be 1 to {SITE_TITLE_MAX} characters"
    assert isinstance(keywords, list) and keywords and all(isinstance(k, str) and k == k.lower() and k for k in keywords), \
        f"{where}: search.keywords must be a non-empty list of lowercase phrases"
    # optional: the page's second H1 line, and its "What it is" paragraph
    heading, about = search.get("heading"), site.get("about")
    assert heading is None or (isinstance(heading, str) and 0 < len(heading) <= SITE_HEADING_MAX), \
        f"{where}: search.heading, when given, must be 1 to {SITE_HEADING_MAX} characters"
    assert about is None or (isinstance(about, str) and 0 < len(about) <= SITE_ABOUT_MAX), \
        f"{where}: about, when given, must be 1 to {SITE_ABOUT_MAX} characters"
    check_readme(folder, site, queries)
    return site


# The sections of a cookbook README. It reads as the landing page of Omnigraph for one
# use case: the record its people and agents share and the agent workflows around it,
# opened from the cookbook's own positioning. It makes sense
# without the sample data, which has its own section, and omnigraph.dev draws its
# use-case page from the same sections (see "Writing a cookbook README" in AGENTS.md).
# Commands belong in the cookbook's AGENTS.md.
README_SECTIONS = ("The data model", "Branching and merging", "Agents and workflows",
                   "Data sources", "Questions you can ask", "Sample data", "Run it")
QUESTIONS = range(3, 6)   # how many questions a cookbook features
QUERY_NAME = re.compile(r"`([a-z][a-z0-9]*(?:_[a-z0-9]+)+)`")
CODE = re.compile(r"`([^`]+)`")
INVOCATION = re.compile(r"omnigraph\s+(query|mutate)\s+([A-Za-z_][A-Za-z0-9_]*)")
TYPE_NAME = re.compile(r"`([A-Z][A-Za-z0-9]*)`")
SCHEMA_TYPE = re.compile(r"^(?:node|edge)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)
# What a site.json claims from the market vocabulary: the list, its slug prefix, the key holding the slug.
CLAIMS = (("needs", "need:", "need"), ("capabilities", "cap:", "capability"))


def readme_sections(folder):
    """A README as its lead and its `##` sections, each with its text and its `###` parts.
    A `#` line inside a code fence is a shell comment, not a heading."""
    lead, sections, section, part, fenced = [], {}, None, None, False
    for line in (ROOT / folder / "README.md").read_text().splitlines():
        if line.startswith("```"):
            fenced = not fenced
        heading = None if fenced else re.match(r"(#{1,3}) (.+)", line)
        if heading and heading[1] == "##":
            assert heading[2] not in sections, f"{folder}/README.md: ## {heading[2]} appears twice"
            section, part = sections.setdefault(heading[2], {"text": [], "parts": {}}), None
        elif heading and heading[1] == "###" and section:
            part = section["parts"].setdefault(heading[2], [])
        elif heading and heading[1] == "#":
            continue
        elif section is None:
            lead.append(line)
        else:
            section["text"].append(line)
            if part is not None:
                part.append(line)
    return lead, sections


def tables(lines):
    """The Markdown tables in some lines: each a list of rows, a row its cells by column header.
    A table is a header line, a delimiter line with as many cells, then its rows; lines of
    cells without that delimiter do not render as a table and are not read as one."""
    found, block = [], []
    for line in [*lines, ""]:
        if line.lstrip().startswith("|"):
            block.append([cell.strip() for cell in line.strip().strip("|").split("|")])
            continue
        if len(block) > 1 and len(block[1]) == len(block[0]) and all(re.fullmatch(r":?-+:?", cell) for cell in block[1]):
            found.append([dict(zip(block[0], cells)) for cells in block[2:]])
        block = []
    return found


def fences(lines):
    """The fenced blocks in some lines, each as (label, body lines). One left open runs to the end."""
    found, body = [], None
    for line in lines:
        if line.startswith("```"):
            if body is None:
                body = []
                found.append((line[3:].strip(), body))
            else:
                body = None
        elif body is not None:
            body.append(line)
    return found


def prompt(name, folder):
    """What a reader pastes into a coding agent to have a cookbook set up."""
    return ("Read https://www.omnigraph.dev/onboarding.md and set up Omnigraph for me with the "
            f"{name} cookbook: https://github.com/ModernRelay/omnigraph-cookbooks/tree/main/{folder}")


def check_readme(folder, site, queries):
    """The README in the shared sections, each claim backed by something the cookbook holds."""
    where, there = f"{folder}/README.md", f"{folder}/site.json"
    lead, sections = readme_sections(folder)
    assert tuple(sections) == README_SECTIONS, \
        f"{where}: its ## sections must be exactly {', '.join(README_SECTIONS)}, in that order; " \
        f"found {', '.join(sections) or 'none'}"
    for title, section in sections.items():
        assert "".join(section["text"]).strip(), f"{where}: ## {title} is empty"
    # The intro: in the words site.json's about carries, and where an agent finds the commands.
    # Its opening comes from the cookbook's positioning ("Positioning" in AGENTS.md), so no
    # fixed wording is checked.
    intro = "\n".join(lead).strip()
    first = " ".join(intro.split("\n\n")[0].split())
    assert first and first == site.get("about"), \
        f"{where}: its first paragraph and about in site.json must be the same text"
    assert "(AGENTS.md)" in intro, f"{where}: the intro must point agents at AGENTS.md"
    # The questions table is site.json's questions: the same ones, word for word, in the same
    # order, each with its stored read.
    assert len(site["questions"]) in QUESTIONS, \
        f"{there}: feature {QUESTIONS.start} to {QUESTIONS.stop - 1} questions, found {len(site['questions'])}"
    for question in site["questions"]:
        assert isinstance(question.get("params", {}), dict), f"{there}: params of {question['q']!r} must be an object"
    listed = [(row.get("Question"), row.get("Stored query"))
              for table in tables(sections["Questions you can ask"]["text"]) for row in table]
    featured = [(question["q"], f"`{question['query']}`") for question in site["questions"]]
    assert listed == featured, \
        f"{where}: the Question and Stored query columns of ## Questions you can ask must be the questions of " \
        f"site.json, in order; the README has {listed}, site.json has {featured}"
    # A workflow or question names the stored queries behind it, and only ones the cookbook has:
    # everything in code in a stored-query column, and any snake_case name in code beside it.
    for title in ("Agents and workflows", "Questions you can ask"):
        text = sections[title]["text"]
        named = QUERY_NAME.findall("\n".join(text))
        named += [name for table in tables(text) for row in table for column, cell in row.items()
                  if column.startswith("Stored quer") for name in CODE.findall(cell)]
        assert named, f"{where}: ## {title} must name the stored queries behind it"
        for name in named:
            assert name in queries, f"{where}: ## {title} names `{name}`, which queries/*.gq does not define"
    assert "(seed.md)" in "\n".join(sections["Sample data"]["text"]), \
        f"{where}: ## Sample data must link seed.md"
    # A type the data model or the data sources name is one the schema declares.
    types = set(SCHEMA_TYPE.findall((ROOT / folder / "schema.pg").read_text()))
    for title in ("The data model", "Data sources"):
        for name in TYPE_NAME.findall("\n".join(sections[title]["text"])):
            assert name in types, f"{where}: ## {title} names `{name}`, which schema.pg does not declare"
    run_it = "\n".join(sections["Run it"]["text"])
    graph = COOKBOOKS[folder][0]
    for needed in ("../docs/local-setup.md", "(AGENTS.md)", f"`{graph}`"):
        assert needed in run_it, f"{where}: ## Run it must link local setup and AGENTS.md and give the Graph ID; {needed} is missing"
    head, tail = prompt("|", folder).split("|")
    assert any(label == "text" and len(body) == 1 and body[0].startswith(head) and body[0].endswith(tail)
               and len(body[0]) > len(head) + len(tail) for label, body in fences(sections["Run it"]["text"])), \
        f"{where}: ## Run it must give the onboarding prompt in a text block: {prompt('<name>', folder)}"
    # The commands live in the agent guide: each stored query it or the README runs exists, with the verb that fits.
    # AGENTS.md is a link to CLAUDE.md, which a checkout without symlinks does not follow.
    guide = (ROOT / folder / "CLAUDE.md").read_text()
    for source, text in ((where, (ROOT / folder / "README.md").read_text()), (f"{folder}/CLAUDE.md", guide)):
        for verb, name in INVOCATION.findall(text):
            assert name in queries, f"{source}: `omnigraph {verb} {name}` names no stored query in queries/*.gq"
            assert queries[name] == (verb == "mutate"), \
                f"{source}: {name} {'writes' if queries[name] else 'reads'}, so `omnigraph {verb} {name}` cannot run it"
    assert any(verb == "mutate" for verb, _ in INVOCATION.findall(guide)), \
        f"{folder}/CLAUDE.md: must run at least one stored mutation; a cookbook is written to, not only read"
    # Where mr-ops has a use case for the cookbook: a need met or a capability used
    # points at the heading that shows it. Where it has none, all three are left out.
    use_case = site.get("use_case")
    assert use_case is None or (isinstance(use_case, str) and use_case.startswith("usecase:")), \
        f"{there}: use_case, when given, must be a use case slug, usecase:<name>"
    headings = set(sections) | {heading for section in sections.values() for heading in section["parts"]}
    for key, prefix, field in CLAIMS:
        claims = site.get(key, [])
        assert isinstance(claims, list), f"{there}: {key} must be a list"
        assert use_case or not claims, \
            f"{there}: {key} needs a use_case; leave all three out where mr-ops has no use case for the cookbook"
        for claim in claims:
            slug, shown_in = claim.get(field), claim.get("shown_in")
            assert isinstance(slug, str) and slug.startswith(prefix), \
                f"{there}: every entry of {key} needs its slug in {field}, {prefix}<name>"
            assert shown_in in headings, \
                f"{there}: {slug} is shown in {shown_in!r}, which is not a heading in the README"


def promised_answers(folder):
    """The questions a cookbook's README answers, as (question, stored read, params)."""
    site = json.loads((ROOT / folder / "site.json").read_text())
    return [(q["q"], q["query"], q.get("params", {})) for q in site["questions"]]


def check_root_readme(sites):
    """The root README is the landing page for the collection: its table is each cookbook's
    name, blurb and first question from site.json, in order, and it carries no commands."""
    lines = (ROOT / "README.md").read_text().splitlines()
    listed = [tuple(row.values()) for table in tables(lines) for row in table]
    wanted = [(f"[{site['name']}]({folder}/)", site["blurb"], site["questions"][0]["q"])
              for folder, site in sorted(sites.items(), key=lambda item: item[1]["order"])]
    for have, want in zip(listed, wanted):
        assert have == want, f"README.md: a row of the cookbook table is {have}; site.json makes it {want}"
    assert len(listed) == len(wanted), \
        f"README.md: the cookbook table has {len(listed)} rows for {len(wanted)} cookbooks"
    assert fences(lines) == [("text", [prompt("<name>", "<folder>")])], \
        "README.md: its only fenced block is the onboarding prompt, in a text block; commands belong in " \
        "docs/local-setup.md and each cookbook's AGENTS.md"


def check_release_docs(selected):
    """The README and setup instructions must point to the release CI installs."""
    assert re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", VERSION), f"invalid .omnigraph-version: {VERSION!r}"
    assert f"Omnigraph **{VERSION}**" in (ROOT / "README.md").read_text(), \
        f"README.md: expected Omnigraph **{VERSION}**"
    setup = ROOT / "docs/local-setup.md"
    release = f"[{VERSION} release](https://github.com/ModernRelay/omnigraph/releases/tag/v{VERSION})"
    assert release in setup.read_text(), f"{setup}: expected {release}"
    for guide in [setup, ROOT / "CLAUDE.md", *(ROOT / folder / "CLAUDE.md" for folder in selected)]:
        for tag in re.findall(r"github\.com/ModernRelay/omnigraph/blob/(v[^/]+)/docs/", guide.read_text()):
            assert tag == f"v{VERSION}", f"{guide}: engine docs link uses {tag}, expected v{VERSION}"


def check_work_references():
    """The samples share source IDs. Only the tracker stores the plan."""
    def records(folder):
        for line in (ROOT / folder / "seed.jsonl").read_text().splitlines():
            row = json.loads(line)
            if "type" in row:
                yield row["type"], row["data"]

    tracker = list(records("project-tracking"))
    work = collections.Counter(data["slug"] for kind, data in tracker if kind in {"Project", "Issue"})
    shared = {(kind, data["slug"]) for kind, data in tracker if kind in {"Team", "Person", "Agent"}}
    for kind, data in records("engineering-context-graph"):
        if kind == "WorkItem":
            assert work[data["slug"]] == 1, f"Expected one tracker record for {data['slug']}"
            assert data.keys() <= {"slug", "url"}, f"Unexpected planning data on {data['slug']}"
        if kind == "Team":
            shared.discard(("Team", data["slug"]))
        if kind == "Actor" and data["actorKind"] in {"human", "agent"}:
            shared.discard(("Person" if data["actorKind"] == "human" else "Agent", data["slug"]))
    assert not shared, f"Meridian's directory IDs disagree across samples: {sorted(shared)}"


def check_sites(selected):
    check_release_docs(selected)
    if "research" in selected or "biology-rd" in selected:
        check_research_sources()
    sites = {folder: check_site(folder) for folder in selected}
    if {"project-tracking", "engineering-context-graph"} <= sites.keys():
        check_work_references()
    if len(selected) == len(COOKBOOKS):
        orders = [site["order"] for site in sites.values()]
        assert len(set(orders)) == len(orders), f"site.json order values repeat: {sorted(orders)}"
        check_root_readme(sites)
    print(f"site.json passed for {len(selected)} cookbooks.")


def main():
    args = sys.argv[1:]
    site_only = "--site" in args
    selected = [a for a in args if a != "--site"] or list(COOKBOOKS)
    unknown = sorted(set(selected) - set(COOKBOOKS))
    if unknown:
        raise SystemExit(f"unknown cookbook: {', '.join(unknown)}; choose from {', '.join(COOKBOOKS)}")
    check_sites(selected)
    if site_only:
        return
    if not CLI or not SERVER:
        raise SystemExit(f"Put {VERSION} omnigraph and omnigraph-server on PATH "
                         "or set OMNIGRAPH_BIN / OMNIGRAPH_SERVER_BIN")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OMNIGRAPH_", "OG_", "AWS_", "AZURE_"))}
    for binary, name in ((CLI, "omnigraph"), (SERVER, "omnigraph-server")):
        result = subprocess.run([binary, "--version"], env=env, timeout=30,
                                capture_output=True, text=True)
        actual = (result.stderr if result.returncode else result.stdout).partition("\n")[0]
        if result.returncode or actual != f"{name} {VERSION}":
            raise SystemExit(f"{binary}: expected {name} {VERSION}, got {actual!r} (see docs/local-setup.md)")
    workspace = Path(tempfile.mkdtemp(prefix="omnigraph-cookbooks-test-"))
    (workspace / "operator").mkdir()
    env.update(OMNIGRAPH_HOME=str(workspace / "operator"),
               **{token_variable(actor): token for actor, token in TOKENS.items()})
    # Every journey's gateway serves the same local CA and certificate.
    spec = importlib.util.spec_from_file_location("local_tls_gateway", GATEWAY)
    gateway = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gateway)
    gateway.ensure_certificates(workspace / "tls")
    try:
        for name in selected:
            graph, query = COOKBOOKS[name]
            qualify(name, graph, query, workspace, env)
    except BaseException:
        print(f"Failed fixture retained: {workspace}", flush=True)
        raise
    else:
        shutil.rmtree(workspace)
        print(f"All {len(selected)} selected cookbooks passed against Omnigraph {VERSION}.")


if __name__ == "__main__":
    main()
