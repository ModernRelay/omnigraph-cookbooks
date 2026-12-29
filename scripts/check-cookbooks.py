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
    "dev-graph": ("dev", "open_epics"),
    "beads": ("beads", "ready"),
    "company-brain": ("company", "current_decisions"),
    "hardware-program": ("program", "budget_rollup"),
    "health-record": ("health", "latest_results"),
    "agent-ops": ("agents", "workflows"),
    "code-graph": ("code", "most_referenced"),
    "research": ("research", "hypotheses"),
    "biology-rd": ("bio", "experiments"),
}
# Cookbooks whose policy lets act-agent write only on unprotected branches.
BRANCH_ONLY_AGENTS = {"company-brain", "hardware-program", "health-record", "agent-ops",
                      "code-graph", "biology-rd", "research"}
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
                  + (", ob client" if name == "beads" else "")
                  + (", review journey" if name == "company-brain" else "")
                  + (", review gate" if name == "hardware-program" else "")
                  + (", intake review" if name == "health-record" else "")
                  + (", run claims and revision review" if name == "agent-ops" else "")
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
    """A publisher-specific schema can compose with the notebook without shipping in it."""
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

        (root / "pages").mkdir()
        (root / "index.html").write_text(
            '<a href="/genome-gazing/1">A</a><a href="/genome-gazing/2">B</a>')
        for number, extra in [(1, "<h2>Outcome</h2><p>Pending</p><p>Notes</p>"), (2, "")]:
            (root / "pages" / f"{number}.html").write_text(
                f'<link rel="canonical" href="https://conjectures.claude.com/genome-gazing/{number}">'
                f'<h1>Survey {number}</h1>{extra}<h2>Supporting evidence</h2>'
                '<h3>Data</h3><p>Limitations</p><h2>References</h2>'
                '<p>1. “Shared”</p><p>2. Unknown</p><p>3. “Shared”</p>', encoding="utf-8")
        batch = root / "batch.jsonl"
        with batch.open("wb") as out:
            subprocess.run([sys.executable, str(example / "conjectures.py"),
                            folder, "--captured", "2026-10-01T00:00:00+00:00"],
                           stdout=out, check=True)
        run(env, "load", *scope, *draft, "--mode", "append", "--data", str(batch), "--json")
        project = json.loads(batch.read_text().splitlines()[0])["data"]["slug"]
        pubs = read("publications", *draft, project=project)
        assert [p.get("outcome") for p in pubs] == ["Pending", None]
        assert all(p["evidence_sections"] == p["limitation_notes"] == 1 for p in pubs)
        refs = read("publication_references", *draft, publication=pubs[0]["publication"])
        assert [r.get("title") for r in refs] == ["Shared", None, "Shared"]
        assert read("title_counts", *draft, project=project) == [{"title": "Shared", "publications": 2}]
        hits = read("citing_publications", *draft, project=project, title="Shared")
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
    assert bio_proposal(env, writer, "review-scale", "check")["dry_run"]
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


def bio_proposal(env, actor, branch, *args, error=None):
    command = [sys.executable, str(BIOLOGY / "client/proposal.py"),
               *actor, "--branch", branch, *args]
    result = subprocess.run(command, env=dict(env, OMNIGRAPH_BIN=CLI),
                            capture_output=True, text=True, timeout=180)
    if error:
        assert result.returncode and error in result.stderr, result
    else:
        assert not result.returncode, result.stderr
        return json.loads(result.stdout)


def check_report_revision(env, agent, writer):
    """Replay the corrected export and hand a revised report to an independent reader."""
    branch = "report-update"
    run(env, "branch", "create", branch, *agent, "--json")

    def propose(name, **params):
        bio_proposal(env, agent, branch, "write", name, "--params", json.dumps(params))

    # The incoming CSV has no graph IDs or dates. Replay must recover the
    # assigned IDs and preserve dates supplied by the original import.
    propose("record_artifact", uri="archive/calibration/v2/calibration.csv")
    propose("correct_observation", experiment="scale", previous="cam-b", artifact="revised",
            locator="row=3", finding="The corrected line spans 120 pixels on camera B.",
            reason="The first export included a five-pixel margin.")
    propose("record_measurement", observation="cam-b-v2", quantity="reference length", value=120, unit="px")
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
    def read(name, *extra, **params):
        return run(env, "query", name, "--target", target("act-reader"), "--graph", "bio",
                   *extra, "--params", json.dumps(params), "--json")["rows"]

    draft = ("--branch", branch)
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
    assert bio_proposal(env, writer, branch, "check")["dry_run"]


def check_bio_proposals(env, read, agent, writer):
    def new(branch):
        run(env, "branch", "create", branch, *agent, "--json")

    def propose(branch, name, params, error=None):
        bio_proposal(env, agent, branch, "write", name, "--params", json.dumps(params), error=error)

    def raw(branch, name, **params):
        run(env, "mutate", name, *agent, "--branch", branch, "--params", json.dumps(params), "--json")

    def check(branch, error=None):
        return bio_proposal(env, writer, branch, "check", error=error)

    def merge(branch):
        preview = check(branch)
        result = run(env, "branch", "merge", branch, *writer, "--json")
        assert preview["dry_run"] and preview["outcome"] == result["outcome"], (preview, result)

    def load(branch, rows, error=None):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows))
            bio_proposal(env, agent, branch, "import", str(path), error=error)

    # Two independent writers start with a URI, a source slot and a shared
    # claim revision ID. Neither sees the other's local IDs or proposal.
    for first, second in (("a", "b"), ("b", "a")):
        study = "dimensions-" + first
        new(study)
        propose(study, "record_experiment", dict(slug=study, question="What width did the image record?"))
        entry = dict(slug=study, uri=f"notebook/{study}/v1", title="Image log", body="Width 125 px.",
                     authored_at="2026-10-01T08:00:00Z", author="lee", project="optics")
        propose(study, "record_document", entry)
        propose(study, "link_document_experiment", dict(document=study, experiment=study))
        note, = read("experiment_entries", "--branch", study, experiment=study)
        assert note["body"] == entry["body"] and note["artifact"] == study
        assert not read("observations", "--branch", study, experiment=study)
        propose(study, "record_document", dict(entry, authored_at="2026-10-01T10:00:00+02:00"))
        propose(study, "record_document", dict(entry, body="Width 130 px."), "replace body")
        propose(study, "record_observation", dict(slug=study, experiment=study, artifact=study,
                                                   locator="line=1", finding=note["body"]))
        propose(study, "record_claim", dict(slug=study, statement="Width 125 px.", observation=study))
        propose(study, "record_review", dict(slug=study, claim=study, verdict="accept", reason="Matches log",
                                             person="lee", occurred="2026-10-02T09:00:00Z"))
        propose(study, "link_used_sample", dict(experiment=study, sample="atlas-lot"))
        merge(study)
        uri, revision = f"archive/{study}/v2.csv", study + "-v2"
        expected = json.dumps(["Observation", study, uri, "row=3"], separators=(",", ":"))
        for side in ("a", "b"):
            branch = study + "-" + side
            new(branch)
            draft = ("--branch", branch)
            assert not read("artifact_by_uri", *draft, uri=uri)
            propose(branch, "record_artifact", dict(uri=uri, available_at="2026-10-03T00:00:00Z"))
            artifact, = read("artifact_by_uri", *draft, uri=uri)
            correction = dict(previous=study, experiment=study, artifact=artifact["artifact"], locator="row=3",
                              finding="Width 120 px.", reason="Exclude border.")
            propose(branch, "correct_observation", correction)
            finding, = read("uncorrected_observations", *draft, experiment=study)
            assert finding["observation"] == expected and finding["source"] == uri
            value = dict(observation=finding["observation"], quantity="width", value=120, unit="px")
            propose(branch, "record_measurement", dict(value, standard_uncertainty=0))
            propose(branch, "link_measured_sample", dict(observation=value["observation"], sample="atlas-lot"))
            claim = dict(slug=revision, previous=study, statement="Width 120 px.",
                         observation=value["observation"], reason="Use corrected source.")
            propose(branch, "revise_claim", claim)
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
        propose(replay, "record_artifact", dict(uri=uri))
        propose(replay, "correct_observation", correction)
        propose(replay, "record_measurement", value)
        propose(replay, "revise_claim", claim)
        propose(replay, "correct_observation", dict(correction, reason="Typo"), "replace reason")
        propose(replay, "revise_claim", dict(claim, reason="Typo"), "replace reason")
        propose(replay, "record_measurement", dict(value, value=121), "replace value")
        assert not run(env, "branch", "diff", replay, *writer, "--json")["changes"]

        # Under one ID the two accounts conflict. Distinct alternatives coexist.
        for distinct in (False, True):
            prefix = study + ("-separate" if distinct else "-same")
            for side in ("a", "b"):
                branch = prefix + "-" + side
                new(branch)
                propose(branch, "revise_claim", dict(claim, previous=revision,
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

    new("rewrite")
    propose("rewrite", "record_artifact", dict(slug="export", uri="replacement"), "replace uri")
    propose("rewrite", "register_biological_record",
            dict(slug="atlas", provider="Demo", accession="A9"), "replace accession")
    propose("rewrite", "cite_observation", dict(claim="caption", observation="cam-a"), "reviewed")
    raw("rewrite", "record_artifact", slug="export", uri="replacement")
    check("rewrite", "changes a known field")
    check("invalid-study", "invalid_groups")
    new("draft-count")
    raw("draft-count", "record_stock_event", slug="unverified", sample="slides", person="lee",
        delta=1, occurred="2026-10-20T00:00:00Z", reason="Unverified return")
    check("draft-count", "physical stock")
    assert not read("stock_events", ids=["unverified"])

    # Updating the cited set alone needs a successor, even with identical prose.
    new("new-basis")
    text = next(r["statement"] for r in read("citations") if r["claim"] == "caption")
    original = dict(slug="caption", statement=text, observation="cam-b")
    propose("new-basis", "record_claim", dict(original, observation="cam-a"), "reviewed")
    propose("new-basis", "record_claim", dict(original, outcome="positive"), "reviewed")
    propose("new-basis", "record_claim", dict(original, statement="New conclusion"), "replace statement")
    propose("new-basis", "revise_claim",
            dict(original, slug="wider", previous="caption", reason="Include both readings"))
    propose("new-basis", "cite_observation", dict(claim="wider", observation="cam-a"))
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
        raw(branch, "record_review_check", **(answer | changes))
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
        raw(report, "record_claim", slug=report, observation=obs, statement="Confirm the export with its author.")
        raw(report, "record_document", slug=report, uri="notebook/" + report, project="optics", author="lee",
            title="Export review", body="Check the source before publication.")
        raw(report, "link_reports_claim", document=report, claim=report)
        raw(report, "record_review", slug=report, claim=report, person="lee", verdict="accept",
            reason="The source needs confirmation.", occurred="2026-10-14T09:00:00Z")
        raw(report, "record_decision", slug=report, review=report, person="lee",
            rationale="Request confirmation.", occurred="2026-10-14T10:00:00Z")
        raw(correction, "correct_observation", slug=correction, previous=obs, experiment=experiment,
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

    # Full and sparse records must converge in both orders, for both entry points.
    for first in ("sparse", "full"):
        slug = "enrich-" + first
        group = dict(slug=slug, experiment="scale", factor=slug, level="A")
        finding = dict(slug=slug, experiment="scale", artifact="export", locator=slug, finding="17")
        claim = dict(slug=slug, statement="Reported result", observation=slug)
        link = dict(slug=slug, edition="atlas-e7", slot=slug, role="reference", target="transcript")
        writes = [("record_group", group, dict(role="control", unit_kind="slide")),
                  ("record_observation", finding, dict(technical_repeat="1")),
                  ("record_claim", claim, dict(outcome="positive")),
                  ("record_mapping", link, dict(version="2"))]
        new(slug)
        for full in (first == "full", first != "full"):
            for name, params, extra in writes:
                propose(slug, name, dict(params, **extra) if full else params)
        propose(slug, "record_claim", dict(claim, outcome=None), "replace outcome")
        propose(slug, "record_claim", dict(claim, outcome="negative"), "replace outcome")
        merge(slug)
        assert {"mapping": slug, "target_edition": "tx-2"} in read("resolved_mappings", edition="atlas-e7")
        # Replaying a shorter JSONL export must preserve every populated property.
        rows = [dict(type="Observation", data=dict(slug=slug, finding="17", locator=slug)),
                dict(type="Claim", data=dict(slug=slug, statement=claim["statement"])),
                {"edge": "GroupOf", "from": slug, "to": "scale", "data": dict(factor=slug, level="A")},
                {"edge": "TargetsRecord", "from": slug, "to": "transcript"}]
        load("partial-" + first, rows)
        assert not run(env, "branch", "diff", "partial-" + first, *writer, "--json")["changes"]
        check("partial-" + first)
        load("conflict-" + first, [dict(type="Observation", data=dict(slug=slug, finding="18"))],
             "replace finding")
        # Start again under a fresh ID, with no stored mutation to supply missing links.
        bulk = "bulk-" + first
        for index, full in enumerate((first == "full", first != "full")):
            metadata = [w[2] if full else {} for w in writes]
            batch = [
                dict(type="StudyGroup", data=dict(slug=bulk)),
                dict(type="Observation", data=dict(slug=bulk, finding="17", locator=bulk, **metadata[1])),
                dict(type="Claim", data=dict(slug=bulk, statement=claim["statement"], **metadata[2])),
                dict(type="RecordMapping", data=dict(slug=bulk, role="reference")),
            ]
            for edge, to, data in [
                ("GroupOf", "scale", dict(factor=bulk, level="A", **metadata[0])),
                ("RecordedIn", "scale", {}), ("FromArtifact", "export", {}), ("Cites", bulk, {}),
                ("ReportedIn", "atlas-e7", dict(slot=bulk)), ("TargetsRecord", "transcript", metadata[3]),
            ]:
                batch.append({"edge": edge, "from": bulk, "to": to, "data": data})
            branch = bulk + str(index)
            load(branch, batch)
            merge(branch)
        assert {"mapping": bulk, "target_edition": "tx-2"} in read("resolved_mappings", edition="atlas-e7")
        for key in (slug, bulk):
            outcome, = (r for r in read("experiment_results", experiment="scale") if r["claim"] == key)
            observation, = (r for r in read("observations", experiment="scale") if r["observation"] == key)
            group, = (r for r in read("study_groups", experiment="scale") if r["group_id"] == key)
            assert (group["role"], group["unit_kind"], observation["technical_repeat"],
                    outcome["outcome"]) == ("control", "slide", "1", "positive")

    # Two valid proposals. Either one may land first. Neither second proposal
    # can change what an existing or incoming reviewer saw.
    for claim, change, first in [
        ("enrich-full", "cite_observation", "review"),
        ("enrich-sparse", "cite_observation", "edit"),
        ("bulk-full", "record_annotation", "review"),
        ("bulk-sparse", "record_annotation", "edit"),
    ]:
        review = dict(slug="review-" + claim, claim=claim, person="lee", verdict="accept",
                      reason="Checked", occurred="2026-10-20T00:00:00Z")
        edit = (dict(claim=claim, observation="cam-a") if change == "cite_observation" else
                dict(claim=claim, revision="atlas-2", category="metadata", locator="feature=F1"))
        for action, name, params in (("review", "record_review", review), ("edit", change, edit)):
            branch = action + "-" + claim
            new(branch)
            propose(branch, name, params)
            assert check(branch)["dry_run"]
        late = "late-" + claim
        new(late)
        raw(late, "record_review", **review)
        propose(late, change, edit, "reviewed")
        raw(late, change, **edit)
        check(late, "predates")
        merge(first + "-" + claim)
        check(("edit-" if first == "review" else "review-") + claim, "reviewed")
        assert len(read("reviews", claim=claim)) == (1 if first == "review" else 0)
        if change == "cite_observation":
            assert len(read("evidence", claim=claim)) == (1 if first == "review" else 2)
        else:
            targets = {r["claim"] for r in read("sequence_features", revision="atlas-2")}
            assert (claim in targets) == (first == "edit")

    # Exact replays of an assessed annotation are harmless. A new location,
    # category or target changes the assertion, even with identical citations.
    new("review-label")
    propose("review-label", "record_review", dict(review, slug="review-label", claim="missing-label"))
    merge("review-label")
    new("annotate")
    annotation = dict(claim="missing-label", revision="atlas-1", category="metadata", locator="feature=F1")
    propose("annotate", "record_annotation", annotation)
    for changed in (dict(revision="atlas-2"), dict(category="label"), dict(locator="feature=F2")):
        propose("annotate", "record_annotation", dict(annotation, **changed), "reviewed")
    load("annotate-bulk", [{"edge": "Annotates", "from": "missing-label", "to": "atlas-2",
                            "data": dict(category="metadata", locator="feature=F1")}], "reviewed")
    propose("annotate", "revise_claim", dict(slug="new-label", previous="missing-label",
            observation="blank", statement="Check the label on the second version.", reason="Different target"))
    propose("annotate", "record_annotation", dict(annotation, claim="new-label", revision="atlas-2"))
    merge("annotate")
    assert not read("reviews", claim="new-label")
    assert {r["claim"] for r in read("sequence_features", revision="atlas-2")} == {"bulk-sparse", "new-label"}

    for branch, src, dst in (("source-a", "catalog", "standard"), ("source-b", "standard", "catalog")):
        new(branch)
        raw(branch, "record_derivation", output=src, input=dst)
        assert check(branch)["dry_run"]
    merge("source-a")
    check("source-b", "cycle")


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
        if i == 3:
            write("record_measurement", observation=obs, quantity="width",
                  value=value, unit=unit, comparator="approx", ok=False)
        write("record_measurement", observation=obs, quantity="width",
              value=value, unit=unit, **extra)
        write("link_measured_sample", observation=obs, sample="reserve")
    write("link_measured_sample", observation="width-0", sample="slides", ok=False)
    result = run(env, "query", "sample_measurements", *writer, "--json",
                 "--params", json.dumps(dict(sample="reserve")))
    rows = sorted(result["rows"], key=lambda r: r["observation"])
    assert len(rows) == len(readings)
    for i, (finding, value, unit, extra) in enumerate(readings):
        assert rows[i] == dict(observation=f"width-{i}", experiment="scale", quantity="width",
                               finding=finding, value=value, unit=unit, source="archive/repeat/v1/repeat.csv",
                               locator=f"row={10+i}", **extra)
    check_measurement_view(env, result)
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

    def transfer(head, destination="slides", amount=1, unit="slides", error=None,
                 source="reserve", identity="return"):
        args = [sys.executable, str(BIOLOGY / "client/transfer.py"), *writer,
                "--if-commit", head, "--id", identity, "--source", source,
                "--destination", destination, "--amount", str(amount), "--unit", unit,
                "--person", "lee", "--occurred", bad["occurred"], "--reason", "Return"]
        result = subprocess.run(args, capture_output=True, text=True, env=env, timeout=120)
        if error:
            assert result.returncode and error in result.stderr, result
        else:
            assert result.returncode == 0, result.stderr
            return json.loads(result.stdout)["commit"]["graph_commit_id"]

    for destination in ("reserve", "weighed", "unrelated"):
        transfer(commit, destination=destination, error="distinct lots")
    transfer(commit, unit="mg", error="matching stock unit")
    transfer(commit, amount=0, error="positive I64")
    transfer(commit, amount=3, error="Insufficient")
    assert inventory()["graph_commit_id"] == commit
    posted = transfer(commit)
    transfer(commit, error="Inventory changed")
    transfer(posted, error="already recorded")
    after = inventory()
    assert after["graph_commit_id"] == posted
    assert [(r["sample"], r["balance"]) for r in after["rows"]] == [("reserve", 1), ("slides", 2)]
    assert [(r["debit"], r["credit"]) for r in read("stock_transfers")] == [
        ("return/debit", "return/credit"), ("sent", "arrived")
    ]
    # A double rounds the first source up and the second one down.
    for lot, delta in (("up", 2**53+3), ("down", 2**53+1), ("full", 2**63-2)):
        write("record_sample", slug=lot, material="glass", unit="slides", container="box")
        write("record_stock_event", slug=lot, sample=lot, delta=delta, reason="Opening count",
              occurred=bad["occurred"], person="lee")
    head = inventory()["graph_commit_id"]
    transfer(head, source="up", amount=2**53+4, identity="over", error="Insufficient")
    head = transfer(head, source="down", amount=2**53+1, identity="all")
    head = transfer(head, source="up", destination="full", identity="fits")
    transfer(head, source="up", destination="full", identity="limit", error="exceed I64")
    assert sum(r["delta"] for r in read("stock_history", sample="full")) == 2**63-1
    assert sum(r["delta"] for r in read("stock_history", sample="down")) == 0
    assert inventory()["graph_commit_id"] == head


def check_measurement_view(env, result):
    def convert(unit, data):
        args = [sys.executable, str(BIOLOGY / "client/measurement_view.py"),
                "--quantity", "width", "--unit", unit]
        return subprocess.run(args, input=json.dumps(data), capture_output=True, text=True, env=env, timeout=30)

    projected = convert("um", result)
    assert projected.returncode == 0, projected.stderr
    data = json.loads(projected.stdout)
    assert data["graph_commit_id"] == result["graph_commit_id"]
    values = {r["observation"]: r.pop("converted") for r in data["rows"]}
    assert data["rows"] == result["rows"]
    assert [float(values[f"width-{i}"]["value"]) for i in range(4)] == [1250, 1250, 1250, 1500]
    assert float(values["width-0"]["standard_uncertainty"]) == 5
    assert "standard_uncertainty" not in values["width-1"]
    assert float(values["width-2"]["standard_uncertainty"]) == 0
    assert values["width-3"]["comparator"] == "lt"
    for unit in ("mg", "px", "unknown"):
        refusal = convert(unit, result)
        assert refusal.returncode and not refusal.stdout
    invalid = dict(result, rows=result["rows"] + [dict(result["rows"][0], standard_uncertainty=-1)])
    refusal = convert("mm", invalid)
    assert refusal.returncode and not refusal.stdout and "invalid standard_uncertainty" in refusal.stderr


def agent_ops_journey(env):
    """An executor claims an occurrence on main, and a second claim is refused. The tuning
    agent proposes a revision on its own branch and cannot run a run or merge; main keeps
    the old instructions, and runs written on main meanwhile survive the merge that makes
    the new revision the one agents run."""
    def scope(actor):
        return ("--target", target(actor), "--graph", "agents")

    def mutate(actor, query, params, *extra, ok=True):
        return run(env, "mutate", query, *scope(actor), *extra, "--params", json.dumps(params), "--json", ok=ok)

    def rows(query, *extra, params=None):
        return run(env, "query", query, *scope("act-reader"), "--params", json.dumps(params or {}),
                   *extra, "--json")["rows"]

    def refused_by_card(result):
        assert "@card violation" in result.stdout + result.stderr, (result.stdout, result.stderr)

    verdicts = {(row["revision"], row["verdict"]): row["judgments"]
                for row in rows("revision_scorecard", params={"workflow": "wf-review-pr"})}
    assert verdicts == {(1, "fail"): 5, (1, "pass"): 7, (2, "fail"): 1, (2, "pass"): 7}, verdicts

    executor, agent, writer = "act-executor", "act-agent", "act-writer"
    claim = {"slug": "wf-triage-support@2026-11-23T10", "revision": "wf-triage-support-r1", "agent": "agent-desk",
             "trigger": "trg-support-hourly", "now": "2026-11-23T10:00:00.000Z",
             "next_due_at": "2026-11-23T11:00:00.000Z"}
    refused(mutate(agent, "start_run", claim, ok=False))
    mutate(executor, "start_run", claim)
    refused_by_card(mutate(executor, "start_run", {**claim, "next_due_at": "2026-11-23T12:00:00.000Z"}, ok=False))
    due = {row["workflow"]: row["due_at"] for row in rows("due_workflows", params={"as_of": "2026-11-23T12:00:00.000Z"})}
    assert due["wf-triage-support"].startswith("2026-11-23T11:00"), due

    run(env, "branch", "create", "tune-wf-review-pr-r3", *scope(agent), "--json")
    branch = ("--branch", "tune-wf-review-pr-r3")
    mutate(agent, "propose_revision", {
        "slug": "wf-review-pr-r3", "workflow": "wf-review-pr", "previous": "wf-review-pr-r2", "agent": "agent-tuner",
        "number": 3, "instructions": "Revision 2, and no point about a name the linter accepts.",
        "rationale": "Pull request 412.", "now": "2026-11-24T07:10:00.000Z"}, *branch)
    mutate(agent, "cite_evaluation", {"revision": "wf-review-pr-r3",
                                      "evaluation": "wf-review-pr@pr-412/crit-review-no-style-nits"}, *branch)
    assert [row["revision"] for row in rows("proposed_revisions", *branch)] == ["wf-review-pr-r3"]
    assert rows("proposed_revisions") == []
    refused(run(env, "branch", "merge", "tune-wf-review-pr-r3", "--into", "main", *scope(agent), "--json", ok=False))
    refused(run(env, "branch", "merge", "tune-wf-review-pr-r3", "--into", "main", *scope(executor), "--json", ok=False))

    # main moves on while the proposal waits.
    mutate(executor, "finish_run", {"slug": claim["slug"], "status": "succeeded", "summary": "Routed 2 emails.",
                                    "now": "2026-11-23T10:02:00.000Z", "covered_from": "2026-11-23T09:00:00.000Z",
                                    "covered_through": "2026-11-23T10:00:00.000Z"})
    mutate(writer, "activate_revision", {"revision": "wf-review-pr-r3", "previous": "wf-review-pr-r2",
                                         "note": "Agreed.", "now": "2026-11-24T09:00:00.000Z"}, *branch)
    assert rows("active_revision", params={"workflow": "wf-review-pr"})[0]["number"] == 2, "main moved before the merge"
    run(env, "branch", "merge", "tune-wf-review-pr-r3", "--into", "main", *scope(writer), "--json")
    run(env, "branch", "delete", "tune-wf-review-pr-r3", *scope(writer), "--yes", "--json")
    assert rows("active_revision", params={"workflow": "wf-review-pr"})[0]["number"] == 3
    assert rows("workflows_with_several_active_revisions") == [] and rows("workflows_without_active_revision") == []
    assert rows("last_covered", params={"workflow": "wf-triage-support"})[0]["covered_through"].startswith(
        "2026-11-23T10:00"), "the merge lost a run written on main"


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


# The website and cookbook README share these sections (see AGENTS.md).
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
    # Check any operation mentioned with a CLI verb, including inline guidance.
    # AGENTS.md is a link to CLAUDE.md, which a checkout without symlinks does not follow.
    guide = (ROOT / folder / "CLAUDE.md").read_text()
    for source, text in ((where, (ROOT / folder / "README.md").read_text()), (f"{folder}/CLAUDE.md", guide)):
        for verb, name in INVOCATION.findall(text):
            assert name in queries, f"{source}: `omnigraph {verb} {name}` names no stored query in queries/*.gq"
            assert queries[name] == (verb == "mutate"), \
                f"{source}: {name} {'writes' if queries[name] else 'reads'}, so `omnigraph {verb} {name}` cannot run it"
    assert any(verb == "mutate" for verb, _ in INVOCATION.findall(guide)), \
        f"{folder}/CLAUDE.md: show how to use a stored mutation for a real change"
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


def check_sites(selected):
    check_release_docs(selected)
    if "research" in selected or "biology-rd" in selected:
        check_research_sources()
    sites = {folder: check_site(folder) for folder in selected}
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
