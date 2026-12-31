"""Run each suite in isolation, from any directory. No online services needed."""
from pathlib import Path
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
for suite in ("test_cad.py", "test_assistant.py", "assembly/test_train.py",
              "solid/test_mechanism.py", "solid/test_pipeline.py",
              "solid/tests_design.py", "solid/test_review.py", "solid/test_projection_checks.py"):
    subprocess.run([sys.executable, str(root / 'scripts' / suite)], cwd=root, check=True)
