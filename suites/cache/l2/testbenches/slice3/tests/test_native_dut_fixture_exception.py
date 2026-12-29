"""Exercise root fixture teardown after a body exception in a child pytest."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from suites.cache.l2 import ROOT


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROBE_FILE = PROJECT_ROOT / "tests" / "_native_dut_fixture_exception_probe.py"
INTENTIONAL_ERROR = "SLICE3_INTENTIONAL_FIXTURE_BODY_ERROR"


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_dut_fixture_releases_after_body_exception(request, tmp_path):
    evidence = tmp_path / "native-dut-exception-lifecycle.json"
    slice3_env = os.environ.copy()
    slice3_env["SLICE3_NATIVE_DUT_PROBE_LOG"] = str(evidence)

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-p", "no:cacheprovider",
        "-c",
        str(ROOT / "pytest.ini"),
    ]
    command.extend(
        [
            "-o",
            "python_files=_native_dut_fixture_exception_probe.py",
            str(PROBE_FILE),
        ]
    )
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=slice3_env,
        capture_output=True,
        text=True,
        timeout=300,
    )
    combined_output = f"{result.stdout}\n{result.stderr}"

    assert result.returncode == 1, combined_output
    assert INTENTIONAL_ERROR in combined_output, combined_output
    assert "1 failed" in combined_output, combined_output
    assert evidence.is_file(), combined_output

    lifecycle = json.loads(evidence.read_text(encoding="utf-8"))
    assert lifecycle["explicit_finish_count"] == 1, lifecycle
    assert lifecycle["declared_seed"] == lifecycle["requested_seed"], lifecycle
    assert len(lifecycle["constructor"]) == 1, lifecycle

    constructor = lifecycle["constructor"][0]
    native_args = [*constructor["args"], *constructor["kwargs"].values()]
    seed_token = f"+verilator+seed+{lifecycle['requested_seed']}"
    assert any(
        isinstance(value, str) and seed_token in value for value in native_args
    ), lifecycle
