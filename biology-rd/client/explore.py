"""Export a read-only evidence explorer from one Biology R&D graph commit."""

import argparse
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
READS = {
    "explorer.gq": ("findings", "corrections", "citations", "reported_claims", "judgments",
                    "review_checks", "decisions", "revisions"),
    "study.gq": ("observed_units", "group_observations", "study_comparisons"),
    "hypotheses.gq": ("hypothesis_evidence",),
    "sequences.gq": ("sequence_features",),
}


def snapshot(target, graph, branch):
    args = ["--target", target, "--json"]
    if graph:
        args += ["--graph", graph]
    data = {}
    for file, names in READS.items():
        for name in names:
            scope = ["--snapshot", data["commit"]] if data else ["--branch", branch]
            if not graph:
                scope += ["--query", str(HERE.parent / "queries" / file)]
            result = subprocess.check_output(
                [os.getenv("OMNIGRAPH_BIN", "omnigraph"), "query", name, *args, *scope],
                timeout=120,
            )
            result = json.loads(result)
            commit = result["graph_commit_id"]
            if not commit or data.setdefault("commit", commit) != commit:
                raise ValueError("Cannot combine reads from different graph commits")
            data[name] = result["rows"]
    reviews = {r["review"]: r for r in data["judgments"]}
    for row in data.pop("hypothesis_evidence"):
        reviews[row["review"]].update({k: row[k] for k in ("hypothesis", "explanation", "stance")})
    for row in data.pop("review_checks"):
        reviews[row.pop("review")].setdefault("checks", []).append(row)
    # Keep the evidence once. Several memberships must not multiply findings.
    findings = {o["observation"]: o for o in data["findings"]}
    for row in data.pop("observed_units"):
        findings[row["observation"]].update(namespace=row["namespace"], source_id=row["source_id"])
    for name in ("group_observations", "study_comparisons"):
        for row in data.pop(name):
            group = {key: row[key] for key in ("factor", "level", "group_id", "side") if key in row}
            findings[row["observation"]].setdefault("groups", []).append(group)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    parser.add_argument("--graph", help="Graph ID for a served target. Omit for a direct local graph.")
    parser.add_argument("--branch", default="main")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = snapshot(args.target, args.graph, args.branch)
    payload = json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")
    template = (HERE / "explorer.html").read_text(encoding="utf-8")
    with args.output.open("x", encoding="utf-8") as output:
        output.write(template.replace("<!--DATA-->", payload))


if __name__ == "__main__":
    main()
