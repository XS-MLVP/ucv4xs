"""Real-DUT and controlled checks for the slice2 environment."""

import asyncio

import pytest
from toffee import (
    Bin,
    CoverGroupDef,
    CoverPointDef,
    Scoreboard,
    ScoreboardIncompleteError,
    ScoreboardMismatch,
    ScoreboardTimeoutError,
)

from suites.cache.l2.testbenches.slice2.transactions import (
    A_REQUEST_WIDTHS,
    BORE_RESPONSE_SPEC_WIDTHS,
    D_RESPONSE_SPEC_WIDTHS,
    ARequest,
    BoreExpectation,
    BoreRequest,
    BoreResponse,
    DExpectation,
    DResponse,
    ResetPulse,
    TransactionRangeError,
    TransactionSchemaError,
    compare_bore_response,
    compare_d_response,
    expect_bore_response,
    expect_d_response,
)


ENV_SELFTEST_COVERAGE = CoverGroupDef(
    "slice2_env_selftest",
    (
        CoverPointDef(
            "comparison",
            {
                "positive": Bin.values("positive"),
                "negative": Bin.values("negative"),
            },
            goal=100.0,
            description="Auxiliary comparison-path self-check; capture disabled.",
        ),
    ),
)


def _bore_request(*, expected_ack: int = 1) -> BoreRequest:
    return BoreRequest(
        array=0x35,
        writeen=1,
        be=0xFF,
        addr=0x12,
        indata=0x5A5A_5A5A,
        expected_ack=expected_ack,
    )


class _SnapshotWord:
    def __init__(self, value: int, width: int) -> None:
        self.value = value
        self.width = width

    def as_int(self) -> int:
        return self.value


class _UnknownSnapshotWord:
    width = 8

    def as_int(self) -> int:
        raise ValueError("contains X/Z")


@pytest.mark.selftest
def test_transaction_schema_and_range_validation():
    """Reject bad mappings and widths while preserving explicit OPEN pressure."""
    required = {
        "opcode": 4,
        "param": 0,
        "size": 6,
        "source": 0x2A,
        "address": 0x1234_5000,
    }
    request = ARequest.from_mapping(required)
    assert request.bits()["source"] == 0x2A

    missing = dict(required)
    missing.pop("source")
    with pytest.raises(TransactionSchemaError, match="missing fields.*source"):
        ARequest.from_mapping(missing)
    with pytest.raises(TransactionSchemaError, match="unknown fields.*typo"):
        ARequest.from_mapping({**required, "typo": 1})
    with pytest.raises(TypeError):
        ARequest(opcode=4, param=0, size=6, address=0)
    with pytest.raises(TypeError):
        ARequest(**required, typo=1)

    max_request = ARequest.from_mapping(
        {name: (1 << width) - 1 for name, width in A_REQUEST_WIDTHS.items()}
    )
    assert max_request.bits()["address"] == (1 << 48) - 1
    with pytest.raises(TransactionRangeError, match="source must be"):
        ARequest.from_mapping({**required, "source": 1 << 8})
    with pytest.raises(TransactionRangeError, match="size must be"):
        ARequest.from_mapping({**required, "size": True})

    assert ResetPulse.from_mapping({"cycles": 1}).cycles == 1
    with pytest.raises(TransactionSchemaError, match="unknown fields.*extra"):
        ResetPulse.from_mapping({"cycles": 1, "extra": 0})
    with pytest.raises(TransactionRangeError, match="reset cycles"):
        ResetPulse(cycles=0)

    assert BoreRequest.from_mapping({"array": 0x35}).expected_ack == 1
    with pytest.raises(TransactionSchemaError, match="unknown fields.*missing"):
        BoreRequest.from_mapping({"array": 0x35, "missing": 0})
    with pytest.raises(TransactionRangeError, match="addr must be"):
        BoreRequest.from_mapping({"array": 0x35, "addr": 1 << 13})

    # The inferred 0x35..0x46 range is not an independently confirmed domain.
    # Keep out-of-range pressure representable rather than laundering it as a
    # legal request or silently treating the historical ack as PASS.
    pressure = BoreRequest.from_mapping({"array": 0x00})
    assert pressure.array == 0x00


@pytest.mark.selftest
def test_response_width_precision_and_snapshot_validation():
    """Preserve sampled widths and reject truncation independently of payload."""
    spec_snapshot = {
        name: _SnapshotWord(0, width)
        for name, width in D_RESPONSE_SPEC_WIDTHS.items()
    }
    exact = DResponse.from_snapshot(spec_snapshot)
    assert dict(exact.sampled_widths) == dict(D_RESPONSE_SPEC_WIDTHS)
    compare_d_response(DExpectation(source=0), exact)

    truncated_snapshot = dict(spec_snapshot)
    truncated_snapshot["data"] = _SnapshotWord(0, 255)
    truncated = DResponse.from_snapshot(truncated_snapshot)
    assert truncated.sampled_width("data") == 255
    with pytest.raises(AssertionError, match="D response data width mismatch"):
        compare_d_response(DExpectation(source=0), truncated)

    missing_snapshot = dict(spec_snapshot)
    missing_snapshot.pop("corrupt")
    with pytest.raises(TransactionSchemaError, match="missing fields.*corrupt"):
        DResponse.from_snapshot(missing_snapshot)
    with pytest.raises(TransactionSchemaError, match="unknown fields.*extra"):
        DResponse.from_snapshot({**spec_snapshot, "extra": _SnapshotWord(0, 1)})
    unknown_snapshot = dict(spec_snapshot)
    unknown_snapshot["source"] = _UnknownSnapshotWord()
    with pytest.raises(TransactionSchemaError, match="not a fully known"):
        DResponse.from_snapshot(unknown_snapshot)

    bore = BoreResponse.from_snapshot(
        {"outdata": _SnapshotWord(0, 147)},
        ack_width=1,
    )
    assert bore.sampled_width("outdata") == 147
    with pytest.raises(AssertionError, match="bore response outdata width"):
        compare_bore_response(
            BoreExpectation(ack=1, outdata=None),
            bore,
        )

    with pytest.raises(TransactionRangeError, match="DResponse.data"):
        DResponse(
            opcode=0,
            param=0,
            source=0,
            sink=0,
            denied=0,
            echo_isKeyword=0,
            data=1 << 256,
            corrupt=0,
        )
    assert dict(DExpectation(0).spec_widths) == dict(D_RESPONSE_SPEC_WIDTHS)
    assert dict(BoreExpectation(1, None).spec_widths) == dict(
        BORE_RESPONSE_SPEC_WIDTHS
    )


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_reset_and_bore_ack(slice2_env):
    """Reset the real DUT, send one write, and settle its ack obligation."""
    async with asyncio.timeout(30):
        await slice2_env.reset(cycles=2)
        response = await slice2_env.send_bore(_bore_request(expected_ack=1))
        status = await slice2_env.finish(timeout_cycles=40, observe_cycles=2)

    assert response.ack == 1
    assert status.bore.checked == 1
    assert status.bore.passed == 1
    assert status.a_to_d.checked == 0


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_bore_ack_mismatch_is_rejected(slice2_env):
    """The same real transaction fails at the ack comparison for wrong expected."""
    async with asyncio.timeout(30):
        await slice2_env.reset(cycles=2)
        with pytest.raises(ScoreboardMismatch) as mismatch:
            await slice2_env.send_bore(_bore_request(expected_ack=0))
    assert "bore ack mismatch" in str(mismatch.value.__cause__)


@pytest.mark.asyncio
@pytest.mark.selftest
@pytest.mark.envcheck
async def test_env_missing_d_response_is_rejected(slice2_env):
    """An accepted A request with no D completion cannot finish cleanly."""
    async with asyncio.timeout(30):
        await slice2_env.reset(cycles=2)
        slice2_env.submit_a(
            ARequest(
                opcode=4,
                param=0,
                size=6,
                source=0x2A,
                address=0x0000_0000_1234_5000,
            )
        )
        with pytest.raises((ScoreboardTimeoutError, ScoreboardIncompleteError)):
            await slice2_env.finish(timeout_cycles=80, observe_cycles=0)


@pytest.mark.selftest
@pytest.mark.envcheck
def test_env_comparators_and_auxiliary_coverage_are_independent():
    """Positive and single-bit negative controls share input/expected/compare."""
    coverage = ENV_SELFTEST_COVERAGE.instantiate(
        "slice2.env_selftest.control",
        capture=False,
    )
    d_scoreboard = Scoreboard("slice2.env_selftest.d", compare=compare_d_response)

    a_request = ARequest(
        opcode=4,
        param=0,
        size=6,
        source=0x2A,
        address=0x0000_0000_1234_5000,
    )
    d_expected = expect_d_response(a_request, None)
    d_positive = DResponse(
        opcode=0,
        param=0,
        source=0x2A,
        sink=0,
        denied=0,
        echo_isKeyword=0,
        data=0x1234,
        corrupt=0,
    )
    d_scoreboard.check(expected=d_expected, actual=d_positive)
    coverage.sample({"comparison": "positive"})
    assert coverage.point_coverage("comparison") == 50.0

    d_negative = DResponse(
        opcode=d_positive.opcode,
        param=d_positive.param,
        source=d_positive.source ^ 1,
        sink=d_positive.sink,
        denied=d_positive.denied,
        echo_isKeyword=d_positive.echo_isKeyword,
        data=d_positive.data,
        corrupt=d_positive.corrupt,
    )
    with pytest.raises(ScoreboardMismatch) as mismatch:
        d_scoreboard.check(expected=d_expected, actual=d_negative)
    assert "D response source mismatch" in str(mismatch.value.__cause__)
    coverage.sample({"comparison": "negative"})
    assert coverage.point_coverage("comparison") == 100.0

    bore_request = BoreRequest(
        array=0x35,
        writeen=0,
        readen=1,
        addr_rd=0x12,
        expected_ack=1,
        expected_outdata=0xCAFE,
    )
    bore_expected = expect_bore_response(bore_request, None)
    bore_positive = BoreResponse(ack=1, outdata=0xCAFE)
    compare_bore_response(bore_expected, bore_positive)

    bore_negative = BoreResponse(ack=1, outdata=0xCAFE ^ (1 << 147))
    with pytest.raises(AssertionError, match="bore outdata mismatch"):
        compare_bore_response(bore_expected, bore_negative)

    assert BoreExpectation(ack=1, outdata=None).outdata is None
    assert DExpectation(source=a_request.source).source == 0x2A
    assert compare_d_response(d_expected, d_positive) is None
