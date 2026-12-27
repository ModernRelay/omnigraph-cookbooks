"""Post a counted transfer on main against an inventory commit reviewed by the writer."""

import argparse
import json
import os
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("target", "graph", "if-commit", "id", "source", "destination", "unit",
                 "person", "occurred", "reason"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--amount", type=int, required=True)
    args = parser.parse_args()
    if not args.id.strip() or not args.unit.strip() or not 0 < args.amount < 2**63:
        parser.error("Supply a transfer ID, a stock unit and a positive I64 count")

    cli = os.getenv("OMNIGRAPH_BIN", "omnigraph")
    scope = ["--target", args.target, "--graph", args.graph, "--json"]

    def read(name, **params):
        result = json.loads(subprocess.check_output(
            [cli, "query", name, *scope, "--branch", "main", "--params", json.dumps(params)],
            timeout=120,
        ))
        if result["graph_commit_id"] != args.if_commit:
            parser.error("Inventory changed. Review the current commit before posting.")
        return result["rows"]

    debit, credit = args.id + "/debit", args.id + "/credit"
    if read("stock_events", ids=[debit, credit]):
        parser.error("Event ID already recorded. Inspect stock_history and stock_transfers.")
    destinations = read("transfer_destinations", sample=args.source)
    if not any(r["destination"] == args.destination and r["unit"] == args.unit for r in destinations):
        parser.error("Choose distinct lots of the same material and matching stock unit")
    # inventory's floating-point sum can round even a single I64 event.
    def balance(sample):
        return sum(row["delta"] for row in read("stock_history", sample=sample))

    if balance(args.source) < args.amount:
        parser.error("Insufficient recorded stock")
    if balance(args.destination) + args.amount >= 2**63:
        parser.error("Destination balance would exceed I64")

    params = dict(debit=debit, credit=credit, source=args.source, destination=args.destination,
                  outgoing=-args.amount, incoming=args.amount, reason=args.reason,
                  occurred=args.occurred, person=args.person)
    # Forward the original receipt. Never retry an uncertain write.
    raise SystemExit(subprocess.call(
        [cli, "mutate", "record_transfer", *scope, "--branch", "main",
         "--if-commit", args.if_commit, "--params", json.dumps(params)],
        timeout=120,
    ))


if __name__ == "__main__":
    main()
