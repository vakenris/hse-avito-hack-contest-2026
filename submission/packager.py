"""Package one verified local finding per unresolved pair."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ALLOWED = {"wrong_answer", "runtime_error"}


def package(output, directories, progress):
    selected = {}
    for directory in directories:
        for candidate in sorted(Path(directory).glob("*.in")):
            pair = candidate.stem
            if not re.fullmatch(r"[0-9]+-[0-9]+", pair):
                continue
            if pair in selected or progress.get(pair) == "HACKED":
                continue
            evidence = candidate.with_suffix(".json")
            if not evidence.is_file():
                continue
            data = candidate.read_bytes()
            report = json.loads(evidence.read_text())
            if (report.get("pair") == pair and report.get("status") in ALLOWED
                    and report.get("input_sha256") == hashlib.sha256(data).hexdigest()):
                selected[pair] = data
    if not selected:
        return []
    if len(selected) > 128 or sum(map(len, selected.values())) > 20 * 1024 * 1024:
        raise ValueError("Package exceeds the confirmed archive limits")
    with ZipFile(output, "x", ZIP_DEFLATED) as archive:
        for pair, data in sorted(selected.items()):
            archive.writestr(f"{pair}.in", data)
    if output.stat().st_size > 15 * 1024 * 1024:
        output.unlink()
        raise ValueError("Package exceeds the confirmed upload limit")
    return sorted(selected)
