"""Join reviewed conversation observations to independent, contemporaneous inventories."""
import argparse
import datetime
import os
from pathlib import Path
from collections import Counter
from contextlib import closing
import json
import sqlite3
import sys

import availability
import check
from reads import classify


def snapshot(target, request):
    """Capture a currently visible file at request start. Never backfill a past chat."""
    availability.timestamp(request["at"])
    captured = datetime.datetime.now(datetime.timezone.utc)
    at = datetime.datetime.fromisoformat(request["at"][:-1]).replace(tzinfo=datetime.timezone.utc)
    check.require((captured-at).total_seconds() <= 300, "too late to capture a startup inventory")
    path = Path(target).expanduser()
    check.require(path.is_absolute(), "use the host-reported absolute skill directory")
    info = check.scan(str(path))["copies"][0]
    name = info["name"]
    visible = request["visible"]
    check.require(isinstance(visible,dict) and name in visible and
                  Path(visible[name]).expanduser().resolve()==Path(info["path"])/"SKILL.md",
                  "missing or different host-listed file")
    entry_path = Path(info["path"])/"SKILL.md"
    check.require(entry_path.stat().st_mtime <= at.timestamp() and
                  check.digest(entry_path.read_text(encoding="utf-8")) == info["entry"],
                  "file changed after request start")
    check.require(isinstance(request["prompt"],str) and request["prompt"].strip(), "missing prompt")
    return dict(at=request["at"],session=check.token(request["session"]),source="request-inventory",
                ref=check.token(request["ref"]),config=check.token(request["config"]),
                target=check.token(name),entry=info["entry"],status="visible",
                promptHash=check.digest(request["prompt"]))


def join(cfg, payload):
    cases = {c["id"]: c for c in cfg["cases"]}
    manifests = {}
    inventories = list(payload.get("inventories", []))
    for chat in payload["chats"]:
        path = check.ROOT/"inventories"/(check.digest(chat["observation"]["session"])+".json")
        if path.is_file() and not path.is_symlink():
            inventories.append(json.loads(path.read_text()))
    for manifest in inventories:
        # Multiple copies, contradictory statuses or versions cannot establish visibility.
        key = (manifest["session"], manifest["at"], manifest["target"])
        manifests[key] = None if key in manifests else manifest
    items = []
    for row in payload["chats"]:
        case = cases[row["id"]]
        obs = dict(row["observation"])
        check.require("inventory" not in obs, "supply inventories separately")
        check.require(check.digest(row["prompt"]) == case["promptHash"] and row["at"] == case["at"],
                      "chat does not match the frozen request")
        record = manifests.get((obs["session"], row["at"], cfg["target"]))
        if record:
            obs["inventory"] = dict(source=record["source"], at=record["at"],
                sessionHash=check.digest(record["session"]), promptHash=record["promptHash"],
                target=record["target"], entry=record.get("entry"), status=record["status"],
                config=record["config"], ref=check.digest(record["ref"]))
            check.require(isinstance(record["ref"], str) and record["ref"].strip(), "missing inventory reference")
        items.append(dict(id=case["id"], observation=obs))
    return items


def analyse(db):
    cfg = check.load(db)
    first = {}
    for row in check.review_history(cfg, check.rows(db)):
        first.setdefault(row["id"], row)
    counts = Counter()
    misses = {}
    for c in cfg["cases"]:
        if c["mode"] != "historical" or c.get("reminder") or c.get("holdout"):
            continue
        if c["kind"] not in ("blind", "indirect") or "loaded" not in c["steps"]:
            continue
        row = first.get(c["id"])
        if not row or not row["finished"]:
            counts["pending"] += 1
            continue
        obs = json.loads(row["evidence"])
        result = "unknown"
        if not row.get("original") and not obs.get("fault") and row["verdict"] in ("passed", "failed"):
            result = classify(c, obs, row["session"])
        counts[result if result != "unknown" else "excluded-" + row["reason"]] += 1
        if result == "miss" and row["reason"] == "missing-loaded":
            misses[c["id"]] = dict(config=c["config"], entry=c["entry"], promptHash=c["promptHash"])
    return dict(target=cfg["target"], counts=dict(counts), misses=misses)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["import", "analyse", "snapshot"])
    parser.add_argument("run")
    args = parser.parse_args()
    if args.action == "snapshot":
        os.umask(0o077)
        result = snapshot(args.run, json.load(sys.stdin))
        folder = check.ROOT/"inventories"
        check.ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
        folder.mkdir(mode=0o700,exist_ok=True)
        for path in (check.ROOT,folder):
            check.require(not path.is_symlink() and path.stat().st_uid==os.getuid()
                          and not path.stat().st_mode&0o077,"private folder required")
        path = folder/(check.digest(result["session"])+".json")
        with path.open("x") as f:
            json.dump(result,f)
        print(json.dumps({"inventory":str(path)}))
        return
    with closing(check.open_db(args.run)) as db:
        if args.action == "import":
            items = join(check.load(db), json.load(sys.stdin))
            with db:
                check.import_history(db, items)
        print(json.dumps(analyse(db), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError, sqlite3.Error, AttributeError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else "Invalid history or ledger")
