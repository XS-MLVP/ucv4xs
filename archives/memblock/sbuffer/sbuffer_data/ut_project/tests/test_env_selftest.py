"""Environment self-checks for SbufferData.

These checks use independent expected answers, paired positive/negative samples
sharing the same comparison path, and controlled width snapshots.  They are
environment self-checks (selftest/envcheck) and do not count as DUT functional
coverage credit.
"""

from __future__ import annotations

import pytest
from toffee import ScoreboardIncompleteError, ScoreboardMismatch

from ut_project.checker import compare_snapshot
from ut_project.coverage import instantiate_selftest
from ut_project.env import SPEC_WIDTHS
from ut_project.transactions import FlushRequest, WriteRequest


class _OverrideLeaf:
    def __init__(self, base, *, value=None, width=None, known=None):
        self.base = base
        self._value = value
        self._width = width
        self._known = known

    @property
    def width(self):
        return self._width if self._width is not None else self.base.width

    @property
    def is_known(self):
        if self._known is not None:
            return self._known
        return self.base.is_known

    def as_int(self):
        if self._value is not None:
            return self._value
        return self.base.as_int()


class _OverrideSection:
    def __init__(self, base, overrides):
        self.base = base
        self.overrides = overrides

    def __getitem__(self, key):
        if key in self.overrides:
            return self.overrides[key]
        return self.base[key]


class _OverrideSnapshot:
    """Derive a single-deviation negative sample from a positive snapshot."""

    def __init__(self, base, *, data=None, mask=None):
        self.base = base
        self.data = _OverrideSection(base["data"], data or {})
        self.mask = _OverrideSection(base["mask"], mask or {})

    def __getitem__(self, key):
        return self.data if key == "data" else self.mask


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_correct_sample(env):
    """A legal write is accepted, captured, committed and compared correctly."""
    await env.reset(cycles=2)
    assert env.reset_done

    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=1, mask=1, data=0xAB, vword_offset=0, wline=0
        )
    )
    # Capture edge must not apply the request yet.
    assert capture.expected.mask[0] == 0
    assert capture.expected.known[0] is False
    assert env.model.pending_count == 1

    commit = (await env.idle(1))[-1]
    assert env.model.pending_count == 0
    assert commit.expected.data[0] == 0xAB
    assert commit.expected.known[0] is True
    assert commit.expected.mask[0] == 1
    assert env.width_gaps == ()

    await env.finish(observe_cycles=1)
    assert env.coverage is not None
    print(
        "ENV_COVERAGE_SAMPLES",
        env.coverage.write.samples,
        env.coverage.flush.samples,
        env.coverage.reset.samples,
        env.coverage.timing.samples,
    )


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_finish_obligation(env):
    """finish() must not auto-commit or reset an unobserved request."""
    await env.reset(cycles=2)
    await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=1, mask=1, data=0x5C, vword_offset=0, wline=0
        )
    )
    with pytest.raises(ScoreboardIncompleteError):
        await env.finish()
    assert env.model.pending_count == 1
    # The request is still pending and has not been silently reset/committed.
    assert env.model.mask[0] == 0
    await env.idle(1)
    assert env.model.pending_count == 0
    await env.finish(observe_cycles=1)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_paired_positive_negative(env, ut_check):
    """Same input/expected/comparison path rejects one-field and timing errors."""
    await env.reset(cycles=2)
    capture = await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=1, mask=1, data=0xAB, vword_offset=0, wline=0
        )
    )
    commit = (await env.idle(1))[-1]
    expected_state = commit.expected
    positive_snapshot = commit.snapshot

    # Positive sample from the real DUT must pass the shared comparison path.
    positive = compare_snapshot(expected_state, positive_snapshot, SPEC_WIDTHS)
    ut_check("M-BYTE-SINGLE", expected=positive.expected, actual=positive.actual)

    # Wrong data field, total mask unchanged: reject at data[0].
    wrong_data = _OverrideSnapshot(
        positive_snapshot, data={"d_0_0_0": _OverrideLeaf(positive_snapshot["data"]["d_0_0_0"], value=0xAC)}
    )
    wrong_data_cmp = compare_snapshot(expected_state, wrong_data, SPEC_WIDTHS)
    with pytest.raises(ScoreboardMismatch, match="M-BYTE-SINGLE") as exc:
        ut_check("M-BYTE-SINGLE", expected=wrong_data_cmp.expected, actual=wrong_data_cmp.actual)
    assert "data[0]" in str(exc.value)

    # Wrong mask field, total count unchanged: reject at mask[0].
    wrong_mask = _OverrideSnapshot(
        positive_snapshot, mask={"m_0_0_0": _OverrideLeaf(positive_snapshot["mask"]["m_0_0_0"], value=0)}
    )
    wrong_mask_cmp = compare_snapshot(expected_state, wrong_mask, SPEC_WIDTHS)
    with pytest.raises(ScoreboardMismatch, match="M-BYTE-SINGLE") as exc:
        ut_check("M-BYTE-SINGLE", expected=wrong_mask_cmp.expected, actual=wrong_mask_cmp.actual)
    assert "mask[0]" in str(exc.value)

    # Timing error: the capture-edge snapshot must not satisfy commit-edge
    # expected state (response moved one cycle early, total unchanged).
    early = compare_snapshot(expected_state, capture.snapshot, SPEC_WIDTHS)
    with pytest.raises(ScoreboardMismatch, match="M-BYTE-SINGLE") as exc:
        ut_check("M-BYTE-SINGLE", expected=early.expected, actual=early.actual)
    assert "mask[0]" in str(exc.value)

    # Contract-allowed variation: unwritten data byte value is unconstrained.
    allowed = _OverrideSnapshot(
        positive_snapshot, data={"d_0_0_1": _OverrideLeaf(positive_snapshot["data"]["d_0_0_1"], value=0x5A)}
    )
    allowed_cmp = compare_snapshot(expected_state, allowed, SPEC_WIDTHS)
    ut_check("M-BYTE-SINGLE", expected=allowed_cmp.expected, actual=allowed_cmp.actual)


@pytest.mark.selftest
@pytest.mark.envcheck
@pytest.mark.asyncio
async def test_env_controlled_width_restore(env, ut_check):
    """Controlled spec-width snapshots: truncation is reported, restored bit errors fail."""
    await env.reset(cycles=2)
    await env.cycle(
        write0=WriteRequest(
            valid=1, wvec=1, mask=1, data=0xAB, vword_offset=0, wline=0
        )
    )
    commit = (await env.idle(1))[-1]
    expected_state = commit.expected
    snapshot = commit.snapshot
    leaf = snapshot["data"]["d_0_0_0"]

    # Controlled truncated output: readable low bits compare; gap is separate.
    truncated_snapshot = _OverrideSnapshot(
        snapshot, data={"d_0_0_0": _OverrideLeaf(leaf, width=4)}
    )
    truncated_cmp = compare_snapshot(expected_state, truncated_snapshot, SPEC_WIDTHS)
    assert truncated_cmp.width_gaps == (("io_dataOut_0_0_0", 8, 4),)
    assert truncated_cmp.expected == truncated_cmp.actual
    ut_check("M-BYTE-SINGLE", expected=truncated_cmp.expected, actual=truncated_cmp.actual)

    # Controlled restored width: full 8-bit value passes.
    restored_snapshot = _OverrideSnapshot(
        snapshot, data={"d_0_0_0": _OverrideLeaf(leaf, width=8, value=0xAB)}
    )
    restored_cmp = compare_snapshot(expected_state, restored_snapshot, SPEC_WIDTHS)
    assert restored_cmp.width_gaps == ()
    ut_check("M-BYTE-SINGLE", expected=restored_cmp.expected, actual=restored_cmp.actual)

    # Flip only the restored top bit: same comparison path rejects at data[0].
    bad_restored_snapshot = _OverrideSnapshot(
        snapshot, data={"d_0_0_0": _OverrideLeaf(leaf, width=8, value=0x2B)}
    )
    bad_restored_cmp = compare_snapshot(expected_state, bad_restored_snapshot, SPEC_WIDTHS)
    with pytest.raises(ScoreboardMismatch, match="M-BYTE-SINGLE") as exc:
        ut_check("M-BYTE-SINGLE", expected=bad_restored_cmp.expected, actual=bad_restored_cmp.actual)
    assert "data[0]" in str(exc.value)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_coverage_classification():
    """Auxiliary classification group (capture=False) reports local hits."""
    aux = instantiate_selftest()
    payloads = [
        {"mask_kind": "zero", "wvec_kind": "single", "lane": 0, "payload_kind": "zero", "dual_port_kind": "diff_line", "concurrent_kind": "same_line_partial_mask"},
        {"mask_kind": "single", "wvec_kind": "two", "lane": 1, "payload_kind": "nonzero", "dual_port_kind": "diff_lane", "concurrent_kind": "same_line_wline"},
        {"mask_kind": "multi", "wvec_kind": "many", "lane": 2, "payload_kind": "zero", "dual_port_kind": "same_lane_disjoint", "concurrent_kind": "different_line"},
        {"mask_kind": "all", "wvec_kind": "all", "lane": 3, "payload_kind": "nonzero", "dual_port_kind": "same_byte_overlap", "concurrent_kind": "same_line_partial_mask"},
    ]
    for payload in payloads:
        aux.sample(payload)
    report = aux.report()
    points = {point["name"]: point for point in report["points"]}
    assert points["mask_kind"]["counts"] == {
        "zero": 1,
        "single": 1,
        "multi": 1,
        "all": 1,
    }
    assert points["wvec_kind"]["counts"] == {
        "single": 1,
        "two": 1,
        "many": 1,
        "all": 1,
    }
    assert points["lane"]["counts"] == {
        "lane0": 1,
        "lane1": 1,
        "lane2": 1,
        "lane3": 1,
    }
    assert points["payload_kind"]["counts"] == {"zero": 2, "nonzero": 2}
    assert points["dual_port_kind"]["counts"] == {
        "diff_line": 1,
        "diff_lane": 1,
        "same_lane_disjoint": 1,
        "same_byte_overlap": 1,
    }
    assert points["concurrent_kind"]["counts"] == {
        "same_line_partial_mask": 2,
        "same_line_wline": 1,
        "different_line": 1,
    }
    assert all(point["goal_met"] for point in report["points"])
    assert aux.samples == len(payloads)
