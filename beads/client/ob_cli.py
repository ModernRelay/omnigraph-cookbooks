"""ob: a dependency-aware issue tracker for coding agents, built on Omnigraph.

ob speaks the beads (`bd`) workflow: create work, link dependencies, ask for
ready work, claim it, close it. The graph lives in Omnigraph; ob is a thin
client over the `omnigraph` CLI and needs nothing beyond the Python standard
library. Every command publishes at most one graph commit.

Run `ob --help`, or `ob onboard` for the agent instructions.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

# tempfile, shutil, secrets, random and threading are imported where used:
# ob runs once per agent action, and on Python 3.14 those imports alone cost
# about as much as the Omnigraph call they wrap.

HERE = Path(os.path.realpath(__file__)).parent
BUNDLE = HERE.parent  # the cookbook: schema.pg, queries/, cluster.yaml
SCHEMA = BUNDLE / "schema.pg"
QUERY_DIR = BUNDLE / "queries"
CONFIG_DIR = ".ob"
CONFIG_FILE = "config.json"
EMBED_DIM = 1536
ID_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"  # Crockford base32, lowercase

KINDS = ["bug", "feature", "task", "epic", "chore", "decision", "spike", "story", "milestone"]
STATUSES = ["open", "in_progress", "deferred", "closed"]
OPEN_STATUSES = ["open", "in_progress", "deferred"]
# The fields the CAS edit writes back. ob has no flag for the lease; `ob update`
# carries it so that moving an issue out of in_progress can clear it.
EDITABLE = [
    "title", "description", "design", "acceptance", "notes", "kind", "status", "priority",
    "labels", "assignee", "defer_until", "due_at", "external_ref", "metadata", "lease_expires_at",
]
# `ob dep add --type` spelling -> (link mutation suffix, schema edge name).
LINK_TYPES = {
    "blocks": ("blocks", "BlockedBy"),
    "parent": ("parent", "ChildOf"),
    "parent-child": ("parent", "ChildOf"),
    "related": ("related", "RelatesTo"),
    "relates-to": ("related", "RelatesTo"),
    "discovered-from": ("discovered_from", "DiscoveredFrom"),
    "duplicates": ("duplicates", "Duplicates"),
    "supersedes": ("supersedes", "Supersedes"),
}
EDGE_LABELS = {
    "BlockedBy": ("depends on", "blocks"),
    "ChildOf": ("parent", "child"),
    "RelatesTo": ("related", "related"),
    "DiscoveredFrom": ("discovered from", "led to"),
    "Duplicates": ("duplicates", "duplicated by"),
    "Supersedes": ("supersedes", "superseded by"),
}
ICONS = {"open": "○", "in_progress": "◐", "deferred": "❄", "closed": "✓", "blocked": "●"}

# Every failed `omnigraph` command reports a disposition whose `effects` say
# whether it changed anything. A write that loses the race for the branch head
# is refused with `effects: none` and a `read_set_conflict`; every ob write
# re-checks its own condition, so rerunning it against fresh state is safe.
# A command refused before it started (busy, or the server unreachable) is sent
# again too. A write with `effects: unknown` (a timeout, a dropped connection, a
# 502/503/504) is different: it may have landed, so ob reads before deciding,
# or stops and says so; it never resends one blindly.
CONFLICT_RETRIES = 24
CONFLICT_BACKOFF_MAX = 0.4
TRANSPORT_RETRIES = 5
# The CLI's exit codes for data commands: 2 is partial or unknown effects, 64
# a refused command line and 75 busy (`action: retry`).
EXIT_UNKNOWN, EXIT_USAGE, EXIT_BUSY = 2, 64, 75
# Each command on a server target briefly takes a lock in the operator
# configuration's credential state, and a concurrent command that finds it
# held is refused at once, before it sends anything. The refusal has no
# `code`, so ob knows it by its message.
LOCKED_CONFIG = "could not lock operator configuration"
# Settings of Omnigraph 0.13 that served mode no longer reads.
RETIRED_ENV = {
    "OB_SERVER": "OB_TARGET, the name of a server target in the operator configuration",
    "OB_TOKEN": "the token source of that target (ob never handles tokens)",
}
# Readiness follows parent links up to eight levels (queries/issues.gq), so ob
# refuses a parent link that would make a hierarchy deeper than that.
MAX_DEPTH = 8
# Hop bound of `reaches`, `upstream` and the frontier queries.
WALK_HOPS = 32


class ObError(Exception):
    def __init__(self, message: str, payload: dict | None = None):
        super().__init__(message)
        self.payload = payload or {}


class KeyConflict(ObError):
    pass


class Conflict(ObError):
    pass


class UnknownOutcome(ObError):
    """A write was sent but no answer came back, so it may have landed."""


class Transient(ObError):
    """Refused before it started (busy, or no server reached); sending it
    again may succeed."""


class Contended(ObError):
    """Refused before it started because another CLI run held the operator
    configuration's lock; it is free again within milliseconds."""


# ---------------------------------------------------------------------------
# Time, ids and small helpers


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


DURATION = re.compile(r"^(\d+)([smhdw])$")


def parse_when(text: str | None) -> str | None:
    """A duration from now (30m, 2h, 3d, 1w) or an ISO date or datetime."""
    if text is None or text in ("", "none", "null"):
        return None
    m = DURATION.match(text.strip())
    if m:
        unit = {"s": "seconds", "m": "minutes", "h": "hours", "d": "days", "w": "weeks"}[m.group(2)]
        return iso(now() + dt.timedelta(**{unit: int(m.group(1))}))
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ObError(f"not a duration or ISO time: {text!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return iso(parsed)


def as_param_time(value: str) -> str:
    """Query results print DateTime without a zone; parameters take UTC with Z."""
    return value if value.endswith("Z") else value + "Z"


def check_json(text: str) -> str:
    try:
        json.loads(text)
    except json.JSONDecodeError as exc:
        raise ObError(f"--metadata is invalid JSON: {exc}") from exc
    return text


def new_id(prefix: str, length: int = 6) -> str:
    import secrets

    return f"{prefix}-" + "".join(secrets.choice(ID_ALPHABET) for _ in range(length))


def memory_key(text: str, words: int = 5) -> str:
    """A readable key that differs whenever the text does: the first words
    plus a short hash, so two memories that start alike never share a key and
    remembering the same text twice stays one memory."""
    import hashlib

    tokens = re.findall(r"[a-z0-9]+", text.lower())[:words]
    return "-".join([*tokens, hashlib.sha256(text.strip().encode()).hexdigest()[:6]])


def strip_row(row: dict) -> dict:
    """Turn `i.slug` style columns into `slug`; aliases are kept as written."""
    out = {}
    for key, value in row.items():
        out[key.split(".", 1)[1] if "." in key else key] = value
    return out


def split_csv(values: list[str] | None) -> list[str]:
    out: list[str] = []
    for value in values or []:
        out.extend(v.strip() for v in value.split(",") if v.strip())
    return out


# ---------------------------------------------------------------------------
# Configuration


def find_config_dir(start: Path) -> Path | None:
    env = os.environ.get("OB_DIR")
    if env:
        return Path(env).resolve()
    for directory in [start, *start.parents]:
        candidate = directory / CONFIG_DIR
        if (candidate / CONFIG_FILE).is_file():
            return candidate
    return None


def refuse_retired_settings() -> None:
    """Omnigraph reaches a server only through a registered target, so the
    old server URL and token settings would be silently wrong; refuse them."""
    found = [name for name in RETIRED_ENV if os.environ.get(name)]
    if found:
        raise ObError("; ".join(f"{name} is no longer read: use {RETIRED_ENV[name]}" for name in found)
                      + ". Unset " + " and ".join(found) + " (see the beads README)")


def load_config(args) -> tuple[Path | None, dict]:
    refuse_retired_settings()
    cfg_dir = Path(args.dir).resolve() if args.dir else find_config_dir(Path.cwd())
    cfg: dict = {}
    if cfg_dir and (cfg_dir / CONFIG_FILE).is_file():
        cfg = json.loads((cfg_dir / CONFIG_FILE).read_text())
        if cfg.get("store"):
            cfg["store"] = local_store(cfg["store"], cfg_dir)
    if "server" in cfg:
        raise ObError(f'{cfg_dir / CONFIG_FILE} names a "server", which Omnigraph no longer accepts: '
                      "register the server as a target in the operator configuration, then replace "
                      '"server" with "target": "<name>" in that file, or set OB_TARGET')
    if os.environ.get("OB_STORE"):
        cfg = {**cfg, "store": local_store(os.environ["OB_STORE"], Path.cwd())}
        cfg.pop("target", None)
    if os.environ.get("OB_TARGET"):
        cfg = {**cfg, "target": os.environ["OB_TARGET"]}
        cfg.pop("store", None)
    if cfg.get("target"):
        cfg["graph"] = os.environ.get("OB_GRAPH") or cfg.get("graph") or "beads"
    return cfg_dir, cfg


def local_store(store: str, base: Path) -> str:
    """A local graph as an absolute path: the CLI reads a bare name as the name
    of a registered target, and reaches s3:// or az:// only through a server."""
    if store.startswith("file://"):
        return store
    if "://" in store:
        raise ObError(f"{store}: Omnigraph reaches remote storage only through a server; serve the "
                      "graph and set OB_TARGET to its server target")
    return str((base / store).resolve())


def default_actor(cfg: dict) -> str:
    for candidate in (os.environ.get("OB_ACTOR"), cfg.get("actor")):
        if candidate:
            return candidate
    try:
        email = subprocess.run(
            ["git", "config", "user.email"], capture_output=True, text=True, timeout=2
        ).stdout.strip()
        if email:
            return email
    except (OSError, subprocess.SubprocessError):
        pass
    return os.environ.get("USER") or "unknown"


# ---------------------------------------------------------------------------
# The Omnigraph client


def omnigraph_binary() -> str:
    found = os.environ.get("OB_OMNIGRAPH")
    if found:
        return found
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(directory, "omnigraph")
        if os.access(candidate, os.X_OK):
            return candidate
    return "omnigraph"


def omnigraph_command() -> list[str]:
    """The CLI and its global flags: an explicit operator configuration file
    when OB_OPERATOR_CONFIG names one (otherwise the CLI finds its own, under
    OMNIGRAPH_HOME or ~/.omnigraph)."""
    operator = os.environ.get("OB_OPERATOR_CONFIG")
    return [omnigraph_binary(), *(["--operator-config", operator] if operator else [])]


def query_index() -> dict[str, Path]:
    index: dict[str, Path] = {}
    for path in sorted(QUERY_DIR.glob("*.gq")):
        for name in re.findall(r"^query\s+(\w+)\s*\(", path.read_text(), re.M):
            index[name] = path
    return index


class Graph:
    """One graph, addressed directly (a local `store`) or through a server
    (`target`, a server target in the operator configuration, and `graph`).

    Every operation goes through the `omnigraph` CLI. A server target owns its
    endpoint, TLS settings and token, so ob never sees a credential.
    """

    def __init__(self, cfg: dict, cfg_dir: Path | None, actor: str, branch: str | None):
        self.cmd = omnigraph_command()
        self.actor = actor
        self.branch = branch
        self.target = cfg.get("target")
        self.graph_id = cfg.get("graph") or "beads"
        self.store = None if self.target else cfg.get("store")
        self.embed = bool(cfg.get("embed"))
        self.queries = query_index()
        if not self.target and not self.store:
            raise ObError("no graph configured: run `ob init` (or set OB_DIR, OB_STORE or OB_TARGET)")

    # -- CLI transport ---------------------------------------------------
    def address(self) -> list[str]:
        if self.target:
            return ["--target", self.target, "--graph", self.graph_id]
        return ["--target", self.store]

    def _exec(self, argv: list[str], read: bool) -> dict:
        proc = subprocess.run([*self.cmd, *argv], capture_output=True, text=True)
        payload = _parse_json(proc.stdout) or _parse_json(proc.stderr)
        if proc.returncode == 0:
            if payload is None:
                raise ObError(f"omnigraph printed no JSON for {argv[0]}: {proc.stdout[:200]}")
            return payload
        fallback = proc.stderr.strip() or proc.stdout.strip() or f"omnigraph {argv[0]} failed"
        raise _classify(payload, proc.returncode, fallback, read)

    def _run(self, argv: list[str], read: bool, rerun_conflicts: bool = True) -> dict:
        """One command, sent again only while its failure says it had no effect:
        a lost race (when the command re-checks its own condition), a busy
        refusal, a locked operator configuration, or a request that never
        reached the server. A read is also sent again after a lost response."""
        import random

        conflicts = transients = 0
        conflict_delay, transient_delay = 0.005, 0.05
        while True:
            try:
                return self._exec(argv, read)
            except (Conflict, Contended) as exc:
                conflicts += 1
                if (isinstance(exc, Conflict) and not rerun_conflicts) or conflicts == CONFLICT_RETRIES:
                    raise
                time.sleep(conflict_delay + random.random() * conflict_delay)
                conflict_delay = min(conflict_delay * 2, CONFLICT_BACKOFF_MAX)
            except Transient as exc:
                transients += 1
                if transients == TRANSPORT_RETRIES:
                    raise ObError(str(exc), exc.payload) from None
                time.sleep(transient_delay + random.random() * transient_delay)
                transient_delay = min(transient_delay * 2, 2.0)

    def _source(self, name: str) -> list[str]:
        if self.target:
            return []  # a stored query on the server
        if name not in self.queries:
            raise ObError(f"unknown query {name}")
        return ["--query", str(self.queries[name])]

    def _direct_actor(self) -> list[str]:
        # A served write's actor is the one its target's token resolves to.
        return [] if self.target else ["--as", self.actor]

    # -- operations ------------------------------------------------------
    def _invoke(self, name: str, params: dict, mutation: bool) -> dict:
        argv = ["mutate" if mutation else "query", name, *self._source(name), *self.address(),
                "--params", json.dumps(params), "--json"]
        if self.branch:
            argv += ["--branch", self.branch]
        if mutation:
            argv += self._direct_actor()
        return self._run(argv, read=not mutation)

    def query(self, name: str, params: dict | None = None) -> list[dict]:
        return [strip_row(r) for r in self._invoke(name, params or {}, False).get("rows", [])]

    def mutate(self, name: str, params: dict) -> dict:
        return self._invoke(name, params, True)

    def load(self, rows: list[dict], mode: str) -> dict:
        import tempfile

        with tempfile.TemporaryDirectory(prefix="ob-") as scratch:
            path = Path(scratch) / "rows.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in rows))
            if self.embed:
                path = self._embed_file(path)
            argv = ["load", "--data", str(path), "--mode", mode, *self.address(), "--json"]
            if self.branch:
                argv += ["--branch", self.branch]
            return self._run(argv + self._direct_actor(), read=False)

    def changes(self) -> dict:
        """The whole change feed of the branch; the CLI follows every page."""
        argv = ["changes", "poll", *self.address(), "--start", "beginning", "--json"]
        if self.branch:
            argv += ["--branch", self.branch]
        return self._run(argv, read=True)

    def branch_op(self, action: str, name: str | None, base: str) -> dict:
        argv = ["branch", action, *([name] if name else []), *self.address(), "--json"]
        if action == "create":
            argv += ["--from", base]
        if action == "merge":
            argv += ["--into", base]
        if action == "delete":
            argv.append("--yes")  # in JSON mode the CLI deletes a served branch only with --yes
        return self._run(argv, read=action == "list", rerun_conflicts=False)

    def _embed_file(self, path: Path) -> Path:
        """Fill the declared embeddings with Omnigraph's offline pipeline."""
        spec = {
            "dimension": EMBED_DIM,
            "types": {
                "Issue": {"target": "embedding", "fields": ["title"]},
                "Memory": {"target": "embedding", "fields": ["body"]},
            },
        }
        spec_path = path.with_name("embed-spec.json")
        spec_path.write_text(json.dumps(spec))
        out = path.with_name(path.stem + ".embedded.jsonl")
        proc = subprocess.run(
            [*self.cmd, "embed", "--input", str(path), "--output", str(out), "--spec", str(spec_path)],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            raise ObError(f"embedding failed: {proc.stderr.strip() or proc.stdout.strip()}")
        return out

    def embed_text(self, slug: str, title: str) -> list[float] | None:
        if not self.embed:
            return None
        import tempfile

        with tempfile.TemporaryDirectory(prefix="ob-") as scratch:
            path = Path(scratch) / "one.jsonl"
            path.write_text(json.dumps({"type": "Issue", "data": {"slug": slug, "title": title}}) + "\n")
            row = json.loads(self._embed_file(path).read_text().splitlines()[0])
            return row["data"].get("embedding")

    def maintain(self, argv: list[str]) -> dict:
        """A maintenance command on the local store, sent once: these commands
        keep their own exit codes, and a retry is the caller's decision."""
        return self._exec([*argv, "--target", self.store, "--json"], read=False)

    def parallel(self, calls: list[tuple[str, dict]]) -> list[list[dict]]:
        """Run independent reads concurrently (each waits on I/O, not the GIL)."""
        import threading

        results: list = [None] * len(calls)

        def run(i: int, name: str, params: dict):
            try:
                results[i] = self.query(name, params)
            except BaseException as exc:  # re-raised on the calling thread
                results[i] = exc

        threads = [threading.Thread(target=run, args=(i, *call)) for i, call in enumerate(calls)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        for r in results:
            if isinstance(r, BaseException):
                raise r
        return results


def _classify(payload: dict | None, returncode: int, fallback: str, read: bool) -> ObError:
    """Turn a failed command into what ob may do next, from its disposition."""
    payload = payload or {}
    disposition = payload.get("disposition") or {}
    effects = disposition.get("effects")
    if effects is None and not read and returncode != EXIT_USAGE:
        effects = "unknown"  # an unclassified write failure may still have landed
    message = payload.get("error") or fallback
    if effects in ("unknown", "partial") or returncode == EXIT_UNKNOWN:
        return UnknownOutcome(message, payload)
    if payload.get("key_conflict"):
        return KeyConflict(message, payload)
    if payload.get("read_set_conflict"):
        return Conflict(message, payload)
    if effects == "none" and "code" not in payload and LOCKED_CONFIG in message:
        return Contended(message, payload)
    never_sent = payload.get("request_dispatched") is False and "http_status" not in payload
    busy = returncode == EXIT_BUSY or disposition.get("action") == "retry"
    # A read changes nothing, so a lost answer (a gateway status, or a transport
    # failure the CLI reports without a code) is safe to ask again.
    lost_read = read and (payload.get("http_status") in (502, 503, 504) or "code" not in payload)
    if busy or never_sent or lost_read:
        return Transient(message, payload)
    return ObError(message, payload)


def _parse_json(text: str) -> dict | None:
    """The JSON document in a CLI stream; diagnostic lines may come first."""
    text = text.strip()
    if not text:
        return None
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {"rows": value}
    except json.JSONDecodeError:
        start = text.find("\n{")
        if start >= 0:
            return _parse_json(text[start + 1:])
        return None


# ---------------------------------------------------------------------------
# Output


class Out:
    def __init__(self, as_json: bool):
        self.as_json = as_json

    def emit(self, data, human=None):
        if self.as_json:
            print(json.dumps(data, indent=2, default=str))
        elif human is not None:
            text = human() if callable(human) else human
            if text:
                print(text)


def issue_line(row: dict, status: str | None = None) -> str:
    status = status or row.get("status") or "open"
    icon = ICONS.get(status, "?")
    parts = [f"{icon} {row.get('slug', ''):<14}", f"P{row.get('priority', '?')}",
             f"{row.get('kind', ''):<9}", row.get("title", "")]
    if row.get("assignee"):
        parts.append(f"@{row['assignee']}")
    if row.get("labels"):
        parts.append("[" + ", ".join(row["labels"]) + "]")
    return "  ".join(str(p) for p in parts)


# ---------------------------------------------------------------------------
# Commands


def cmd_init(args, out: Out):
    base = Path(args.dir or os.environ.get("OB_DIR") or Path.cwd() / CONFIG_DIR).resolve()
    cfg_path = base / CONFIG_FILE
    refuse_retired_settings()
    if args.server:
        raise ObError("--server is no longer accepted: register the server as a target in the operator "
                      "configuration and run `ob init --target NAME`")
    if cfg_path.exists():
        raise ObError(f"already initialized: {cfg_path}")
    store = None if args.target else local_store(args.store or "graph.omni", base)
    base.mkdir(parents=True, exist_ok=True)
    # Resolve the default actor once, so later commands need not ask git.
    cfg: dict = {"prefix": args.prefix, "embed": bool(args.embed), "actor": args.actor or default_actor({})}
    if args.target:
        cfg.update({"target": args.target, "graph": args.graph})
        detail = f"served graph {args.graph} through target {args.target}"
    else:
        cfg["store"] = args.store or "graph.omni"
        proc = subprocess.run([*omnigraph_command(), "init", "--schema", str(SCHEMA), store],
                              capture_output=True, text=True)
        if proc.returncode != 0:
            raise ObError(f"omnigraph init failed: {proc.stderr.strip() or proc.stdout.strip()}")
        detail = f"local graph {store}"
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n")
    (base / ".gitignore").write_text("*.omni/\ntmp/\n")
    out.emit({"config": str(cfg_path), **cfg}, f"initialized ob ({detail}); prefix {args.prefix}-")


def _require_issue(g: Graph, slug: str) -> dict:
    rows = g.query("show", {"id": slug})
    if not rows:
        raise ObError(f"no issue {slug}")
    return rows[0]["i"]


def cmd_create(args, out: Out, g: Graph, cfg: dict):
    prefix = cfg.get("prefix", "ob")
    created = iso(now())
    labels = split_csv(args.labels)
    data = {
        "title": args.title,
        "kind": args.type,
        "status": "open",
        "priority": args.priority,
        "created_by": g.actor,
        "created_at": created,
        "updated_at": created,
    }
    for key, value in (("description", args.description), ("design", args.design),
                       ("acceptance", args.acceptance), ("notes", args.notes),
                       ("assignee", args.assignee), ("external_ref", args.external_ref)):
        if value:
            data[key] = value
    if labels:
        data["labels"] = labels
    if args.defer:
        data["defer_until"] = parse_when(args.defer)
    if args.due:
        data["due_at"] = parse_when(args.due)
    if args.metadata:
        data["metadata"] = check_json(args.metadata)
    edges = []
    for dep in split_csv(args.deps):
        kind, _, target = dep.rpartition(":")
        mutation, edge = LINK_TYPES.get(kind or "blocks", (None, None))
        if edge is None:
            raise ObError(f"unknown dependency type {kind!r}")
        edges.append((edge, target))
    if args.parent:
        edges.append(("ChildOf", args.parent))
    if args.discovered_from:
        edges.append(("DiscoveredFrom", args.discovered_from))
    # --parent and --deps parent:<id> are the same link, so one check covers both.
    parents = sorted({target for edge, target in edges if edge == "ChildOf"})
    if len(parents) > 1:
        raise ObError(f"an issue has at most one parent; got {', '.join(parents)}")
    if parents:
        above = _above(g, parents[0])
        waits = {target for edge, target in edges if edge == "BlockedBy"} & above
        if waits:
            raise ObError(_ANCESTOR_BLOCK.format(child="a new issue", ancestor=sorted(waits)[0]))

    def ours(slug: str) -> bool:
        existing = g.query("show", {"id": slug})
        return bool(existing) and existing[0]["i"].get("created_at", "").startswith(created[:19]) \
            and existing[0]["i"].get("title") == args.title

    # One strict append: the issue and all of its links publish as one commit,
    # and an id that already exists is refused rather than overwritten. After
    # a lost response the row itself says whether the append landed; resending
    # the same id is safe because a second append of it is refused.
    slug = args.id or new_id(prefix)
    for _ in range(5):
        rows = [{"type": "Issue", "data": {"slug": slug, **data}}]
        rows += [{"edge": edge, "from": slug, "to": target} for edge, target in edges]
        try:
            receipt = g.load(rows, "append")
            break
        except UnknownOutcome:
            if ours(slug):
                receipt = {"commit": None}
                break
        except KeyConflict:
            if ours(slug):
                receipt = {"commit": None}  # an earlier attempt of ours landed
                break
            if args.id:
                raise ObError(f"issue {slug} already exists")
            slug = new_id(prefix)
    else:
        raise ObError(f"could not create {slug}; check `ob show {slug}` before trying again")
    out.emit({"id": slug, "commit": (receipt.get("commit") or {}).get("graph_commit_id")},
             f"created {slug}: {args.title}")


def cmd_show(args, out: Out, g: Graph, cfg: dict):
    results = []
    for slug in args.ids:
        issue, outs, ins, comments, ancestors, mems = g.parallel([
            ("show", {"id": slug}), ("out_links", {"id": slug}), ("in_links", {"id": slug}),
            ("comments", {"id": slug}), ("ancestor_blockers", {"id": slug}),
            ("memories_about", {"id": slug}),
        ])
        if not issue:
            raise ObError(f"no issue {slug}")
        row = issue[0]["i"]
        row.pop("@id", None)
        open_blockers = [o for o in outs if o["link"] == "BlockedBy" and o["status"] != "closed"]
        derived = row["status"]
        if derived == "open" and (open_blockers or ancestors):
            derived = "blocked"
        results.append({**row, "state": derived, "links_out": outs, "links_in": ins,
                        "inherited_blockers": ancestors, "comments": comments, "memories": mems})

    def human():
        lines = []
        for r in results:
            lines.append(issue_line(r, r["state"]))
            for key in ("description", "design", "acceptance", "notes"):
                if r.get(key):
                    lines.append(f"  {key}: {r[key]}")
            meta = [f"status {r['status']}", f"created {r.get('created_at', '')} by {r.get('created_by', '?')}"]
            if r.get("lease_expires_at"):
                meta.append(f"lease until {r['lease_expires_at']}")
            if r.get("defer_until"):
                meta.append(f"deferred until {r['defer_until']}")
            if r.get("closed_at"):
                meta.append(f"closed {r['closed_at']} ({r.get('close_reason') or 'no reason'})")
            lines.append("  " + " · ".join(meta))
            for link in r["links_out"]:
                lines.append(f"  {EDGE_LABELS[link['link']][0]}: {link['slug']} [{link['status']}] {link['title']}")
            for link in r["links_in"]:
                lines.append(f"  {EDGE_LABELS[link['link']][1]}: {link['slug']} [{link['status']}] {link['title']}")
            for a in r["inherited_blockers"]:
                lines.append(f"  blocked via ancestor {a['ancestor']}: {a['blocker']} [{a['status']}] {a['title']}")
            for c in r["comments"]:
                lines.append(f"  💬 {c.get('author', '?')} {c.get('created_at', '')}: {c['body']}")
            for m in r["memories"]:
                lines.append(f"  🧠 {m['slug']}: {m['body']}")
        return "\n".join(lines)

    out.emit(results if len(results) > 1 else results[0], human)


def _filter_rows(rows: list[dict], args, me: str) -> list[dict]:
    kinds = set(split_csv(getattr(args, "type", None)))
    excluded = set(split_csv(getattr(args, "exclude_type", None)))
    labels = split_csv(getattr(args, "label", None))
    assignee = getattr(args, "assignee", None)
    max_p = getattr(args, "priority_max", None)
    kept = []
    for r in rows:
        if kinds and r.get("kind") not in kinds:
            continue
        if r.get("kind") in excluded:
            continue
        if labels and not set(labels) <= set(r.get("labels") or []):
            continue
        if assignee == "none" and r.get("assignee"):
            continue
        if assignee and assignee not in ("none", "me") and r.get("assignee") != assignee:
            continue
        if assignee == "me" and r.get("assignee") != me:
            continue
        if max_p is not None and r.get("priority", 9) > max_p:
            continue
        kept.append(r)
    return kept


READY_LIMIT = 500  # the row limit of `ready` and `ready_filtered`


def cmd_ready(args, out: Out, g: Graph, cfg: dict):
    kinds = split_csv(args.type) or KINDS
    excluded = set(split_csv(args.exclude_type))
    labels = split_csv(args.label)
    assignee = args.assignee
    if kinds == KINDS and not excluded and not labels and assignee is None and args.priority_max is None:
        rows = g.query("ready")
    else:
        # Filter on the server, so the row limit applies to matching issues.
        rows = g.query("ready_filtered", {
            "kinds": [k for k in kinds if k not in excluded],
            "max_priority": 4 if args.priority_max is None else args.priority_max,
            "any_label": not labels, "label": labels[0] if labels else "",
            "any_assignee": assignee is None, "unassigned": assignee == "none",
            "assignees": [g.actor] if assignee == "me" else [assignee] if assignee not in (None, "none") else [],
        })
        if len(labels) > 1:  # GQ matches one list member per parameter; check the rest here
            full = len(rows) == READY_LIMIT
            rows = [r for r in rows if set(labels) <= set(r.get("labels") or [])]
            if full:
                print(f"ob: matched the first {READY_LIMIT} ready issues labeled {labels[0]}; "
                      "more may carry every label", file=sys.stderr)
    if args.claim:
        # Take the oldest top-priority issue. Agents that lose that race would
        # all chase the next one too, so after a loss each walks the rest of
        # every priority level in its own random order.
        import random

        candidates = [r for r in rows if r.get("assignee") in (None, g.actor)]
        ordered: list[dict] = candidates[:1]
        rest = candidates[1:]
        for priority in sorted({r["priority"] for r in rest}):
            level = [r for r in rest if r["priority"] == priority]
            random.shuffle(level)
            ordered += level
        for candidate in ordered:
            if _claim(g, candidate["slug"], args.lease, confirm=False):
                out.emit({"claimed": candidate["slug"], "issue": candidate},
                         f"claimed {candidate['slug']}: {candidate['title']}")
                return
        out.emit({"claimed": None}, "no ready work to claim")
        return
    rows = rows[: args.limit]
    out.emit(rows, lambda: "\n".join(issue_line(r) for r in rows) or "no ready work")


def cmd_list(args, out: Out, g: Graph, cfg: dict):
    statuses = split_csv(args.status) or (STATUSES if args.all else OPEN_STATUSES)
    listed = g.query("list", {"statuses": statuses})
    rows = _filter_rows(listed, args, g.actor)
    if len(listed) == 8192 and len(rows) < len(listed):
        print("ob: filtered the first 8192 issues the list query returns; more may match", file=sys.stderr)
    rows = rows[: args.limit]
    out.emit(rows, lambda: "\n".join(issue_line(r) for r in rows) or "no issues")


def cmd_blocked(args, out: Out, g: Graph, cfg: dict):
    direct, inherited, counts, unblocked = g.parallel(
        [("blocked", {}), ("blocked_by_ancestor", {}), ("stats", {}), ("unblocked_open_count", {})])
    open_total = sum(r["issues"] for r in counts if r["status"] == "open")
    expected = open_total - unblocked[0]["unblocked"]
    grouped: dict[str, dict] = {}
    for r in direct:
        entry = grouped.setdefault(r["slug"], {**r, "blockers": [], "via": []})
        entry["blockers"].append(r["blocker"])
    for r in inherited:
        entry = grouped.setdefault(r["slug"], {**r, "blockers": [], "via": []})
        entry["via"].append(f"{r['ancestor']}<-{r['blocker']}")
    rows = sorted(grouped.values(), key=lambda r: (r.get("priority", 9), r["slug"]))
    for r in rows:
        for k in ("blocker", "blocker_status", "ancestor"):
            r.pop(k, None)
    if sum(1 for r in rows if r["status"] == "open") < expected:
        print(f"ob: the listing is capped; {expected} open issues are blocked in all", file=sys.stderr)

    def human():
        lines = []
        for r in rows:
            why = []
            if r["blockers"]:
                why.append("by " + ", ".join(r["blockers"]))
            if r["via"]:
                why.append("via " + ", ".join(r["via"]))
            lines.append(f"{ICONS['blocked']} {r['slug']:<14} P{r.get('priority', '?')}  {r['title']}  ({'; '.join(why)})")
        return "\n".join(lines) or "nothing is blocked"

    out.emit(rows, human)


def _claim(g: Graph, slug: str, lease: str | None, confirm: bool = True) -> bool:
    expires = parse_when(lease)
    for _ in range(3):
        try:
            receipt = g.mutate("claim", {"id": slug, "who": g.actor, "lease": expires})
        except UnknownOutcome:
            receipt = None  # the row says whether it landed
        if receipt and receipt.get("affected_nodes"):
            return True
        if receipt is not None and not confirm:
            return False  # someone else holds it, or it is not open
        # Zero rows: someone else holds it, it is ours already, or a lost
        # response hides whether our claim landed. The row says which.
        rows = g.query("show", {"id": slug})
        if not rows:
            raise ObError(f"no issue {slug}")
        issue = rows[0]["i"]
        if issue.get("status") == "in_progress" and issue.get("assignee") == g.actor:
            if expires and receipt is not None:  # claiming again with a lease renews it
                g.mutate("renew", {"id": slug, "who": g.actor, "lease": expires})
            return True
        claimable = issue.get("status") == "open" and issue.get("assignee") in (None, g.actor)
        if receipt is not None or not claimable:
            return False
        # The claim did not land and the issue is still free: claim again.
    raise UnknownOutcome(f"no answer to the claim on {slug}")


def cmd_claim(args, out: Out, g: Graph, cfg: dict):
    if _claim(g, args.id, args.lease):
        out.emit({"claimed": args.id}, f"claimed {args.id}")
        return
    issue = _require_issue(g, args.id)
    raise ObError(f"{args.id} is {issue.get('status')}"
                  + (f", held by {issue['assignee']}" if issue.get("assignee") else ""), issue)


def cmd_release(args, out: Out, g: Graph, cfg: dict):
    receipt = g.mutate("release", {"id": args.id, "who": g.actor, "none": None, "never": None})
    if not receipt.get("affected_nodes"):
        raise ObError(f"{args.id} is not held by {g.actor}")
    out.emit({"released": args.id}, f"released {args.id}")


def cmd_renew(args, out: Out, g: Graph, cfg: dict):
    lease = parse_when(args.lease)
    receipt = g.mutate("renew", {"id": args.id, "who": g.actor, "lease": lease})
    if not receipt.get("affected_nodes"):
        raise ObError(f"{args.id} is not held by {g.actor}")
    out.emit({"renewed": args.id, "lease_expires_at": lease}, f"lease on {args.id} runs to {lease}")


def cmd_reclaim(args, out: Out, g: Graph, cfg: dict):
    expired = g.query("expired_leases")
    receipt = g.mutate("reclaim_expired", {"none": None, "never": None}) if expired else {}
    out.emit({"reclaimed": receipt.get("affected_nodes", 0), "issues": expired},
             lambda: "\n".join(f"reopened {r['slug']} (lease of {r.get('assignee')} expired {r['lease_expires_at']})"
                               for r in expired) or "no expired leases")


def cmd_close(args, out: Out, g: Graph, cfg: dict):
    if not getattr(args, "force", False):
        # beads' rule: work still waiting below or in front of an issue keeps it
        # open. Issues closed together may wait on each other.
        blockers, children = g.parallel([("open_blockers_of", {"ids": args.ids}),
                                         ("open_children_of", {"ids": args.ids})])
        closing = set(args.ids)
        problems = [f"{r['slug']} waits on open {r['other']}" for r in blockers if r["other"] not in closing]
        problems += [f"{r['slug']} has open child {r['other']}" for r in children if r["other"] not in closing]
        if problems:
            raise ObError("not closed: " + "; ".join(problems[:5]) + (" …" if len(problems) > 5 else "")
                          + " (use --force to close anyway)")
    receipt = g.mutate("close", {"ids": args.ids, "reason": args.reason, "never": None})
    out.emit({"closed": receipt.get("affected_nodes", 0), "ids": args.ids},
             f"closed {receipt.get('affected_nodes', 0)} of {len(args.ids)}")


def cmd_reopen(args, out: Out, g: Graph, cfg: dict):
    receipt = g.mutate("reopen", {"ids": args.ids, "none": None, "never": None})
    out.emit({"reopened": receipt.get("affected_nodes", 0)}, f"reopened {receipt.get('affected_nodes', 0)}")


def cmd_defer(args, out: Out, g: Graph, cfg: dict):
    receipt = g.mutate("defer", {"ids": args.ids, "until": parse_when(args.until), "none": None, "never": None})
    out.emit({"deferred": receipt.get("affected_nodes", 0)}, f"deferred {receipt.get('affected_nodes', 0)}")


def cmd_undefer(args, out: Out, g: Graph, cfg: dict):
    receipt = g.mutate("undefer", {"ids": args.ids, "never": None})
    out.emit({"undeferred": receipt.get("affected_nodes", 0)}, f"undeferred {receipt.get('affected_nodes', 0)}")


TIME_FIELDS = ("defer_until", "due_at", "lease_expires_at")


def _edit(g: Graph, slug: str, change) -> dict:
    """Read-modify-write guarded by the issue's own updated_at (per-issue CAS).

    The guard also makes a lost response safe to retry: if the first write
    landed, `updated_at` moved and the re-read shows the change already made.
    """
    import random

    sent = None
    for _ in range(CONFLICT_RETRIES):
        issue = _require_issue(g, slug)
        fields = {k: issue.get(k) for k in EDITABLE}
        for key in TIME_FIELDS:
            if fields[key]:
                fields[key] = as_param_time(fields[key])
        before = dict(fields)
        change(fields)
        if fields == before:
            return sent or {"changed": False}
        params = {"id": slug, "expected": as_param_time(issue["updated_at"]), **fields}
        name = "edit"
        if g.embed and fields["title"] != before["title"]:
            params["embedding"] = g.embed_text(slug, fields["title"])
            name = "edit_embedded"
        try:
            if g.mutate(name, params).get("affected_nodes"):
                return {"changed": True, "before": before, "after": fields}
        except UnknownOutcome:
            sent = {"changed": True, "before": before, "after": fields}
            continue  # the re-read shows whether it landed
        time.sleep(random.random() * 0.02)  # someone edited it first: re-read
    if sent:
        raise UnknownOutcome(f"no answer to the edit of {slug}")
    raise ObError(f"{slug} kept changing underneath the edit; try again")


def cmd_update(args, out: Out, g: Graph, cfg: dict):
    if args.status == "closed":
        return cmd_close(argparse.Namespace(ids=[args.id], reason=args.reason, force=False), out, g, cfg)
    sets = {}
    for key in ("title", "description", "design", "acceptance", "notes", "assignee", "external_ref"):
        value = getattr(args, key)
        if value is not None:
            sets[key] = value or None
    if args.type:
        sets["kind"] = args.type
    if args.status:
        sets["status"] = args.status
    if args.priority is not None:
        sets["priority"] = args.priority
    if args.defer is not None:
        sets["defer_until"] = parse_when(args.defer)
    if args.due is not None:
        sets["due_at"] = parse_when(args.due)
    if args.metadata is not None:
        sets["metadata"] = check_json(args.metadata) if args.metadata else None
    add, remove = split_csv(args.add_label), set(split_csv(args.remove_label))
    # In progress means held: `--status in_progress` claims the issue for you
    # unless it names who holds it, and a claim sets both status and assignee,
    # so it runs first and alone decides them.
    claim = args.claim or (sets.get("status") == "in_progress" and "assignee" not in sets)
    if claim:
        if sets.get("assignee", g.actor) != g.actor:
            raise ObError("--claim assigns the issue to you; drop --assignee or --claim")
        if sets.get("status", "in_progress") != "in_progress":
            raise ObError(f"--claim sets the status to in_progress, not {sets['status']}")
        sets.pop("status", None)
        sets.pop("assignee", None)

    def change(fields):
        was = fields["status"]
        fields.update(sets)
        labels = [l for l in (fields.get("labels") or []) if l not in remove]
        labels += [l for l in add if l not in labels]
        fields["labels"] = labels or None
        if was == "in_progress" and fields["status"] != "in_progress":
            fields["lease_expires_at"] = None  # the claim ends with the status
            if "assignee" not in sets:
                fields["assignee"] = None
        held = fields["status"] != "in_progress" or fields["assignee"]
        if not held and ("status" in sets or "assignee" in sets):
            raise ObError(f"an in-progress issue needs an assignee; use `ob release {args.id}` to give it back")

    result = {"changed": False}
    if claim:
        if not _claim(g, args.id, args.lease):
            issue = _require_issue(g, args.id)
            raise ObError(f"could not claim {args.id}: it is {issue.get('status')}"
                          + (f", held by {issue['assignee']}" if issue.get("assignee") else ""), issue)
        result["claimed"] = True
    if sets or add or remove:
        result.update(_edit(g, args.id, change))
    out.emit({"id": args.id, **result}, f"updated {args.id}" if result.get("changed") or result.get("claimed")
             else f"{args.id} unchanged")


def cmd_label(args, out: Out, g: Graph, cfg: dict):
    ns = argparse.Namespace(id=args.id, status=None, claim=False, lease=None, reason=None, type=None,
                            priority=None, defer=None, due=None, metadata=None,
                            add_label=args.labels if args.action == "add" else None,
                            remove_label=args.labels if args.action == "rm" else None,
                            **{k: None for k in ("title", "description", "design", "acceptance",
                                                 "notes", "assignee", "external_ref")})
    cmd_update(ns, out, g, cfg)


def cmd_dep(args, out: Out, g: Graph, cfg: dict):
    if args.action in ("list", "tree"):
        slug = args.issue
        if args.action == "list":
            outs, ins = g.parallel([("out_links", {"id": slug}), ("in_links", {"id": slug})])
            data = {"out": outs, "in": ins}
            out.emit(data, lambda: "\n".join(
                [f"{EDGE_LABELS[l['link']][0]}: {l['slug']} [{l['status']}] {l['title']}" for l in outs]
                + [f"{EDGE_LABELS[l['link']][1]}: {l['slug']} [{l['status']}] {l['title']}" for l in ins])
                or "no links")
        else:
            up, down, up_far, down_far = g.parallel([
                ("upstream", {"id": slug}), ("downstream", {"id": slug}),
                ("waits_frontier", {"ids": [slug]}), ("waited_frontier", {"ids": [slug]})])
            if up_far or down_far:
                print(f"ob: the tree stops {WALK_HOPS} links from {slug}; the dependency chain goes on",
                      file=sys.stderr)
            out.emit({"waits_on": up, "waited_on_by": down}, lambda: "\n".join(
                [f"waits on   {r['slug']} [{r['status']}] {r['title']}" for r in up]
                + [f"blocks     {r['slug']} [{r['status']}] {r['title']}" for r in down]) or "no dependencies")
        return
    mutation, edge = LINK_TYPES.get(args.type, (None, None))
    if mutation is None:
        raise ObError(f"unknown dependency type {args.type!r}; use one of {', '.join(sorted(LINK_TYPES))}")
    src, dst = args.issue, args.target
    if not dst:
        raise ObError("dep add/rm needs two issues")
    if args.action == "add":
        if src == dst:
            raise ObError("an issue cannot depend on itself")
        if edge == "BlockedBy":
            above_src, above_dst = g.parallel([("lineage", {"id": src}), ("lineage", {"id": dst})])
            if dst in {r["slug"] for r in above_src}:
                raise ObError(_ANCESTOR_BLOCK.format(child=src, ancestor=dst))
            if src in {r["slug"] for r in above_dst}:
                raise ObError(_DESCENDANT_BLOCK.format(parent=src, descendant=dst))
            if _waits_on(g, dst, src):
                raise ObError(f"{dst} already waits on {src}; adding this dependency would form a cycle")
        if edge == "ChildOf":
            _check_parent_link(g, src, dst)
        receipt = g.mutate(f"link_{mutation}", {"src": src, "dst": dst})
        verb = "linked"
    else:
        receipt = g.mutate(f"unlink_{mutation}", {"src": src, "dst": dst})
        verb = "unlinked" if receipt.get("affected_edges") else "no such link"
    out.emit({"action": args.action, "type": edge, "from": src, "to": dst,
              "affected": receipt.get("affected_edges", 0)}, f"{verb}: {src} {EDGE_LABELS[edge][0]} {dst}")


def _waits_on(g: Graph, start: str, target: str) -> bool:
    """Whether `start` transitively waits on `target`, however long the chain.

    `reaches` looks 32 links ahead. Hop counts are shortest distances, so
    anything further lies beyond an issue exactly 32 links out, and the walk
    goes on from those until no issue is left unvisited.
    """
    frontier, seen = [start], {start}
    while frontier:
        hit, beyond = g.parallel([("reaches", {"from": frontier, "to": target}),
                                  ("waits_frontier", {"ids": frontier})])
        if hit:
            return True
        if len(beyond) >= 10000:
            raise ObError(f"too many issues lie more than {WALK_HOPS} links beyond {start} to check for a cycle")
        frontier = [r["slug"] for r in beyond if r["slug"] not in seen]
        seen.update(frontier)
    return False


def _above(g: Graph, parent: str) -> set[str]:
    """`parent` and its ancestors: what a new child of `parent` sits under."""
    lineage = [r["slug"] for r in g.query("lineage", {"id": parent})]
    if len(lineage) + 1 > MAX_DEPTH:
        raise ObError(_TOO_DEEP.format(depth=MAX_DEPTH))
    return {parent, *lineage}


def _check_parent_link(g: Graph, child: str, parent: str) -> None:
    """Refuse a ChildOf link that would loop, nest deeper than readiness
    follows, or make anything wait on its own ancestor or descendant.

    The link puts every issue below `child`, and `child` itself, under
    `parent` and everything above it. Both sets are complete because ob keeps
    hierarchies within MAX_DEPTH, which `lineage` and `subtree` cover.
    """
    lineage, below = g.parallel([("lineage", {"id": parent}), ("subtree", {"id": child})])
    above = {parent} | {r["slug"] for r in lineage}
    if child in above:
        raise ObError(f"{child} is already above {parent}; making it a child of {parent} would form a cycle")
    if len(below) >= 10000:
        raise ObError(f"{child} has too many descendants to check")
    up = {r["slug"]: r["parent"] for r in below}

    def depth(slug: str) -> int:  # levels below `child`
        n = 0
        while slug != child and n <= MAX_DEPTH:
            slug, n = up.get(slug, child), n + 1
        return n

    height = max((depth(s) for s in up), default=0)
    if len(above) + height > MAX_DEPTH:
        raise ObError(_TOO_DEEP.format(depth=MAX_DEPTH))
    moved = sorted({child, *up})
    waits_up, waits_down = g.parallel([("waits_among", {"ids": moved, "targets": sorted(above)}),
                                       ("waits_among", {"ids": sorted(above), "targets": moved})])
    if waits_up:
        hit = waits_up[0]
        raise ObError(_ANCESTOR_BLOCK.format(child=hit["slug"], ancestor=hit["other"]))
    if waits_down:
        hit = waits_down[0]
        raise ObError(_DESCENDANT_BLOCK.format(parent=hit["slug"], descendant=hit["other"]))


# An ancestor cannot close while a descendant is open, so a descendant that
# waits on it would wait forever. beads refuses this link for the same reason.
_ANCESTOR_BLOCK = ("{child} cannot wait on its own ancestor {ancestor}: the ancestor cannot close "
                   "until its descendants do")
# The parent-child link already makes a parent wait for its descendants, so
# an explicit block from a parent onto its own descendant is refused too.
_DESCENDANT_BLOCK = ("{parent} cannot wait on its own descendant {descendant}: a parent already "
                     "waits for its children to close")
_TOO_DEEP = ("this would nest issues more than {depth} levels deep; readiness follows parent "
             "links only that far")


def cmd_comment(args, out: Out, g: Graph, cfg: dict):
    slug = new_id("c", 10)
    g.mutate("comment", {"slug": slug, "id": args.id, "body": args.text, "author": g.actor})
    out.emit({"comment": slug, "id": args.id}, f"commented on {args.id}")


def cmd_search(args, out: Out, g: Graph, cfg: dict):
    rows = g.query("search", {"q": args.query})
    out.emit(rows, lambda: "\n".join(issue_line(r) for r in rows) or "no matches")


def cmd_similar(args, out: Out, g: Graph, cfg: dict):
    if not g.embed:
        raise ObError("similar needs embeddings: `ob init --embed`, and an embedding provider (see README)")
    text = args.text
    if re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]*-[a-z0-9.]+$", text):
        found = g.query("show", {"id": text})
        if found:
            text = found[0]["i"]["title"]
    rows = g.query("similar", {"q": text})
    out.emit(rows, lambda: "\n".join(f"{r['distance']:.3f}  {issue_line(r)}" for r in rows))


def cmd_remember(args, out: Out, g: Graph, cfg: dict):
    key = args.key or memory_key(args.text)
    params = {"slug": key, "body": args.text, "who": g.actor}
    if g.embed:
        row = {"type": "Memory", "data": {"slug": key, "body": args.text, "created_by": g.actor,
                                          "updated_at": iso(now())}}
        rows = [row] + ([{"edge": "MemoryAbout", "from": key, "to": args.about}] if args.about else [])
        g.load(rows, "merge")
    elif args.about:
        g.mutate("remember_about", {**params, "id": args.about})
    else:
        g.mutate("remember", params)
    out.emit({"key": key}, f"remembered {key}")


def cmd_recall(args, out: Out, g: Graph, cfg: dict):
    if not args.query:
        rows = g.query("memories")
    elif g.embed and args.semantic:
        rows = g.query("recall_semantic", {"q": args.query})
    else:
        rows = g.query("recall", {"q": args.query})
    out.emit(rows, lambda: "\n".join(f"{r['slug']}: {r['body']}" for r in rows) or "no memories")


def cmd_forget(args, out: Out, g: Graph, cfg: dict):
    receipt = g.mutate("forget", {"slug": args.key})
    out.emit({"forgot": args.key, "affected": receipt.get("affected_nodes", 0)},
             f"forgot {args.key}" if receipt.get("affected_nodes") else f"no memory {args.key}")


def cmd_stats(args, out: Out, g: Graph, cfg: dict):
    counts, ready, unblocked = g.parallel([("stats", {}), ("ready_count", {}), ("unblocked_open_count", {})])
    by_status = {r["status"]: r["issues"] for r in counts}
    data = {"by_status": by_status, "ready": ready[0]["ready"],
            "blocked": by_status.get("open", 0) - unblocked[0]["unblocked"]}
    out.emit(data, lambda: "  ".join(f"{k}: {v}" for k, v in by_status.items())
             + f"\nready: {data['ready']}  blocked: {data['blocked']}")


def cmd_history(args, out: Out, g: Graph, cfg: dict):
    """Who changed an issue, when, and how, from the commit history itself."""
    events = []
    for block in g.changes().get("blocks", []):
        cause = block.get("cause", {})
        for change in block.get("changes", []):
            ends = change.get("after", change.get("before", {})).get("endpoints") or {}
            if change.get("id") != args.id and args.id not in (ends.get("from"), ends.get("to")):
                continue
            before = (change.get("before") or {}).get("properties") or {}
            after = (change.get("after") or {}).get("properties") or {}
            diff = {k: [before.get(k), after.get(k)] for k in sorted(set(before) | set(after))
                    if before.get(k) != after.get(k) and k not in ("updated_at", "embedding")}
            events.append({
                "commit": cause.get("graph_commit_id"),
                "actor": cause.get("actor_id"),
                "at": iso(dt.datetime.fromtimestamp(cause.get("authored_at", 0) / 1e6, dt.timezone.utc)),
                "type": change["type"]["name"], "op": change["op"],
                "endpoints": ends or None, "changed": diff,
            })

    def human():
        lines = []
        for e in events:
            what = e["type"] + " " + e["op"]
            if e["endpoints"]:
                what += f" {e['endpoints']['from']} -> {e['endpoints']['to']}"
            detail = ", ".join(f"{k}: {v[0]!r} -> {v[1]!r}" for k, v in e["changed"].items()
                               if e["op"] == "update")
            lines.append(f"{e['at']}  {e['actor'] or '-':<24} {what}" + (f"  ({detail})" if detail else ""))
        return "\n".join(lines) or f"no history for {args.id}"

    out.emit(events, human)


def cmd_prime(args, out: Out, g: Graph, cfg: dict):
    mine, ready, total, memories = g.parallel(
        [("assigned", {"who": g.actor}), ("ready", {}), ("ready_count", {}), ("memories", {})])
    data = {"actor": g.actor, "in_progress": mine, "ready": ready[:10], "ready_total": total[0]["ready"],
            "memories": memories}

    def human():
        lines = [ONBOARD.strip(), "", f"You are {g.actor}."]
        if mine:
            lines += ["", "In progress (yours):"] + ["  " + issue_line(r, "in_progress") for r in mine]
        lines += ["", f"Ready ({data['ready_total']}):"] + ["  " + issue_line(r) for r in ready[:10]]
        if memories:
            lines += ["", "Project memories:"] + [f"  - {m['slug']}: {m['body']}" for m in memories]
        return "\n".join(lines)

    out.emit(data, human)


ONBOARD = """
This project tracks work with ob (beads on Omnigraph). Do not keep markdown TODO lists.
- `ob ready` lists claimable work; `ob ready --claim` takes the top item atomically.
- `ob show <id>` shows an issue, its links, comments and memories.
- `ob create "title" -t bug|task|feature|epic -p 0-4 [--deps <id>] [--parent <id>]` files work;
  file anything you discover with `--discovered-from <current id>`.
- `ob dep add <issue> <blocker>` orders work; `ob close <id> --reason "..."` finishes it.
- `ob remember "insight"` stores a durable project fact that `ob prime` shows every session.
- Add `--json` to any command for machine-readable output.
"""


def cmd_onboard(args, out: Out):
    out.emit({"instructions": ONBOARD.strip()}, ONBOARD.strip())


# -- bd interchange ---------------------------------------------------------

BD_STATUS = {"open": "open", "in_progress": "in_progress", "hooked": "in_progress", "blocked": "open",
             "deferred": "deferred", "closed": "closed", "pinned": "open"}


def import_slug(prefix: str, *parts) -> str:
    """A stable id for an imported record that has no key of its own in ob, so
    that importing the same export again updates it instead of adding a copy."""
    import hashlib

    digest = hashlib.sha256(json.dumps(parts).encode()).digest()
    return f"{prefix}-" + "".join(ID_ALPHABET[b % len(ID_ALPHABET)] for b in digest[:10])


def bd_to_rows(path: Path) -> tuple[list[dict], list[list[dict]], dict, dict]:
    """A bd export as ob rows: issue and memory nodes plus the links between
    issues, then each comment together with its CommentOn edge (the edge is
    1..1, so a comment loads only in the same commit as it). The two counts
    are the links and the record types that ob does not model."""
    nodes, edges, comments, skipped, skipped_records = [], [], [], {}, {}
    seen_comments: set[str] = set()
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        bead = json.loads(line)
        # `bd export` types each line; an export without `_type` holds issues only.
        record = bead.get("_type") or "issue"
        if record == "memory" and bead.get("key"):
            nodes.append({"type": "Memory", "data": {"slug": bead["key"], "body": bead.get("value") or "",
                                                     "updated_at": iso(now())}})
            continue
        if record != "issue":
            skipped_records[record] = skipped_records.get(record, 0) + 1
            continue
        kind = bead.get("issue_type") or "task"
        labels = list(bead.get("labels") or [])
        if kind not in KINDS:
            labels.append(f"bd-type:{kind}")
            kind = "task"
        status = bead.get("status") or "open"
        if status == "blocked":
            labels.append("bd-status:blocked")
        created = bead.get("created_at") or iso(now())
        data = {
            "slug": bead["id"], "title": bead.get("title") or bead["id"], "kind": kind,
            "status": BD_STATUS.get(status, "open"),
            "priority": min(max(int(bead.get("priority", 2)), 0), 4),
            "created_at": created, "updated_at": bead.get("updated_at") or created,
        }
        mapping = {"description": "description", "design": "design", "acceptance_criteria": "acceptance",
                   "notes": "notes", "assignee": "assignee", "created_by": "created_by",
                   "started_at": "started_at", "closed_at": "closed_at", "close_reason": "close_reason",
                   "defer_until": "defer_until", "due_at": "due_at", "external_ref": "external_ref"}
        for src, dst in mapping.items():
            if bead.get(src):
                data[dst] = bead[src]
        if bead.get("metadata"):
            data["metadata"] = json.dumps(bead["metadata"]) if not isinstance(bead["metadata"], str) else bead["metadata"]
        if labels:
            data["labels"] = labels
        nodes.append({"type": "Issue", "data": data})
        for dep in bead.get("dependencies") or []:
            dtype = dep.get("type", "blocks")
            target = dep.get("depends_on_id")
            _, edge = LINK_TYPES.get(dtype, (None, None))
            if edge is None or not target or str(target).startswith("external:"):
                skipped[dtype] = skipped.get(dtype, 0) + 1
                continue
            edges.append({"edge": edge, "from": bead["id"], "to": target})
        for comment in bead.get("comments") or []:
            key = comment.get("id")
            slug = import_slug("c", bead["id"], *([key] if key is not None else
                                                  [comment.get("created_at"), comment.get("author"),
                                                   comment.get("text")]))
            if slug in seen_comments:
                continue
            seen_comments.add(slug)
            data = {"slug": slug, "body": comment.get("text") or "",
                    "created_at": comment.get("created_at") or created}
            if comment.get("author"):
                data["author"] = comment["author"]
            comments.append([{"type": "Comment", "data": data},
                             {"edge": "CommentOn", "from": slug, "to": bead["id"]}])
    return nodes + edges, comments, skipped, skipped_records


def cmd_import(args, out: Out, g: Graph, cfg: dict):
    rows, comments, skipped, skipped_records = bd_to_rows(Path(args.file))
    nodes = [r for r in rows if "type" in r]
    edges = [r for r in rows if "edge" in r]
    issues = sum(1 for n in nodes if n["type"] == "Issue")
    parent = {e["from"]: e["to"] for e in edges if e["edge"] == "ChildOf"}

    def ancestors(slug: str) -> set[str]:
        seen: set[str] = set()
        while slug in parent and parent[slug] not in seen:
            slug = parent[slug]
            seen.add(slug)
        return seen

    kept = []
    for e in edges:
        if e["edge"] == "BlockedBy" and e["to"] in ancestors(e["from"]):
            skipped["blocks-on-ancestor"] = skipped.get("blocks-on-ancestor", 0) + 1
            continue
        if e["edge"] == "BlockedBy" and e["from"] in ancestors(e["to"]):
            skipped["blocks-on-descendant"] = skipped.get("blocks-on-descendant", 0) + 1
            continue
        kept.append(e)
    edges = kept
    # One commit per chunk. A load is bounded (8,192 entities and 32 MiB of
    # Arrow per type); a nullable Vector(1536) still costs ~6 KiB per row, so
    # start at 2,000 rows and halve a chunk the engine refuses as too large.
    # A chunk never splits a group: a comment and its edge share a commit.
    commits = 0

    def load_chunks(groups: list[list[dict]], size: int):
        nonlocal commits
        i = 0
        while i < len(groups):
            chunk = groups[i:i + size]
            try:
                g.load([row for group in chunk for row in group], "merge")
            except ObError as exc:
                if "resource limit" not in str(exc) or size == 1:
                    raise
                size //= 2
                continue
            commits += 1
            i += len(chunk)

    load_chunks([[n] for n in nodes], 2000)
    load_chunks([[e] for e in edges], 8000)
    load_chunks(comments, 4000)
    # Compact and index the bulk load now, as Omnigraph advises after a large
    # load; reads are correct without it, but scan what the indexes miss.
    if g.store:
        g.maintain(["optimize"])
    memories = len(nodes) - issues
    out.emit({"issues": issues, "links": len(edges), "comments": len(comments), "memories": memories,
              "skipped_links": skipped, "skipped_records": skipped_records, "commits": commits},
             f"imported {issues} issues, {len(edges)} links, {len(comments)} comments and {memories} memories"
             f" in {commits} commit(s)"
             + (f"; skipped {skipped}" if skipped else "")
             + (f"; skipped records {skipped_records}" if skipped_records else ""))


def cmd_export(args, out: Out, g: Graph, cfg: dict):
    # Page through every issue by slug, with each page's links, so that no
    # query limit can cut the export short.
    full: list[dict] = []
    outgoing: dict[str, list[dict]] = {}
    after = ""
    while True:
        page = [row["i"] for row in g.query("export_issues", {"after": after})]
        if not page:
            break
        links = g.query("links_from", {"ids": [i["slug"] for i in page]})
        if len(links) >= 100000:
            raise ObError(f"issues after {after or 'the start'} have too many links to export in one page")
        for link in links:
            outgoing.setdefault(link["src"], []).append({"slug": link["dst"], "link": link["link"]})
        full += page
        after = page[-1]["slug"]
    reverse = {edge: name for name, (_, edge) in LINK_TYPES.items()
               if name in ("blocks", "parent-child", "related", "discovered-from", "duplicates", "supersedes")}
    beads = []
    for issue in full:
        outs = outgoing.get(issue["slug"], [])
        beads.append({
            "id": issue["slug"], "title": issue["title"], "description": issue.get("description"),
            "design": issue.get("design"), "acceptance_criteria": issue.get("acceptance"),
            "notes": issue.get("notes"), "status": issue["status"], "priority": issue["priority"],
            "issue_type": issue["kind"], "assignee": issue.get("assignee"), "labels": issue.get("labels"),
            "created_at": issue.get("created_at"), "created_by": issue.get("created_by"),
            "updated_at": issue.get("updated_at"), "closed_at": issue.get("closed_at"),
            "close_reason": issue.get("close_reason"), "started_at": issue.get("started_at"),
            "defer_until": issue.get("defer_until"), "due_at": issue.get("due_at"),
            "external_ref": issue.get("external_ref"),
            "metadata": json.loads(issue["metadata"]) if issue.get("metadata") else None,
            "dependencies": [{"issue_id": issue["slug"], "depends_on_id": o["slug"], "type": reverse[o["link"]]}
                             for o in outs],
        })
    # Omnigraph prints DateTime in UTC without a zone; bd requires RFC 3339.
    for bead in beads:
        for key in ("created_at", "updated_at", "closed_at", "started_at", "defer_until", "due_at"):
            if bead.get(key):
                bead[key] = as_param_time(bead[key])
    text = "\n".join(json.dumps({k: v for k, v in b.items() if v not in (None, [])}) for b in beads)
    if args.output:
        Path(args.output).write_text(text + "\n")
        print(f"exported {len(beads)} issues to {args.output}", file=sys.stderr)
    else:
        print(text)


def cmd_branch(args, out: Out, g: Graph, cfg: dict):
    if args.action != "list" and not args.name:
        raise ObError(f"branch {args.action} needs a name")
    data = g.branch_op(args.action, args.name, args.base)
    out.emit(data, json.dumps(data, indent=2))


def cmd_maintain(args, out: Out, g: Graph, cfg: dict):
    if g.target:
        raise ObError("maintenance runs against storage; run it where the cluster storage is reachable")
    report = {"optimize": g.maintain(["optimize"])}
    if args.cleanup:
        report["cleanup"] = g.maintain(["cleanup", "--keep", str(args.keep), "--confirm"])
    out.emit(report, "optimized" + (f"; kept the newest {args.keep} commits" if args.cleanup else ""))


# ---------------------------------------------------------------------------
# Entry point


def build_parser() -> argparse.ArgumentParser:
    # Colored help costs a 30 ms import on every run; ob is called in tight agent loops.
    plain = {"color": False} if sys.version_info >= (3, 14) else {}
    p = argparse.ArgumentParser(prog="ob", description="Beads on Omnigraph: issue tracking for coding agents.",
                                **plain)
    def global_flags(parser, suppress=False):
        unset = {"default": argparse.SUPPRESS} if suppress else {}
        parser.add_argument("--json", action="store_true", help="machine-readable output", **unset)
        parser.add_argument("--dir", help="ob directory (default: nearest .ob/, or $OB_DIR)", **unset)
        parser.add_argument("--as", dest="actor", help="actor for this command (default: $OB_ACTOR, config, git email)",
                            **unset)
        parser.add_argument("--branch", help="read and write a graph branch instead of main", **unset)

    global_flags(p)
    # The same flags after the subcommand (`ob ready --json`), as bd accepts
    # them. SUPPRESS leaves the value parsed before the subcommand alone.
    common = argparse.ArgumentParser(add_help=False, **plain)
    global_flags(common, suppress=True)
    subparsers = p.add_subparsers(dest="command", required=True)

    class _Sub:  # every subcommand parser opts out of color too
        @staticmethod
        def add_parser(name, **kw):
            return subparsers.add_parser(name, parents=[common], **plain, **kw)

    sub = _Sub()

    s = sub.add_parser("init", help="create a local graph, or point at a served one")
    s.add_argument("--prefix", default="ob")
    s.add_argument("--store", help="local graph path or file:// URI (default .ob/graph.omni)")
    s.add_argument("--target", help="server target in the operator configuration (served mode)")
    s.add_argument("--graph", default="beads", help="graph id on the server")
    s.add_argument("--server", help=argparse.SUPPRESS)  # Omnigraph 0.13; refused with a pointer to --target
    s.add_argument("--embed", action="store_true", help="store title and memory embeddings")
    s.set_defaults(fn=cmd_init, needs_graph=False)

    s = sub.add_parser("onboard", help="print agent instructions for AGENTS.md")
    s.set_defaults(fn=cmd_onboard, needs_graph=False)

    s = sub.add_parser("prime", help="session context: your work, ready work, memories")
    s.set_defaults(fn=cmd_prime)

    s = sub.add_parser("create", help="file an issue (one commit, links included)")
    s.add_argument("title")
    s.add_argument("-t", "--type", default="task", choices=KINDS)
    s.add_argument("-p", "--priority", type=int, default=2, choices=range(5))
    s.add_argument("-d", "--description")
    s.add_argument("--design")
    s.add_argument("--acceptance")
    s.add_argument("--notes")
    s.add_argument("-a", "--assignee")
    s.add_argument("-l", "--labels", action="append")
    s.add_argument("--deps", action="append", help="ids this waits on; type:id for other links")
    s.add_argument("--parent")
    s.add_argument("--discovered-from")
    s.add_argument("--defer", help="hide from ready until (2h, 3d, ISO time)")
    s.add_argument("--due")
    s.add_argument("--external-ref")
    s.add_argument("--metadata", help="JSON object")
    s.add_argument("--id", help="explicit id")
    s.set_defaults(fn=cmd_create)

    s = sub.add_parser("show", help="an issue with its links, comments and memories")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_show)

    def filters(sp):
        sp.add_argument("-t", "--type", action="append")
        sp.add_argument("--exclude-type", action="append")
        sp.add_argument("-l", "--label", action="append")
        sp.add_argument("-a", "--assignee", help="name, 'me' or 'none'")
        sp.add_argument("--priority-max", type=int)
        sp.add_argument("-n", "--limit", type=int, default=50)

    s = sub.add_parser("ready", help="claimable work")
    filters(s)
    s.add_argument("--claim", action="store_true", help="atomically claim the first match")
    s.add_argument("--lease", help="claim lease, e.g. 2h")
    s.set_defaults(fn=cmd_ready)

    s = sub.add_parser("list", help="issues by status")
    filters(s)
    s.add_argument("-s", "--status", action="append")
    s.add_argument("--all", action="store_true", help="include closed")
    s.set_defaults(fn=cmd_list)

    s = sub.add_parser("blocked", help="issues waiting on open work, and why")
    s.set_defaults(fn=cmd_blocked)

    s = sub.add_parser("update", help="edit fields (per-issue compare-and-swap)")
    s.add_argument("id")
    for flag in ("title", "description", "design", "acceptance", "notes", "assignee", "external_ref",
                 "metadata"):
        s.add_argument(f"--{flag.replace('_', '-')}")
    s.add_argument("-t", "--type", choices=KINDS)
    s.add_argument("-s", "--status", choices=STATUSES)
    s.add_argument("-p", "--priority", type=int, choices=range(5))
    s.add_argument("--defer")
    s.add_argument("--due")
    s.add_argument("--add-label", action="append")
    s.add_argument("--remove-label", action="append")
    s.add_argument("--claim", action="store_true")
    s.add_argument("--lease")
    s.add_argument("--reason")
    s.set_defaults(fn=cmd_update)

    s = sub.add_parser("claim", help="atomically take an open issue")
    s.add_argument("id")
    s.add_argument("--lease", help="e.g. 2h; `ob reclaim` reopens it after expiry")
    s.set_defaults(fn=cmd_claim)

    s = sub.add_parser("release", help="give back an issue you hold")
    s.add_argument("id")
    s.set_defaults(fn=cmd_release)

    s = sub.add_parser("renew", help="extend your lease on an issue")
    s.add_argument("id")
    s.add_argument("--lease", default="2h")
    s.set_defaults(fn=cmd_renew)

    s = sub.add_parser("reclaim", help="reopen issues whose lease expired")
    s.set_defaults(fn=cmd_reclaim)

    s = sub.add_parser("close", help="finish issues (one commit)")
    s.add_argument("ids", nargs="+")
    s.add_argument("-r", "--reason")
    s.add_argument("-f", "--force", action="store_true", help="close despite open blockers or children")
    s.set_defaults(fn=cmd_close)

    s = sub.add_parser("reopen")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_reopen)

    s = sub.add_parser("defer", help="put issues on ice")
    s.add_argument("ids", nargs="+")
    s.add_argument("--until")
    s.set_defaults(fn=cmd_defer)

    s = sub.add_parser("undefer")
    s.add_argument("ids", nargs="+")
    s.set_defaults(fn=cmd_undefer)

    s = sub.add_parser("label", help="add or remove labels")
    s.add_argument("action", choices=["add", "rm"])
    s.add_argument("id")
    s.add_argument("labels", nargs="+")
    s.set_defaults(fn=cmd_label)

    s = sub.add_parser("dep", help="link issues: `dep add A B` means A waits on B")
    s.add_argument("action", choices=["add", "rm", "list", "tree"])
    s.add_argument("issue")
    s.add_argument("target", nargs="?")
    s.add_argument("--type", default="blocks", help=", ".join(sorted(LINK_TYPES)))
    s.set_defaults(fn=cmd_dep)

    s = sub.add_parser("comment", help="comment on an issue")
    s.add_argument("id")
    s.add_argument("text")
    s.set_defaults(fn=cmd_comment)

    s = sub.add_parser("search", help="full-text search")
    s.add_argument("query")
    s.set_defaults(fn=cmd_search)

    s = sub.add_parser("similar", help="semantically similar issues (needs embeddings)")
    s.add_argument("text", help="an issue id or free text")
    s.set_defaults(fn=cmd_similar)

    s = sub.add_parser("remember", help="store a durable project memory")
    s.add_argument("text")
    s.add_argument("--key")
    s.add_argument("--about", help="link the memory to an issue")
    s.set_defaults(fn=cmd_remember)

    s = sub.add_parser("recall", help="list or search memories")
    s.add_argument("query", nargs="?")
    s.add_argument("--semantic", action="store_true", help="rank by meaning (needs embeddings)")
    s.set_defaults(fn=cmd_recall)
    s = sub.add_parser("memories", help="list memories")
    s.set_defaults(fn=cmd_recall, query=None, semantic=False)

    s = sub.add_parser("forget", help="delete a memory")
    s.add_argument("key")
    s.set_defaults(fn=cmd_forget)

    s = sub.add_parser("history", help="who changed an issue, from commit history")
    s.add_argument("id")
    s.set_defaults(fn=cmd_history)

    s = sub.add_parser("stats", help="counts by status, ready and blocked")
    s.set_defaults(fn=cmd_stats)

    s = sub.add_parser("import", help="import a bd (beads) JSONL export")
    s.add_argument("file")
    s.set_defaults(fn=cmd_import)

    s = sub.add_parser("export", help="export issues as bd-compatible JSONL")
    s.add_argument("-o", "--output")
    s.set_defaults(fn=cmd_export)

    s = sub.add_parser("branch", help="plan on a branch, merge after review")
    s.add_argument("action", choices=["list", "create", "merge", "delete"])
    s.add_argument("name", nargs="?")
    s.add_argument("--base", default="main", help="fork from / merge into")
    s.set_defaults(fn=cmd_branch)

    s = sub.add_parser("maintain", help="compact storage; --cleanup also drops old versions")
    s.add_argument("--cleanup", action="store_true")
    s.add_argument("--keep", type=int, default=100)
    s.set_defaults(fn=cmd_maintain)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out = Out(args.json)
    try:
        if not getattr(args, "needs_graph", True):
            args.fn(args, out)
            return 0
        cfg_dir, cfg = load_config(args)
        g = Graph(cfg, cfg_dir, args.actor or default_actor(cfg), args.branch)
        args.fn(args, out, g, cfg)
        return 0
    except ObError as exc:
        message = str(exc)
        unknown = isinstance(exc, UnknownOutcome)
        if unknown:
            message += ("; the write may have landed. Read the issue (`ob show <id>`) before running "
                        "the command again")
        if args.json:
            print(json.dumps({"error": message, **({"outcome": "unknown"} if unknown else {}),
                              **({"detail": exc.payload} if exc.payload else {})}, indent=2))
        else:
            print(f"ob: {message}", file=sys.stderr)
        return 3 if unknown else 1


if __name__ == "__main__":
    sys.exit(main())
