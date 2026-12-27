"""Directed CHI link, credit, routing, and cache-data scenarios."""

from __future__ import annotations

import pytest

from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import (
    DAT_PREFIX,
    LINK,
    RSP_PREFIX,
    SNP_PREFIX,
    ChiWireHarness,
    accept_l1_request,
    bits,
    l1_get_writes,
    rx_dat_flit,
    rx_rsp_flit,
    rx_snp_flit,
)
from suites.cache.l2.testbenches.coupled_l2.env.scenario_support import (
    L1_A_FIELDS as _L1_A_FIELDS,
    accept_l1_many as _accept_l1_many,
    accept_mmio as _accept_mmio_shared,
    collect_l1_d as _collect_l1_d_shared,
    compare_all as _compare_all,
    expected_line_words as _expected_line_words,
    grant_tx_dat as _grant_one_tx_dat,
    grant_tx_req as _grant_tx_req,
    grant_tx_rsp as _grant_one_tx_rsp,
    l1_bits as _l1_bits,
    l1_get as _l1_get,
    mmio_writes as _mmio_writes_shared,
    send_channel_flit as _send_channel_flit,
    send_l1_compdata as _send_l1_compdata,
    wait_mmio_d as _wait_mmio_d_shared,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import L1Request, MMIORequest


def _grant_one_tx_req(wire: ChiWireHarness, *, timeout_cycles: int = 16) -> int | None:
    return _grant_tx_req(wire, timeout_cycles=timeout_cycles)


def _peer_link_ready() -> dict[str, int]:
    return {
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    }


def _wait_reset_sweep(wire: ChiWireHarness, cycles: int = 1030) -> None:
    """Let the RTL directory reset sweep complete before offering demand traffic."""
    for _ in range(cycles):
        wire.step()


def _activate_and_wait(
    wire: ChiWireHarness,
    *,
    timeout_cycles: int = 20,
) -> tuple[bool, list[int]]:
    """Acknowledge the link and return terminal status plus pre-termination flits."""
    wire.write(_peer_link_ready())
    early_flits = []
    terminal = False
    for _ in range(timeout_cycles):
        sample = wire.tick(
            {},
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_rsp_flitv",
            f"{LINK}tx_dat_flitv",
            f"{LINK}tx_linkactivereq",
            f"{LINK}tx_linkactiveack",
            f"{LINK}rx_linkactiveack",
            f"{LINK}txsactive",
        )
        early_flits.append(sum(sample.before[name] for name in (
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_rsp_flitv",
            f"{LINK}tx_dat_flitv",
        )))
        if (
            sample.before[f"{LINK}tx_linkactivereq"] == 1
            and sample.before[f"{LINK}tx_linkactiveack"] == 1
            and sample.before[f"{LINK}rx_linkactiveack"] == 1
            and sample.before[f"{LINK}txsactive"] == 1
        ):
            terminal = True
            break
    return terminal, early_flits


def _wait_first_tx_req(
    wire: ChiWireHarness,
    *,
    timeout_cycles: int = 20,
) -> tuple[int | None, int]:
    """Grant one request credit and capture the first emitted request flit."""
    wire.write({f"{LINK}tx_req_lcrdv": 1})
    first = None
    for cycle in range(timeout_cycles):
        wire.write({f"{LINK}tx_req_lcrdv": int(cycle == 0)})
        sample = wire.tick(
            {},
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_req_flit",
        )
        if sample.before[f"{LINK}tx_req_flitv"]:
            first = sample.before[f"{LINK}tx_req_flit"]
            break
    wire.write({f"{LINK}tx_req_lcrdv": 0})
    return first, 0


def _grant_one_tx_req(wire: ChiWireHarness, *, timeout_cycles: int = 16) -> int | None:
    """Pulse one L-credit and wait for one emitted request flit."""
    wire.write({f"{LINK}tx_req_lcrdv": 1})
    wire.tick({}, f"{LINK}tx_req_flitv")
    wire.write({f"{LINK}tx_req_lcrdv": 0})
    for _ in range(timeout_cycles):
        sample = wire.tick(
            {},
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_req_flit",
        )
        if sample.before[f"{LINK}tx_req_flitv"]:
            return sample.before[f"{LINK}tx_req_flit"]
    return None


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-INIT")
def test_chi_link_initialization(coupled_l2_native_dut, ut_check):
    node_id = 0x5A
    request = _l1_get(lane=0, source=0x11, address=0x80000000)
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({"io_nodeID": node_id})
    _wait_reset_sweep(wire)

    accepted_cycle = accept_l1_request(wire, request, timeout_cycles=12)
    assert accepted_cycle >= 0

    inactive_flitv = 0
    request_high = False
    for _ in range(4):
        sample = wire.tick(
            {},
            f"{LINK}tx_linkactivereq",
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_rsp_flitv",
            f"{LINK}tx_dat_flitv",
        )
        request_high |= bool(sample.before[f"{LINK}tx_linkactivereq"])
        inactive_flitv += sum(sample.before[name] for name in (
            f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv", f"{LINK}tx_dat_flitv",
        ))

    terminal, activate_early = _activate_and_wait(wire)
    inactive_flitv += sum(activate_early)

    first, _ = _wait_first_tx_req(wire, timeout_cycles=24)
    src_id = None if first is None else bits(first, 15, 11)
    address = None if first is None else bits(first, 72, 48)

    _compare_all(ut_check, (
        ("M-CHI-INIT-ACK", (1, 1, 1, 1, 0x80000000), (
            int(request_high),
            int(terminal),
            int(first is not None),
            int(wire.value(f"{LINK}txsactive")),
            address if address is not None else -1,
        )),
        ("M-CHI-INIT-GATE", (0, 0), (
            inactive_flitv,
            int(first is not None and address != request.address),
        )),
        ("M-CHI-INIT-NODE", node_id, -1 if src_id is None else src_id),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-INIT-DELAY")
def test_chi_link_initialization_with_peer_delay(coupled_l2_native_dut, ut_check):
    node_id = 0x6B
    request = _l1_get(lane=1, source=0x22, address=0x80000040)
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({"io_nodeID": node_id})
    _wait_reset_sweep(wire)
    accept_l1_request(wire, request, timeout_cycles=12)

    delayed_flitv = []
    delayed_txsactive = []
    for _ in range(12):
        sample = wire.tick(
            {},
            f"{LINK}tx_req_flitv",
            f"{LINK}tx_rsp_flitv",
            f"{LINK}tx_dat_flitv",
            f"{LINK}txsactive",
        )
        delayed_flitv.append(sum(sample.before[name] for name in (
            f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv", f"{LINK}tx_dat_flitv",
        )))
        delayed_txsactive.append(sample.before[f"{LINK}txsactive"])

    terminal, after_ack = _activate_and_wait(wire)
    first, _ = _wait_first_tx_req(wire, timeout_cycles=24)
    active_req = first is not None and bits(first, 72, 48) == request.address

    _compare_all(ut_check, (
        ("M-CHI-INIT-DELAY-GATE", (0, 1), (
            max(delayed_flitv) if delayed_flitv else 0,
            int(active_req and not any(after_ack[:-1])),
        )),
        ("M-CHI-INIT-STUCK", (1, 1, 1), (
            int(terminal),
            int(wire.value(f"{LINK}txsactive")),
            int(active_req),
        )),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-CREDIT-TX")
def test_chi_tx_credit_boundary(coupled_l2_native_dut, ut_check):
    requests = tuple(
        _l1_get(lane=lane, source=0x30 + lane, address=0x80000000 + 0x40 * lane)
        for lane in range(4)
    )
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({"io_nodeID": 0x7C})
    _wait_reset_sweep(wire)
    for request in requests:
        accept_l1_request(wire, request, timeout_cycles=16)

    terminal, _ = _activate_and_wait(wire)
    assert terminal

    zero_credit_flits = []
    for _ in range(10):
        sample = wire.tick({}, f"{LINK}tx_req_flitv")
        zero_credit_flits.append(sample.before[f"{LINK}tx_req_flitv"])

    emitted = []
    for _ in range(len(requests)):
        flit = _grant_one_tx_req(wire, timeout_cycles=16)
        emitted.append(None if flit is None else bits(flit, 72, 48))
    expected_addresses = frozenset(request.address for request in requests)
    actual_addresses = frozenset(address for address in emitted if address is not None)

    _compare_all(ut_check, ((
        "M-CHI-CREDIT-TX-GATE",
        (0, expected_addresses, True),
        (
            sum(zero_credit_flits),
            actual_addresses,
            all(flit is not None for flit in emitted)
            and len(actual_addresses) == len(requests),
        ),
    ),))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-CREDIT-RX")
def test_chi_rx_credit_boundary(coupled_l2_native_dut, ut_check):
    lane = 2
    flit = rx_snp_flit(address=(lane << 3) | 0x80, opcode=6, txn_id=7)
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.bind_internal({
        "snp_inflight": (
            "CoupledL2Dut_top.CoupledL2.linkMonitor."
            "LCredit2Decoupled_rxsnp.lcreditInflight"
        ),
        "snp_pool": (
            "CoupledL2Dut_top.CoupledL2.linkMonitor."
            "LCredit2Decoupled_rxsnp.lcreditPool"
        ),
        **{
            f"route{lane_id}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane_id}.io_out_rx_snp_valid"
            )
            for lane_id in range(4)
        },
    })
    wire.reset_local()
    wire.write({"io_nodeID": 0x81})

    pre_grant = 0
    for _ in range(2):
        sample = wire.tick(
            {
                f"{SNP_PREFIX}flitpend": 1,
                f"{SNP_PREFIX}flitv": 1,
                f"{SNP_PREFIX}flit": flit,
            },
            f"{LINK}rx_snp_lcrdv",
            internal_names=tuple(f"route{lane_id}" for lane_id in range(4)),
        )
        pre_grant += sample.before[f"{LINK}rx_snp_lcrdv"]
        pre_grant += sum(sample.before[f"internal:route{lane_id}"] for lane_id in range(4))
    wire.write({
        f"{SNP_PREFIX}flitpend": 0,
        f"{SNP_PREFIX}flitv": 0,
        f"{SNP_PREFIX}flit": 0,
    })
    wire.tick({}, f"{LINK}rx_snp_lcrdv",
              internal_names=tuple(f"route{lane_id}" for lane_id in range(4)))

    terminal, _ = _activate_and_wait(wire)
    issued = 0
    inflight_seen = wire.internal("snp_inflight")
    for _ in range(12):
        if inflight_seen > 0:
            break
        sample = wire.tick(
            {},
            f"{LINK}rx_snp_lcrdv",
            internal_names=("snp_inflight", "snp_pool"),
        )
        issued += sample.before[f"{LINK}rx_snp_lcrdv"]
        inflight_seen = sample.after["internal:snp_inflight"]

    route_cycles = []
    sample = wire.tick(
        {
            f"{SNP_PREFIX}flitpend": 1,
            f"{SNP_PREFIX}flitv": 1,
            f"{SNP_PREFIX}flit": flit,
        },
        f"{LINK}rx_snp_lcrdv",
        internal_names=tuple(f"route{lane_id}" for lane_id in range(4)),
    )
    route_cycles.append({
        lane_id: sample.after[f"internal:route{lane_id}"]
        for lane_id in range(4)
    })
    wire.write({
        f"{SNP_PREFIX}flitpend": 0,
        f"{SNP_PREFIX}flitv": 0,
        f"{SNP_PREFIX}flit": 0,
    })
    for _ in range(12):
        sample = wire.tick(
            {},
            f"{LINK}rx_snp_lcrdv",
            internal_names=tuple(f"route{lane_id}" for lane_id in range(4)),
        )
        issued += sample.before[f"{LINK}rx_snp_lcrdv"]
        routes = {
            lane_id: sample.before[f"internal:route{lane_id}"]
            for lane_id in range(4)
        }
        route_cycles.append(routes)
        if any(routes.values()):
            break

    observed_routes = []
    for routes in route_cycles:
        observed_routes.extend(index for index, value in routes.items() if value)
    post_targets = tuple(dict.fromkeys(observed_routes))
    for _ in range(4):
        sample = wire.tick({}, f"{LINK}rx_snp_lcrdv")
        issued += sample.before[f"{LINK}rx_snp_lcrdv"]

    _compare_all(ut_check, ((
        "M-CHI-CREDIT-RX-GATE",
        (0, 1, (lane,), True, 1),
        (
            pre_grant,
            int(lane in observed_routes),
            post_targets,
            issued - 1 <= 4,
            int(terminal),
        ),
    ),))


def _collect_rx_credit_window(
    wire: ChiWireHarness,
    channel: str,
    *,
    cycles: int = 20,
) -> int:
    name = f"{LINK}rx_{channel}_lcrdv"
    return sum(wire.tick({}, name).before[name] for _ in range(cycles))


def _inject_rx_and_observe(
    wire: ChiWireHarness,
    channel: str,
    flit: int,
    internal_names: tuple[str, ...],
    *,
    timeout_cycles: int = 12,
) -> tuple[str, ...]:
    prefix = {
        "rsp": RSP_PREFIX,
        "dat": DAT_PREFIX,
        "snp": SNP_PREFIX,
    }[channel]
    observed = set()
    sample = wire.tick(
        {
            f"{prefix}flitpend": 1,
            f"{prefix}flitv": 1,
            f"{prefix}flit": flit,
        },
        internal_names=internal_names,
    )
    for phase in (sample.before, sample.after):
        observed.update(
            name for name in internal_names if phase[f"internal:{name}"]
        )
    wire.write({
        f"{prefix}flitpend": 0,
        f"{prefix}flitv": 0,
        f"{prefix}flit": 0,
    })
    for _ in range(timeout_cycles):
        sample = wire.tick({}, internal_names=internal_names)
        for phase in (sample.before, sample.after):
            observed.update(
                name for name in internal_names if phase[f"internal:{name}"]
            )
        if observed:
            # Drain the short decode pipeline and detect crosstalk after first hit.
            for _ in range(2):
                tail = wire.tick({}, internal_names=internal_names)
                for phase in (tail.before, tail.after):
                    observed.update(
                        name for name in internal_names if phase[f"internal:{name}"]
                    )
            break
    return tuple(sorted(observed))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-RX-TARGETS")
def test_chi_rx_routing_targets(coupled_l2_native_dut, ut_check):
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.bind_internal({
        **{
            f"rsp_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_rsp_valid"
            )
            for lane in range(4)
        },
        **{
            f"dat_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_dat_valid"
            )
            for lane in range(4)
        },
        **{
            f"snp_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_snp_valid"
            )
            for lane in range(4)
        },
        "rsp_mmio": "CoupledL2Dut_top.CoupledL2.mmioBridge.io_rx_rsp_valid",
        "dat_mmio": "CoupledL2Dut_top.CoupledL2.mmioBridge.io_rx_dat_valid",
        "rsp_stash": "CoupledL2Dut_top.CoupledL2.prefetcher.io_stash_rxrsp_valid",
        "dat_pipe": "CoupledL2Dut_top.CoupledL2.rxdatPipe_pipeline.io_out_valid",
    })
    wire.reset_local()
    node_id = 0x92
    wire.write({"io_nodeID": node_id, "auto_in_0_b_ready": 1})
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    rsp_credits = _collect_rx_credit_window(wire, "rsp")
    dat_credits = _collect_rx_credit_window(wire, "dat")
    snp_credits = _collect_rx_credit_window(wire, "snp")

    slice_rsp_results = {}
    slice_dat_results = {}
    for lane in range(4):
        txn_id = (lane << 9) | 0x20
        route = _inject_rx_and_observe(
            wire, "rsp", rx_rsp_flit(
                txn_id=txn_id, opcode=1, src_id=2, tgt_id=node_id,
            ),
            tuple(f"rsp_slice_{index}" for index in range(4)) + ("rsp_mmio", "rsp_stash"),
        )
        slice_rsp_results[lane] = route
        route = _inject_rx_and_observe(
            wire, "dat", rx_dat_flit(
                txn_id=txn_id, opcode=4, src_id=2, tgt_id=node_id,
                home_nid=2, data_id=0,
            ),
            tuple(f"dat_slice_{index}" for index in range(4)) + (
                "dat_mmio", "dat_pipe",
            ),
        )
        slice_dat_results[lane] = route

    mmio_txn = 0x800
    mmio_rsp = _inject_rx_and_observe(
        wire, "rsp", rx_rsp_flit(
            txn_id=mmio_txn, opcode=1, src_id=2, tgt_id=node_id,
        ),
        tuple(f"rsp_slice_{index}" for index in range(4)) + ("rsp_mmio", "rsp_stash"),
    )
    mmio_dat = _inject_rx_and_observe(
        wire, "dat", rx_dat_flit(
            txn_id=mmio_txn, opcode=4, src_id=2, tgt_id=node_id,
            home_nid=2, data_id=0,
        ),
        tuple(f"dat_slice_{index}" for index in range(4)) + (
            "dat_mmio", "dat_pipe",
        ),
    )
    stash_txn = 0x100
    stash_rsp = _inject_rx_and_observe(
        wire, "rsp", rx_rsp_flit(
            txn_id=stash_txn, opcode=1, src_id=2, tgt_id=node_id,
        ),
        tuple(f"rsp_slice_{index}" for index in range(4)) + ("rsp_mmio", "rsp_stash"),
    )
    stash_dat = _inject_rx_and_observe(
        wire, "dat", rx_dat_flit(
            txn_id=stash_txn, opcode=4, src_id=2, tgt_id=node_id,
            home_nid=2, data_id=0,
        ),
        tuple(f"dat_slice_{index}" for index in range(4)) + (
            "dat_mmio", "dat_pipe",
        ),
    )
    snoop_route = _inject_rx_and_observe(
        wire, "snp", rx_snp_flit(address=0x80 | (3 << 3), opcode=6, txn_id=3),
        tuple(f"snp_slice_{index}" for index in range(4)),
    )

    slice_rsp_ok = all(result == (f"rsp_slice_{lane}",)
                       for lane, result in slice_rsp_results.items())
    slice_dat_ok = all(
        set(result) - {"dat_pipe"} == {f"dat_slice_{lane}"}
        for lane, result in slice_dat_results.items()
    )
    mmio_ok = mmio_rsp == ("rsp_mmio",) and (
        set(mmio_dat) - {"dat_pipe"}
    ) == {"dat_mmio"}
    stash_ok = stash_rsp == ("rsp_stash",)
    stash_dat_delivered = (
        "dat_stash" in stash_dat
        or "dat_prefetcher" in stash_dat
    )
    snoop_ok = snoop_route == ("snp_slice_3",)

    _compare_all(ut_check, (
        ("M-CHI-RX-SLICE", (True, True), (slice_rsp_ok, slice_dat_ok)),
        ("M-CHI-RX-SNP", True, snoop_ok),
        ("M-CHI-RX-MMIO", True, mmio_ok),
        ("M-CHI-RX-STASH", (True, True), (stash_ok, stash_dat_delivered)),
        ("M-CHI-RX-CREDIT", (True, True, True, True), (
            rsp_credits <= 15,
            dat_credits <= 15,
            snp_credits <= 4,
            terminal,
        )),
    ))


def _drive_rx_concurrent(
    wire: ChiWireHarness,
    rsp: int,
    dat: int,
    snp: int,
    internal_names: tuple[str, ...],
    *,
    timeout_cycles: int = 12,
) -> tuple[str, ...]:
    observed = set()
    writes = {
        f"{RSP_PREFIX}flitpend": 1,
        f"{RSP_PREFIX}flitv": 1,
        f"{RSP_PREFIX}flit": rsp,
        f"{DAT_PREFIX}flitpend": 1,
        f"{DAT_PREFIX}flitv": 1,
        f"{DAT_PREFIX}flit": dat,
        f"{SNP_PREFIX}flitpend": 1,
        f"{SNP_PREFIX}flitv": 1,
        f"{SNP_PREFIX}flit": snp,
    }
    sample = wire.tick(writes, internal_names=internal_names)
    for phase in (sample.before, sample.after):
        observed.update(name for name in internal_names if phase[f"internal:{name}"])
    wire.write({
        f"{RSP_PREFIX}flitpend": 0,
        f"{RSP_PREFIX}flitv": 0,
        f"{RSP_PREFIX}flit": 0,
        f"{DAT_PREFIX}flitpend": 0,
        f"{DAT_PREFIX}flitv": 0,
        f"{DAT_PREFIX}flit": 0,
        f"{SNP_PREFIX}flitpend": 0,
        f"{SNP_PREFIX}flitv": 0,
        f"{SNP_PREFIX}flit": 0,
    })
    for _ in range(timeout_cycles):
        sample = wire.tick({}, internal_names=internal_names)
        for phase in (sample.before, sample.after):
            observed.update(name for name in internal_names if phase[f"internal:{name}"])
        if observed:
            for _ in range(3):
                tail = wire.tick({}, internal_names=internal_names)
                for phase in (tail.before, tail.after):
                    observed.update(
                        name for name in internal_names if phase[f"internal:{name}"]
                    )
            break
    return tuple(sorted(observed))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-CHI-RX-CONCURRENT")
def test_chi_rx_concurrent_targets(coupled_l2_native_dut, ut_check):
    wire = ChiWireHarness(coupled_l2_native_dut)
    destinations = (
        *(f"rsp_slice_{lane}" for lane in range(4)),
        *(f"dat_slice_{lane}" for lane in range(4)),
        *(f"snp_slice_{lane}" for lane in range(4)),
        "rsp_mmio",
        "dat_mmio",
        "rsp_stash",
        "dat_pipe",
    )
    wire.bind_internal({
        **{
            f"rsp_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_rsp_valid"
            )
            for lane in range(4)
        },
        **{
            f"dat_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_dat_valid"
            )
            for lane in range(4)
        },
        **{
            f"snp_slice_{lane}": (
                f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_rx_snp_valid"
            )
            for lane in range(4)
        },
        "rsp_mmio": "CoupledL2Dut_top.CoupledL2.mmioBridge.io_rx_rsp_valid",
        "dat_mmio": "CoupledL2Dut_top.CoupledL2.mmioBridge.io_rx_dat_valid",
        "rsp_stash": "CoupledL2Dut_top.CoupledL2.prefetcher.io_stash_rxrsp_valid",
        "dat_pipe": "CoupledL2Dut_top.CoupledL2.rxdatPipe_pipeline.io_out_valid",
    })
    wire.reset_local()
    node_id = 0x93
    wire.write({"io_nodeID": node_id, "auto_in_0_b_ready": 1})
    rsp = rx_rsp_flit(
        txn_id=(1 << 9) | 0x31, opcode=1, src_id=2, tgt_id=node_id,
    )
    dat = rx_dat_flit(
        txn_id=(2 << 9) | 0x32, opcode=4, src_id=2, tgt_id=node_id,
        home_nid=2, data_id=0,
    )
    snp = rx_snp_flit(address=0x80 | (3 << 3), opcode=6, txn_id=4)

    before_grant = _drive_rx_concurrent(wire, rsp, dat, snp, destinations)
    terminal, _ = _activate_and_wait(wire)
    _collect_rx_credit_window(wire, "rsp")
    _collect_rx_credit_window(wire, "dat")
    _collect_rx_credit_window(wire, "snp")
    after_grant = _drive_rx_concurrent(wire, rsp, dat, snp, destinations)
    expected = ("dat_slice_2", "rsp_slice_1", "snp_slice_3")

    actual_destinations = tuple(name for name in after_grant if name != "dat_pipe")
    _compare_all(ut_check, (
        ("M-CHI-RX-CONC", expected, actual_destinations),
        ("M-CHI-RX-BP", ((), expected), (before_grant, actual_destinations)),
    ))


_MMIO_PREFIX = "auto_mmioBridge_mmio_in_"


def _mmio_writes(request: MMIORequest) -> dict[str, int]:
    return _mmio_writes_shared(request)


def _accept_mmio(
    wire: ChiWireHarness,
    request: MMIORequest,
    *,
    timeout_cycles: int = 24,
) -> None:
    if not _accept_mmio_shared(wire, request, timeout_cycles=timeout_cycles):
        raise TimeoutError("MMIO request was not accepted")


def _wait_mmio_response(
    wire: ChiWireHarness,
    *,
    timeout_cycles: int = 40,
) -> tuple[int, int, int, int, int]:
    response = _wait_mmio_d_shared(wire, timeout_cycles=timeout_cycles)
    if response is None:
        raise TimeoutError("MMIO response did not complete")
    return response


def _mmio_readback(
    wire: ChiWireHarness,
    *,
    source: int,
    address: int,
    memory: bytearray,
) -> tuple[int, int, int, int, int]:
    request = MMIORequest.read(
        source=source, address=address, size=3,
        user_memBackType_MM=1, user_memPageType_NC=1,
    )
    _accept_mmio(wire, request)
    tx_flit = _grant_one_tx_req(wire, timeout_cycles=24)
    if tx_flit is None:
        raise TimeoutError("MMIO read did not emit CHI request")
    txn_id = bits(tx_flit, 26, 12)
    rn = bits(tx_flit, 15, 11)
    receipt = rx_rsp_flit(
        txn_id=txn_id, opcode=8, src_id=2, tgt_id=rn,
    )
    _send_channel_flit(wire, "rsp", receipt)
    for _ in range(2):
        wire.tick()
    segment = ((address % 64) // 32) * 2
    data = (
        int.from_bytes(memory[:32], "little")
        if segment == 0
        else int.from_bytes(memory[32:64], "little")
    )
    data_flit = rx_dat_flit(
        txn_id=txn_id, opcode=4, src_id=2, tgt_id=rn,
        home_nid=2, resp=2, db_id=0, data_id=segment,
        be=0xFFFFFFFF, data=data,
    )
    _send_channel_flit(wire, "dat", data_flit)
    opcode, source_observed, denied, corrupt, payload = _wait_mmio_response(wire)
    return opcode, source_observed, denied, corrupt, payload


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-DATA-PARTIAL")
def test_data_partial_byte_enable_readback(coupled_l2_native_dut, ut_check):
    """Exercise reachable partial writes and byte-for-byte readback.

    The staged public L1 A channel has no data or mask field. The dedicated
    MMIO A channel is therefore the reachable legal data-bearing write entry;
    it maps an 8-bit mask into a 32-bit CHI data beat byte enable. The peer
    applies that independent mask to a known 64-byte line and returns the line
    for a real D-channel readback.
    """
    line_base = 0x80200000
    address = 0x80200008
    initial = bytearray((0x40 + index) & 0xFF for index in range(64))
    observed_writes = []
    readbacks = []
    expected_writes = []
    expected_readbacks = []
    write_responses = []

    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({"io_nodeID": 0x94})
    _wait_reset_sweep(wire)
    wire.write(_peer_link_ready())
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    _collect_rx_credit_window(wire, "rsp")
    _collect_rx_credit_window(wire, "dat")

    cases = (
        ("single-byte", 0x01, 0xA5),
        ("boundary-byte", 0x80, 0x5A << 56),
        ("word", 0xFF, 0x8877665544332211),
    )
    for index, (_, mask, data) in enumerate(cases):
        request = MMIORequest(
            opcode=1,
            param=0,
            size=3,
            source=index,
            address=address,
            user_memBackType_MM=1,
            user_memPageType_NC=1,
            mask=mask,
            data=data,
            corrupt=0,
        )
        _accept_mmio(wire, request)
        tx_flit = _grant_one_tx_req(wire, timeout_cycles=24)
        if tx_flit is None:
            raise TimeoutError("MMIO write did not emit CHI request")
        txn_id = bits(tx_flit, 26, 12)
        rn = bits(tx_flit, 15, 11)
        response = rx_rsp_flit(
            txn_id=txn_id, opcode=5, src_id=2, tgt_id=rn, db_id=5 + index,
        )
        _send_channel_flit(wire, "rsp", response)
        dat_flit = _grant_one_tx_dat(wire, timeout_cycles=24)
        if dat_flit is None:
            raise TimeoutError("MMIO write did not emit CHI data")
        beat_offset = address % 32
        actual_be = bits(dat_flit, 98, 32)
        actual_data = bits(dat_flit, 130, 256)
        expected_be = (mask & 0xFF) << beat_offset
        expected_data = (data & ((1 << 64) - 1)) << (8 * beat_offset)
        observed_writes.append((actual_be, actual_data))
        expected_writes.append((expected_be, expected_data))

        offset_in_line = address - line_base
        for lane in range(8):
            if (mask >> lane) & 1:
                initial[offset_in_line + lane] = (data >> (8 * lane)) & 0xFF
        expected_readbacks.append(int.from_bytes(
            initial[offset_in_line:offset_in_line + 8], "little"))

        write_responses.append(_wait_mmio_response(wire))
        read_response = _mmio_readback(
            wire, source=index + 8, address=address, memory=initial,
        )
        readbacks.append(read_response)

    actual_readback_data = tuple(response[-1] for response in readbacks)
    actual_readback_identity = tuple(response[1] for response in readbacks)
    expected_readback_identity = tuple(index + 8 for index in range(len(cases)))
    write_completion_ok = all(
        response[0] == 0
        and response[1] == index
        and response[2] == 0
        and response[3] == 0
        for index, response in enumerate(write_responses)
    )
    complete_be_ok = (
        observed_writes == expected_writes
        and actual_readback_data == tuple(expected_readbacks)
        and actual_readback_identity == expected_readback_identity
        and write_completion_ok
    )
    one_write_ok = observed_writes[:2] == expected_writes[:2]
    one_readback_ok = (
        actual_readback_data[:2] == tuple(expected_readbacks[:2])
        and actual_readback_identity[:2] == expected_readback_identity[:2]
    )

    _compare_all(ut_check, (
        ("M-DATA-BE", (
            tuple(expected_writes),
            tuple(expected_readbacks),
            expected_readback_identity,
            True,
        ), (
            tuple(observed_writes),
            actual_readback_data,
            actual_readback_identity,
            complete_be_ok,
        )),
        ("M-DATA-BE-ONE", (
            tuple(expected_writes[:2]),
            tuple(expected_readbacks[:2]),
            True,
        ), (
            tuple(observed_writes[:2]),
            actual_readback_data[:2],
            one_write_ok and one_readback_ok,
        )),
    ))


def _collect_l1_d(
    wire: ChiWireHarness,
    expected: dict[tuple[int, int], tuple[int, int]],
    *,
    timeout_cycles: int = 200,
) -> dict[str, object]:
    expected_counts = {identity: 2 for identity in expected}
    return _collect_l1_d_shared(wire, expected_counts, timeout_cycles=timeout_cycles)


def _capture_l1_batch(
    wire: ChiWireHarness,
    requests: list[L1Request],
    model: dict[int, tuple[int, int]],
    *,
    miss_addresses: tuple[int, ...],
) -> dict[str, object]:
    accepted, acceptance = _accept_l1_many(wire, requests)
    txreqs = []
    for _ in miss_addresses:
        flit = _grant_one_tx_req(wire, timeout_cycles=40)
        if flit is None:
            raise TimeoutError("accepted miss did not emit a CHI request")
        txreqs.append(flit)
    for flit in txreqs:
        address = bits(flit, 72, 48)
        _send_l1_compdata(wire, flit, model[address])
    expected = {
        (request.lane, request.source): model[request.address]
        for request in requests
    }
    d_trace = _collect_l1_d(wire, expected)
    compacks = []
    for _ in miss_addresses:
        compacks.append(_grant_one_tx_rsp(wire, timeout_cycles=32))
    return {
        "accepted": accepted,
        "acceptance": acceptance,
        "txreqs": tuple(txreqs),
        "d_trace": d_trace,
        "compacks": tuple(compacks),
    }


def _d_words(result: dict[str, object], response: list[tuple[int, ...]]) -> tuple[int, int]:
    return response[0][-1], response[1][-1]


def _batch_words(result: dict[str, object], lane: int, source: int) -> tuple[int, int]:
    response = result["d_trace"]["responses"][(lane, source)]
    return response[0][-1], response[1][-1]


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-DIR-LOOKUP")
@pytest.mark.scenario("S-DIR-BOUNDARY")
def test_directory_lookup_slices_tags_and_boundaries(coupled_l2_native_dut, ut_check):
    lines = (
        0x80000000,
        0x80000040,
        0x80000080,
        0x800000C0,
        0x000000000000,
        0xFFFFFFFFFFC0,
        0x80040000,
    )
    model = {address: _expected_line_words(address) for address in lines}
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": 0x51,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    _wait_reset_sweep(wire)
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    _collect_rx_credit_window(wire, "dat")

    observations = {}
    for index, address in enumerate(lines):
        lane = (address >> 6) & 3
        miss_source = 0x20 + 2 * index
        miss_request = _l1_get(
            lane=lane, source=miss_source, address=address,
        )
        miss = _capture_l1_batch(
            wire, [miss_request], model, miss_addresses=(address,),
        )
        txreq_address = (
            bits(miss["txreqs"][0], 72, 48)
            if miss["txreqs"] else None
        )
        hit_source = 0x21 + 2 * index
        hit_request = _l1_get(
            lane=lane, source=hit_source, address=address,
        )
        hit = _capture_l1_batch(
            wire, [hit_request], model, miss_addresses=(),
        )
        observations[address] = {
            "lane": lane,
            "miss_source": miss_source,
            "miss_txreq": txreq_address,
            "miss_words": _batch_words(miss, lane, miss_source),
            "miss_extras": tuple(miss["d_trace"]["extras"]),
            "hit_source": hit_source,
            "hit_txreq_lanes": tuple(hit["d_trace"]["txreq_seen"]),
            "hit_words": _batch_words(hit, lane, hit_source),
            "hit_extras": tuple(hit["d_trace"]["extras"]),
            "compack": miss["compacks"][0] is not None,
        }

    rereads = {}
    for offset, address in enumerate((
        0x80000000, 0x80040000, 0x000000000000, 0xFFFFFFFFFFC0,
    )):
        lane = (address >> 6) & 3
        source = 0x70 + offset
        request = _l1_get(lane=lane, source=source, address=address)
        result = _capture_l1_batch(
            wire, [request], model, miss_addresses=(),
        )
        rereads[address] = {
            "words": _batch_words(result, lane, source),
            "txreq_lanes": tuple(result["d_trace"]["txreq_seen"]),
            "extras": tuple(result["d_trace"]["extras"]),
        }

    def expected_observation(address):
        lane = (address >> 6) & 3
        return {
            "lane": lane,
            "miss_source": observations[address]["miss_source"],
            "miss_txreq": address,
            "miss_words": model[address],
            "miss_extras": (),
            "hit_source": observations[address]["hit_source"],
            "hit_txreq_lanes": (),
            "hit_words": model[address],
            "hit_extras": (),
            "compack": True,
        }

    miss_ok = all(
        observations[address] == expected_observation(address)
        for address in lines
    )
    rereads_ok = all(
        rereads[address] == {
            "words": model[address],
            "txreq_lanes": (),
            "extras": (),
        }
        for address in rereads
    )
    slice_lines = lines[:4]
    slice_actual = tuple(
        (
            observations[address]["lane"],
            observations[address]["miss_words"],
            observations[address]["hit_words"],
            observations[address]["hit_txreq_lanes"],
        )
        for address in slice_lines
    )
    slice_expected = tuple(
        ((address >> 6) & 3, model[address], model[address], ())
        for address in slice_lines
    )
    boundary_addresses = (0x000000000000, 0xFFFFFFFFFFC0)
    boundary_ok = all(
        observations[address] == expected_observation(address)
        and rereads[address] == {
            "words": model[address],
            "txreq_lanes": (),
            "extras": (),
        }
        for address in boundary_addresses
    )
    tag_set_ok = all(
        observations[address] == expected_observation(address)
        for address in (0x80000000, 0x80040000)
    )

    _compare_all(ut_check, (
        ("M-DIR-HIT-MISS", (True, True), (miss_ok, rereads_ok)),
        ("M-DIR-TAG-SET", True, tag_set_ok),
        ("M-DIR-SLICE", slice_expected, slice_actual),
        ("M-DIR-BOUNDARY-NOALIAS", True, boundary_ok),
        ("M-DIR-BOUNDARY-SEPARATE", True, tag_set_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1A-SINGLE")
@pytest.mark.scenario("S-L1ORDER-BP")
def test_l1_a_single_handshake_hold_and_completion(coupled_l2_native_dut, ut_check):
    address = 0x80000000
    words = _expected_line_words(address)
    model = {address: words}
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": 0x52,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    _wait_reset_sweep(wire)
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    _collect_rx_credit_window(wire, "dat")

    seed_request = _l1_get(lane=0, source=0x40, address=address)
    seed = _capture_l1_batch(
        wire, [seed_request], model, miss_addresses=(address,),
    )
    seed_ok = (
        _batch_words(seed, 0, 0x40) == words
        and seed["compacks"][0] is not None
        and not seed["d_trace"]["extras"]
    )

    wire.write({
        "auto_in_0_a_valid": 0,
        "auto_in_0_b_ready": 1,
        "auto_in_0_c_valid": 0,
        "auto_in_0_d_ready": 0,
        "auto_in_0_e_valid": 0,
    })
    wire.bind_internal({
        "txreq_lane_0": "CoupledL2Dut_top.CoupledL2.slices_0.io_out_tx_req_valid",
    })
    fields = (
        "auto_in_0_a_ready",
        "auto_in_0_d_valid",
        "auto_in_0_d_ready",
        "auto_in_0_d_bits_opcode",
        "auto_in_0_d_bits_param",
        "auto_in_0_d_bits_source",
        "auto_in_0_d_bits_sink",
        "auto_in_0_d_bits_denied",
        "auto_in_0_d_bits_corrupt",
        "auto_in_0_d_bits_data",
        "auto_in_0_b_valid",
        "auto_in_0_c_valid",
        "auto_in_0_e_valid",
        f"{LINK}tx_req_flitv",
        f"{LINK}tx_rsp_flitv",
    )
    d_fields = fields[3:10]
    a_payload_names = tuple(
        f"auto_in_0_a_bits_{field}" for field in _L1_A_FIELDS
    )

    next_source = 0x80
    current = None
    accepted_sources = []
    responses = {}
    extras = []
    hold_cycles = 0
    hold_stable = True
    hold_d_one_cycle = False
    hold_d_source = None
    stalled_d_payload = None
    d_handshake_payload = None
    release_d = False
    stop_offering = False
    handshake_duplicates = []
    unaccepted_d_seen = False
    side_effect_seen = False
    d_stability = True
    a_handshake_count = 0
    quiet = 0

    for _ in range(600):
        if current is None and not stop_offering and next_source < 0xB0:
            current = _l1_get(lane=0, source=next_source, address=address)
            next_source += 1
        writes = {"auto_in_0_a_valid": int(current is not None),
                  "auto_in_0_d_ready": int(release_d)}
        if current is not None:
            writes.update(_l1_bits(current))
        sample = wire.tick(
            writes,
            *fields,
            *a_payload_names,
            internal_names=("txreq_lane_0",),
        )
        before = sample.before
        if before["auto_in_0_d_valid"]:
            d_fields_now = tuple(before[name] for name in d_fields)
            if before["auto_in_0_d_ready"]:
                identity = (0, d_fields_now[2])
                if identity not in {(0, source) for source in accepted_sources}:
                    extras.append(identity)
                elif len(responses.setdefault(identity, [])) >= 2:
                    extras.append(identity)
                else:
                    responses[identity].append(d_fields_now)
                if stalled_d_payload is not None:
                    d_stability &= d_fields_now == stalled_d_payload
                    stalled_d_payload = None
            else:
                if stalled_d_payload is None:
                    stalled_d_payload = d_fields_now
                    hold_d_one_cycle = True
                    hold_d_source = d_fields_now[2]
                else:
                    d_stability &= d_fields_now == stalled_d_payload

        if before["internal:txreq_lane_0"]:
            side_effect_seen = True
        if any(before[name] for name in (
            "auto_in_0_b_valid", f"{LINK}tx_req_flitv", f"{LINK}tx_rsp_flitv",
        )):
            side_effect_seen = True

        if current is not None:
            expected_payload = tuple(
                getattr(current, field) for field in _L1_A_FIELDS
            )
            actual_payload = tuple(
                before[f"auto_in_0_a_bits_{field}"] for field in _L1_A_FIELDS
            )
            hold_stable &= actual_payload == expected_payload
            if before["auto_in_0_a_ready"] == 1:
                handshake_count = accepted_sources.count(current.source)
                if handshake_count:
                    handshake_duplicates.append(current.source)
                accepted_sources.append(current.source)
                a_handshake_count += 1
                current = None
                if stop_offering:
                    release_d = True
            else:
                hold_cycles += 1
                if current.source not in accepted_sources and any(
                    before[f"auto_in_0_d_bits_source"] == current.source
                    for _ in [0]
                ) and before["auto_in_0_d_valid"]:
                    unaccepted_d_seen = True
                if hold_cycles >= 4 and not release_d:
                    stop_offering = True
                    release_d = True

        complete = all(
            len(responses.get((0, source), ())) >= 2
            for source in accepted_sources
        ) and current is None
        if release_d and complete:
            quiet += 1
            if quiet >= 3:
                break
        else:
            quiet = 0

    expected_identities = {(0, source) for source in accepted_sources}
    counts_ok = all(
        len(responses.get(identity, ())) == 2
        for identity in expected_identities
    )
    payloads_ok = all(
        tuple(item[-1] for item in responses[identity]) == words
        for identity in expected_identities
    )
    no_extra = not extras
    completion_ok = (
        bool(accepted_sources)
        and release_d
        and counts_ok
        and payloads_ok
        and no_extra
        and not side_effect_seen
        and len(accepted_sources) == a_handshake_count
        and not handshake_duplicates
    )

    _compare_all(ut_check, (
        ("M-L1A-HANDSHAKE", (True, True), (
            seed_ok,
            bool(accepted_sources) and len(accepted_sources) == len(set(accepted_sources)),
        )),
        ("M-L1A-HOLD", (True, True, True), (
            hold_cycles >= 4 and hold_stable,
            hold_d_one_cycle,
            d_stability,
        )),
        ("M-L1A-NO-RESP", (False, False), (
            side_effect_seen,
            unaccepted_d_seen,
        )),
        ("M-L1A-TMAX", True, completion_ok),
        ("M-L1ORDER-HOLD", (True, True), (hold_d_one_cycle, d_stability)),
        ("M-L1ORDER-LEDGER", True,
         completion_ok and counts_ok and payloads_ok and no_extra),
        ("M-L1ORDER-GATE", True, hold_d_one_cycle and counts_ok),
        ("M-L1ORDER-TMAX", True, completion_ok),
        ("M-L1ORDER-SIDE", False, side_effect_seen),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1A-CONCURRENT")
@pytest.mark.scenario("S-L1A-MULTI-SOURCE")
def test_l1_a_concurrent_and_multi_source(coupled_l2_native_dut, ut_check):
    concurrent_lines = (
        0x80000000, 0x80000040, 0x80000080, 0x800000C0,
    )
    multi_lines = (0x80001000, 0x80001400)
    all_lines = concurrent_lines + multi_lines
    model = {address: _expected_line_words(address) for address in all_lines}

    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": 0x53,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    _wait_reset_sweep(wire)
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    _collect_rx_credit_window(wire, "dat")

    concurrent_requests = [
        _l1_get(lane=lane, source=0x10 + lane, address=address)
        for lane, address in enumerate(concurrent_lines)
    ]
    concurrent = _capture_l1_batch(
        wire,
        concurrent_requests,
        model,
        miss_addresses=concurrent_lines,
    )
    concurrent_identity = {
        (request.lane, request.source): model[request.address]
        for request in concurrent_requests
    }
    concurrent_lanes_ok = all(
        (
            len(concurrent["d_trace"]["responses"][identity]) == 2
            and tuple(
                item[-1]
                for item in concurrent["d_trace"]["responses"][identity]
            ) == words
        )
        for identity, words in concurrent_identity.items()
    )
    concurrent_txreq_addresses = tuple(sorted(
        bits(flit, 72, 48) for flit in concurrent["txreqs"]
    ))
    concurrent_txreq_txns = tuple(bits(flit, 26, 12)
                                  for flit in concurrent["txreqs"])
    concurrent_accept_cycles = tuple(concurrent["accepted"].values())
    concurrent_each_ok = (
        len(concurrent["accepted"]) == 4
        and len(set(concurrent_accept_cycles)) == 1
        and concurrent_lanes_ok
        and not concurrent["d_trace"]["extras"]
    )
    concurrent_crosstalk_ok = (
        concurrent_txreq_addresses == tuple(sorted(concurrent_lines))
        and len(set(concurrent_txreq_txns)) == 4
        and concurrent_lanes_ok
        and not concurrent["d_trace"]["extras"]
        and all(compack is not None for compack in concurrent["compacks"])
    )

    multi_requests = [
        _l1_get(lane=0, source=0x31, address=multi_lines[0]),
        _l1_get(lane=0, source=0x32, address=multi_lines[1]),
    ]
    multi = _capture_l1_batch(
        wire,
        multi_requests,
        model,
        miss_addresses=multi_lines,
    )
    multi_identities = [(0, 0x31), (0, 0x32)]
    multi_counts = tuple(
        len(multi["d_trace"]["responses"][identity])
        for identity in multi_identities
    )
    multi_payloads_ok = all(
        tuple(
            item[-1] for item in multi["d_trace"]["responses"][(0, source)]
        ) == model[address]
        for source, address in zip((0x31, 0x32), multi_lines, strict=True)
    )
    multi_source_set = {
        item[2]
        for item in (
            *multi["d_trace"]["responses"][(0, 0x31)],
            *multi["d_trace"]["responses"][(0, 0x32)],
        )
    }
    multi_count_ok = (
        len(multi["accepted"]) == 2
        and multi_counts == (2, 2)
        and multi_payloads_ok
        and not multi["d_trace"]["extras"]
    )
    multi_ident_ok = (
        multi_source_set == {0x31, 0x32}
        and len(set(source for _, source in multi_identities)) == 2
        and all(compack is not None for compack in multi["compacks"])
    )

    _compare_all(ut_check, (
        ("M-L1A-CONC-EACH", True, concurrent_each_ok),
        ("M-L1A-CONC-CROSSTALK", True, concurrent_crosstalk_ok),
        ("M-L1A-MULTI-COUNT", True, multi_count_ok),
        ("M-L1A-MULTI-IDENT", True, multi_ident_ok),
    ))


@pytest.mark.parametrize('coupled_l2_native_dut', ["parent_reset"], indirect=True)
@pytest.mark.scenario("S-L1BCE-PROBE")
@pytest.mark.scenario("S-L1BCE-MULTI")
@pytest.mark.scenario("S-L1ORDER-BCE-BP")
def test_l1_bce_probe_multi_slice_and_backpressure(coupled_l2_native_dut, ut_check):
    lines = tuple(0x80002000 + 0x40 * lane for lane in range(4))
    model = {address: _expected_line_words(address) for address in lines}
    wire = ChiWireHarness(coupled_l2_native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": 0x54,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    _wait_reset_sweep(wire)
    terminal, _ = _activate_and_wait(wire)
    assert terminal
    _collect_rx_credit_window(wire, "dat")
    _collect_rx_credit_window(wire, "snp")

    acquire_requests = []
    for lane, address in enumerate(lines):
        vaddr = address
        acquire_requests.append(L1Request(
            lane=lane,
            opcode=6,
            param=1,
            size=6,
            source=0x60 + lane,
            address=address,
            user_reqSource=3,
            user_alias=(vaddr >> 12) & 3,
            user_vaddr=vaddr >> 6,
            user_needHint=1,
            corrupt=0,
        ))
    accepted, acceptance = _accept_l1_many(wire, acquire_requests)
    ar_txreqs = []
    for _ in acquire_requests:
        flit = _grant_one_tx_req(wire, timeout_cycles=40)
        if flit is None:
            raise TimeoutError("Acquire did not emit CHI ReadUnique")
        ar_txreqs.append(flit)
    for flit in ar_txreqs:
        _send_l1_compdata(wire, flit, model[bits(flit, 72, 48)])
    acquire_expected = {
        (request.lane, request.source): model[request.address]
        for request in acquire_requests
    }
    acquire_d = _collect_l1_d(wire, acquire_expected)
    grant_sinks = {
        identity: response[0][3]
        for identity, response in acquire_d["responses"].items()
        if response
    }
    e_writes = {
        f"auto_in_{lane}_e_bits_sink": grant_sinks[(lane, 0x60 + lane)]
        for lane in range(4)
    }
    e_writes.update({f"auto_in_{lane}_e_valid": 1 for lane in range(4)})
    wire.tick(e_writes)
    wire.write({f"auto_in_{lane}_e_valid": 0 for lane in range(4)})
    acquire_compacks = tuple(
        _grant_one_tx_rsp(wire, timeout_cycles=32)
        for _ in range(4)
    )

    b_addresses = []
    b_lanes = []
    b_hold_cycles = []
    b_stable = True
    c_handshakes = []
    snoop_txrsp = []
    snoop_cycles = []
    unexpected_b_lanes = set()

    for lane, address in enumerate(lines):
        wire.write({f"auto_in_{lane}_b_ready": 0})
        snoop = rx_snp_flit(
            address=address >> 3,
            opcode=7,
            txn_id=0x610 + lane,
            src_id=2,
        )
        _send_channel_flit(wire, "snp", snoop)

        b_fields = {
            "valid": f"auto_in_{lane}_b_valid",
            "ready": f"auto_in_{lane}_b_ready",
            "opcode": f"auto_in_{lane}_b_bits_opcode",
            "param": f"auto_in_{lane}_b_bits_param",
            "address": f"auto_in_{lane}_b_bits_address",
            "data": f"auto_in_{lane}_b_bits_data",
        }
        b_sample_names = tuple(b_fields.values()) + tuple(
            f"auto_in_{index}_b_valid" for index in range(4)
        )
        observed = None
        held = 0
        cycles = 0
        while cycles < 80:
            sample = wire.tick({}, *b_sample_names)
            for other in range(4):
                if other != lane and sample.before[f"auto_in_{other}_b_valid"]:
                    unexpected_b_lanes.add(other)
            if sample.before[b_fields["valid"]]:
                payload = tuple(sample.before[b_fields[name]] for name in (
                    "opcode", "param", "address", "data",
                ))
                if observed is None:
                    observed = payload
                else:
                    b_stable &= payload == observed
                held += 1
                if held >= 4:
                    break
            cycles += 1
        if observed is None:
            b_addresses.append(None)
            b_lanes.append(None)
            b_hold_cycles.append(0)
            continue

        b_addresses.append(observed[2])
        b_lanes.append((observed[2] >> 6) & 3)
        b_hold_cycles.append(held)
        handshake = wire.tick(
            {f"auto_in_{lane}_b_ready": 1},
            b_fields["valid"],
        )
        b_stable &= handshake.before[b_fields["valid"]] == 1
        wire.write({f"auto_in_{lane}_b_ready": 0})

        c_writes = {
            f"auto_in_{lane}_c_valid": 1,
            f"auto_in_{lane}_c_bits_opcode": 4,
            f"auto_in_{lane}_c_bits_param": 1,
            f"auto_in_{lane}_c_bits_size": 6,
            f"auto_in_{lane}_c_bits_source": (0x60 + lane + 17) & 0xFF,
            f"auto_in_{lane}_c_bits_address": address,
            f"auto_in_{lane}_c_bits_data": 0,
            f"auto_in_{lane}_c_bits_corrupt": 0,
        }
        c_ready = f"auto_in_{lane}_c_ready"
        c_accepted = False
        for _ in range(40):
            c_sample = wire.tick(c_writes, c_ready)
            if c_sample.before[c_ready] == 1:
                c_accepted = True
                break
        wire.write({f"auto_in_{lane}_c_valid": 0})
        c_handshakes.append(c_accepted)
        compack = _grant_one_tx_rsp(wire, timeout_cycles=40)
        snoop_txrsp.append(compack)
        snoop_cycles.append(cycles + 4 + (0 if c_accepted else 40))

    acquire_opcodes = tuple(bits(flit, 62, 7) for flit in ar_txreqs)
    acquire_addresses = tuple(bits(flit, 72, 48) for flit in ar_txreqs)
    acquire_d_ok = all(
        tuple(item[-1] for item in acquire_d["responses"][identity])
        == model[address]
        and len(acquire_d["responses"][identity]) == 2
        and acquire_d["responses"][identity][0][0] == 5
        for (lane, source), address in zip(
            acquire_expected, lines, strict=True,
        )
        for identity in [(lane, source)]
    )
    acquire_txreq_ok = (
        acquire_opcodes == (7, 7, 7, 7)
        and tuple(sorted(acquire_addresses)) == tuple(sorted(lines))
    )
    e_pair_ok = (
        acquire_d_ok
        and acquire_txreq_ok
        and all(
            identity in grant_sinks
            and 0 <= grant_sinks[identity] < 16
            for identity in acquire_expected
        )
    )
    b_dispatch_ok = (
        tuple(b_lanes) == (0, 1, 2, 3)
        and tuple(b_addresses) == lines
        and not unexpected_b_lanes
    )
    b_hold_min = min(b_hold_cycles) if b_hold_cycles else 0
    ce_pair_ok = (
        b_dispatch_ok
        and c_handshakes == [True, True, True, True]
        and e_pair_ok
        and all(response is not None for response in snoop_txrsp)
    )
    tmax_ok = (
        all(value <= 100 for value in snoop_cycles)
        and len(acquire_compacks) == 4
        and all(response is not None for response in acquire_compacks)
        and not acquire_d["extras"]
    )

    _compare_all(ut_check, (
        ("M-L1BCE-B-ADDR", (lines, (0, 1, 2, 3)), (
            tuple(b_addresses), tuple(b_lanes),
        )),
        ("M-L1BCE-B-HOLD", (True, 4, True), (
            b_hold_min >= 4,
            b_hold_min,
            b_stable,
        )),
        ("M-L1BCE-CE-PAIR", True, ce_pair_ok),
        ("M-L1BCE-TMAX", True, tmax_ok),
        ("M-L1BCE-MULTI-DISPATCH", (lines, (0, 1, 2, 3)), (
            tuple(b_addresses), tuple(b_lanes),
        )),
        ("M-L1BCE-MULTI-COUNT", (4, 4, 4, 4), (
            len(b_addresses),
            len(c_handshakes),
            len(grant_sinks),
            sum(response is not None for response in snoop_txrsp),
        )),
        ("M-L1ORDER-BCE-HOLD", (True, True), (
            b_hold_min >= 4,
            b_stable,
        )),
        ("M-L1ORDER-BCE-CLEAR", True, ce_pair_ok and tmax_ok),
    ))
