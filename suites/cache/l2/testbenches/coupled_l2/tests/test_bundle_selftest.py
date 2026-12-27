"""Check the exact native binding and the exclusive input owner registry."""

from ucv.runtime import historical_path

import csv
from dataclasses import replace
from pathlib import Path

import pytest

from ..env.bundle import KEYWORD_INPUTS

from suites.cache.l2.testbenches.coupled_l2.env.bundle import PUBLIC_FIELDS, CoupledL2Bundle


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_bundle_metadata(coupled_l2_native_dut):
    port_table = (
        historical_path("l2", "coupled_l2") / "operator_inputs/rtl2spec/evidence/ports.csv"
    )
    with port_table.open(encoding="utf-8", newline="") as source:
        expected = {
            row["name"]: (row["direction"], int(row["width"]))
            for row in csv.DictReader(source)
        }
    assert len(expected) == 321
    expected.update(dict.fromkeys(KEYWORD_INPUTS, ("input", 1)))
    bundle = CoupledL2Bundle(coupled_l2_native_dut)
    actual = {name: (item.direction, item.width) for name, item in bundle.metadata.items()}
    assert actual == expected
    assert len(actual) == 325
    assert sum(direction == "input" for direction, _ in actual.values()) == 155


@pytest.mark.selftest
@pytest.mark.envcheck
def test_native_bundle_rejects_mismaps_and_claim_conflicts(coupled_l2_native_dut):
    fields = {field.name: field for field in PUBLIC_FIELDS}

    class WrongResetBinding:
        reset = coupled_l2_native_dut.clock

        def __getattr__(self, name):
            return getattr(coupled_l2_native_dut, name)

    with pytest.raises(ValueError, match="reset: native port alias"):
        CoupledL2Bundle(WrongResetBinding())

    with pytest.raises(ValueError, match="ports differ.*reset"):
        CoupledL2Bundle(coupled_l2_native_dut, (*PUBLIC_FIELDS[:1], *PUBLIC_FIELDS[2:]))
    with pytest.raises(ValueError, match="duplicate field"):
        CoupledL2Bundle(coupled_l2_native_dut, (*PUBLIC_FIELDS, fields["reset"]))

    data = "io_lcreditCHI_rx_dat_flit"
    for bad, error in (
        (replace(fields[data], width=421), "expected width 421, got 422"),
        (replace(fields[data], direction="output"), "expected output"),
    ):
        with pytest.raises(ValueError, match=error):
            CoupledL2Bundle(coupled_l2_native_dut, tuple(
                bad if field.name == data else field for field in PUBLIC_FIELDS
            ))

    bundle = CoupledL2Bundle(coupled_l2_native_dut)
    with pytest.raises(RuntimeError, match="already has a bound input owner"):
        CoupledL2Bundle(coupled_l2_native_dut)
    with pytest.raises(RuntimeError, match="clock: already claimed"):
        bundle.claim("second clock", ("clock",))
    with pytest.raises(ValueError, match="cannot drive a DUT output"):
        bundle.claim("driver", ("io_l2Miss",))

    first, second = "auto_in_0_b_ready", "auto_in_3_d_ready"
    claim = bundle.claim("L1 consumer 0", (first,))
    with pytest.raises(RuntimeError, match=f"{first}: already claimed"):
        bundle.claim("overlapping consumer", (second, first))
    other = bundle.claim("L1 consumer 3", (second,))
    with pytest.raises(ValueError, match="outside this input claim"):
        claim.write({first: 1, second: 1})
    with pytest.raises(ValueError, match="expected unsigned 1-bit integer"):
        other.write({second: 2})
    assert (bundle.read(first), bundle.read(second)) == (0, 0)
    claim.write({first: 1})
    assert (bundle.read(first), bundle.read(second)) == (1, 0)
