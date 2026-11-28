"""Persist and reconcile one official submission using the organizer's client."""
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path


def save(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n")
    temporary.replace(path)


def official(client, *arguments):
    result = subprocess.run(
        [sys.executable, str(client), *map(str, arguments)],
        env={"PATH": os.defpath, "HACK_TOKEN": os.environ["TEAM_API_KEY"]},
        capture_output=True, text=True, timeout=35,
    )
    value = json.loads(result.stdout)
    if result.returncode or "error" in value:
        raise RuntimeError(value.get("error", "Official client failed"))
    return value


def reconcile(client: Path, input_file: Path):
    pair = input_file.stem
    evidence = json.loads(input_file.with_suffix(".json").read_text())
    digest = hashlib.sha256(input_file.read_bytes()).hexdigest()
    if (input_file.suffix != ".in" or evidence.get("pair") != pair
            or evidence.get("status") not in {"wrong_answer", "runtime_error"}
            or evidence.get("input_sha256") != digest):
        raise ValueError("Input must match saved evidence for a local finding")
    state_file = input_file.with_suffix(".submission.json")
    with input_file.with_suffix(".submission.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if state_file.exists():
            state = json.loads(state_file.read_text())
            if state["input_sha256"] != digest:
                raise ValueError("Input changed after submission intent was recorded")
        else:
            target = official(client, "problem", pair)
            if target.get("id") != pair or target.get("input_filename") != input_file.name:
                raise ValueError("Official target does not match the finding")
            state = {"input_sha256": digest, "key": str(uuid.uuid4())}
            save(state_file, state)
        if state.get("state") == "DONE":
            return state
        if "submission_id" not in state:
            result = official(client, "submit", input_file, "--key", state["key"])
            state["submission_id"] = result["submission_id"]
            state.update({k: result[k] for k in ("state", "poll_after_ms") if k in result})
            save(state_file, state)
            return state
        result = official(client, "status", state["submission_id"])
        if result.get("submission_id") != state["submission_id"]:
            raise RuntimeError("Official status returned an unexpected submission id")
        state.update({k: result[k] for k in ("state", "poll_after_ms", "results") if k in result})
        save(state_file, state)
        return state
