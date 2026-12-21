"""Run one of the retrieval studies from the repository root."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = {
    "exp9": "exp9_dense/bench.py",
    "exp10": "exp10_replacements/bench.py",
    "exp11": "exp11_erp/dataset.py",
    "exp11-bench": "exp11_erp/bench.py",
    "exp12": "exp12_agentic/run12.py",
    "exp13-review": "exp13_discovery/inspect13.py",
    "exp14": "exp14_debian/run14.py",
    "exp14-replay": "exp14_debian/replay14.py",
}


def main(args):
    if not args or args[0] not in SCRIPTS:
        print("Usage: python lab.py <study> [arguments]")
        print("Studies:", ", ".join(SCRIPTS))
        return 0 if not args or args[0] in {"-h", "--help"} else 2
    script = ROOT / "experiments" / SCRIPTS[args[0]]
    return subprocess.call([sys.executable, str(script), *args[1:]], cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
