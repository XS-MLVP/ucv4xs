"""Environment self-checks with known-good and single-deviation samples.

These nodes verify the Sbuffer environment binding, sampling, comparison and
completion chain.  They are selftests/envcheck only and do not count as DUT
functional coverage or hardware pass credit.
"""

import pytest
from toffee import Bin, CoverGroupDef, CoverPointDef, ScoreboardMismatch


SPEC_DCACHE_WIDTHS = {
    "vaddr": 50,
    "addr": 48,
    "data": 512,
    "mask": 64,
    "id": 6,
}


class Leaf:
    """Controlled readable leaf carrying an explicit width and integer."""

    def __init__(self, value, width):
        self._value = value
        self.width = width

    def as_int(self):
        return self._value


def make_dcache_snapshot(values, widths=None):
    widths = dict(SPEC_DCACHE_WIDTHS, **(widths or {}))
    return {
        "dcache": {
            f"req_{field}": Leaf(values[field], widths[field])
            for field in SPEC_DCACHE_WIDTHS
        }
    }


def make_dcache_values():
    return {
        "vaddr": 0x123456789ABC0 & ((1 << 50) - 1),
        "addr": 0x123456789AB0 & ((1 << 48) - 1),
        "data": 0x112233445566778899AABBCCDDEEFF00,
        "mask": 0x0000FFFF0000FFFF,
        "id": 0x05,
    }


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_accepts_known_good_and_rejects_single_field_error():
    """Same snapshot path passes on spec values and fails at the mutated field."""
    values = make_dcache_values()
    snapshot = make_dcache_snapshot(values)
    checker = env_checker()
    checker.check_dcache_req(snapshot, values)

    # Contract-allowed variation: a byte outside the expected mask is not
    # part of the compared payload and must pass.
    ignored = dict(values)
    ignored["data"] = values["data"] ^ (1 << 500)
    checker.check_dcache_req(snapshot, ignored)

    for field, wrong in (
        ("id", values["id"] ^ 0x01),
        ("mask", values["mask"] ^ (1 << 17)),
        ("addr", values["addr"] ^ (1 << 12)),
        ("data", values["data"] ^ (1 << 300)),
        ("vaddr", values["vaddr"] ^ (1 << 49)),
    ):
        expected = dict(values)
        expected[field] = wrong
        with pytest.raises(ScoreboardMismatch, match=f"dcache.req_{field}"):
            checker.check_dcache_req(snapshot, expected)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_trimmed_width_compares_readable_bits_and_reports_gap():
    """A trimmed output compares readable bits and records missing width."""
    values = make_dcache_values()
    trimmed = make_dcache_snapshot(values, widths={"data": 256})
    checker = env_checker()
    expected = dict(values)
    # High expected bits are not readable on the trimmed binding: low bits pass
    # and the missing range is reported separately.
    checker.check_dcache_req(trimmed, expected)
    assert {
        "field": "dcache.req_data",
        "expected_width": 512,
        "actual_width": 256,
        "missing_bits": [256, 512],
    } in checker.missing_widths
    # A wrong readable low bit still fails at the data comparison.
    bad = dict(expected)
    bad["data"] = values["data"] ^ (1 << 3)
    with pytest.raises(ScoreboardMismatch, match="dcache.req_data"):
        checker.check_dcache_req(trimmed, bad)

    # Restored spec-width snapshot: flipping only a restored high bit fails on
    # the same comparison path.
    restored = make_dcache_snapshot(values)
    bad_high = dict(expected)
    bad_high["data"] = values["data"] ^ (1 << 300)
    with pytest.raises(ScoreboardMismatch, match="dcache.req_data"):
        checker.check_dcache_req(restored, bad_high)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_checker_width_report_and_flags_negative_control():
    """Width mismatch report and flag comparison have paired controls."""
    checker = env_checker()
    checker.check_widths([])
    with pytest.raises(ScoreboardMismatch):
        checker.check_widths(
            [
                {
                    "field": "dcache.req_data",
                    "pin": "io_dcache_req_bits_data",
                    "expected_width": 512,
                    "actual_width": 256,
                }
            ]
        )
    snapshot = {
        "flags": {"sbempty": Leaf(1, 1), "sbFull": Leaf(0, 1)},
        "parent": {"flush_empty": Leaf(1, 1)},
    }
    checker.check_flags(
        snapshot, {"sbempty": 1, "sbFull": 0, "flush_empty": 1}
    )
    with pytest.raises(ScoreboardMismatch, match="flush_empty"):
        checker.check_flags(
            snapshot, {"sbempty": 1, "sbFull": 0, "flush_empty": 0}
        )


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_binding_reset_sample_and_monitor_chain(env):
    """Real DUT chain: bind ports, reset, sample, accept request, monitor write."""
    report = env.width_report()
    assert isinstance(report, list)
    for item in report:
        assert set(item) == {
            "field",
            "pin",
            "expected_width",
            "actual_width",
        }

    snap = await env.reset()
    env.checker.check_flags(
        snap, {"sbempty": 1, "sbFull": 0, "flush_empty": 1}
    )

    # Drive one legal request and verify the driver reports its acceptance.
    event = await env.send_enqueue(
        0,
        vaddr=0x40,
        data=0xAB,
        mask=0x1,
        addr=0x40,
        wline=0,
    )
    assert event is not None

    # Trigger a drain write and verify the dcache.req fire monitor delivers it.
    await env.pulse_flush(is_cmo=0)
    transfer = await env.wait_dcache_req(timeout_seconds=2.0)
    payload = transfer["payload"]
    env.checker.check_dcache_req(
        transfer["snapshot"],
        {
            "vaddr": 0x40,
            "addr": 0x40,
            "data": 0xAB,
            "mask": 0x1,
            "id": payload.id.as_int(),
        },
    )
    await env.finish(timeout_cycles=2, observe_cycles=1)


AUX_COVER = CoverGroupDef(
    "envcheck_aux",
    (
        CoverPointDef(
            "value",
            {"zero": Bin.values(0), "one": Bin.values(1)},
        ),
    ),
)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_auxiliary_coverage_hits_and_comparison_stays_independent():
    """A capture=False aux group records hits without blocking comparison."""
    group = AUX_COVER.instantiate("envcheck.aux", capture=False)
    assert group.point_coverage("value") == 0
    group.sample({"value": 1})
    assert group.point_coverage("value") > 0

    checker = env_checker()
    values = make_dcache_values()
    snapshot = make_dcache_snapshot(values)
    bad = dict(values)
    bad["id"] = values["id"] ^ 0x01
    with pytest.raises(ScoreboardMismatch, match="dcache.req_id"):
        checker.check_dcache_req(snapshot, bad)
    group.sample({"value": 0})
    assert not group.uncovered()


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_api_four_phase_contract_and_validation(env):
    """Public transaction API separates offer/accept/response/finish and validates input."""
    from ut_project.env import (
        RESPONSE_SPEC_WIDTHS,
        AcceptRecord,
        DcacheReqResponse,
        validate_enqueue_request,
    )

    legal = {
        "vaddr": 0x40,
        "data": 0xAB,
        "mask": 0x1,
        "addr": 0x40,
        "wline": 0,
    }
    assert validate_enqueue_request(0, legal) == legal
    with pytest.raises(KeyError, match="unknown enqueue fields"):
        validate_enqueue_request(0, dict(legal, extra=1))
    missing = dict(legal)
    missing.pop("mask")
    with pytest.raises(KeyError, match="missing enqueue fields"):
        validate_enqueue_request(0, missing)
    for field, bad in (
        ("vaddr", 1 << 50),
        ("data", 1 << 128),
        ("mask", 1 << 16),
        ("addr", 1 << 48),
        ("wline", 2),
    ):
        bad_req = dict(legal)
        bad_req[field] = bad
        with pytest.raises(ValueError, match=field):
            validate_enqueue_request(0, bad_req)
    with pytest.raises(ValueError):
        validate_enqueue_request(2, legal)

    with pytest.raises(KeyError, match="missing input bundle fields"):
        env.drive_inputs({})
    with pytest.raises(KeyError, match="unknown input bundle fields"):
        env.drive_inputs({"bogus": 1})
    with pytest.raises(ValueError, match="clock"):
        env.drive_inputs({"clock": 1})
    with pytest.raises(ValueError):
        await env.pulse_hit_resp(16)
    with pytest.raises(ValueError):
        await env.drive_forward(3, s0_vaddr=0, s1_paddr=0)

    await env.reset()
    offer = await env.offer_enqueue(0, **legal)
    assert offer.accepted is False
    accepted = await env.wait_enqueue_accepted(offer, timeout_seconds=2.0)
    assert isinstance(accepted, AcceptRecord)
    assert accepted.accepted is True
    assert accepted.request == legal

    await env.pulse_flush(is_cmo=0)
    response = await env.receive_dcache_req(timeout_seconds=2.0)
    assert isinstance(response, DcacheReqResponse)
    assert response.spec_widths == RESPONSE_SPEC_WIDTHS
    assert set(response.sampled_widths) == set(RESPONSE_SPEC_WIDTHS)
    assert all(isinstance(w, int) and w > 0 for w in response.sampled_widths.values())
    assert response.payload["vaddr"] == 0x40
    assert response.payload["addr"] == 0x40
    assert response.payload["mask"] == 0x1
    assert response.payload["data"] & 0xFF == 0xAB

    expected = {
        "vaddr": 0x40,
        "addr": 0x40,
        "data": 0xAB,
        "mask": 0x1,
        "id": response.payload["id"],
    }
    env.check_response(response, expected)
    with pytest.raises(KeyError, match="missing response fields"):
        env.check_response(
            response, {k: v for k, v in expected.items() if k != "id"}
        )
    with pytest.raises(KeyError, match="unknown response fields"):
        env.check_response(response, dict(expected, extra=1))
    await env.finish(timeout_cycles=2, observe_cycles=1)


def env_checker():
    from ut_project.env import SbufferChecker

    return SbufferChecker()
