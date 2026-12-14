"""Per-request inventory evidence. Never consult today's installation for past availability."""
import datetime
import hashlib
import re

FIELDS = set("source sessionHash promptHash target config entry status at ref".split())


def validate(proof):
    if not isinstance(proof, dict) or set(proof) != FIELDS:
        raise ValueError("expected a per-request inventory record")
    for key in ("sessionHash", "promptHash", "entry", "ref"):
        if key == "entry" and proof[key] is None:
            continue
        if not isinstance(proof[key], str) or not re.fullmatch("[a-f0-9]{64}", proof[key]):
            raise ValueError("expected inventory hashes")
    if proof["source"] not in ("request-inventory", "session-manifest"):
        raise ValueError("use recorded inventory only")
    if proof["status"] not in ("visible", "absent", "disabled", "unknown", "hidden"):
        raise ValueError("invalid inventory status")
    timestamp(proof["at"])


def timestamp(at):
    if not isinstance(at, str) or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?Z", at):
        raise ValueError("UTC request timestamp required")
    if datetime.datetime.fromisoformat(at[:-1]) > datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None):
        raise ValueError("future inventory")


def exclusion(case, obs, session_hash=None):
    if case.get("mode") != "historical":
        return None
    proof = obs.get("inventory")
    if not proof:
        return "unknown-inventory"
    if session_hash is None and isinstance(obs.get("session"), str):
        session_hash = hashlib.sha256(obs["session"].encode()).hexdigest()
    if (not session_hash or proof.get("sessionHash") != session_hash
            or proof.get("at") != case.get("at")
            or proof.get("target") != case.get("target") or proof.get("config") != case["config"]
            or proof.get("promptHash") != case.get("promptHash")):
        return "unmatched-inventory"
    if proof.get("status") != "visible":
        return "inventory-" + proof["status"]
    if not proof.get("entry") or not case.get("entry"):
        return "unknown-version"
    if proof["entry"] != case["entry"]:
        return "different-version"
    if any(e[2] == "fixture" for e in obs["events"]):
        return "synthetic-history"
    return None
