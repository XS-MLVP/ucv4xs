"""Deterministic constrained-random checks for active L2Top scenarios."""

import os
import random

from ..env.fabric import drive_sideband, read_sideband

import pytest

from ..coverage import IRQ_LANE_NAMES, IRQ_PORT_BINDINGS
from ..env import replay_public_inputs
from ..env.mmio_bridge import OrderedMmioOverlapDriver, OrderedMmioOverlapMonitor
from .test_chi_coherence_replay import bound_outer_projection
from .test_chi_nested_cmo import FULL_LINK_BALANCES
from .test_l2top_active_scenarios import (
    _BuffersPeer,
    _HintPeer,
    _compare_all,
    _observe_fixture_reset,
    _reset_clean,
    _xbar_signal_map,
)
from .test_l2top_batch2_scenarios import _release_initial_reset, _zero_other_inputs
from ..env.fabric import _XbarPeer
from ..transactions import SameSetRequest


def _case_rng(request, salt):
    seed = int(request.config.getoption("toffee_ut_seed", default=os.environ.get("UCV_SEED", "1")))
    return seed, random.Random(seed * 0x9E3779B1 + salt)


def _record_seed(record_property, seed):
    record_property("random_case_seed", seed)


def _unique_values(rng, count, bits):
    values = []
    seen = set()
    while len(values) < count:
        value = rng.getrandbits(bits)
        if value not in seen:
            seen.add(value)
            values.append(value)
    return tuple(values)


@pytest.mark.random
@pytest.mark.scenario("S-RSTVEC")
def test_random_rstvec_delivery(
    l2top_reset_asserted_before_first_eval, request, record_property, ut_check,
):
    dut = l2top_reset_asserted_before_first_eval
    seed, rng = _case_rng(request, 0x17)
    _record_seed(record_property, seed)
    pins = _release_initial_reset(dut)
    random_values = _unique_values(rng, 28, 48)
    offered = random_values + (0,) * 8
    inject_start = 8 + rng.randrange(0, 8)
    core = []
    observed = []
    for index, value in enumerate(offered):
        pins["io_reset_vector_fromTile"].ImmSet(value)
        pins["reset"].ImmSet(int(inject_start <= index < inject_start + 2))
        dut.Step(1)
        dut.RefreshComb()
        core.append(int(dut.reset_core.value))
        observed.append(read_sideband(dut, "io_reset_vector_toCore"))
    expected_delivery = offered[:len(observed) - 4]
    actual_delivery = tuple(observed[4:])
    protected_count = inject_start + 6
    _compare_all(ut_check, (
        ("M-RSTVEC-DELAY", expected_delivery, actual_delivery),
        ("M-RSTVEC-NOCLEAR", (1, offered[:protected_count]), (
            max(core[inject_start:inject_start + 2]),
            actual_delivery[:protected_count],
        )),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-MSI-STAGE")
def test_random_msi_valid_hold(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x2D)
    _record_seed(record_property, seed)
    pins, _ = _reset_clean(dut)
    rows = [(1, rng.getrandbits(12))]
    for index in range(36):
        valid = 0 if index in (1, 2, 13, 14, 27) else rng.randrange(2)
        rows.append((valid, rng.getrandbits(12)))
    state = None
    expected_valid = []
    expected_bits = []
    actual_valid = []
    actual_bits = []
    for valid, bits in rows:
        pins["io_msiInfo_fromTile_valid"].ImmSet(valid)
        pins["io_msiInfo_fromTile_bits"].ImmSet(bits)
        dut.Step(1)
        dut.RefreshComb()
        if valid:
            state = bits
        expected_valid.append(valid)
        expected_bits.append(state)
        actual_valid.append(read_sideband(dut, "io_msiInfo_toCore_valid"))
        actual_bits.append(read_sideband(dut, "io_msiInfo_toCore_bits"))
    _compare_all(ut_check, (
        ("M-MSI-VALID", tuple(expected_valid), tuple(actual_valid)),
        ("M-MSI-BITS", tuple(expected_bits), tuple(actual_bits)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-CLINT-STAGE")
def test_random_clint_valid_hold(
    l2top_reset_asserted_before_first_eval, request, record_property, ut_check,
):
    dut = l2top_reset_asserted_before_first_eval
    seed, rng = _case_rng(request, 0x3A)
    _record_seed(record_property, seed)
    pins, reset_valid = _observe_fixture_reset(dut, "io_clintTime_toCore_valid")
    rows = [(1, rng.getrandbits(64))]
    for index in range(23):
        valid = 0 if index in (1, 6, 7, 15, 18) else rng.randrange(2)
        rows.append((valid, rng.getrandbits(64)))
    state = None
    expected_valid = [0, 0]
    expected_bits = []
    actual_valid = list(reset_valid)
    actual_bits = []
    for valid, bits in rows:
        pins["io_clintTime_fromTile_valid"].ImmSet(valid)
        pins["io_clintTime_fromTile_bits"].ImmSet(bits)
        dut.Step(1)
        dut.RefreshComb()
        if valid:
            state = bits
        expected_valid.append(valid)
        expected_bits.append(state)
        actual_valid.append(read_sideband(dut, "io_clintTime_toCore_valid"))
        actual_bits.append(read_sideband(dut, "io_clintTime_toCore_bits"))
    _compare_all(ut_check, (
        ("M-CLINT-VALID", tuple(expected_valid), tuple(actual_valid)),
        ("M-CLINT-BITS", tuple(expected_bits), tuple(actual_bits)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-TRACE-REG")
def test_random_trace_register_fields(
    l2top_reset_asserted_before_first_eval, request, record_property, ut_check,
):
    dut = l2top_reset_asserted_before_first_eval
    seed, rng = _case_rng(request, 0x4C)
    _record_seed(record_property, seed)
    pins = _zero_other_inputs(dut, keep={
        "reset", "io_dft_reset_mode", "io_dft_reset_scan_mode",
        "io_dft_reset_lgc_rst_n",
    })
    pins["io_dft_reset_mode"].ImmSet(0)
    pins["io_dft_reset_scan_mode"].ImmSet(0)
    pins["io_dft_reset_lgc_rst_n"].ImmSet(1)
    dut.RefreshComb()
    reset_valid = []
    for _ in range(2):
        dut.Step(1)
        dut.RefreshComb()
        reset_valid.append(tuple(
            int(getattr(dut, f"io_traceCoreInterface_toTile_toEncoder_groups_{group}_valid").value)
            for group in range(3)
        ))
    pins["reset"].ImmSet(0)
    dut.Step(3)
    dut.RefreshComb()

    rows = []
    for index in range(20):
        valid = tuple(rng.randrange(2) for _ in range(3)) if index else (1, 1, 1)
        rows.append(dict(
            mstatus=rng.getrandbits(64),
            valid=valid,
            itype=tuple(rng.getrandbits(4) for _ in range(3)),
            iretire=tuple(rng.getrandbits(8) for _ in range(3)),
        ))
    expected_valid = list(reset_valid)
    actual_valid = list(reset_valid)
    expected_fields = []
    actual_fields = []
    for row in rows:
        pins["io_traceCoreInterface_fromCore_toEncoder_mstatus"].ImmSet(row["mstatus"])
        for group in range(3):
            prefix = f"io_traceCoreInterface_fromCore_toEncoder_groups_{group}_"
            pins[prefix + "valid"].ImmSet(row["valid"][group])
            pins[prefix + "bits_itype"].ImmSet(row["itype"][group])
            pins[prefix + "bits_iretire"].ImmSet(row["iretire"][group])
        dut.Step(1)
        dut.RefreshComb()
        output = "io_traceCoreInterface_toTile_toEncoder_"
        expected_valid.append(row["valid"])
        actual_valid.append(tuple(
            int(getattr(dut, f"{output}groups_{group}_valid").value)
            for group in range(3)
        ))
        expected_fields.append((
            row["mstatus"],
            tuple((row["itype"][group], row["iretire"][group]) for group in range(3)),
        ))
        actual_fields.append((
            int(getattr(dut, output + "mstatus").value),
            tuple((
                int(getattr(dut, f"{output}groups_{group}_bits_itype").value),
                int(getattr(dut, f"{output}groups_{group}_bits_iretire").value),
            ) for group in range(3)),
        ))
    _compare_all(ut_check, (
        ("M-TRACE-VALID", tuple(expected_valid), tuple(actual_valid)),
        ("M-TRACE-FIELDS", tuple(expected_fields), tuple(actual_fields)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-TRACE-CAPTURE")
def test_random_trace_capture_history(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x5B)
    _record_seed(record_property, seed)
    pins, _ = _reset_clean(dut)
    expected_g0 = []
    expected_trap = []
    expected_g12 = []
    actual_g0 = []
    actual_trap = []
    actual_g12 = []
    state_g0 = state_trap = None
    state_g12 = [None, None]
    for index in range(40):
        valid = (1, 1, 1) if index == 0 else tuple(rng.randrange(2) for _ in range(3))
        values = dict(
            mstatus=rng.getrandbits(64),
            trap_cause=rng.getrandbits(64),
            trap_tval=rng.getrandbits(50),
            priv=rng.getrandbits(3),
            iaddr=tuple(rng.getrandbits(50) for _ in range(3)),
            itype=(1 if index == 0 else rng.getrandbits(4),) + tuple(
                rng.getrandbits(4) for _ in range(2)
            ),
            ilast=tuple(rng.randrange(2) for _ in range(3)),
        )
        pins["io_traceCoreInterface_fromCore_toEncoder_mstatus"].ImmSet(values["mstatus"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_cause"].ImmSet(values["trap_cause"])
        pins["io_traceCoreInterface_fromCore_toEncoder_trap_tval"].ImmSet(values["trap_tval"])
        pins["io_traceCoreInterface_fromCore_toEncoder_priv"].ImmSet(values["priv"])
        for group, bit in enumerate(valid):
            prefix = f"io_traceCoreInterface_fromCore_toEncoder_groups_{group}_"
            pins[prefix + "valid"].ImmSet(bit)
            pins[prefix + "bits_iaddr"].ImmSet(values["iaddr"][group])
            pins[prefix + "bits_itype"].ImmSet(values["itype"][group])
            pins[prefix + "bits_iretire"].ImmSet(rng.getrandbits(8))
            pins[prefix + "bits_ilastsize"].ImmSet(values["ilast"][group])
        if valid[0]:
            state_g0 = (values["priv"], values["iaddr"][0], values["ilast"][0])
        if valid[0] and values["itype"][0] in (1, 2):
            state_trap = (values["trap_cause"], values["trap_tval"])
        if valid[1]:
            state_g12[0] = (values["iaddr"][1], values["ilast"][1])
        if valid[2]:
            state_g12[1] = (values["iaddr"][2], values["ilast"][2])
        dut.Step(1)
        dut.RefreshComb()
        output = "io_traceCoreInterface_toTile_toEncoder_"
        actual_g0.append((
            int(getattr(dut, output + "priv").value),
            int(getattr(dut, output + "groups_0_bits_iaddr").value),
            int(getattr(dut, output + "groups_0_bits_ilastsize").value),
        ))
        actual_trap.append((
            int(getattr(dut, output + "trap_cause").value),
            int(getattr(dut, output + "trap_tval").value),
        ))
        actual_g12.append((
            int(getattr(dut, output + "groups_1_bits_iaddr").value),
            int(getattr(dut, output + "groups_1_bits_ilastsize").value),
            int(getattr(dut, output + "groups_2_bits_iaddr").value),
            int(getattr(dut, output + "groups_2_bits_ilastsize").value),
        ))
        expected_g0.append(state_g0)
        expected_trap.append(state_trap)
        expected_g12.append(state_g12[0] + state_g12[1])
    _compare_all(ut_check, (
        ("M-TRACE-G0-CAP", tuple(expected_g0), tuple(actual_g0)),
        ("M-TRACE-TRAP", tuple(expected_trap), tuple(actual_trap)),
        ("M-TRACE-G12-CAP", tuple(expected_g12), tuple(actual_g12)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-TOPPASS")
def test_random_toppass_vectors(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x6E)
    _record_seed(record_property, seed)
    _reset_clean(dut)
    input_pins = {
        lane: getattr(dut, f"auto_inner_{family}_in_{suffix}")
        for lane, family, suffix in IRQ_PORT_BINDINGS
    }
    output_pins = {
        lane: getattr(dut, f"auto_inner_{family}_out_{suffix}")
        for lane, family, suffix in IRQ_PORT_BINDINGS
    }
    expected_hart = []
    actual_hart = []
    expected_ack = []
    actual_ack = []
    expected_irq = []
    actual_irq = []
    for _ in range(64):
        hart = rng.getrandbits(64)
        ack = rng.randrange(2)
        mask = rng.getrandbits(len(IRQ_LANE_NAMES))
        expected_irq.append(tuple((mask >> index) & 1 for index in range(len(IRQ_LANE_NAMES))))
        drive_sideband(dut, hart, ack)
        for index, lane in enumerate(IRQ_LANE_NAMES):
            input_pins[lane].ImmSet((mask >> index) & 1)
        dut.RefreshComb()
        expected_hart.append(hart)
        actual_hart.append(read_sideband(dut, "io_hartId_toCore"))
        expected_ack.append(ack)
        actual_ack.append(read_sideband(dut, "io_msiAck_toTile"))
        actual_irq.append(tuple(int(output_pins[lane].value) for lane in IRQ_LANE_NAMES))
    _compare_all(ut_check, (
        ("M-TOPPASS-HARTID", tuple(expected_hart), tuple(actual_hart)),
        ("M-TOPPASS-MSIACK", tuple(expected_ack), tuple(actual_ack)),
        ("M-TOPPASS-INT", tuple(expected_irq), tuple(actual_irq)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-HINT")
def test_random_hint_sources_and_requests(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x7F)
    _record_seed(record_property, seed)
    requests = []
    for lane, base in ((0, 0x80040000), (1, 0x80080000)):
        for index in range(3):
            source = (rng.randrange(1, 16) << 4) | rng.randrange(16)
            address = base + 0x1000 * index + 0x40 * rng.randrange(16)
            fields = dict(SameSetRequest(lane, source, address).fields)
            fields["user_needHint"] = 1 if index == 0 else rng.randrange(2)
            requests.append(dict(lane=lane, source=source, address=address, fields=fields))
    rng.shuffle(requests)
    peer = _HintPeer(dut, requests).run(max_cycles=2400)
    _compare_all(ut_check, (
        ("M-HINT-PASS", tuple(peer.pass_expected), tuple(peer.pass_actual)),
        ("M-HINT-TRUNC", tuple(peer.trunc_expected), tuple(peer.trunc_actual)),
        ("M-HINT-PASS", (True, True), tuple(peer.valid_by_lane)),
        ("M-HINT-TRUNC", (True, True), tuple(peer.high_nonzero)),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-IMMIO-0")
def test_random_immio_fields_and_backpressure(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x8A)
    _record_seed(record_property, seed)
    pins, _ = _reset_clean(dut)
    xbar = _xbar_signal_map(dut)
    offsets = rng.sample(range(0, 0x400, 8), 6)
    requests = tuple(dict(
        param=rng.getrandbits(3),
        address=0x38010000 + offset,
        mm=rng.randrange(2),
        nc=rng.randrange(2),
        corrupt=rng.randrange(2),
    ) for offset in offsets)
    accepted = 0
    d_fires = []
    stalled = False
    stall_left = 0
    captures = []
    fixed_captures = []
    for _ in range(512):
        request = requests[accepted] if accepted < len(requests) else None
        pins["auto_inner_i_mmio_buffer_in_a_valid"].ImmSet(int(request is not None))
        if request is not None:
            pins["auto_inner_i_mmio_buffer_in_a_bits_param"].ImmSet(request["param"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_address"].ImmSet(request["address"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_user_memBackType_MM"].ImmSet(request["mm"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_user_memPageType_NC"].ImmSet(request["nc"])
            pins["auto_inner_i_mmio_buffer_in_a_bits_corrupt"].ImmSet(request["corrupt"])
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
            fixed_captures.append(tuple(
                int(xbar[f"auto_in_0_a_bits_{field}"].value)
                for field in ("opcode", "size", "source", "mask", "data")
            ))
            captures.append(tuple(
                int(xbar[f"auto_in_0_a_bits_{field}"].value)
                for field in ("param", "address", "user_memBackType_MM",
                              "user_memPageType_NC", "corrupt")
            ))
        if (int(pins["auto_inner_i_mmio_buffer_in_a_valid"].value)
                and int(dut.auto_inner_i_mmio_buffer_in_a_ready.value)):
            accepted += 1
        if (int(dut.auto_inner_i_mmio_buffer_in_d_valid.value)
                and int(pins["auto_inner_i_mmio_buffer_in_d_ready"].value)):
            d_fires.append((
                int(dut.auto_inner_i_mmio_buffer_in_d_bits_source.value),
                int(dut.auto_inner_i_mmio_buffer_in_d_bits_opcode.value),
            ))
        dut.Step(1)
        if accepted == len(requests) and len(d_fires) == len(requests):
            break
    _compare_all(ut_check, (
        ("M-IMMIO-CONST", tuple((4, 3, 0, 0xFF, 0) for _ in requests),
         tuple(fixed_captures)),
        ("M-IMMIO-FIELDS", tuple(
            (request["param"], request["address"], request["mm"],
             request["nc"], request["corrupt"])
            for request in requests
        ), tuple(captures)),
        ("M-IMMIO-RESP", (len(requests), len(requests), True, (0,) * len(requests)), (
            accepted, len(d_fires), stalled, tuple(item[0] for item in d_fires),
        )),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-BUFFERS-1")
def test_random_buffer_routes_and_attributes(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0x9B)
    _record_seed(record_property, seed)
    routes = [index % 3 for index in range(16)]
    rng.shuffle(routes)
    sources = list(range(16))
    rng.shuffle(sources)
    route_offsets = {
        0: rng.sample(range(0, 0x1000, 0x40), 16),
        1: rng.sample(range(0x80, 0x100, 0x20), 4),
    }
    route_indices = {route: 0 for route in range(3)}
    requests = []
    for source, route in zip(sources, routes):
        memtype = rng.randrange(4)
        if route == 0:
            address = 0x38010000 + route_offsets[0][source]
        elif route == 1:
            address = 0x38022000 + route_offsets[1][route_indices[1] % 4]
            route_indices[1] += 1
        else:
            address = 0x80000000 + (rng.getrandbits(22) << 6)
        requests.append(dict(
            source=source,
            route=route,
            address=address,
            mm=memtype & 1,
            nc=(memtype >> 1) & 1,
        ))
    peer = _BuffersPeer(dut, requests).run(max_cycles=3600)
    actual_src = []
    actual_type = []
    for item in requests:
        source = item["source"]
        out = peer.xbar_out.get(source)
        actual_src.append((source, source, None if out is None else out[1]))
        in_type = peer.xbar_in.get(source)
        actual_type.append((
            item["mm"], item["nc"],
            None if in_type is None else in_type[0],
            None if in_type is None else in_type[1],
        ))
    expected_routes = tuple(
        (item["route"], item["source"],
         item["address"] if item["route"] == 2 else item["address"] & ((1 << 30) - 1))
        for item in requests
    )
    actual_routes = tuple(peer.xbar_out.get(item["source"]) for item in requests)
    expected_out1 = tuple(sorted(
        item["source"] for item in requests if item["route"] == 1
    ))
    expected_bridge = tuple(
        (item["source"], item["address"], item["mm"], item["nc"])
        for item in requests if item["route"] == 2
    )
    _compare_all(ut_check, (
        ("M-BUFFERS-SRC", tuple(
            (item["source"], item["source"], item["source"]) for item in requests
        ), tuple(actual_src)),
        ("M-BUFFERS-MEMTYPE", (
            tuple((item["mm"], item["nc"], item["mm"], item["nc"]) for item in requests),
            expected_bridge,
        ), (tuple(actual_type), tuple(peer.bridge_requests))),
        ("M-BUFFERS-RESP", (
            tuple(sorted(item["source"] for item in requests)),
            expected_out1,
            expected_out1,
            expected_routes,
            True,
        ), (
            tuple(sorted(peer.responses)),
            tuple(sorted(peer.out1_a_sources)),
            tuple(sorted(peer.out1_d_sources)),
            actual_routes,
            peer.backpressured,
        )),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-XBAR-ROUTE")
def test_random_xbar_route_sequences(
    l2top_registered_l2top, request, record_property, ut_check,
):
    dut = l2top_registered_l2top
    seed, rng = _case_rng(request, 0xAC)
    _record_seed(record_property, seed)
    routes = [0, 1, 2] * 4
    ingresses = [0, 1] * 6
    rng.shuffle(routes)
    rng.shuffle(ingresses)
    requests = []
    for ingress, route in zip(ingresses, routes):
        if route == 0:
            address = 0x38010000 + 0x40 * rng.randrange(64)
        elif route == 1:
            address = 0x38022080 + 0x20 * rng.randrange(4)
        else:
            address = 0x80000000 + (rng.getrandbits(28) << 6)
        requests.append(dict(
            ingress=ingress,
            source=rng.getrandbits(4),
            address=address,
            route=route,
        ))
    peer = _XbarPeer(dut, requests).run(max_cycles=2600)
    expected_routes = {0: [], 1: [], 2: []}
    expected_source = []
    expected_address = []
    for item in requests:
        source = item["source"]
        ingress = item["ingress"]
        route = item["route"]
        expected_source.append((
            ingress,
            source if ingress == 1 else 0,
            0x10 if ingress == 0 else source,
        ))
        routed_address = (
            item["address"] if route == 2 else item["address"] & ((1 << 30) - 1)
        )
        expected_address.append((route, routed_address))
        expected_routes[route].append((
            ingress,
            0x10 if ingress == 0 else source,
            routed_address,
        ))
    actual_source = []
    actual_address = []
    for index in range(len(requests)):
        input_capture = peer.in_capture.get(index)
        output_capture = peer.out_capture.get(index)
        actual_source.append((
            input_capture[0] if input_capture else None,
            input_capture[1] if input_capture else None,
            output_capture[1] if output_capture else None,
        ))
        actual_address.append((
            output_capture[0] if output_capture else None,
            output_capture[2] if output_capture else None,
        ))
    _compare_all(ut_check, (
        ("M-XBAR-OUT0", tuple(expected_routes[0]), tuple(peer.route_records[0])),
        ("M-XBAR-OUT1", tuple(expected_routes[1]), tuple(peer.route_records[1])),
        ("M-XBAR-OUT2", tuple(expected_routes[2]), tuple(peer.route_records[2])),
        ("M-XBAR-SRC", tuple(expected_source), tuple(actual_source)),
        ("M-XBAR-ADDR", tuple(expected_address), tuple(actual_address)),
        ("M-XBAR-ADDR", (
            tuple(0 for item in requests if item["ingress"] == 0),
            tuple(item["source"] for item in requests if item["ingress"] == 1),
        ), (
            tuple(source for source, _ in peer.responses[0]),
            tuple(source for source, _ in peer.responses[1]),
        )),
        ("M-XBAR-OUT2", True, peer.backpressured),
    ))


@pytest.mark.random
@pytest.mark.scenario("S-MMIO-BRIDGE")
def test_random_mmio_bridge_addresses(
    l2top_reset_asserted_before_first_eval, request, record_property, ut_check,
):
    seed, rng = _case_rng(request, 0xBD)
    _record_seed(record_property, seed)
    changes = bound_outer_projection(
        "mmio-bridge-ordered-20261222", "late",
        "dbbc02593d99a51b286f5416fb8e54fbc8a77e5bc4ada7b569a26297c4e7679d",
        "b4d2eb061c7e458cbded83bc257bcf6ab25c9937f29b5f0de82d557f5471276b",
        1222, record_property,
    )
    startup = {edge: pins for edge, pins in changes.items() if edge < 1062}
    dut = l2top_reset_asserted_before_first_eval
    monitor = OrderedMmioOverlapMonitor(dut)
    offsets = sorted(rng.sample(range(0x1000), 17))
    addresses = tuple(0x80200000 + offset * 0x40 for offset in offsets)
    driver = OrderedMmioOverlapDriver(
        monitor, addresses,
        back_to_back=True, hold_outer_d=(1074, 1170),
        unique_sources=True, overflow_immio=True,
    )
    immio_d = []

    def observe(edge, read):
        monitor.sample(edge, read)
        if (read("auto_inner_i_mmio_buffer_in_d_valid")
                and read("auto_inner_i_mmio_buffer_in_d_ready")):
            immio_d.append((
                edge,
                tuple(read("auto_inner_i_mmio_buffer_in_d_bits_" + field) for field in (
                    "opcode", "size", "source", "param", "sink", "denied", "corrupt",
                )),
            ))

    replay_public_inputs(dut, startup, 1800, observe, drive=driver.prepare)
    monitor.finish()
    keys = (
        "opcode", "param", "size", "source", "address",
        "user_memBackType_MM", "user_memPageType_NC", "mask", "data", "corrupt",
    )
    response_keys = ("opcode", "size", "source", "param", "sink", "denied", "corrupt")
    local_a = [
        (edge, fields) for edge, ready, fields in monitor.requests["local"] if ready
    ]
    local_d = [
        fields for _, ready, fields in monitor.responses["local"][1] if ready
    ]
    outer_d = [
        fields for _, ready, fields in monitor.responses["outer"][1] if ready
    ]
    expected_a = (
        tuple(
            (4, 0, 3, source, address, 1, 1, 0xFF, 0, 0)
            for source, address in enumerate(addresses[:16])
        )
        + ((4, 0, 3, 0x10, addresses[16], 1, 1, 0xFF, 0, 0),)
    )
    expected_local = tuple(sorted(
        (1, 3, source, 0, 0, 0, 0) for source in (*range(16), 0x10)
    ))
    expected_outer = tuple(
        (1, 3, source, 0, 0, 0, 0) for source in range(16)
    )
    accepted_edges = tuple(edge for edge, _ in local_a)
    consecutive = any(
        accepted_edges[index + 1] == accepted_edges[index] + 1
        for index in range(len(accepted_edges) - 1)
    )
    bridge_backpressured = (
        any(not ready for _, ready, _ in monitor.requests["local"])
        or any(not ready for _, ready, _ in monitor.responses["local"][1])
    )
    actual_a = tuple(tuple(fields[key] for key in keys) for _, fields in local_a)
    actual_local = tuple(sorted(
        tuple(fields[key] for key in response_keys) for fields in local_d
    ))
    actual_outer = tuple(sorted(
        tuple(fields[key] for key in response_keys) for fields in outer_d
    ))
    actual_immio = tuple(item[1] for item in immio_d)
    _compare_all(ut_check, (
        ("M-MMIO-BRIDGE-A", (expected_a, True), (actual_a, consecutive)),
        ("M-MMIO-BRIDGE-RESP", (
            expected_local, expected_outer, ((1, 3, 0, 0, 0, 0, 0),),
            True, True, FULL_LINK_BALANCES,
        ), (
            actual_local, actual_outer, actual_immio,
            bridge_backpressured,
            len(local_a) == len(local_d) == len(addresses)
            and len(outer_d) == 16 and len(immio_d) == 1,
            monitor.credits,
        )),
    ))
