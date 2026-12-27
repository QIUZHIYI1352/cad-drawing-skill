"""Run each test suite separately to isolate the CAD drawing state."""
from pathlib import Path
import subprocess
import sys

skill = Path(__file__).resolve().parents[1] / "cad-drawing"
suites = (
    "test_cad.py",
    "assembly/test_train.py",
    "solid/test_mechanism.py",
    "solid/test_pipeline.py",
    "solid/tests_design.py",
    "solid/test_review.py",
)
for suite in suites:
    subprocess.run([sys.executable, str(skill / "scripts" / suite)], cwd=skill, check=True)
