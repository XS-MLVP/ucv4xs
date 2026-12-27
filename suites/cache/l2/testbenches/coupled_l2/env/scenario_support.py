"""Reusable low-level stimulus and observation helpers for directed L2 tests.

These helpers construct legal wire traffic and collect observed DUT samples.
They do not compute expected cache contents; callers supply an independent
byte/word model and compare it through ``ut_check``.
"""

from __future__ import annotations

import hashlib

from toffee import ScoreboardMismatch

from suites.cache.l2.testbenches.coupled_l2.env.chi_wire import (
    DAT_PREFIX,
    LINK,
    RSP_PREFIX,
    SNP_PREFIX,
    ChiWireHarness,
    bits,
    rx_dat_flit,
    rx_rsp_flit,
)
from suites.cache.l2.testbenches.coupled_l2.transactions import L1Request, MMIORequest


L1_A_FIELDS = (
    "opcode", "param", "size", "source", "address", "user_reqSource",
    "user_alias", "user_vaddr", "user_needHint", "echo_isKeyword", "corrupt",
)
MMIO_PREFIX = "auto_mmioBridge_mmio_in_"
MMIO_A_FIELDS = (
    "opcode", "param", "size", "source", "address", "user_memBackType_MM",
    "user_memPageType_NC", "mask", "data", "corrupt",
)


def compare_all(ut_check, rows):
    first_failure = None
    for matrix_id, expected, actual in rows:
        try:
            ut_check(matrix_id, expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            if first_failure is None:
                first_failure = error
    if first_failure is not None:
        raise first_failure


def expected_line_words(address: int) -> tuple[int, int]:
    key = address.to_bytes(6, "little")
    low = hashlib.sha256(b"coupled-l2-low:" + key).digest()
    high = hashlib.sha256(b"coupled-l2-high:" + key).digest()
    return int.from_bytes(low, "little"), int.from_bytes(high, "little")


def l1_get(*, lane: int, source: int, address: int) -> L1Request:
    return L1Request.get(
        lane=lane,
        source=source,
        address=address,
        user_reqSource=1,
        user_alias=0,
        user_vaddr=0,
        user_needHint=0,
    )


def l1_acquire(*, lane: int, source: int, address: int) -> L1Request:
    return L1Request(
        lane=lane,
        opcode=6,
        param=1,
        size=6,
        source=source,
        address=address,
        user_reqSource=3,
        user_alias=(address >> 12) & 3,
        user_vaddr=address >> 6,
        user_needHint=1,
        corrupt=0,
    )


def prepare_wire(
    native_dut,
    *,
    node_id: int,
    rx_channels: tuple[str, ...] = ("dat",),
    reset_sweep: int = 1030,
) -> ChiWireHarness:
    wire = ChiWireHarness(native_dut)
    wire.reset_local()
    wire.write({
        "io_nodeID": node_id,
        **{f"auto_in_{lane}_b_ready": 1 for lane in range(4)},
    })
    for _ in range(reset_sweep):
        wire.step()
    wire.write({
        f"{LINK}rxsactive": 1,
        f"{LINK}syscoack": 1,
        f"{LINK}tx_linkactiveack": 1,
        f"{LINK}rx_linkactivereq": 1,
    })
    for _ in range(24):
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
        raise TimeoutError("CHI link did not activate")
    for channel in rx_channels:
        name = f"{LINK}rx_{channel}_lcrdv"
        for _ in range(20):
            wire.tick({}, name)
    return wire


def l1_bits(request: L1Request) -> dict[str, int]:
    prefix = f"auto_in_{request.lane}_a_"
    return {
        f"{prefix}bits_{field}": getattr(request, field)
        for field in L1_A_FIELDS
    }


def accept_l1_many(
    wire: ChiWireHarness,
    requests: list[L1Request],
    *,
    timeout_cycles: int = 240,
) -> tuple[dict[int, int], dict[str, object]]:
    pending = list(enumerate(requests))
    active = {}
    accepted = {}
    cycles = 0
    stalls = 0
    stable = True
    hold_sources = set()
    for lane in range(4):
        wire.write({
            f"auto_in_{lane}_a_valid": 0,
            f"auto_in_{lane}_b_ready": 1,
            f"auto_in_{lane}_c_valid": 0,
            f"auto_in_{lane}_d_ready": 0,
            f"auto_in_{lane}_e_valid": 0,
        })

    while (pending or active) and cycles < timeout_cycles:
        for lane in range(4):
            if lane in active:
                continue
            for position, (_, request) in enumerate(pending):
                if request.lane == lane:
                    active[lane] = pending.pop(position)
                    break
        writes = {f"auto_in_{lane}_a_valid": 0 for lane in range(4)}
        for lane, (_, request) in active.items():
            writes.update(l1_bits(request))
            writes[f"auto_in_{lane}_a_valid"] = 1
        ready_names = tuple(f"auto_in_{lane}_a_ready" for lane in range(4))
        payload_names = tuple(
            f"auto_in_{lane}_a_bits_{field}"
            for lane in range(4) for field in L1_A_FIELDS
        )
        sample = wire.tick(writes, *ready_names, *payload_names)
        for lane, (request_index, request) in tuple(active.items()):
            if sample.before[f"auto_in_{lane}_a_ready"] == 1:
                accepted[request_index] = cycles
                active.pop(lane)
            else:
                stalls += 1
                hold_sources.add(request.source)
                actual = tuple(
                    sample.before[f"auto_in_{lane}_a_bits_{field}"]
                    for field in L1_A_FIELDS
                )
                expected = tuple(getattr(request, field) for field in L1_A_FIELDS)
                stable &= actual == expected
        cycles += 1

    wire.write({f"auto_in_{lane}_a_valid": 0 for lane in range(4)})
    if pending or active:
        raise TimeoutError(
            f"L1 A requests remained unaccepted: pending={len(pending)}, "
            f"active={sorted(active)}"
        )
    return accepted, {
        "cycles": cycles,
        "stalls": stalls,
        "stable": stable,
        "hold_sources": sorted(hold_sources),
    }


def send_channel_flit(wire: ChiWireHarness, channel: str, flit: int) -> None:
    prefix = {
        "rsp": RSP_PREFIX,
        "dat": DAT_PREFIX,
        "snp": SNP_PREFIX,
    }[channel]
    wire.tick({
        f"{prefix}flitpend": 1,
        f"{prefix}flitv": 1,
        f"{prefix}flit": flit,
    })
    wire.write({
        f"{prefix}flitpend": 0,
        f"{prefix}flitv": 0,
        f"{prefix}flit": 0,
    })


def grant_tx_req(wire: ChiWireHarness, *, timeout_cycles: int = 40) -> int | None:
    wire.write({f"{LINK}tx_req_lcrdv": 1})
    wire.tick({}, f"{LINK}tx_req_flitv")
    wire.write({f"{LINK}tx_req_lcrdv": 0})
    for _ in range(timeout_cycles):
        sample = wire.tick({}, f"{LINK}tx_req_flitv", f"{LINK}tx_req_flit")
        if sample.before[f"{LINK}tx_req_flitv"]:
            return sample.before[f"{LINK}tx_req_flit"]
    return None


def grant_tx_rsp(wire: ChiWireHarness, *, timeout_cycles: int = 40) -> int | None:
    wire.write({f"{LINK}tx_rsp_lcrdv": 1})
    wire.tick({}, f"{LINK}tx_rsp_flitv")
    wire.write({f"{LINK}tx_rsp_lcrdv": 0})
    for _ in range(timeout_cycles):
        sample = wire.tick({}, f"{LINK}tx_rsp_flitv", f"{LINK}tx_rsp_flit")
        if sample.before[f"{LINK}tx_rsp_flitv"]:
            return sample.before[f"{LINK}tx_rsp_flit"]
    return None


def grant_tx_dat(wire: ChiWireHarness, *, timeout_cycles: int = 40) -> int | None:
    wire.write({f"{LINK}tx_dat_lcrdv": 1})
    wire.tick({}, f"{LINK}tx_dat_flitv")
    wire.write({f"{LINK}tx_dat_lcrdv": 0})
    for _ in range(timeout_cycles):
        sample = wire.tick({}, f"{LINK}tx_dat_flitv", f"{LINK}tx_dat_flit")
        if sample.before[f"{LINK}tx_dat_flitv"]:
            return sample.before[f"{LINK}tx_dat_flit"]
    return None


def send_l1_compdata(
    wire: ChiWireHarness,
    tx_flit: int,
    words: tuple[int, int],
) -> None:
    txn_id = bits(tx_flit, 26, 12)
    requester = bits(tx_flit, 15, 11)
    for beat, payload in enumerate(words):
        send_channel_flit(wire, "dat", rx_dat_flit(
            txn_id=txn_id,
            opcode=4,
            src_id=2,
            tgt_id=requester,
            home_nid=2,
            resp=2,
            db_id=0,
            data_id=2 * beat,
            be=0xFFFFFFFF,
            data=payload,
        ))
        wire.tick()


def collect_l1_d(
    wire: ChiWireHarness,
    expected_counts: dict[tuple[int, int], int],
    *,
    timeout_cycles: int = 240,
) -> dict[str, object]:
    lanes = {lane for lane, _ in expected_counts}
    wire.write({f"auto_in_{lane}_d_ready": 1 for lane in lanes})
    wire.bind_internal({
        f"txreq_lane_{lane}": (
            f"CoupledL2Dut_top.CoupledL2.slices_{lane}.io_out_tx_req_valid"
        )
        for lane in range(4)
    })
    counts = dict.fromkeys(expected_counts, 0)
    responses = {identity: [] for identity in expected_counts}
    extras = []
    txreq_seen = set()
    quiet_left = 2
    for _ in range(timeout_cycles):
        names = []
        for lane in range(4):
            names.extend((
                f"auto_in_{lane}_d_valid",
                f"auto_in_{lane}_d_ready",
                f"auto_in_{lane}_d_bits_opcode",
                f"auto_in_{lane}_d_bits_param",
                f"auto_in_{lane}_d_bits_source",
                f"auto_in_{lane}_d_bits_sink",
                f"auto_in_{lane}_d_bits_denied",
                f"auto_in_{lane}_d_bits_corrupt",
                f"auto_in_{lane}_d_bits_data",
            ))
        sample = wire.tick(
            {},
            *names,
            internal_names=tuple(f"txreq_lane_{lane}" for lane in range(4)),
        )
        for lane in range(4):
            if sample.before[f"internal:txreq_lane_{lane}"]:
                txreq_seen.add(lane)
            if not (
                sample.before[f"auto_in_{lane}_d_valid"]
                and sample.before[f"auto_in_{lane}_d_ready"]
            ):
                continue
            fields = (
                sample.before[f"auto_in_{lane}_d_bits_opcode"],
                sample.before[f"auto_in_{lane}_d_bits_param"],
                sample.before[f"auto_in_{lane}_d_bits_source"],
                sample.before[f"auto_in_{lane}_d_bits_sink"],
                sample.before[f"auto_in_{lane}_d_bits_denied"],
                sample.before[f"auto_in_{lane}_d_bits_corrupt"],
                sample.before[f"auto_in_{lane}_d_bits_data"],
            )
            identity = (lane, fields[2])
            if identity not in expected_counts or counts[identity] >= expected_counts[identity]:
                extras.append((lane, fields))
            else:
                responses[identity].append(fields)
                counts[identity] += 1
        if all(counts[identity] >= needed for identity, needed in expected_counts.items()):
            if quiet_left == 0:
                break
            quiet_left -= 1
        else:
            quiet_left = 2
    return {
        "counts": counts,
        "responses": responses,
        "extras": extras,
        "txreq_seen": tuple(sorted(txreq_seen)),
    }


def capture_l1_batch(
    wire: ChiWireHarness,
    requests: list[L1Request],
    model: dict[int, tuple[int, int]],
    *,
    miss_addresses: tuple[int, ...],
    beats_per_source: dict[tuple[int, int], int] | None = None,
) -> dict[str, object]:
    accepted, acceptance = accept_l1_many(wire, requests)
    txreqs = []
    for _ in miss_addresses:
        flit = grant_tx_req(wire)
        if flit is None:
            raise TimeoutError("accepted miss did not emit a CHI request")
        txreqs.append(flit)
    for flit in txreqs:
        send_l1_compdata(wire, flit, model[bits(flit, 72, 48)])
    counts = beats_per_source or {
        (request.lane, request.source): 2 for request in requests
    }
    d_trace = collect_l1_d(wire, counts)
    compacks = tuple(grant_tx_rsp(wire) for _ in miss_addresses)
    return {
        "accepted": accepted,
        "acceptance": acceptance,
        "txreqs": tuple(txreqs),
        "d_trace": d_trace,
        "compacks": compacks,
    }


def mmio_writes(request: MMIORequest, *, d_ready: int = 0) -> dict[str, int]:
    values = {
        f"{MMIO_PREFIX}a_bits_{field}": getattr(request, field)
        for field in MMIO_A_FIELDS
    }
    values[f"{MMIO_PREFIX}a_valid"] = 1
    values[f"{MMIO_PREFIX}d_ready"] = d_ready
    return values


def accept_mmio(
    wire: ChiWireHarness,
    request: MMIORequest,
    *,
    timeout_cycles: int = 40,
    d_ready: int = 0,
) -> bool:
    ready = f"{MMIO_PREFIX}a_ready"
    writes = mmio_writes(request, d_ready=d_ready)
    for _ in range(timeout_cycles):
        sample = wire.tick(writes, ready)
        if sample.before[ready] == 1:
            wire.write({f"{MMIO_PREFIX}a_valid": 0})
            return True
    wire.write({f"{MMIO_PREFIX}a_valid": 0})
    return False


def wait_mmio_d(
    wire: ChiWireHarness,
    *,
    timeout_cycles: int = 100,
) -> tuple[int, int, int, int, int] | None:
    wire.write({f"{MMIO_PREFIX}d_ready": 1})
    names = (
        f"{MMIO_PREFIX}d_valid",
        f"{MMIO_PREFIX}d_ready",
        f"{MMIO_PREFIX}d_bits_opcode",
        f"{MMIO_PREFIX}d_bits_source",
        f"{MMIO_PREFIX}d_bits_denied",
        f"{MMIO_PREFIX}d_bits_corrupt",
        f"{MMIO_PREFIX}d_bits_data",
    )
    for _ in range(timeout_cycles):
        sample = wire.tick({}, *names)
        if sample.before[names[0]] and sample.before[names[1]]:
            return tuple(sample.before[name] for name in names[2:])
    return None
