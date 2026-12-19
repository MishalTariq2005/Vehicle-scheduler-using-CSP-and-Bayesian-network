"""Load parameters: instance.json + config.yaml overrides. Nothing else is hard-coded."""
import json
import os
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
# Where tables/figures go. run_all.py --quick sets OEL_RESULTS=results/quick so a quick viva rerun never
# overwrites the full results used in the report.
RESULTS = ROOT / os.environ.get("OEL_RESULTS", "results")
RESULTS.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))          # so we can import the instructor's oel_instance.py
from oel_instance import stamp          # noqa: E402  (never modify oel_instance.py, only import)


def load_config():
    """Read config.yaml. Why: one human-editable file for members, twist flags, LLM model, overrides."""
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def members():
    """Members as a list of (name, cms) tuples, the format stamp() expects."""
    return [tuple(m) for m in load_config()["members"]]


def cms_seed(tag=""):
    """Integer seed derived from our CMS IDs (+ a tag). Why: every random choice is reproducible
    by anyone who knows the IDs, and different tags give independent streams."""
    import hashlib
    key = "|".join(sorted(cms for _, cms in members())) + "|" + tag
    return int(hashlib.sha256(key.encode()).hexdigest()[:16], 16)


def load_params(apply_overrides=True):
    """Instance + twist params with config.yaml overrides applied on top.
    Why: the instructor edits only config.yaml in the viva; instance.json stays as generated.
    apply_overrides=False gives the original instance (used by the self-checks, which test the code,
    not a live-changed scenario)."""
    cfg = load_config()
    with open(ROOT / cfg["instance_file"], encoding="utf-8") as f:
        params = json.load(f)
    if apply_overrides:
        params.update(cfg.get("overrides") or {})
        # project values (fleet_size, parcels_per_day, risk_lambda, disruptions, ...) are changed one key at a time
        params["project_extension"] = {**params.get("project_extension", {}), **(cfg.get("project_overrides") or {})}
    params["project"] = cfg.get("project") or {}       # our own project design knobs (slot length, class mix, ...)
    params["twists_enabled"] = cfg["twists_enabled"]
    params["llm"] = cfg["llm"]
    params["game"] = cfg["game"]
    params["stamp"] = stamp(members())
    return params
