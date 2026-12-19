"""Regenerate every table and figure into results/ with one command.

  python run_all.py            full run (~15 min on our laptop), LLM part from the reply cache
  python run_all.py --quick    fewer games, no tuning/ablation (~2-5 min), written to results/quick/: live viva changes
  python run_all.py --llm      also call Ollama for any LLM reply that is not cached yet (slow on CPU)
  python run_all.py --quick --oel-only   OEL Parts A-E only (no project steps): the OEL viva's live rerun
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QUICK = "--quick" in sys.argv
if QUICK:
    os.environ["OEL_RESULTS"] = "results/quick"   # quick reruns go to results/quick (full results stay untouched)
sys.path.insert(0, str(ROOT / "src"))
from config import RESULTS, load_params   # noqa: E402
STEPS = [
    ("Instance + twist parameters", ["src/make_instance_json.py"]),
    ("Grid figure", ["src/plot_grid.py"]),
    ("Part A: cost-map benchmark", ["src/costmap_bench.py"]),
    ("Part A: reflex-agent demo", ["src/world.py"]),
    ("Part B: route planning", ["src/part_b.py"] + (["--quick"] if QUICK else [])),
    ("Part C: rival agent vs the smart chaser (node counts, all-positive weight tuning, games, slip)",
     ["src/part_c_smart.py"] + (["--quick"] if QUICK else [])),
    ("Part C: no rival vs smart chaser + robot without a rival", ["src/part_c.py"] + (["--quick"] if QUICK else [])),
    ("Part D: LLM dispatcher", ["src/part_d.py"] + ([] if "--llm" in sys.argv else ["--skip-llm"])),
    ("Part E: heuristic ablation", ["src/part_e.py"]),
    ("Self-checks", ["tests/test_core.py"]),
    # ---- semester project (Smart City Delivery Control Tower): results/project/ (Task 1 = the Part C smart-chaser step)
    ("Project Task 2: fleet CSP", ["src/project_csp.py"] + (["--quick"] if QUICK else [])),
    ("Project Task 3: delivery-risk Bayesian network", ["src/project_risk.py"] + (["--quick"] if QUICK else [])),
    ("Project Task 4: control tower C0 / C1 / C2", ["src/project_integration.py"] + (["--quick"] if QUICK else [])),
    ("Project Task 4: LLM dispatcher (4 tools)", ["src/project_dispatcher.py"] + ([] if "--llm" in sys.argv else ["--skip-llm"])),
    ("Project self-checks", ["tests/test_project.py"]),
]
if QUICK:   # the ablation uses its own random scenarios and changes little with live parameters: skip it in quick mode
    STEPS = [s for s in STEPS if not s[0].startswith("Part E")]
if "--oel-only" in sys.argv:   # OEL viva: only Parts A-E (a quick OEL rerun then fits in the 5-minute live-change limit)
    STEPS = [s for s in STEPS if not s[0].startswith("Project")]


def main():
    """Run each step as its own process (fresh state, its own argv) and stop at the first failure."""
    print(load_params()["stamp"])
    t_all = time.time()
    for name, cmd in STEPS:
        t = time.time()
        print(f"\n=== {name} ===", flush=True)
        r = subprocess.run([sys.executable, *cmd], cwd=ROOT)
        if r.returncode:
            sys.exit(f"FAILED: {name} (exit code {r.returncode})")
        print(f"--- {name}: {time.time() - t:.0f} s", flush=True)
    print(f"\nAll done in {(time.time() - t_all) / 60:.1f} min. Results are in {RESULTS}")
    print(load_params()["stamp"])


if __name__ == "__main__":
    main()
