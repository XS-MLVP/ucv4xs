"""Executable active scenarios for the staged L2Top RTL.

The expected values are the explicitly enumerated RTL-inferred contracts from
``docs/spec/verification/l2top.md``.  Each test drives public inputs, samples
real DUT state or outputs, compares through ``ut_check`` and records a bounded
completion condition.
"""

import pytest

from ..env.fabric import _xbar_signal_map, _BuffersPeer, _HintPeer, read_sideband

from ..env.reri import ReriPort
from suites.cache.l2.testbenches.l2top.env.mmio_bridge import OrderedMmioOverlapDriver
from suites.cache.l2.testbenches.l2top.transactions import (
    BEU_ACCRUED, BEU_CAUSE, BEU_ENABLE, BEU_GLOBAL_MASK, BEU_LOCAL_MASK, BEU_VALUE,
    PEER_DAT, BeuMmio, SameSetRequest,
)


def _compare_all(ut_check, checks):
    failures = []
    for matrix_id, expected, actual in checks:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except Exception as exc:
            failures.append(exc)
    if failures:
        raise failures[0]


def _public_pins(dut):
    port = dut.GetXPort()
    return {
        name: getattr(dut, name)
        for name in port.GetKeys()
        if name != "clock" and getattr(dut, name).IsInIO()
    }


def _reset_clean(dut, *, hold=2):
    pins = _public_pins(dut)
    for pin in pins.values():
        pin.ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    pins["reset"].ImmSet(1)
    dut.RefreshComb()
    during = []
    for _ in range(hold):
        dut.Step(1)
        dut.RefreshComb()
        during.append(int(dut.reset_core.value))
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()
    return pins, tuple(during)


def _observe_fixture_reset(dut, output_name):
    pins = _public_pins(dut)
    for name, pin in pins.items():
        if name not in {
            "reset", "io_dft_reset_mode", "io_dft_reset_scan_mode",
            "io_dft_reset_lgc_rst_n",
        }:
            pin.ImmSet(0)
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    dut.RefreshComb()
    observed = []
    for _ in range(2):
        dut.Step(1)
        dut.RefreshComb()
        observed.append(int(getattr(dut, output_name).value))
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()
    return pins, tuple(observed)


@pytest.mark.scenario("S-CRITERR-STAGE")
def test_criterr_stage(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins, reset_outputs = _observe_fixture_reset(
        dut, "io_cpu_critical_error_toTile",
    )
    sequence = (0, 1, 1, 0, 1, 0, 0)
    observed = []
    for value in sequence:
        pins["io_cpu_critical_error_fromCore"].ImmSet(value)
        dut.Step(1)
        dut.RefreshComb()
        observed.append(read_sideband(dut, "io_cpu_critical_error_toTile"))
    _compare_all(ut_check, (
        ("M-CRITERR-RESET", (0, 0), reset_outputs),
        ("M-CRITERR-DELAY", sequence, tuple(observed)),
    ))


@pytest.mark.scenario("S-HARTRESET-STAGE")
def test_hartreset_stage(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins, reset_outputs = _observe_fixture_reset(
        dut, "io_hartIsInReset_toTile",
    )
    sequence = (0, 1, 0, 0, 1, 0, 0)
    observed = []
    for value in sequence:
        pins["io_hartIsInReset_resetInFrontend"].ImmSet(value)
        dut.Step(1)
        dut.RefreshComb()
        observed.append(read_sideband(dut, "io_hartIsInReset_toTile"))
    _compare_all(ut_check, (
        ("M-HARTRESET-RESET", (1, 1), reset_outputs),
        ("M-HARTRESET-DELAY", (0, 1, 0, 0, 1, 0, 0), tuple(observed)),
    ))


@pytest.mark.scenario("S-L3MISS-STAGE")
def test_l3miss_stage(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins, _ = _reset_clean(dut)
    sequence = (0, 1, 1, 0, 1, 0, 1, 0)
    observed = []
    for value in sequence:
        pins["io_l3Miss_fromTile"].ImmSet(value)
        dut.Step(1)
        dut.RefreshComb()
        observed.append(read_sideband(dut, "io_l3Miss_toCore"))
    _compare_all(ut_check, (("M-L3MISS-DELAY", sequence, tuple(observed)),))


@pytest.mark.scenario("S-CLINT-STAGE")
def test_clint_stage(l2top_reset_asserted_before_first_eval, ut_check):
    dut = l2top_reset_asserted_before_first_eval
    pins, reset_valid = _observe_fixture_reset(dut, "io_clintTime_toCore_valid")
    seq = ((1, 0x1111), (0, 0x2222), (1, 0x3333),
           (0, 0x4444), (1, 0x5555), (0, 0x6666))
    valid, bits = [], []
    for offered_valid, offered_bits in seq:
        pins["io_clintTime_fromTile_valid"].ImmSet(offered_valid)
        pins["io_clintTime_fromTile_bits"].ImmSet(offered_bits)
        dut.Step(1)
        dut.RefreshComb()
        valid.append(read_sideband(dut, "io_clintTime_toCore_valid"))
        bits.append(read_sideband(dut, "io_clintTime_toCore_bits"))
    expected_valid = (0, 0, 1, 0, 1, 0, 1, 0)
    expected_bits = (0x1111, 0x1111, 0x3333, 0x3333, 0x5555, 0x5555)
    _compare_all(ut_check, (
        ("M-CLINT-VALID", expected_valid, reset_valid + tuple(valid)),
        ("M-CLINT-BITS", expected_bits, tuple(bits)),
    ))


@pytest.mark.scenario("S-RERI-REG")
def test_beu_reg(l2top_native_dut, ut_check):
    """Read the RERI header and verify masked record storage through the fabric."""
    port = ReriPort(l2top_native_dut)
    assert port.transfer(0) == 0x86F
    port.transfer(0x50, 0x12345678, mask=15)
    port.transfer(0x50, 0xAABBCCDD, mask=5)
    ut_check("M-RERI-MASK", expected=0x12BB56DD, actual=port.transfer(0x50, stalls=2))
    assert port.transfer(0x90) == 0


@pytest.mark.scenario("S-RERI-INT")
def test_intbuf(l2top_native_dut, ut_check):
    """Check externally enabled CE notification and clearing via reset."""
    port = ReriPort(l2top_native_dut)
    port.check_record(0, 1, 0x1234, notify=True)
    ut_check("M-RERI-IRQ", expected=1, actual=port.irq)
    restarted = ReriPort(l2top_native_dut)
    ut_check("M-RERI-RESET", expected=0, actual=restarted.irq)


@pytest.mark.scenario("S-RERI-ERR")
def test_beu_err(l2top_native_dut, ut_check):
    """The three externally driven sources have two independently selected records."""
    for lane in (0, 1, 3):
        for selector in (0, 1):
            port = ReriPort(l2top_native_dut)
            port.check_record(lane, selector, 0x1000 + 64 * (2 * lane + selector), stalls=2)
            ut_check("M-RERI-GATE", expected=0, actual=port.irq)


@pytest.mark.scenario("S-IMMIO-0")
def test_immio_0(l2top_native_dut, ut_check):
    dut = l2top_native_dut
    pins, _ = _reset_clean(dut)
    xbar = _xbar_signal_map(dut)
    requests = tuple(
        dict(param=index, address=0x38010000 + 0x20 * index,
             mm=index & 1, nc=(index >> 1) & 1, corrupt=index & 1)
        for index in range(4)
    )
    accepted = current = 0
    d_fires = []
    stalled = False
    stall_left = 0
    captures = []
    fixed_captures = []
    quiet = 0
    for _ in range(256):
        if current < len(requests) and accepted == current:
            req = requests[current]
            pins["auto_inner_i_mmio_buffer_in_a_valid"].ImmSet(1)
            pins["auto_inner_i_mmio_buffer_in_a_bits_param"].ImmSet(req["param"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_address"].ImmSet(req["address"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_user_memBackType_MM"].ImmSet(req["mm"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_user_memPageType_NC"].ImmSet(req["nc"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_corrupt"].ImmSet(req["corrupt"])
        else:
            pins["auto_inner_i_mmio_buffer_in_a_valid"].ImmSet(0)
        if int(dut.auto_inner_i_mmio_buffer_in_d_valid.value) and stall_left == 0 and not stalled:
            stall_left = 2
            stalled = True
        d_ready = stall_left == 0
        if stall_left:
            stall_left -= 1
        pins["auto_inner_i_mmio_buffer_in_d_ready"].ImmSet(int(d_ready))
        dut.RefreshComb()
        if (int(xbar["auto_in_0_a_valid"].value)
                and int(xbar["auto_in_0_a_ready"].value)):
            fixed_captures.append((
                int(xbar["auto_in_0_a_bits_opcode"].value),
                int(xbar["auto_in_0_a_bits_size"].value),
                int(xbar["auto_in_0_a_bits_source"].value),
                int(xbar["auto_in_0_a_bits_mask"].value),
                int(xbar["auto_in_0_a_bits_data"].value),
            ))
            captures.append((
                int(xbar["auto_in_0_a_bits_param"].value),
                int(xbar["auto_in_0_a_bits_address"].value),
                int(xbar["auto_in_0_a_bits_user_memBackType_MM"].value),
                int(xbar["auto_in_0_a_bits_user_memPageType_NC"].value),
                int(xbar["auto_in_0_a_bits_corrupt"].value),
            ))
        if (int(pins["auto_inner_i_mmio_buffer_in_a_valid"].value)
                and int(dut.auto_inner_i_mmio_buffer_in_a_ready.value)):
            accepted += 1
            current += 1
        d_valid = int(dut.auto_inner_i_mmio_buffer_in_d_valid.value)
        if d_valid and d_ready:
            d_fires.append((
                int(dut.auto_inner_i_mmio_buffer_in_d_bits_source.value),
                int(dut.auto_inner_i_mmio_buffer_in_d_bits_opcode.value),
            ))
            quiet = 0
        else:
            quiet += 1
        dut.Step(1)
        if accepted == len(requests) and len(d_fires) == len(requests) and quiet >= 3:
            break
    _compare_all(ut_check, (
        ("M-IMMIO-CONST", tuple((4, 3, 0, 0xFF, 0) for _ in requests),
         tuple(fixed_captures)),
        ("M-IMMIO-FIELDS", tuple(
            (req["param"], req["address"], req["mm"], req["nc"], req["corrupt"])
            for req in requests
        ), tuple(captures)),
        ("M-IMMIO-RESP", (4, 4, True, (0, 0, 0, 0)), (
            accepted, len(d_fires), stalled, tuple(item[0] for item in d_fires),
        )),
    ))


def _buffer_requests():
    requests = []
    source = 0
    for memtype in range(4):
        for route in range(3):
            if route == 0:
                address = 0x38010040 + 0x40 * memtype
            elif route == 1:
                address = 0x38022000 + 0x40 * memtype
            else:
                address = 0x80200000 + 0x40 * memtype
            requests.append(dict(
                source=source, address=address, mm=memtype & 1, nc=(memtype >> 1) & 1,
            ))
            source += 1
    return tuple(requests)


@pytest.mark.scenario("S-BUFFERS-1")
def test_buffers_1(l2top_native_dut, ut_check):
    requests = _buffer_requests()
    peer = _BuffersPeer(l2top_native_dut, requests).run()
    actual_src = []
    actual_type = []
    for request in requests:
        source = request["source"]
        out = peer.xbar_out.get(source)
        actual_src.append((source, source, None if out is None else out[1]))
        in_type = peer.xbar_in.get(source)
        actual_type.append((
            request["mm"], request["nc"],
            None if in_type is None else in_type[0],
            None if in_type is None else in_type[1],
        ))
    expected_resp = tuple(sorted(req["source"] for req in requests))
    out1_expected = tuple(sorted(
        req["source"] for req in requests if 0x38022080 <= req["address"] < 0x38022100
    ))
    _compare_all(ut_check, (
        ("M-BUFFERS-SRC", tuple(
            (req["source"], req["source"], req["source"]) for req in requests
        ), tuple(actual_src)),
        ("M-BUFFERS-MEMTYPE", tuple(
            (req["mm"], req["nc"], req["mm"], req["nc"]) for req in requests
        ), tuple(actual_type)),
        ("M-BUFFERS-RESP", (expected_resp, out1_expected, out1_expected), (
            tuple(sorted(peer.responses)), tuple(sorted(peer.out1_a_sources)),
            tuple(sorted(peer.out1_d_sources)),
        )),
    ))


def _hint_requests():
    requests = []
    for lane, sources, start in (
        (0, (0x10, 0x11), 0x80040000),
        (1, (0x12, 0x13), 0x80080000),
    ):
        for index, source in enumerate(sources):
            address = start + 0x1000 * index
            fields = dict(SameSetRequest(lane, source, address).fields)
            fields["user_needHint"] = int(index == 0)
            requests.append(dict(
                lane=lane, source=source, address=address, fields=fields,
            ))
    return tuple(requests)


@pytest.mark.scenario("S-HINT")
def test_hint(l2top_native_dut, ut_check):
    peer = _HintPeer(l2top_native_dut, _hint_requests()).run()
    _compare_all(ut_check, (
        ("M-HINT-PASS", tuple(peer.pass_expected), tuple(peer.pass_actual)),
        ("M-HINT-TRUNC", tuple(peer.trunc_expected), tuple(peer.trunc_actual)),
        ("M-HINT-PASS", (True, True), tuple(peer.valid_by_lane)),
        ("M-HINT-TRUNC", (True, True), tuple(peer.high_nonzero)),
    ))
    print("hint summary", peer.completed, peer.valid_by_lane, peer.low_by_lane,
          peer.high_nonzero, peer.keyword_by_lane, peer.chi_requests)
