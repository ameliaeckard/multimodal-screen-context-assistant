# -------------------------
# Last Edited by: Amelia on 11/30/2026
# Records reproducibility metadata for evaluation runs. It includes dependency versions and manifest checksums without credentials.
# -------------------------
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version, PackageNotFoundError
import json
import platform
import subprocess
import uuid


def git_value(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              check=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def collect_metadata(manifest, *, experiment, models, config, trials, planned_calls, synthetic=False):
    manifest_bytes = manifest.read_bytes()
    raw = json.loads(manifest_bytes)
    deps = {}
    for package in ("openai", "Pillow", "matplotlib", "numpy", "pytest", "PyAutoGUI", "pynput", "pyperclip"):
        try:
            deps[package] = version(package)
        except PackageNotFoundError:
            deps[package] = None
    dirty = git_value("status", "--porcelain", "--untracked-files=no")
    return {"experiment_id": uuid.uuid4().hex, "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "git_commit": git_value("rev-parse", "HEAD"), "git_tracked_dirty": None if dirty is None else bool(dirty),
            "python": platform.python_version(), "platform": platform.system(),
            "platform_release": platform.release(), "experiment": experiment,
            "models": list(models), "config": dict(config), "trials": trials,
            "planned_calls": planned_calls, "manifest_id": raw.get("dataset_id"),
            "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
            "data_origin": "synthetic_test" if synthetic else raw.get("data_origin", "user_supplied_unverified"),
            "synthetic": synthetic or raw.get("data_origin") == "synthetic_test",
            "dependencies": deps}
