"""Propose lab records on a branch or check a proposal against main."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from graphlib import TopologicalSorter
from pathlib import Path


# These writes pass properties under their stored names. Other changes
# are checked in the branch history before publication.
RECORDS = {
    "record_artifact": ("Artifact",),
    "record_document": ("Artifact", "Document"),
    "link_amendment": ("Amends",),
    "record_observation": ("Observation",),
    "correct_observation": ("Observation", "Corrects"),
    "record_measurement": ("Reading",),
    "record_claim": ("Claim",),
    "revise_claim": ("Claim", "Revises"),
    "record_review": ("Review",),
    "record_decision": ("Decision",),
    "register_biological_record": ("BiologicalRecord",),
    "record_edition": ("RecordEdition",),
    "record_mapping": ("RecordMapping", "TargetsRecord"),
    "record_sequence_revision": ("SequenceRevision",),
    "record_group": ("GroupOf",),
}
SINGLE = {"GroupOf", "TargetsRecord", "Corrects", "Revises", "Amends"}
CLAIM_LINKS = {"Cites": (), "Annotates": ("category", "locator")}
EVIDENCE = {"Claim", "Assesses", *CLAIM_LINKS}
LINEAGE = {"Corrects", "Revises", "Amends", "DerivedFrom"}


def instant(value):
    # The CLI exports UTC without a suffix. A source can supply an offset.
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return stamp if stamp.tzinfo else stamp.replace(tzinfo=timezone.utc)


def preserve(old, new, label, *, frozen=False):
    """Enrichment is the union of compatible fields. Null is an explicit value."""
    for field, value in old.items():
        if value is None or new.setdefault(field, value) == value:
            continue
        if field in ("observed_at", "authored_at", "available_at", "occurred"):
            if isinstance(new[field], str) and instant(new[field]) == instant(value):
                continue
        raise ValueError(f"{label} would replace {field}. Use a fresh revision.")
    if frozen and any(value != old.get(key) for key, value in new.items()):
        raise ValueError(f"{label} is reviewed. Use a fresh revision.")


def claim_link(kind, claim, target, data):
    return (kind, claim, target, *(data[key] for key in CLAIM_LINKS[kind]))


class Records:
    def __init__(self, rows):
        self.data = {}
        self.reviewed = set()
        self.links = set()
        self.lineage = set()
        for row in rows:
            kind = row.get("type") or row["edge"]
            if kind == "Assesses":
                self.reviewed.add(row["to"])
            elif kind in CLAIM_LINKS:
                self.links.add(claim_link(kind, row["from"], row["to"], row.get("data", {})))
            elif kind in LINEAGE:
                self.lineage.add((kind, row["from"], row["to"]))
            if kind in SINGLE:
                self.data[kind, row["from"]] = row["data"]
            elif "type" in row and "slug" in row["data"]:
                self.data[kind, row["data"]["slug"]] = row["data"]

    def enrich(self, kind, slug, data):
        known = self.data.get((kind, slug), {})
        preserve(known, data, f"{kind} {slug}", frozen=kind == "Claim" and slug in self.reviewed)

    def check_link(self, link):
        claim = link[1]
        if claim in self.reviewed and link not in self.links:
            raise ValueError(f"Claim {claim} is reviewed. Change citations or targets on a fresh revision.")

    def prepare(self, row):
        if row.get("edge") in CLAIM_LINKS:
            self.check_link(claim_link(row["edge"], row["from"], row["to"], row.get("data", {})))
        elif row.get("edge") in SINGLE:
            self.enrich(row["edge"], row["from"], row.setdefault("data", {}))
        elif "type" in row and "slug" in row["data"]:
            self.enrich(row["type"], row["data"]["slug"], row["data"])

    def check_against(self, other):
        for link in other.links - self.links:
            self.check_link(link)
        for claim in self.reviewed:
            # A missing field on the other side adds nothing to this review.
            self.enrich("Claim", claim, other.data.get(("Claim", claim), {}).copy())


def check_history(steps):
    """Walk backwards and flag a review if its basis changed in a later commit."""
    later = set()
    for changes in steps:
        touched = set()
        for change in changes:
            kind = change["type"]["name"]
            label = f"{kind} {change['id']}"
            if kind == "StockEvent":
                raise ValueError("Post physical stock changes on main against a reviewed count.")
            if change["op"] == "delete":
                raise ValueError(f"{label} removed. Use an additive proposal.")
            after = change["after"]
            if change["op"] == "update":
                before = change["before"]
                if before.get("endpoints") != after.get("endpoints"):
                    raise ValueError(f"{label} changes endpoints")
                # A committed image is complete. A missing field here is a loss.
                if any(v is not None and v != after["properties"].get(k)
                       for k, v in before["properties"].items()):
                    raise ValueError(f"{label} changes a known field. Use a fresh revision.")
            if kind == "Claim":
                touched.add(change["id"])
            elif kind in CLAIM_LINKS:
                touched.add(after["endpoints"]["from"])
            elif kind == "Assesses" and after["endpoints"]["to"] in later:
                raise ValueError(f"{label} predates a claim, citation or annotation change. Use a fresh revision.")
        later.update(touched)


class Graph:
    def __init__(self, args):
        self.branch = args.branch
        self.scope = ["--target", args.target, "--graph", args.graph]
        self.cli = os.getenv("OMNIGRAPH_BIN", "omnigraph")

    def run(self, *args):
        result = subprocess.run([self.cli, *args, *self.scope], capture_output=True,
                                text=True, timeout=120)
        if result.returncode:
            sys.stderr.write(result.stderr)
            sys.stderr.write(result.stdout)
            raise SystemExit(result.returncode)
        return result.stdout

    def call(self, *args):
        return json.loads(self.run(*args, "--json"))

    def head(self, branch):
        return self.call("commit", "list", "--branch", branch, "--limit", "1")["commits"][0]["graph_commit_id"]

    def read(self, branch, types):
        flags = [arg for kind in sorted(types) for arg in ("--type", kind)]
        lines = self.run("export", "--branch", branch, *flags).splitlines()
        return Records(map(json.loads, lines))

    def resolve_slug(self, name, params, head):
        """Resolve assigned IDs first. New sources and source slots have deterministic defaults."""
        def rows(query, **keys):
            return self.call("query", query, "--snapshot", head, "--params", json.dumps(keys))["rows"]

        if name in ("record_artifact", "record_document"):
            uri = params["uri"]
            known = rows("artifact_by_uri", uri=uri)
            params["slug"] = known[0]["artifact"] if known else uri
        elif name in ("record_observation", "correct_observation"):
            experiment, artifact, locator = (params[k] for k in ("experiment", "artifact", "locator"))
            known = [r["observation"] for r in rows("observations", experiment=experiment)
                     if r["artifact"] == artifact and r["locator"] == locator]
            if len(known) > 1:
                raise ValueError("Several findings share this locator. Supply the verified observation ID.")
            params["slug"] = known[0] if known else json.dumps(
                ["Observation", experiment, artifact, locator], ensure_ascii=False, separators=(",", ":"))

    def write(self, name, params):
        head = self.head(self.branch)
        if "slug" not in params:
            self.resolve_slug(name, params, head)
        kinds = RECORDS.get(name, ())
        link = None
        if name in ("record_claim", "revise_claim", "cite_observation"):
            claim = params["claim" if name == "cite_observation" else "slug"]
            link = claim_link("Cites", claim, params["observation"], params)
        elif name == "record_annotation":
            link = claim_link("Annotates", params["claim"], params["revision"], params)
        if kinds or link:
            known = self.read(self.branch, set(kinds) | (EVIDENCE if link else set()))
            for kind in kinds:
                # A frozen claim's properties do not include the query's other parameters.
                if kind == "Claim":
                    data = {k: params[k] for k in ("slug", "statement", "outcome") if k in params}
                    known.enrich(kind, params["slug"], data)
                    params.update(data)
                elif kind == "Reading":
                    known.enrich(kind, params["observation"], params)
                    params.pop("slug", None)
                else:
                    known.enrich(kind, params["slug"], params)
            if link:
                known.check_link(link)
        return self.call("mutate", name, "--params", json.dumps(params), "--branch", self.branch,
                         "--if-commit", head)

    def load(self, path):
        # The load command lacks a commit precondition. Always fork a new
        # proposal from the exact baseline and check its parent afterwards.
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        if not rows:
            raise ValueError("Empty proposal")
        types = {row.get("type") or row["edge"] for row in rows}
        base = self.head("main")
        known = self.read("main", types | (EVIDENCE if types & EVIDENCE else set()))
        for row in rows:
            known.prepare(row)
        if base != self.head("main"):
            raise ValueError("Baseline moved while reading. Start a new review.")
        with tempfile.TemporaryDirectory() as directory:
            data = Path(directory) / "proposal.jsonl"
            data.write_text("".join(json.dumps(row) + "\n" for row in rows))
            self.call("branch", "create", self.branch, "--from-commit", base)
            receipt = self.call("load", "--branch", self.branch, "--data", str(data), "--mode", "merge")
        if receipt["commit"]["parent_commit_id"] != base:
            print(json.dumps(receipt), file=sys.stderr)
            raise ValueError("Concurrent proposal write. Inspect the branch and do not merge.")
        return receipt

    def steps(self, source, base):
        while source != base:
            step = self.call("commit", "changes", source)
            cause = step["cause"]
            if cause.get("merged_parent_commit_id") or not cause.get("parent_commit_id"):
                raise ValueError("Use a linear proposal branch from main for review.")
            yield step["changes"]
            source = cause["parent_commit_id"]

    def check(self):
        def heads():
            return self.call("branch", "merge-base", self.branch, "--into", "main")

        pair = heads()
        check_history(self.steps(pair["source_commit_id"], pair["merge_base"]["graph_commit_id"]))
        target = self.read("main", EVIDENCE | LINEAGE)
        proposal = self.read(self.branch, EVIDENCE | LINEAGE)
        proposal.check_against(target)
        target.check_against(proposal)
        # Net additions compose by union. Keep unrelated ID spaces separate.
        graph = TopologicalSorter()
        for kind, src, dst in target.lineage | proposal.lineage:
            graph.add((kind, src), (kind, dst))
        graph.prepare()
        for query in ("invalid_groups", "misplaced_observations", "incomplete_comparisons",
                      "invalid_sequence_versions"):
            if self.call("query", query, "--snapshot", pair["source_commit_id"])["rows"]:
                raise ValueError(f"Resolve {query} on the proposal before review")
        result = self.call("branch", "merge", self.branch, "--into", "main", "--dry-run")
        if pair != heads() or result["outcome"] not in ("merged", "fast_forward", "up_to_date"):
            raise ValueError("Merge conflict or branch moved. Inspect both heads before review.")
        return {**result, "source_commit_id": pair["source_commit_id"],
                "target_commit_id": pair["target_commit_id"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--graph", required=True)
    parser.add_argument("--branch", required=True)
    commands = parser.add_subparsers(dest="operation", required=True)
    write = commands.add_parser("write", help="Use a stored write on an existing proposal")
    write.add_argument("name")
    write.add_argument("--params", type=json.loads, required=True)
    commands.add_parser("import", help="Enrich a new branch from main").add_argument("path", type=Path)
    commands.add_parser("check", help="Check both heads without publishing")
    args = parser.parse_args()
    if not args.branch.strip() or args.branch.strip() == "main":
        parser.error("Name an unprotected proposal branch")
    graph = Graph(args)
    try:
        if args.operation == "write":
            result = graph.write(args.name, args.params)
        elif args.operation == "import":
            result = graph.load(args.path)
        else:
            result = graph.check()
    except (KeyError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
