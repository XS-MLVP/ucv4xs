"""Temporary selftest probe: inspect toffee_ut coverage_checks batch rules."""

import pathlib

import pytest


@pytest.mark.selftest
def test_probe_coverage_checks_source():
    import toffee_ut

    root = pathlib.Path(toffee_ut.__file__).resolve().parent
    chunks = []
    for path in sorted(root.rglob("*.py")):
        text = path.read_text(encoding="utf-8", errors="replace")
        if any(token in text for token in (
                "coverage_implementation", "coverage_checks", "essential", "batch")):
            chunks.append(f"=== {path.relative_to(root)} ===\n{text}")
    out = pathlib.Path("results/_toffee_ut_probe.txt")
    out.write_text("\n\n".join(chunks), encoding="utf-8")
    print("PROBE_CHUNKS", [item.splitlines()[0] for item in chunks], "chars", out.stat().st_size)
