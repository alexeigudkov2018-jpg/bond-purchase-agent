"""Smoke: полная сборка терминала не деградировала до sync-slim."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_terminal_integrity_script():
    script = ROOT / "scripts" / "verify_terminal_integrity.py"
    r = subprocess.run(
        [sys.executable, str(script)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, (r.stdout + r.stderr)[-4000:]