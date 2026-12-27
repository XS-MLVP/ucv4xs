"""Asynchronous reset behavior for idle-explicit outputs and post-reset requests."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import LINK, activate_chi_link
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    accept_l1_many,
    capture_l1_batch,
    compare_all,
    expected_line_words,
    grant_tx_req,
    l1_get,
    prepare_wire,
    send_l1_compdata,
)


_RESET_OUTPUTS = (
    "io_l2_hint_0_valid",
    "io_l2_hint_1_valid",
    "io_error_valid",
    "io_l2Miss",
    f"{LINK}tx_req_flitv",
    f"{LINK}tx_rsp_flitv",
    f"{LINK}tx_dat_flitv",
    "auto_in_0_d_valid",
    "auto_in_1_d_valid",
)


def _assert_reset_and_hold(wire):
    wire.write({"reset": 1})
    wire.refresh()
    seen = [wire.value(name) for name in _RESET_OUTPUTS]
    for _ in range(4):
        sample = wire.tick({"reset": 1}, *_RESET_OUTPUTS)
        seen = [old | new for old, new in zip(seen, sample.before.values())]
    return tuple(seen)


def _release_and_activate(wire, node_id):
    wire.write({
        "reset": 0,
        "io_nodeID": node_id,
        f"{LINK}rxsactive": 0,
        f"{LINK}syscoack": 0,
        f"{LINK}tx_linkactiveack": 0,
        f"{LINK}rx_linkactivereq": 0,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    wire.refresh()
    for _ in range(1030):
        wire.step()
    result = activate_chi_link(wire, node_id=node_id, timeout_cycles=40)
    if not result["terminal"]:
        raise TimeoutError("CHI link did not reactivate after reset")
    for _ in range(40):
        sample = wire.tick(
            {},
            f"{LINK}tx_linkactivereq",
            f"{LINK}tx_linkactiveack",
            f"{LINK}rx_linkactiveack",
            f"{LINK}txsactive",
        )
        if (
            sample.before[f"{LINK}tx_linkactivereq"]
            and sample.before[f"{LINK}tx_linkactiveack"]
            and sample.before[f"{LINK}rx_linkactiveack"]
            and sample.before[f"{LINK}txsactive"]
        ):
            break
    else:
        raise TimeoutError("CHI link did not reach txsactive after reset")
    for _ in range(4):
        wire.tick({})


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-RESET-ASSERT")
def test_async_reset_clears_explicit_outputs_and_first_request(coupled_l2_native_dut, ut_check):
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x7A)
    inflight_request = l1_get(
        lane=0,
        source=0x90,
        address=0x80050000,
    )
    accepted, _ = accept_l1_many(wire, [inflight_request])
    assert 0 in accepted
    assert grant_tx_req(wire, timeout_cycles=80) is not None

    reset_snapshot = _assert_reset_and_hold(wire)
    _release_and_activate(wire, 0x7A)

    first_address = 0x80051000
    first_source = 0x91
    first_words = expected_line_words(first_address)
    first = None
    try:
        first = capture_l1_batch(
            wire,
            [l1_get(lane=0, source=first_source, address=first_address)],
            {first_address: first_words},
            miss_addresses=(first_address,),
        )
    except TimeoutError:
        first = None
    if first is None:
        first_read = ()
        first_ok = False
    else:
        first_read = tuple(
            item[-1]
            for item in first["d_trace"]["responses"][(0, first_source)]
        )
        first_ok = (
            first_read == first_words
            and not first["d_trace"]["extras"]
            and first["compacks"][0] is not None
        )

    for channel in ("tx_req", "tx_rsp", "tx_dat"):
        wire.write({f"{LINK}{channel}_lcrdv": 1})
        wire.tick({})
        wire.write({f"{LINK}{channel}_lcrdv": 0})
    residual = [0 for _ in _RESET_OUTPUTS]
    for _ in range(32):
        sample = wire.tick({}, *_RESET_OUTPUTS)
        residual = [
            old | sample.before[name]
            for old, name in zip(residual, _RESET_OUTPUTS)
        ]

    compare_all(ut_check, (
        ("M-RESET-DURING", (0,) * len(_RESET_OUTPUTS), reset_snapshot),
        ("M-RESET-FIRST", True, first_ok),
        ("M-RESET-STALE", (0,) * len(_RESET_OUTPUTS), tuple(residual)),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-RESET-INFLIGHT")
def test_async_reset_with_inflight_work_then_new_request(coupled_l2_native_dut, ut_check):
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x7B)
    requests = (
        l1_get(lane=0, source=0x92, address=0x80052000),
        l1_get(lane=1, source=0x93, address=0x80052040),
    )
    accepted, _ = accept_l1_many(wire, list(requests))
    assert set(accepted) == {0, 1}
    txreqs = tuple(
        grant_tx_req(wire, timeout_cycles=80)
        for _ in requests
    )
    if any(flit is None for flit in txreqs):
        raise TimeoutError("in-flight setup did not emit both CHI requests")
    first_tx = next(
        flit for flit in txreqs
        if (flit >> 72) & ((1 << 48) - 1) == requests[0].address
    )
    first_words = expected_line_words(requests[0].address)
    send_l1_compdata(wire, first_tx, first_words)
    wire.write({
        "auto_in_0_d_ready": 0,
        "auto_in_1_d_ready": 0,
    })
    for _ in range(8):
        wire.tick({})

    _assert_reset_and_hold(wire)
    _release_and_activate(wire, 0x7B)

    new_address = 0x80053000
    new_source = 0x94
    new_words = expected_line_words(new_address)
    result = None
    try:
        result = capture_l1_batch(
            wire,
            [l1_get(lane=0, source=new_source, address=new_address)],
            {new_address: new_words},
            miss_addresses=(new_address,),
        )
    except TimeoutError:
        result = None
    if result is None:
        read_words = ()
        new_ok = False
    else:
        read_words = tuple(
            item[-1]
            for item in result["d_trace"]["responses"][(0, new_source)]
        )
        new_ok = (
            read_words == new_words
            and not result["d_trace"]["extras"]
            and result["compacks"][0] is not None
        )
    compare_all(ut_check, (
        ("M-RESET-INFLIGHT-NEW", True, new_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-RESET-REASSERT")
def test_second_async_reset_and_first_request(coupled_l2_native_dut, ut_check):
    wire = prepare_wire(coupled_l2_native_dut, node_id=0x7C)
    before_address = 0x80054000
    before_source = 0xA0
    before_words = expected_line_words(before_address)
    before = capture_l1_batch(
        wire,
        [l1_get(lane=0, source=before_source, address=before_address)],
        {before_address: before_words},
        miss_addresses=(before_address,),
    )
    before_ok = (
        tuple(
            item[-1]
            for item in before["d_trace"]["responses"][(0, before_source)]
        )
        == before_words
        and before["compacks"][0] is not None
    )

    reset_snapshot = _assert_reset_and_hold(wire)
    _release_and_activate(wire, 0x7C)

    after_address = 0x80055000
    after_source = 0xA1
    after_words = expected_line_words(after_address)
    after = None
    try:
        after = capture_l1_batch(
            wire,
            [l1_get(lane=0, source=after_source, address=after_address)],
            {after_address: after_words},
            miss_addresses=(after_address,),
        )
    except TimeoutError:
        after = None
    if after is None:
        after_ok = False
    else:
        after_ok = (
            tuple(
                item[-1]
                for item in after["d_trace"]["responses"][(0, after_source)]
            )
            == after_words
            and not after["d_trace"]["extras"]
            and after["compacks"][0] is not None
        )

    compare_all(ut_check, (
        ("M-RESET-REPEAT", ((0,) * len(_RESET_OUTPUTS), True), (
            reset_snapshot,
            before_ok and after_ok,
        )),
    ))
