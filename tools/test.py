"""Run the same isolated suites as the standalone Skill, from any directory."""
from pathlib import Path
import subprocess
import sys

if __name__ == '__main__':
    entry = Path(__file__).resolve().parents[1] / 'cad-drawing/scripts/run_tests.py'
    sys.exit(subprocess.call([sys.executable, str(entry)]))
