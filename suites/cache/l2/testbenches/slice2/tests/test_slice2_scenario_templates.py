"""Real-DUT scenario tests for the active slice2 verification contract.

Each test drives protocol-shaped candidate inputs through the validated pin
bindings, compares only observations derived from input history or declared
arithmetic, and leaves protocol questions marked OPEN in the verification
specification.  No body is a placeholder.
"""

import asyncio

import pytest
from toffee import CombStable, FallingEdge, RisingEdge, SamplingMonitor

from suites.cache.l2.testbenches.slice2.model import expected_rx_data_check, split_address
from suites.cache.l2.testbenches.slice2.transactions import ARequest

from ._scenario_support import (
    acquire_and_fill_line,
    capture_tx_handshake,
    complete_and_drain_mshr,
    complete_mshr,
    fill_request_path_until_blocked,
    observe_cycles,
    observe_until,
    observe_until_with_credit_grants,
    offer_until_ready,
    output_handshakes,
    output_valids,
    prefetch_request_bits,
    reset_dut,
    sample_after_comb,
    send_beat,
    send_retry_response,
    send_valid_only,
)


def _probe_a_task(slice2_env) -> dict[str, int]:
    """Read the candidate SinkA task view after a rising-edge update."""
    prefix = "Slice_2Dut_top.Slice_2.sinkA.io_task_bits_"
    return {
        "tag": slice2_env.probe_int(prefix + "tag"),
        "set": slice2_env.probe_int(prefix + "set"),
        "off": slice2_env.probe_int(prefix + "off"),
        "opcode": slice2_env.probe_int(prefix + "opcode"),
        "param": slice2_env.probe_int(prefix + "param"),
        "size": slice2_env.probe_int(prefix + "size"),
        "sourceId": slice2_env.probe_int(prefix + "sourceId"),
        "alias": slice2_env.probe_int(prefix + "alias"),
        "vaddr": slice2_env.probe_int(prefix + "vaddr"),
        "corrupt": slice2_env.probe_int(prefix + "corrupt"),
        "needHint": slice2_env.probe_int(prefix + "needHint"),
        "cdpPfDepth": slice2_env.probe_int(prefix + "cdpPfDepth"),
        "fromL2pft": slice2_env.probe_int(prefix + "fromL2pft"),
        "reqSource": slice2_env.probe_int(prefix + "reqSource"),
    }


@pytest.mark.asyncio
@pytest.mark.scenario("SC-A-HANDSHAKE-ACCEPT")
async def test_template_a_handshake_accept(slice2_pin_env, slice2_coverage, ut_check):
    """Accept two legal A requests and reconcile task fields and tx_req count."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x21,
            address=0x0000_1234_5000,
            user_reqSource=0x05,
            user_alias=2,
            user_vaddr=0x1234_567,
            user_needHint=1,
            corrupt=0,
        ),
        ARequest(
            opcode=4,
            param=2,
            size=6,
            source=0x22,
            address=0x0000_5678_9000,
            user_reqSource=0x0A,
            user_alias=1,
            user_vaddr=0x2345_678,
            user_needHint=0,
            corrupt=1,
        ),
    )
    async with asyncio.timeout(30):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        accepted: list[dict[str, int]] = []
        task_views: list[dict[str, int]] = []
        for request in requests:
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("in_a", {"valid": 1, **request.bits()})
            await CombStable()
            a_snapshot = (await sample_after_comb(slice2_env, "in_a"))["in_a"]
            ut_check(
                "M-A-ACCEPT-HANDSHAKE",
                expected=1,
                actual=a_snapshot["ready"],
            )
            await RisingEdge(slice2_env.clock)
            await CombStable()
            prefix = "Slice_2Dut_top.Slice_2.sinkA.io_task_bits_"
            task_view = {
                "tag": slice2_env.probe_int(prefix + "tag"),
                "set": slice2_env.probe_int(prefix + "set"),
                "off": slice2_env.probe_int(prefix + "off"),
                "opcode": slice2_env.probe_int(prefix + "opcode"),
                "param": slice2_env.probe_int(prefix + "param"),
                "size": slice2_env.probe_int(prefix + "size"),
                "sourceId": slice2_env.probe_int(prefix + "sourceId"),
                "alias": slice2_env.probe_int(prefix + "alias"),
                "vaddr": slice2_env.probe_int(prefix + "vaddr"),
                "corrupt": slice2_env.probe_int(prefix + "corrupt"),
                "needHint": slice2_env.probe_int(prefix + "needHint"),
                "cdpPfDepth": slice2_env.probe_int(prefix + "cdpPfDepth"),
                "fromL2pft": slice2_env.probe_int(prefix + "fromL2pft"),
                "reqSource": slice2_env.probe_int(prefix + "reqSource"),
            }
            accepted.append(a_snapshot)
            task_views.append(task_view)
            slice2_coverage.sample_observed(
                "a_handshake",
                {
                    "a_event": "accepted",
                    "request_slot": "first" if len(accepted) == 1 else "following",
                },
            )
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("in_a", {"valid": 0})

        fields = split_address(requests[0].address)
        expected_task = {
            "tag": fields.tag,
            "set": fields.set_index,
            "off": fields.offset,
            "opcode": 4,
            "param": 1,
            "size": 6,
            "sourceId": 0x21,
            "alias": 2,
            "vaddr": 0x1234_567,
            "corrupt": 0,
            "needHint": 1,
            "cdpPfDepth": 0,
            "fromL2pft": 0,
            "reqSource": 5,
        }
        for name, expected in expected_task.items():
            ut_check(
                "M-A-ACCEPT-ADDR" if name in {"tag", "set", "off"} else "M-A-ACCEPT-HANDSHAKE",
                expected=expected,
                actual=task_views[0][name],
            )
        second_fields = split_address(requests[1].address)
        for name, expected in (
            ("tag", second_fields.tag),
            ("set", second_fields.set_index),
            ("off", second_fields.offset),
        ):
            ut_check("M-A-ACCEPT-ADDR", expected=expected, actual=task_views[1][name])

        seen_tx = 0

        def saw_two_tx(values):
            nonlocal seen_tx
            if values["out_tx_req"]["valid"] == 1 and values["out_tx_req"]["ready"] == 1:
                seen_tx += 1
            return seen_tx >= 2

        observations, saw_two, granted_ports = await observe_until_with_credit_grants(
            slice2_env,
            ("out_tx_req", "in_d"),
            saw_two_tx,
            max_cycles=80,
            before_sample=lambda _index: slice2_env.drive("out_tx_req", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("out_tx_req", "in_d"), cycles=8)
        all_observations = observations + quiet
        tx_transfers = output_handshakes(all_observations, "out_tx_req")
        d_transfers = output_handshakes(all_observations, "in_d")
        ut_check("M-A-ACCEPT-NO-EXTRA", expected=True, actual=saw_two)
        ut_check("M-A-ACCEPT-NO-EXTRA", expected=2, actual=len(tx_transfers))
        ut_check("M-A-ACCEPT-NO-EXTRA", expected=0, actual=len(d_transfers))
        tx_addresses = sorted(item["addr"] for item in tx_transfers)
        expected_tx_addresses = sorted(
            (request.address & ~0xC0) | (2 << 6) for request in requests
        )
        ut_check(
            "M-A-ACCEPT-ADDR",
            expected=expected_tx_addresses,
            actual=tx_addresses,
        )
        ut_check("M-A-ACCEPT-HANDSHAKE", expected=2, actual=len(accepted))


@pytest.mark.asyncio
@pytest.mark.scenario("SC-A-HANDSHAKE-BACKPRESSURE")
async def test_template_a_handshake_backpressure(slice2_pin_env, slice2_coverage, ut_check):
    """Fill the A request path, hold a stalled request, then free one MSHR."""
    slice2_env = slice2_pin_env
    async with asyncio.timeout(90):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})

        accepted_before_stall = 0
        first_tx = None
        stalled_request = None
        for index in range(48):
            request = ARequest(
                opcode=4,
                param=0,
                size=6,
                source=index + 1,
                address=(index + 1) << 18,
            )
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("in_a", {"valid": 1, **request.bits()})
            a_snapshot = (await sample_after_comb(slice2_env, "in_a"))["in_a"]
            tx_snapshot = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
            if first_tx is None and tx_snapshot["valid"]:
                first_tx = tx_snapshot
            if a_snapshot["ready"] == 1:
                await RisingEdge(slice2_env.clock)
                accepted_before_stall += 1
                continue
            stalled_request = request
            break

        if stalled_request is None:
            raise TimeoutError("A request path did not expose ready=0 within 48 requests")

        expected_fields = split_address(stalled_request.address)
        expected_task = {
            "tag": expected_fields.tag,
            "set": expected_fields.set_index,
            "off": expected_fields.offset,
            "opcode": stalled_request.opcode,
            "param": stalled_request.param,
            "size": stalled_request.size,
            "sourceId": stalled_request.source,
            "alias": stalled_request.user_alias,
            "vaddr": stalled_request.user_vaddr,
            "corrupt": stalled_request.corrupt,
            "needHint": stalled_request.user_needHint,
            "cdpPfDepth": 0,
            "fromL2pft": 0,
            "reqSource": stalled_request.user_reqSource,
        }

        stall_ready_values: list[int] = []
        stall_tasks: list[dict[str, int]] = []
        for _ in range(3):
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            a_snapshot = (await sample_after_comb(slice2_env, "in_a"))["in_a"]
            stall_ready_values.append(a_snapshot["ready"])
            stall_tasks.append(_probe_a_task(slice2_env))

        ut_check(
            "M-A-BP-STABLE",
            expected=0,
            actual=sum(stall_ready_values),
        )
        slice2_coverage.sample_observed(
            "a_handshake",
            {"a_event": "backpressured", "request_slot": "following"},
        )
        for task in stall_tasks:
            ut_check(
                "M-A-BP-STABLE",
                expected=expected_task,
                actual=task,
            )

        if first_tx is None:
            first_tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
        if first_tx["valid"] != 1:
            raise AssertionError("no allocated MSHR tx_req was visible for release")

        slice2_env.drive("out_tx_req", {"ready": 1})
        await complete_mshr(slice2_env, first_tx["txnID"])

        resume_ready = 0
        resume_task = None
        for _ in range(64):
            a_snapshot = (await sample_after_comb(slice2_env, "in_a"))["in_a"]
            if a_snapshot["ready"] == 1:
                resume_ready = 1
                await RisingEdge(slice2_env.clock)
                await CombStable()
                resume_task = _probe_a_task(slice2_env)
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("in_a", {"valid": 0})
                break
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)

        ut_check("M-A-BP-RESUME", expected=1, actual=resume_ready)
        ut_check("M-A-BP-RESUME", expected=expected_task, actual=resume_task)
        slice2_coverage.sample_observed(
            "a_handshake",
            {"a_event": "resumed", "request_slot": "following"},
        )
        ut_check(
            "M-A-BP-RESUME",
            expected=accepted_before_stall + 1,
            actual=accepted_before_stall + resume_ready,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-PREFETCH-REQ-PRIORITY")
async def test_template_prefetch_req_priority(slice2_pin_env, slice2_coverage, ut_check):
    """Give A priority over prefetch, then accept a prefetch when A is idle."""
    slice2_env = slice2_pin_env
    a_request = ARequest(
        opcode=4,
        param=0,
        size=6,
        source=0x61,
        address=0x0000_1234_5000,
        user_reqSource=0x05,
        user_alias=2,
        user_vaddr=0x1234_567,
    )
    prefetch_payload = prefetch_request_bits(
        0x0000_5678_9000,
        source=0x62,
        pf_source=0x10,
        cdp_pf_depth=2,
        need_t=1,
        vaddr=0x5678_9AB,
    )
    alone_payload = prefetch_request_bits(
        0x0000_9ABC_D000,
        source=0x63,
        pf_source=0x09,
        cdp_pf_depth=1,
        need_t=0,
        vaddr=0x2345_678,
    )

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_a", {"valid": 1, **a_request.bits()})
        slice2_env.drive("prefetch_req", {"valid": 1, **prefetch_payload})
        simultaneous = await sample_after_comb(slice2_env, "in_a", "prefetch_req")
        priority_task = _probe_a_task(slice2_env)
        slice2_coverage.sample_observed(
            "prefetch_req",
            {
                "prefetch_result": "blocked_by_a",
                "a_valid": "asserted",
                "pf_source_class": "source_other",
            },
        )
        ut_check(
            "M-PREFETCH-PRIORITY",
            expected=[1, 0],
            actual=[
                simultaneous["in_a"]["ready"],
                simultaneous["prefetch_req"]["ready"],
            ],
        )
        ut_check(
            "M-PREFETCH-PRIORITY",
            expected={"opcode": 4, "sourceId": 0x61},
            actual={
                "opcode": priority_task["opcode"],
                "sourceId": priority_task["sourceId"],
            },
        )
        await RisingEdge(slice2_env.clock)

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_a", {"valid": 0})
        selected_prefetch = await sample_after_comb(slice2_env, "in_a", "prefetch_req")
        prefetch_task = _probe_a_task(slice2_env)
        slice2_coverage.sample_observed(
            "prefetch_req",
            {
                "prefetch_result": "accepted_after_a_clears",
                "a_valid": "clear",
                "pf_source_class": "source_9",
            },
        )
        expected_prefetch_task = {
            "tag": 0x0000_5678_9000 >> 18,
            "set": (0x0000_5678_9000 >> 8) & 0x3FF,
            "off": 0,
            "opcode": 5,
            "param": 1,
            "size": 6,
            "sourceId": 0x62,
            "alias": 0,
            "vaddr": 0x5678_9AB,
            "corrupt": 0,
            "needHint": 0,
            "cdpPfDepth": 2,
            "fromL2pft": 0,
            "reqSource": 0x10,
        }
        ut_check(
            "M-PREFETCH-ACCEPT-ONCE",
            expected=expected_prefetch_task,
            actual=prefetch_task,
        )
        ut_check(
            "M-PREFETCH-ACCEPT-ONCE",
            expected=1,
            actual=selected_prefetch["prefetch_req"]["ready"],
        )
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("prefetch_req", {"valid": 0})

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("prefetch_req", {"valid": 1, **alone_payload})
        alone = await sample_after_comb(slice2_env, "in_a", "prefetch_req")
        ut_check(
            "M-PREFETCH-PRIORITY",
            expected=[
                alone["in_a"]["ready"],
                alone["in_a"]["ready"],
            ],
            actual=[
                alone["in_a"]["ready"],
                alone["prefetch_req"]["ready"],
            ],
        )
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("prefetch_req", {"valid": 0})


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "The legal pfSource enumeration and fromL2pft downstream contract remain "
        "OPEN; this test records only the staged candidate task mapping."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-PREFETCH-REQ-PFSRC",
)
@pytest.mark.scenario("SC-PREFETCH-REQ-PFSRC")
async def test_template_prefetch_req_pfsrc(slice2_pin_env):
    """Record candidate prefetch source and fromL2pft mappings on the real DUT."""
    slice2_env = slice2_pin_env
    cases = (
        (0x0000_1111_0000, 0x81, 0x08, 1, 1),
        (0x0000_2222_0000, 0x82, 0x09, 2, 1),
        (0x0000_3333_0000, 0x83, 0x0A, 0, 0),
    )
    observed = []

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        for address, source, pf_source, cdp_depth, expected_from_l2 in cases:
            payload = prefetch_request_bits(
                address,
                source=source,
                pf_source=pf_source,
                cdp_pf_depth=cdp_depth,
                need_t=1,
            )
            await offer_until_ready(slice2_env, "prefetch_req", payload)
            task = _probe_a_task(slice2_env)
            observed.append(
                {
                    "sourceId": task["sourceId"],
                    "reqSource": task["reqSource"],
                    "cdpPfDepth": task["cdpPfDepth"],
                    "fromL2pft": task["fromL2pft"],
                    "expectedFromL2": expected_from_l2,
                }
            )

    assert len(observed) == 3
    assert [item["sourceId"] for item in observed] == [0x81, 0x82, 0x83]
    assert [item["reqSource"] for item in observed] == [0x08, 0x09, 0x0A]
    assert [item["cdpPfDepth"] for item in observed] == [1, 2, 0]
    assert all("fromL2pft" in item for item in observed)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-HANDSHAKE-SINGLE")
async def test_template_c_handshake_single(slice2_pin_env, slice2_coverage, ut_check):
    """Exercise single-beat C response and task candidates without extra beats."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."

    def task_for_source(source: int) -> int:
        return int(
            any(
                slice2_env.probe_int(prefix + f"taskValids_{index}") == 1
                and slice2_env.probe_int(prefix + f"taskBuf_{index}_sourceId") == source
                for index in range(4)
            )
        )

    cases = (
        (4, 6, 0x51),
        (5, 5, 0x52),
        (6, 6, 0x53),
        (7, 5, 0x54),
    )
    ready_values: list[int] = []
    last_values: list[int] = []
    form_values: list[int] = []
    async with asyncio.timeout(120):
        await reset_dut(slice2_env)
        for index, (opcode, size, source) in enumerate(cases):
            await FallingEdge(slice2_env.clock)
            slice2_env.drive(
                "in_c",
                {
                    "valid": 1,
                    "opcode": opcode,
                    "param": 0,
                    "size": size,
                    "source": source,
                    "address": 0x0000_0090_0000 + (index << 18),
                    "data": 0xE000 + index,
                    "corrupt": 0,
                },
            )
            await CombStable()
            ready_values.append(slice2_env.sample("in_c").channel("in_c")["ready"])
            last_values.append(slice2_env.probe_int(prefix + "io_resp_respInfo_last"))
            response_valid = slice2_env.probe_int(prefix + "io_resp_valid")
            await RisingEdge(slice2_env.clock)
            await CombStable()
            task_valid = task_for_source(source)
            form_values.append(task_valid if opcode >= 6 else response_valid)
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("in_c", {"valid": 0})
            slice2_coverage.sample_observed(
                "c_handshake",
                {
                    "c_shape": "single",
                    "c_backpressure": "none",
                },
            )

        ut_check(
            "M-C-HS-SINGLE-READY",
            expected=[1] * len(cases),
            actual=ready_values,
        )
        ut_check(
            "M-C-HS-SINGLE-FORM",
            expected=[1] * len(cases),
            actual=last_values,
        )
        ut_check(
            "M-C-HS-SINGLE-FORM",
            expected=[1] * len(cases),
            actual=form_values,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-HANDSHAKE-MULTI")
async def test_template_c_handshake_multi(slice2_pin_env, slice2_coverage, ut_check):
    """Exercise two-beat formation, size boundary, full-buffer stall, and recovery."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."

    def task_for_source(source: int) -> int:
        return int(
            any(
                slice2_env.probe_int(prefix + f"taskValids_{index}") == 1
                and slice2_env.probe_int(prefix + f"taskBuf_{index}_sourceId") == source
                for index in range(4)
            )
        )

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)

        boundary_payload = {
            "opcode": 7,
            "param": 0,
            "size": 5,
            "source": 0x61,
            "address": 0x0000_0030_0000,
            "data": 0x1001,
            "corrupt": 0,
        }
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 1, **boundary_payload})
        await CombStable()
        boundary_ready = slice2_env.sample("in_c").channel("in_c")["ready"]
        await RisingEdge(slice2_env.clock)
        await CombStable()
        boundary_task_valid = slice2_env.probe_int(prefix + "io_task_valid")
        boundary_counter = slice2_env.probe_int(prefix + "r_counter")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})
        if boundary_ready == 1:
            slice2_coverage.sample_observed(
                "c_handshake",
                {"c_shape": "single", "c_backpressure": "none"},
            )

        await fill_request_path_until_blocked(slice2_env)

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 6,
                "param": 0,
                "size": 5,
                "source": 0x70,
                "address": 0x0000_0040_0000,
                "data": 0xA000,
                "corrupt": 0,
            },
        )
        for index in range(32):
            await CombStable()
            ready = slice2_env.sample("in_c").channel("in_c")["ready"]
            if ready != 1:
                raise AssertionError(f"C buffer fill entry {index} was not ready")
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            await CombStable()
            if slice2_env.probe_int(prefix + "bufValids") == 0xF:
                break
            slice2_env.drive(
                "in_c",
                {
                    "source": 0x70 + index + 1,
                    "address": 0x0000_0040_0000 + ((index + 1) << 18),
                    "data": 0xA000 + index + 1,
                },
            )

        buf_full = slice2_env.probe_int(prefix + "bufValids")
        ut_check("M-C-HS-MULTI-BP", expected=0xF, actual=buf_full)

        data0 = 0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001
        data1 = 0xF0F0_0F0F_AAAA_5555_1234_5678_9ABC_DEF0_0FED_CBA9_8765_4321_DEAD_BEEF_CAFE_BABE
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 7,
                "param": 0,
                "size": 6,
                "source": 0x62,
                "address": 0x0000_0038_0000,
                "data": data0,
                "corrupt": 0,
            },
        )
        stall_ready: list[int] = []
        stall_buf: list[int] = []
        stall_payload: list[tuple[int, int, int, int]] = []
        beat0_ready = 0
        beat0_task_valid = None
        beat0_counter = None
        for _ in range(16):
            await CombStable()
            ready = slice2_env.sample("in_c").channel("in_c")["ready"]
            if ready == 1:
                beat0_ready = 1
                await RisingEdge(slice2_env.clock)
                await CombStable()
                beat0_task_valid = task_for_source(0x62)
                beat0_counter = slice2_env.probe_int(prefix + "r_counter")
                break
            stall_ready.append(ready)
            stall_buf.append(slice2_env.probe_int(prefix + "bufValids"))
            stall_payload.append(
                (
                    slice2_env.pin("io_in_c_bits_opcode").U(),
                    slice2_env.pin("io_in_c_bits_size").U(),
                    slice2_env.pin("io_in_c_bits_address").U(),
                    slice2_env.pin("io_in_c_bits_data").U(),
                )
            )
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)

        ut_check("M-C-HS-MULTI-BP", expected=True, actual=bool(stall_ready))
        ut_check("M-C-HS-MULTI-BP", expected=[0] * len(stall_ready), actual=stall_ready)
        ut_check("M-C-HS-MULTI-BP", expected=[0xF] * len(stall_buf), actual=stall_buf)
        ut_check(
            "M-C-HS-MULTI-BP",
            expected=[stall_payload[0]] * len(stall_payload),
            actual=stall_payload,
        )
        if beat0_ready != 1:
            raise TimeoutError("C multi-beat request did not recover from full buffer")
        slice2_coverage.sample_observed(
            "c_handshake",
            {"c_shape": "multi", "c_backpressure": "full_buffer"},
        )

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"data": data1})
        await CombStable()
        beat1_ready = slice2_env.sample("in_c").channel("in_c")["ready"]
        await RisingEdge(slice2_env.clock)
        await CombStable()
        beat1_task_valid = task_for_source(0x62)
        beat1_counter = slice2_env.probe_int(prefix + "r_counter")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})

        ut_check("M-C-HS-MULTI-BEATS", expected=1, actual=boundary_ready)
        ut_check("M-C-HS-MULTI-BEATS", expected=1, actual=boundary_task_valid)
        ut_check("M-C-HS-MULTI-BEATS", expected=2, actual=beat0_ready + beat1_ready)
        ut_check("M-C-HS-MULTI-BEATS", expected=0, actual=beat0_task_valid)
        ut_check("M-C-HS-MULTI-BEATS", expected=1, actual=beat1_task_valid)
        ut_check("M-C-HS-MAX2", expected=0, actual=boundary_counter)
        ut_check("M-C-HS-MAX2", expected=1, actual=beat0_counter)
        ut_check("M-C-HS-MAX2", expected=0, actual=beat1_counter)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-HANDSHAKE-FULL")
async def test_template_c_handshake_full(slice2_pin_env, ut_check):
    """Fill all C entries, stall a multi-beat offer, then verify recovery."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."

    def task_for_source(source: int) -> int:
        return int(
            any(
                slice2_env.probe_int(prefix + f"taskValids_{index}") == 1
                and slice2_env.probe_int(prefix + f"taskBuf_{index}_sourceId") == source
                for index in range(4)
            )
        )

    def task_slots() -> tuple[tuple[int, int], ...]:
        return tuple(
            (
                slice2_env.probe_int(prefix + f"taskValids_{index}"),
                slice2_env.probe_int(prefix + f"taskBuf_{index}_sourceId"),
            )
            for index in range(4)
        )

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        await fill_request_path_until_blocked(slice2_env)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 6,
                "param": 0,
                "size": 5,
                "source": 0x80,
                "address": 0x0000_0050_0000,
                "data": 0xB000,
                "corrupt": 0,
            },
        )
        for index in range(32):
            await CombStable()
            ready = slice2_env.sample("in_c").channel("in_c")["ready"]
            if ready != 1:
                raise AssertionError(f"C full-buffer fill entry {index} was not ready")
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            await CombStable()
            if slice2_env.probe_int(prefix + "bufValids") == 0xF:
                break
            slice2_env.drive(
                "in_c",
                {
                    "source": 0x80 + index + 1,
                    "address": 0x0000_0050_0000 + ((index + 1) << 18),
                    "data": 0xB000 + index + 1,
                },
            )

        before_slots = task_slots()
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 7,
                "param": 0,
                "size": 6,
                "source": 0x63,
                "address": 0x0000_0039_0000,
                "data": 0x2222_3333,
                "corrupt": 0,
            },
        )
        stall_ready = 0
        stall_buf: list[int] = []
        for _ in range(8):
            await CombStable()
            ready = slice2_env.sample("in_c").channel("in_c")["ready"]
            if ready == 1:
                break
            stall_ready += 1
            stall_buf.append(slice2_env.probe_int(prefix + "bufValids"))
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)

        after_slots = task_slots()
        ut_check("M-C-HS-FULL-MULTI-STALL", expected=True, actual=stall_ready >= 1)
        ut_check(
            "M-C-HS-FULL-MULTI-STALL",
            expected=[0xF] * len(stall_buf),
            actual=stall_buf,
        )
        slot_safe = [
            (not after_valid) or (after_source == before_source)
            for (before_valid, before_source), (after_valid, after_source) in zip(
                before_slots, after_slots
            )
        ]
        ut_check(
            "M-C-HS-FULL-MULTI-STALL",
            expected=[True] * 4,
            actual=slot_safe,
        )
        ut_check(
            "M-C-HS-FULL-MULTI-STALL",
            expected=0,
            actual=task_for_source(0x63),
        )

        beat0_ready = slice2_env.sample("in_c").channel("in_c")["ready"]
        await RisingEdge(slice2_env.clock)
        await CombStable()
        after_beat0_task = task_for_source(0x63)
        after_beat0_counter = slice2_env.probe_int(prefix + "r_counter")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"data": 0x4444_5555})
        await CombStable()
        beat1_ready = slice2_env.sample("in_c").channel("in_c")["ready"]
        await RisingEdge(slice2_env.clock)
        await CombStable()
        after_beat1_task = task_for_source(0x63)
        after_beat1_counter = slice2_env.probe_int(prefix + "r_counter")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})

        ut_check("M-C-HS-FULL-RECOVER", expected=1, actual=beat0_ready)
        ut_check("M-C-HS-FULL-RECOVER", expected=1, actual=beat1_ready)
        ut_check("M-C-HS-FULL-RECOVER", expected=0, actual=after_beat0_task)
        ut_check("M-C-HS-FULL-RECOVER", expected=1, actual=after_beat1_task)
        ut_check("M-C-HS-FULL-RECOVER", expected=1, actual=after_beat0_counter)
        ut_check("M-C-HS-FULL-RECOVER", expected=0, actual=after_beat1_counter)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-DATA-BUFFER")
async def test_template_c_data_buffer(slice2_pin_env, slice2_coverage, ut_check):
    """Write four C data slots, check assembly/cross-talk, then reuse one slot."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."

    def data_buffers() -> tuple[tuple[int, int], ...]:
        return tuple(
            (
                slice2_env.probe_int(prefix + f"dataBuf_{slot}_0"),
                slice2_env.probe_int(prefix + f"dataBuf_{slot}_1"),
            )
            for slot in range(4)
        )

    async def send_two_beat(index: int) -> tuple[int, int]:
        low = 0x1111_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000 + index
        high = 0xAAAA_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000 + index
        payload = {
            "valid": 1,
            "opcode": 7,
            "param": 0,
            "size": 6,
            "source": 0x90 + index,
            "address": 0x0000_0060_0000 + (index << 18),
            "data": low,
            "corrupt": 0,
        }
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", payload)
        for _ in range(64):
            await CombStable()
            if slice2_env.sample("in_c").channel("in_c")["ready"] == 1:
                break
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
        else:
            raise TimeoutError("C data buffer did not accept beat0")
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"data": high})
        await CombStable()
        if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
            raise AssertionError("C data buffer beat1 was unexpectedly stalled")
        await RisingEdge(slice2_env.clock)
        await CombStable()
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})
        return low, high

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        await fill_request_path_until_blocked(slice2_env)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 6,
                "param": 0,
                "size": 5,
                "source": 0xA0,
                "address": 0x0000_0070_0000,
                "data": 0xC000,
                "corrupt": 0,
            },
        )
        for index in range(32):
            await CombStable()
            if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
                raise AssertionError(f"C buffer occupancy fill {index} was not ready")
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            await CombStable()
            if slice2_env.probe_int(prefix + "bufValids") == 0xF:
                break
            slice2_env.drive(
                "in_c",
                {
                    "source": 0xA0 + index + 1,
                    "address": 0x0000_0070_0000 + ((index + 1) << 18),
                    "data": 0xC000 + index + 1,
                },
            )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})

        slot_patterns: dict[int, tuple[int, int]] = {}
        for index in range(12):
            low, high = await send_two_beat(index)
            current = data_buffers()
            matches = [
                slot
                for slot, (slot_low, slot_high) in enumerate(current)
                if slot_low == low and slot_high == high
            ]
            if len(matches) != 1:
                raise AssertionError(
                    f"two-beat pattern {index} matched slots {matches}, buffers={current!r}"
                )
            slot_patterns[matches[0]] = (low, high)
            if len(slot_patterns) == 4:
                break

        if len(slot_patterns) != 4:
            target_low = 0x1111_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000 + 30
            target_high = 0xAAAA_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000_0000 + 30
            for iteration in range(128):
                current_mask = slice2_env.probe_int(prefix + "bufValids")
                if (current_mask & 0x7) == 0x7 and (current_mask & 0x8) == 0:
                    slice2_env.drive(
                        "in_c",
                        {
                            "valid": 1,
                            "opcode": 7,
                            "param": 0,
                            "size": 6,
                            "source": 0x90 + 30,
                            "address": 0x0000_0060_0000 + (30 << 18),
                            "data": target_low,
                            "corrupt": 0,
                        },
                    )
                    await CombStable()
                    if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
                        raise AssertionError("slot-3 beat0 was unexpectedly stalled")
                    await RisingEdge(slice2_env.clock)
                    await FallingEdge(slice2_env.clock)
                    slice2_env.drive("in_c", {"data": target_high})
                    await CombStable()
                    if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
                        raise AssertionError("slot-3 beat1 was unexpectedly stalled")
                    await RisingEdge(slice2_env.clock)
                    await CombStable()
                    current = data_buffers()
                    matches = [
                        slot
                        for slot, (slot_low, slot_high) in enumerate(current)
                        if slot_low == target_low and slot_high == target_high
                    ]
                    await FallingEdge(slice2_env.clock)
                    slice2_env.drive("in_c", {"valid": 0})
                    if len(matches) != 1:
                        raise AssertionError(
                            f"targeted slot-3 pattern matched {matches}, buffers={current!r}"
                        )
                    slot_patterns[matches[0]] = (target_low, target_high)
                    break
                if (current_mask & 0x7) != 0x7:
                    slice2_env.drive(
                        "in_c",
                        {
                            "valid": 1,
                            "opcode": 6,
                            "param": 0,
                            "size": 5,
                            "source": 0xC0 + (iteration % 32),
                            "address": 0x0000_0080_0000 + (iteration << 18),
                            "data": 0xD000 + iteration,
                            "corrupt": 0,
                        },
                    )
                    await CombStable()
                    if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
                        raise AssertionError("lower-slot refill was unexpectedly stalled")
                    await RisingEdge(slice2_env.clock)
                    await FallingEdge(slice2_env.clock)
                    slice2_env.drive("in_c", {"valid": 0})
                    continue
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)

        if len(slot_patterns) != 4:
            raise AssertionError(f"failed to populate all four C data slots: {slot_patterns}")

        assembled = data_buffers()
        expected_assembled = tuple(
            (slot_patterns[slot][1] << 256) | slot_patterns[slot][0]
            for slot in range(4)
        )
        actual_assembled = tuple(
            (high << 256) | low for low, high in assembled
        )
        ut_check(
            "M-C-DATA-ASSEMBLE",
            expected=expected_assembled,
            actual=actual_assembled,
        )
        ut_check(
            "M-C-DATA-CROSS",
            expected=4,
            actual=len(set(actual_assembled)),
        )
        slice2_coverage.sample_observed(
            "c_data",
            {"data_path": "assemble", "buffer_history": "fresh"},
        )

        reuse_low, reuse_high = await send_two_beat(20)
        reused_buffers = data_buffers()
        reuse_matches = [
            slot
            for slot, (slot_low, slot_high) in enumerate(reused_buffers)
            if slot_low == reuse_low and slot_high == reuse_high
        ]
        if len(reuse_matches) != 1:
            raise AssertionError(
                f"reuse pattern matched slots {reuse_matches}, buffers={reused_buffers!r}"
            )
        reused_slot = reuse_matches[0]
        ut_check(
            "M-C-DATA-REUSE",
            expected=(reuse_high << 256) | reuse_low,
            actual=(reused_buffers[reused_slot][1] << 256)
            | reused_buffers[reused_slot][0],
        )
        other_slots_unchanged = [
            reused_buffers[slot] == assembled[slot]
            for slot in range(4)
            if slot != reused_slot
        ]
        ut_check(
            "M-C-DATA-REUSE",
            expected=[True] * 3,
            actual=other_slots_unchanged,
        )
        slice2_coverage.sample_observed(
            "c_data",
            {"data_path": "assemble", "buffer_history": "reused"},
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-DATA-RELEASE")
async def test_template_c_data_release(slice2_pin_env, slice2_coverage, ut_check):
    """Check opcode-5 release timing/data and a non-5 two-beat control."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."
    beat0 = 0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001
    beat1 = 0xF0F0_0F0F_AAAA_5555_1234_5678_9ABC_DEF0_0FED_CBA9_8765_4321_DEAD_BEEF_CAFE_BABE
    async with asyncio.timeout(90):
        await reset_dut(slice2_env)
        release_valid: list[int] = []
        release_data: list[int] = []
        slice2_env.probe(prefix + "io_releaseBufWrite_valid")
        slice2_env.probe(prefix + "io_releaseBufWrite_bits_data_data")
        slice2_env.probe(prefix + "probeAckDataBuf")
        for opcode in (5, 7):
            for beat_index, data in enumerate((beat0, beat1)):
                payload = {
                    "opcode": opcode,
                    "param": 0,
                    "size": 6,
                    "source": 0x50 + opcode,
                    "address": 0x0000_0024_5000 + (opcode << 18),
                    "data": data,
                    "corrupt": 0,
                }
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("in_c", {"valid": 1, **payload})
                await CombStable()
                ready = slice2_env.sample("in_c").channel("in_c")["ready"]
                if ready != 1:
                    raise AssertionError(
                        f"C beat opcode={opcode} beat={beat_index} was not ready"
                    )
                valid = slice2_env.probe_int(prefix + "io_releaseBufWrite_valid")
                release_valid.append(valid)
                if valid:
                    release_data.append(
                        slice2_env.probe_int(prefix + "io_releaseBufWrite_bits_data_data")
                    )
                await RisingEdge(slice2_env.clock)
                await CombStable()
                if opcode == 5 and beat_index == 0:
                    ut_check(
                        "M-C-DATA-RELEASE-CONCAT",
                        expected=beat0,
                        actual=slice2_env.probe_int(prefix + "probeAckDataBuf"),
                    )
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("in_c", {"valid": 0})

        ut_check(
            "M-C-DATA-RELEASE-VALID",
            expected=[0, 1, 0, 0],
            actual=release_valid,
        )
        ut_check(
            "M-C-DATA-RELEASE-CONCAT",
            expected=[(beat1 << 256) | beat0],
            actual=release_data,
        )
        ut_check(
            "M-C-DATA-RELEASE-NEG",
            expected=0,
            actual=sum(release_valid[2:]),
        )
        if release_valid[1] == 1:
            slice2_coverage.sample_observed(
                "c_data",
                {"data_path": "release", "buffer_history": "fresh"},
            )
        if sum(release_valid[2:]) == 0:
            slice2_coverage.sample_observed(
                "c_data",
                {"data_path": "non_release", "buffer_history": "fresh"},
            )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-DATA-REFILL")
async def test_template_c_data_refill(slice2_pin_env, slice2_coverage, ut_check):
    """Match opcode-7 C data to a blockRefill MSHR and check unmatched control."""
    slice2_env = slice2_pin_env
    c_prefix = "Slice_2Dut_top.Slice_2.sinkC."
    matched_address = 0x0000_1234_5000
    unmatched_address = 0x0000_5678_9000
    data0 = 0x1234_5678_9ABC_DEF0_0FED_CBA9_8765_4321_1111_2222_3333_4444_5555_6666_7777_8888
    data1 = 0xF0F0_0F0F_AAAA_5555_1234_5678_9ABC_DEF0_0FED_CBA9_8765_4321_DEAD_BEEF_CAFE_BABE

    async def send_two_beat(address: int, source: int, low: int, high: int) -> None:
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "in_c",
            {
                "valid": 1,
                "opcode": 7,
                "param": 0,
                "size": 6,
                "source": source,
                "address": address,
                "data": low,
                "corrupt": 0,
            },
        )
        await CombStable()
        if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
            raise AssertionError("C refill beat0 was not ready")
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"data": high})
        await CombStable()
        if slice2_env.sample("in_c").channel("in_c")["ready"] != 1:
            raise AssertionError("C refill beat1 was not ready")
        await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_c", {"valid": 0})

    async def collect_refills(cycles: int = 12) -> list[tuple[int, int]]:
        found: list[tuple[int, int]] = []
        for _ in range(cycles):
            await FallingEdge(slice2_env.clock)
            if slice2_env.probe_int(c_prefix + "io_refillBufWrite_valid") == 1:
                found.append(
                    (
                        slice2_env.probe_int(c_prefix + "io_refillBufWrite_bits_id"),
                        slice2_env.probe_int(c_prefix + "io_refillBufWrite_bits_data_data"),
                    )
                )
            await RisingEdge(slice2_env.clock)
        return found

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        await acquire_and_fill_line(
            slice2_env,
            matched_address,
            source=0x21,
            alias=0,
            data=0x1234,
        )
        slice2_env.drive("out_tx_req", {"ready": 0})

        flush = ARequest(
            opcode=0xD,
            param=0,
            size=6,
            source=0x42,
            address=matched_address,
        )
        await offer_until_ready(slice2_env, "in_a", flush.bits())
        mshr_index = None
        for _ in range(80):
            await FallingEdge(slice2_env.clock)
            active = []
            for index in range(16):
                base = f"Slice_2Dut_top.Slice_2.mshrCtl.mshrs_{index}."
                if (
                    slice2_env.probe_int(base + "io_status_valid") == 1
                    and slice2_env.probe_int(base + "io_msInfo_bits_blockRefill") == 1
                ):
                    active.append(index)
            if active:
                mshr_index = active[0]
                await RisingEdge(slice2_env.clock)
                break
            await RisingEdge(slice2_env.clock)
        if mshr_index is None:
            raise AssertionError("Flush did not create a blockRefill MSHR")

        await send_two_beat(matched_address, 0x43, data0, data1)
        matched = await collect_refills()
        await send_two_beat(unmatched_address, 0x44, data0 ^ 1, data1 ^ 1)
        unmatched = await collect_refills()

        ut_check("M-C-DATA-REFILL-MATCH", expected=1, actual=len(matched))
        ut_check(
            "M-C-DATA-REFILL-DATA",
            expected=[(mshr_index, (data1 << 256) | data0)],
            actual=matched,
        )
        ut_check("M-C-DATA-REFILL-NOMATCH", expected=0, actual=len(unmatched))
        if len(matched) == 1:
            slice2_coverage.sample_observed(
                "c_data",
                {"data_path": "refill", "buffer_history": "fresh"},
            )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-C-CORRUPT-MAP")
async def test_template_c_corrupt_map(slice2_pin_env, slice2_coverage, ut_check):
    """Check clean and corrupt C candidates for opcodes 4 through 7."""
    slice2_env = slice2_pin_env
    prefix = "Slice_2Dut_top.Slice_2.sinkC."
    async with asyncio.timeout(120):
        await reset_dut(slice2_env)
        for opcode in (4, 5, 6, 7):
            for corrupt in (0, 1):
                address = 0x0000_0010_0000 + (opcode << 18) + (corrupt << 8)
                payload = {
                    "opcode": opcode,
                    "param": 0,
                    "size": 5,
                    "source": 0x40 + opcode * 2 + corrupt,
                    "address": address,
                    "data": 0x1000 + opcode * 0x100 + corrupt,
                    "corrupt": corrupt,
                }
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("in_c", {"valid": 1, **payload})
                await CombStable()
                ready = slice2_env.sample("in_c").channel("in_c")["ready"]
                response_flags = (
                    slice2_env.probe_int(prefix + "io_resp_respInfo_corrupt"),
                    slice2_env.probe_int(prefix + "io_resp_respInfo_denied"),
                )
                if ready != 1:
                    raise AssertionError(
                        f"C candidate opcode={opcode} corrupt={corrupt} was not ready"
                    )
                await RisingEdge(slice2_env.clock)
                await CombStable()
                task_valid = slice2_env.probe_int(prefix + "io_task_valid")
                task_flags = (
                    slice2_env.probe_int(prefix + "io_task_bits_corrupt"),
                    slice2_env.probe_int(prefix + "io_task_bits_denied"),
                )
                flag_source = response_flags if any(response_flags) else task_flags
                observed_record = {
                    "corrupt_input": "corrupt" if corrupt else "clean",
                    "error_effect": "flagged" if any(flag_source) else "none",
                }
                if any(flag_source):
                    observed_record["exact_error_marker"] = (
                        "corrupt" if flag_source[0] else "denied"
                    )
                slice2_coverage.sample_observed("c_corrupt", observed_record)
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("in_c", {"valid": 0})

                if corrupt == 0:
                    ut_check(
                        "M-C-CORRUPT-CLEAN",
                        expected=(0, 0),
                        actual=response_flags,
                    )
                    if task_valid:
                        ut_check(
                            "M-C-CORRUPT-CLEAN",
                            expected=(0, 0),
                            actual=task_flags,
                        )
                else:
                    expected_flags = (1, 0) if opcode in (5, 7) else (0, 1)
                    ut_check(
                        "M-C-CORRUPT-ONCE",
                        expected=expected_flags,
                        actual=response_flags,
                    )
                    ut_check(
                        "M-C-CORRUPT-ONCE",
                        expected=1,
                        actual=sum(response_flags),
                    )
                    if opcode in (6, 7):
                        ut_check(
                            "M-C-CORRUPT-ONCE",
                            expected=expected_flags,
                            actual=task_flags,
                        )
                        ut_check(
                            "M-C-CORRUPT-ONCE",
                            expected=1,
                            actual=sum(task_flags),
                        )
                        ut_check(
                            "M-C-CORRUPT-ONCE",
                            expected=1,
                            actual=task_valid,
                        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-HIT-MISS-COLD-HIT")
async def test_template_hit_miss_cold_hit(slice2_pin_env, slice2_coverage, ut_check):
    """Refill X, hit X without tx_req, then miss on distinct Y."""
    slice2_env = slice2_pin_env
    x_address = 0x0000_1234_5000
    y_address = 0x0000_5678_9000
    x_data = (
        0x1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111,
        0x2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222,
    )
    y_data = (
        0x3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333,
        0x4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444,
    )

    async def run_get(
        address: int,
        source: int,
        data: tuple[int, int],
        *,
        expect_miss: bool,
    ) -> tuple[int, int | None, list[dict[str, int]]]:
        slice2_env.drive("in_d", {"ready": 0})
        slice2_env.drive("out_tx_req", {"ready": 0 if expect_miss else 1})
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=source,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())

        tx_seen = 0
        tx_address = None
        if expect_miss:
            txn_id = None
            for _ in range(64):
                await FallingEdge(slice2_env.clock)
                tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
                if tx["valid"] == 1:
                    txn_id = tx["txnID"]
                    tx_address = tx["addr"]
                    slice2_env.drive("out_tx_req", {"ready": 1})
                    await RisingEdge(slice2_env.clock)
                    tx_seen += 1
                    break
                await RisingEdge(slice2_env.clock)
            if txn_id is None:
                raise TimeoutError("expected miss did not emit tx_req")
            await complete_mshr(
                slice2_env,
                txn_id,
                data=data[0],
                second_data=data[1],
            )

        found = False
        for _ in range(80):
            await CombStable()
            d_snapshot = slice2_env.sample("in_d").channel("in_d")
            if not expect_miss:
                tx_snapshot = slice2_env.sample("out_tx_req").channel("out_tx_req")
                if tx_snapshot["valid"] == 1:
                    tx_seen += 1
            if d_snapshot["valid"] == 1:
                found = True
                break
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
        if not found:
            raise TimeoutError("GET request produced no D response")

        seen = 0

        def two_d(values):
            nonlocal seen
            if values["in_d"]["valid"] == 1 and values["in_d"]["ready"] == 1:
                seen += 1
            return seen >= 2

        released, saw_two = await observe_until(
            slice2_env,
            ("in_d", "out_tx_req"),
            two_d,
            max_cycles=80,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("in_d", "out_tx_req"), cycles=4)
        handshakes = output_handshakes(released + quiet, "in_d")
        tx_seen += len(output_handshakes(released + quiet, "out_tx_req"))
        if not saw_two:
            raise TimeoutError("D response did not deliver two beats")
        if handshakes:
            await send_valid_only(slice2_env, "in_e", {"sink": handshakes[0]["sink"]})
            for _ in range(3):
                await RisingEdge(slice2_env.clock)
        return tx_seen, tx_address, handshakes

    def expected_tx_address(address: int) -> int:
        return (address & ~0xC0) | (2 << 6)

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        cold_tx, cold_addr, cold_d = await run_get(
            x_address,
            0x21,
            x_data,
            expect_miss=True,
        )
        hit_tx, hit_addr, hit_d = await run_get(
            x_address,
            0x22,
            x_data,
            expect_miss=False,
        )
        other_tx, other_addr, other_d = await run_get(
            y_address,
            0x23,
            y_data,
            expect_miss=True,
        )
        if cold_tx == 1:
            slice2_coverage.sample_observed(
                "hit_miss",
                {
                    "access_case": "cold_miss",
                    "channel_pressure": "tx_req_backpressure",
                },
            )
        if hit_tx == 0:
            slice2_coverage.sample_observed(
                "hit_miss",
                {
                    "access_case": "post_refill_hit",
                    "channel_pressure": "d_backpressure",
                },
            )
        if other_tx == 1:
            slice2_coverage.sample_observed(
                "hit_miss",
                {
                    "access_case": "distinct_address",
                    "channel_pressure": "tx_req_backpressure",
                },
            )

        ut_check(
            "M-HIT-MISS-COLD",
            expected=[1, expected_tx_address(x_address)],
            actual=[cold_tx, cold_addr],
        )
        ut_check(
            "M-HIT-MISS-COLD",
            expected=[x_data[0], x_data[1]],
            actual=[item["data"] for item in cold_d],
        )
        ut_check(
            "M-HIT-MISS-HIT-DATA",
            expected=0,
            actual=hit_tx,
        )
        ut_check(
            "M-HIT-MISS-HIT-DATA",
            expected=[x_data[0], x_data[1]],
            actual=[item["data"] for item in hit_d],
        )
        ut_check(
            "M-HIT-MISS-HIT-DATA",
            expected=[0x22, 0x22],
            actual=[item["source"] for item in hit_d],
        )
        ut_check(
            "M-HIT-MISS-DIFF",
            expected=[1, expected_tx_address(y_address)],
            actual=[other_tx, other_addr],
        )
        ut_check(
            "M-HIT-MISS-DIFF",
            expected=[y_data[0], y_data[1]],
            actual=[item["data"] for item in other_d],
        )
        ut_check(
            "M-HIT-MISS-DIFF",
            expected=True,
            actual=[item["data"] for item in cold_d]
            != [item["data"] for item in other_d],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-HIT-MISS-BACKPRESSURE")
async def test_template_hit_miss_backpressure(slice2_pin_env, ut_check):
    """Hold tx_req and D low for two misses, then verify both settle once."""
    slice2_env = slice2_pin_env
    first_address = 0x0000_1234_5000
    second_address = 0x0000_5678_9000
    first_data = (
        0x1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111,
        0x2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222,
    )
    second_data = (
        0x3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333,
        0x4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444,
    )
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x41,
            address=first_address,
        ),
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x42,
            address=second_address,
        ),
    )
    data_by_address = {
        first_address: first_data,
        second_address: second_data,
    }

    def expected_tx_address(address: int) -> int:
        return (address & ~0xC0) | (2 << 6)

    def stable_tx(item: dict[str, int]) -> dict[str, int]:
        return {
            key: item[key]
            for key in ("valid", "addr", "txnID", "opcode", "returnTxnID")
        }

    def stable_d(item: dict[str, int]) -> dict[str, int]:
        return {
            key: item[key]
            for key in ("valid", "opcode", "source", "sink", "data", "corrupt", "denied")
        }

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 0})
        for request in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())

        _, tx_ready_visible = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        ut_check("M-HIT-MISS-TX-BP", expected=True, actual=tx_ready_visible)
        stalled_tx = await observe_cycles(slice2_env, ("out_tx_req",), cycles=4)
        stalled_tx_valids = output_valids(stalled_tx, "out_tx_req")
        ut_check(
            "M-HIT-MISS-TX-BP",
            expected=True,
            actual=bool(stalled_tx_valids),
        )
        if stalled_tx_valids:
            stable = [stable_tx(item) for item in stalled_tx_valids]
            ut_check(
                "M-HIT-MISS-TX-BP",
                expected=[stable[0]] * len(stable),
                actual=stable,
            )
        else:
            ut_check(
                "M-HIT-MISS-TX-BP",
                expected=[{"held": True}],
                actual=[],
            )

        tx_seen = 0

        def two_tx(values: dict[str, dict[str, int]]) -> bool:
            nonlocal tx_seen
            tx = values["out_tx_req"]
            if tx["valid"] == 1 and tx["ready"] == 1:
                tx_seen += 1
            return tx_seen >= 2

        released_tx, saw_two_tx = await observe_until(
            slice2_env,
            ("out_tx_req",),
            two_tx,
            max_cycles=80,
            before_rising=lambda _index: slice2_env.drive("out_tx_req", {"ready": 1}),
        )
        tx_handshakes = output_handshakes(released_tx, "out_tx_req")
        tx_by_address = {item["addr"]: item["txnID"] for item in tx_handshakes}
        ut_check("M-HIT-MISS-TX-BP", expected=True, actual=saw_two_tx)
        ut_check(
            "M-HIT-MISS-TX-BP",
            expected=sorted(expected_tx_address(address) for address in data_by_address),
            actual=sorted(item["addr"] for item in tx_handshakes),
        )
        ut_check(
            "M-HIT-MISS-TX-BP",
            expected=2,
            actual=len(set(tx_by_address.values())),
        )

        for address, data in data_by_address.items():
            txn_id = tx_by_address[expected_tx_address(address)]
            await complete_mshr(
                slice2_env,
                txn_id,
                data=data[0],
                second_data=data[1],
            )

        _, d_ready_visible = await observe_until(
            slice2_env,
            ("in_d",),
            lambda values: values["in_d"]["valid"] == 1,
            max_cycles=80,
        )
        ut_check("M-HIT-MISS-D-BP", expected=True, actual=d_ready_visible)
        stalled_d = await observe_cycles(slice2_env, ("in_d",), cycles=4)
        stalled_d_valids = output_valids(stalled_d, "in_d")
        ut_check(
            "M-HIT-MISS-D-BP",
            expected=True,
            actual=bool(stalled_d_valids),
        )
        if stalled_d_valids:
            stable = [stable_d(item) for item in stalled_d_valids]
            ut_check(
                "M-HIT-MISS-D-BP",
                expected=[stable[0]] * len(stable),
                actual=stable,
            )
        else:
            ut_check(
                "M-HIT-MISS-D-BP",
                expected=[{"held": True}],
                actual=[],
            )

        d_seen = 0

        def four_d(values: dict[str, dict[str, int]]) -> bool:
            nonlocal d_seen
            d_response = values["in_d"]
            if d_response["valid"] == 1 and d_response["ready"] == 1:
                d_seen += 1
            return d_seen >= 4

        released_d, saw_four_d = await observe_until(
            slice2_env,
            ("in_d", "out_tx_req"),
            four_d,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("in_d", "out_tx_req"), cycles=6)
        d_handshakes = output_handshakes(released_d + quiet, "in_d")
        duplicate_tx = output_handshakes(released_d + quiet, "out_tx_req")
        actual_by_source: dict[int, list[int]] = {}
        for item in d_handshakes:
            actual_by_source.setdefault(item["source"], []).append(item["data"])
        expected_by_source = {
            request.source: list(data_by_address[request.address])
            for request in requests
        }
        ut_check("M-HIT-MISS-NO-LOSS", expected=True, actual=saw_four_d)
        ut_check("M-HIT-MISS-NO-LOSS", expected=4, actual=len(d_handshakes))
        ut_check(
            "M-HIT-MISS-NO-LOSS",
            expected=expected_by_source,
            actual=actual_by_source,
        )
        ut_check(
            "M-HIT-MISS-NO-LOSS",
            expected={address: 1 for address in data_by_address},
            actual={
                address: sum(
                    1
                    for item in tx_handshakes
                    if item["addr"] == expected_tx_address(address)
                )
                for address in data_by_address
            },
        )
        ut_check(
            "M-HIT-MISS-NO-LOSS",
            expected=0,
            actual=len(duplicate_tx),
        )

        for sink in sorted({item["sink"] for item in d_handshakes}):
            await send_valid_only(slice2_env, "in_e", {"sink": sink})


@pytest.mark.asyncio
@pytest.mark.scenario("SC-MSHR-MERGE")
async def test_template_mshr_merge(slice2_pin_env, slice2_coverage, ut_check):
    """Merge an acquire into an active prefetch MSHR and compare a control miss."""
    slice2_env = slice2_pin_env
    shared_address = 0x0000_1234_5000
    control_address = 0x0000_5678_9000
    prefetch_payload = prefetch_request_bits(
        shared_address,
        source=0x51,
        pf_source=0x10,
        cdp_pf_depth=2,
        need_t=0,
    )
    merge_request = ARequest(
        opcode=6,
        param=2,
        size=6,
        source=0x52,
        address=shared_address,
        user_alias=1,
        user_vaddr=0x555_5555,
    )
    control_request = ARequest(
        opcode=6,
        param=2,
        size=6,
        source=0x53,
        address=control_address,
        user_alias=2,
        user_vaddr=0x666_6666,
    )
    first_data = 0xA1A1_A1A1
    second_data = 0xB2B2_B2B2
    control_data = 0xC3C3_C3C3
    mismatches: list[Exception] = []

    def record_check(cell: str, *, expected, actual) -> None:
        try:
            ut_check(cell, expected=expected, actual=actual)
        except Exception as error:
            mismatches.append(error)

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        slice2_env.drive("l1_hint", {"ready": 1})

        await offer_until_ready(slice2_env, "prefetch_req", prefetch_payload)
        original_tx = await capture_held_tx()

        await offer_until_ready(slice2_env, "in_a", merge_request.bits())
        merge_stall = await observe_cycles(slice2_env, ("out_tx_req",), cycles=16)
        extra_merge_tx = output_valids(merge_stall, "out_tx_req")
        if extra_merge_tx:
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("out_tx_req", {"ready": 1})
            await sample_after_comb(slice2_env, "out_tx_req")
            await RisingEdge(slice2_env.clock)
            slice2_env.drive("out_tx_req", {"ready": 0})

        await offer_until_ready(slice2_env, "in_a", control_request.bits())
        control_tx = await capture_held_tx()

        await complete_mshr(
            slice2_env,
            original_tx["txnID"],
            data=first_data,
            second_data=second_data,
        )
        merged_observations = []
        acked_sinks: set[int] = set()
        for _ in range(3):
            phase = await observe_cycles(
                slice2_env,
                ("in_d", "l1_hint"),
                cycles=16,
            )
            merged_observations.extend(phase)
            for response in output_handshakes(phase, "in_d"):
                sink = response["sink"]
                if sink not in acked_sinks:
                    acked_sinks.add(sink)
                    await send_valid_only(slice2_env, "in_e", {"sink": sink})

        d_responses = output_handshakes(merged_observations, "in_d")
        d_by_source: dict[int, list[int]] = {}
        for response in d_responses:
            d_by_source.setdefault(response["source"], []).append(
                response["data"]
            )
        hint_responses = output_valids(merged_observations, "l1_hint")
        hint_origins = {
            item["sourceId"] + 0x40
            for item in hint_responses
            if item["sourceId"] < 0x40
        }
        response_sources = sorted(set(d_by_source) | hint_origins)

        control_response = await complete_and_drain_mshr(
            slice2_env,
            control_tx["txnID"],
            source=control_request.source,
            data=control_data,
        )
        record_check(
            "M-MSHR-MERGE-ONE-TX",
            expected=1,
            actual=1 + len(extra_merge_tx),
        )
        record_check(
            "M-MSHR-MERGE-RESP",
            expected=[first_data, second_data],
            actual=d_by_source.get(0x52, []),
        )
        record_check(
            "M-MSHR-NOMERGE",
            expected=[(control_address & ~0xC0) | (2 << 6)],
            actual=[control_tx["addr"]],
        )
        record_check(
            "M-MSHR-NOMERGE",
            expected=[control_data, control_data],
            actual=[item["data"] for item in control_response],
        )
        record_check(
            "M-MSHR-NOMERGE",
            expected=[control_request.source, control_request.source],
            actual=[item["source"] for item in control_response],
        )
        record_check(
            "M-MSHR-MERGE-RESP",
            expected=sorted((0x51, 0x52)),
            actual=response_sources,
        )

    if mismatches:
        raise mismatches[0]


@pytest.mark.asyncio
@pytest.mark.scenario("SC-MSHR-CAP16")
async def test_template_mshr_cap16(slice2_pin_env, ut_check):
    """Fill distinct sets through MSHR capacity, then test recovery and draining."""
    slice2_env = slice2_pin_env
    requests = tuple(
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x40 + index,
            address=((index + 1) << 18) | ((index + 1) << 8),
        )
        for index in range(17)
    )
    data_by_source = {
        request.source: 0x1000 + index
        for index, request in enumerate(requests)
    }
    mismatches: list[Exception] = []

    def record_check(cell: str, *, expected, actual) -> None:
        try:
            ut_check(cell, expected=expected, actual=actual)
        except Exception as error:
            mismatches.append(error)

    def expected_tx_address(request: ARequest) -> int:
        return (request.address & ~0xC0) | (2 << 6)

    async def offer_and_capture(request: ARequest, *, wait_cycles: int):
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        observations, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=wait_cycles,
        )
        if not found:
            return None
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async def wait_and_capture_tx(*, max_cycles: int = 120) -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=max_cycles,
        )
        if not found:
            raise TimeoutError("no recovery tx_req became valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(900):
        await reset_dut(slice2_env)
        slice2_env.drive("in_d", {"ready": 1})

        initial_tx = []
        for request in requests[:16]:
            record = await offer_and_capture(
                request,
                wait_cycles=80,
            )
            if record is None:
                break
            initial_tx.append(record)

        seventeenth = requests[16]
        slice2_env.drive("out_tx_req", {"ready": 0})
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_a", {"valid": 1, **seventeenth.bits()})
        accepted_seventeenth = False
        stall_valids = 0
        for _ in range(8):
            snapshot = await sample_after_comb(slice2_env, "in_a", "out_tx_req")
            stall_valids += int(snapshot["out_tx_req"]["valid"] == 1)
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            if snapshot["in_a"]["ready"] == 1:
                accepted_seventeenth = True
                slice2_env.drive("in_a", {"valid": 0})
                break
        if not accepted_seventeenth:
            slice2_env.drive("in_a", {"valid": 0})
        if accepted_seventeenth:
            extra_stall = await observe_cycles(
                slice2_env,
                ("out_tx_req",),
                cycles=6,
            )
            stall_valids += len(output_valids(extra_stall, "out_tx_req"))

        first_response = await complete_and_drain_mshr(
            slice2_env,
            initial_tx[0]["txnID"],
            source=requests[0].source,
            data=data_by_source[requests[0].source],
        )
        recovered_tx = [await wait_and_capture_tx()]

        if not accepted_seventeenth:
            await offer_until_ready(slice2_env, "in_a", seventeenth.bits())
        second_response = await complete_and_drain_mshr(
            slice2_env,
            initial_tx[1]["txnID"],
            source=requests[1].source,
            data=data_by_source[requests[1].source],
        )
        recovered_tx.append(await wait_and_capture_tx())

        address_to_request = {
            expected_tx_address(request): request for request in requests
        }
        recovered_requests = [
            address_to_request.get(record["addr"]) for record in recovered_tx
        ]

        responses = list(first_response) + list(second_response)
        for index, request in enumerate(requests[2:15], start=2):
            responses.extend(
                await complete_and_drain_mshr(
                    slice2_env,
                    initial_tx[index]["txnID"],
                    source=request.source,
                    data=data_by_source[request.source],
                )
            )
        for record, request in zip(recovered_tx, recovered_requests):
            if request is None:
                continue
            responses.extend(
                await complete_and_drain_mshr(
                    slice2_env,
                    record["txnID"],
                    source=request.source,
                    data=data_by_source[request.source],
                )
            )

        actual_by_source: dict[int, list[int]] = {}
        for response in responses:
            actual_by_source.setdefault(response["source"], []).append(
                response["data"]
            )
        expected_by_source = {
            source: [data, data] for source, data in data_by_source.items()
        }
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=6)

        record_check(
            "M-MSHR-CAP16-FILL",
            expected=16,
            actual=len(initial_tx),
        )
        record_check(
            "M-MSHR-CAP16-FILL",
            expected=sorted(
                expected_tx_address(request) for request in requests[:16]
            ),
            actual=sorted(record["addr"] for record in initial_tx),
        )
        record_check(
            "M-MSHR-CAP16-STALL",
            expected=0,
            actual=stall_valids,
        )
        record_check(
            "M-MSHR-CAP16-RECOVER",
            expected=expected_tx_address(seventeenth),
            actual=recovered_tx[0]["addr"],
        )
        record_check(
            "M-MSHR-CAP16-RECOVER",
            expected=sorted(
                (
                    expected_tx_address(requests[15]),
                    expected_tx_address(requests[16]),
                )
            ),
            actual=sorted(record["addr"] for record in recovered_tx),
        )
        record_check(
            "M-MSHR-CAP16-RECOVER",
            expected=expected_by_source,
            actual=actual_by_source,
        )
        record_check(
            "M-MSHR-CAP16-RECOVER",
            expected=0,
            actual=len(output_handshakes(quiet, "in_d")),
        )

    if mismatches:
        raise mismatches[0]


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "RetryAck encoding and backoff bounds come from staged RTL candidates; "
        "this test checks only that the candidate retry path does not duplicate "
        "or lose the original transaction."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-MSHR-RETRY-BACKOFF",
)
@pytest.mark.scenario("SC-MSHR-RETRY-BACKOFF")
async def test_template_mshr_retry_backoff(slice2_pin_env, ut_check):
    """Exercise the staged retry path and verify no unauthorized response."""
    slice2_env = slice2_pin_env
    request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x61,
        address=0x0000_1234_5000,
    )
    data = 0xD1D1_D1D1
    credit_channels = tuple(f"pCrd_{index}" for index in range(16))
    observed_channels = credit_channels + ("out_tx_req", "in_d")

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "in_a", request.bits())

        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("retry test miss produced no tx_req")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        tx_snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        initial_tx = tx_snapshot["out_tx_req"]

        await send_retry_response(slice2_env, initial_tx["txnID"], 6)
        query_head, saw_query = await observe_until(
            slice2_env,
            observed_channels,
            lambda values: any(
                values[f"pCrd_{index}"]["query_valid"] == 1
                for index in range(16)
            ),
            max_cycles=80,
        )
        if not saw_query:
            raise TimeoutError("candidate retry produced no pCrd query")

        active_query = next(
            observation
            for observation in query_head
            if any(
                observation.channels[f"pCrd_{index}"]["query_valid"] == 1
                for index in range(16)
            )
        )
        active_ports = [
            index
            for index in range(16)
            if active_query.channels[f"pCrd_{index}"]["query_valid"] == 1
        ]
        port = active_ports[0]

        pre_grant = await observe_cycles(
            slice2_env,
            observed_channels,
            cycles=6,
        )
        pre_grant_tx = output_handshakes(pre_grant, "out_tx_req")
        pre_grant_d = output_handshakes(pre_grant, "in_d")

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{port}", {"grant": 1})
        grant_head, saw_retry_tx = await observe_until(
            slice2_env,
            observed_channels,
            lambda values: (
                values["out_tx_req"]["valid"] == 1
                and values["out_tx_req"]["ready"] == 1
            ),
            max_cycles=80,
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{port}", {"grant": 0})
        post_grant_tail = await observe_cycles(
            slice2_env,
            observed_channels,
            cycles=6,
        )
        retry_tx = output_handshakes(grant_head, "out_tx_req")
        tail_tx = output_handshakes(post_grant_tail, "out_tx_req")
        tail_d = output_handshakes(post_grant_tail, "in_d")

        response = await complete_and_drain_mshr(
            slice2_env,
            initial_tx["txnID"],
            source=request.source,
            data=data,
        )
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=6)

        ut_check(
            "M-MSHR-RETRY-NO-DUP",
            expected=[0, 1],
            actual=[
                len(pre_grant_tx),
                len(retry_tx) if saw_retry_tx else 0,
            ],
        )
        ut_check(
            "M-MSHR-RETRY-NO-DUP",
            expected=[initial_tx["addr"]],
            actual=[
                item["addr"]
                for item in (retry_tx[:1] if retry_tx else [])
            ],
        )
        ut_check(
            "M-MSHR-RETRY-NO-DUP",
            expected=[data, data],
            actual=[item["data"] for item in response],
        )
        ut_check(
            "M-MSHR-RETRY-NO-DUP",
            expected=[request.source, request.source],
            actual=[item["source"] for item in response],
        )
        ut_check(
            "M-MSHR-RETRY-NO-DUP",
            expected=0,
            actual=(
                len(pre_grant_d)
                + len(tail_d)
                + len(tail_tx)
                + len(output_handshakes(quiet, "in_d"))
            ),
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-REPLACE-CAP8")
async def test_template_replace_cap8(slice2_pin_env, ut_check):
    """Fill eight ways in one set, then verify the ninth miss replaces once."""
    slice2_env = slice2_pin_env
    set_index = 0x40
    tags = tuple(0x100 + index for index in range(9))
    data_by_tag = {tag: 0x9000 + index for index, tag in enumerate(tags)}
    repl_prefix = "Slice_2Dut_top.Slice_2.directory."

    def address_for(tag: int) -> int:
        return (tag << 18) | (set_index << 8)

    async def fill_line(
        address: int,
        source: int,
        data: int,
    ) -> list[dict[str, int]]:
        repl_events: list[dict[str, int]] = []
        last_hold = 0

        def sample_repl() -> None:
            nonlocal last_hold
            hold = slice2_env.probe_int(
                repl_prefix + "io_replResp_bits_validHold"
            )
            if hold == 1 and last_hold == 0:
                state = slice2_env.probe_int(
                    repl_prefix + "io_replResp_bits_meta_state"
                )
                if state != 0:
                    repl_events.append(
                        {
                            "tag": slice2_env.probe_int(
                                repl_prefix + "io_replResp_bits_tag"
                            ),
                            "state": state,
                        }
                    )
            last_hold = hold

        async def monitored_pulse(channel: str, payload: dict[str, int]) -> None:
            await FallingEdge(slice2_env.clock)
            sample_repl()
            slice2_env.drive(channel, {"valid": 1, **payload})
            await CombStable()
            sample_repl()
            await RisingEdge(slice2_env.clock)
            slice2_env.drive(channel, {"valid": 0})
            await FallingEdge(slice2_env.clock)
            sample_repl()

        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        request = ARequest(
            opcode=6,
            param=0,
            size=6,
            source=source,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())

        txn_id = None
        for _ in range(100):
            sample_repl()
            snapshot = (await sample_after_comb(slice2_env, "out_tx_req"))[
                "out_tx_req"
            ]
            if snapshot["valid"] == 1:
                txn_id = snapshot["txnID"]
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("out_tx_req", {"ready": 1})
                sample_repl()
                await RisingEdge(slice2_env.clock)
                slice2_env.drive("out_tx_req", {"ready": 0})
                await FallingEdge(slice2_env.clock)
                sample_repl()
                break
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
        if txn_id is None:
            raise TimeoutError("fill miss produced no tx_req")

        mshr_id = txn_id & 0xFF
        await monitored_pulse(
            "out_rx_dat",
            {
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": 0,
                "traceTag": 0,
                "data": data,
                "dataCheck": expected_rx_data_check(data),
                "poison": 0,
            },
        )
        await monitored_pulse(
            "out_rx_rsp",
            {
                "srcID": 0x120 + mshr_id,
                "txnID": txn_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        await monitored_pulse(
            "out_rx_dat",
            {
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": 2,
                "traceTag": 0,
                "data": data,
                "dataCheck": expected_rx_data_check(data),
                "poison": 0,
            },
        )

        d_seen = 0
        d_responses = []
        for _ in range(100):
            sample_repl()
            response = (await sample_after_comb(slice2_env, "in_d"))["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                d_seen += 1
                d_responses.append(response)
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            sample_repl()
            if d_seen >= 2:
                break
        if len(d_responses) < 2:
            raise TimeoutError("fill miss produced fewer than two D beats")

        await monitored_pulse("in_e", {"sink": d_responses[0]["sink"]})
        extra_tx = []
        for _ in range(24):
            sample_repl()
            tx_snapshot = (await sample_after_comb(slice2_env, "out_tx_req"))[
                "out_tx_req"
            ]
            if tx_snapshot["valid"] == 1:
                await FallingEdge(slice2_env.clock)
                slice2_env.drive("out_tx_req", {"ready": 1})
                sample_repl()
                handshake = (
                    await sample_after_comb(slice2_env, "out_tx_req")
                )["out_tx_req"]
                extra_tx.append(handshake)
                await RisingEdge(slice2_env.clock)
                slice2_env.drive("out_tx_req", {"ready": 0})
            else:
                await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
            sample_repl()
        return repl_events, extra_tx, txn_id

    async def hit_line(address: int, source: int):
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 0})
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=source,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())
        d_head, _ = await observe_until(
            slice2_env,
            ("in_d", "out_tx_req"),
            lambda values: values["in_d"]["valid"] == 1,
            max_cycles=80,
        )
        d_seen = 0

        def two_d(values):
            nonlocal d_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                d_seen += 1
            return d_seen >= 2

        d_released, _ = await observe_until(
            slice2_env,
            ("in_d", "out_tx_req"),
            two_d,
            max_cycles=80,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        responses = output_handshakes(d_head + d_released, "in_d")
        tx_valids = output_valids(d_head + d_released, "out_tx_req")
        if responses:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": responses[0]["sink"]},
            )
        return len(tx_valids), [item["data"] for item in responses]

    async with asyncio.timeout(1500):
        await reset_dut(slice2_env)
        fill_events = []
        for index, tag in enumerate(tags[:8]):
            events, _extra_tx, _txn_id = await fill_line(
                address_for(tag),
                0x60 + index,
                data_by_tag[tag],
            )
            fill_events.append(events)

        ninth_events, _ninth_extra_tx, ninth_txn_id = await fill_line(
            address_for(tags[8]),
            0x68,
            data_by_tag[tags[8]],
        )
        victim_tag = ninth_events[0]["tag"] if ninth_events else tags[0]
        await send_valid_only(
            slice2_env,
            "in_c",
            {
                "opcode": 4,
                "param": 0,
                "size": 6,
                "source": 0x77,
                "address": address_for(victim_tag),
                "data": 0,
                "corrupt": 0,
            },
        )
        for _ in range(4):
            await RisingEdge(slice2_env.clock)
        ninth_mshr = ninth_txn_id & 0xFF
        await send_valid_only(
            slice2_env,
            "out_rx_rsp",
            {
                "srcID": 0x120 + ninth_mshr,
                "txnID": ninth_txn_id,
                "opcode": 5,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + ninth_mshr,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        replacement_tx = []
        for _ in range(24):
            tx_snapshot = (await sample_after_comb(slice2_env, "out_tx_req"))[
                "out_tx_req"
            ]
            if tx_snapshot["valid"] == 1:
                slice2_env.drive("out_tx_req", {"ready": 1})
                handshake = (
                    await sample_after_comb(slice2_env, "out_tx_req")
                )["out_tx_req"]
                replacement_tx.append(handshake)
                await RisingEdge(slice2_env.clock)
                slice2_env.drive("out_tx_req", {"ready": 0})
                await FallingEdge(slice2_env.clock)
            else:
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)
        preserved_tag = next(
            (tag for tag in tags[:8] if tag != victim_tag),
            tags[0],
        )
        new_tx_valids, new_data = await hit_line(
            address_for(tags[8]),
            0x69,
        )
        old_tx_valids, old_data = await hit_line(
            address_for(preserved_tag),
            0x6A,
        )

    ut_check(
        "M-REPLACE-FILL8",
        expected=0,
        actual=sum(len(events) for events in fill_events),
    )
    ut_check(
        "M-REPLACE-EVICT-ONCE",
        expected={"repl_events": 1, "replacement_tx": 1},
        actual={
            "repl_events": len(ninth_events),
            "replacement_tx": len(replacement_tx),
        },
    )
    ut_check(
        "M-REPLACE-INSTALL",
        expected={
            "new_tx": 0,
            "new_data": [data_by_tag[tags[8]], data_by_tag[tags[8]]],
            "old_tx": 0,
            "old_data": [data_by_tag[preserved_tag], data_by_tag[preserved_tag]],
        },
        actual={
            "new_tx": new_tx_valids,
            "new_data": new_data,
            "old_tx": old_tx_valids,
            "old_data": old_data,
        },
    )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-ERROR-CLEAN-AND-ADDR")
async def test_template_error_clean_and_addr(slice2_pin_env, ut_check):
    """Observe clean error pulses and their registered task addresses."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(opcode=0xD, param=0, size=6, source=0x51, address=0x0000_1234_5000),
        ARequest(opcode=0xD, param=0, size=6, source=0x52, address=0x0000_5678_9000),
    )

    def expected_error_address(request: ARequest) -> int:
        fields = split_address(request.address)
        return (fields.tag << 16) | (fields.set_index << 6) | fields.offset

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        for index, request in enumerate(requests):
            await acquire_and_fill_line(
                slice2_env,
                request.address,
                source=0x21 + index,
                alias=0,
                data=0x1234 + index,
            )
            slice2_env.drive("out_tx_req", {"ready": 0})
            await offer_until_ready(slice2_env, "in_a", request.bits())
            pulses = []
            for _ in range(40):
                await CombStable()
                status = slice2_env.sample("status").channel("status")
                if status["error_valid"] == 1:
                    pulses.append(status)
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)
            ut_check(
                "M-ERROR-VALID-PULSE",
                expected=1,
                actual=len(pulses),
            )
            ut_check(
                "M-ERROR-CLEAN-BITS",
                expected=[0] * len(pulses),
                actual=[item["error_bits_valid"] for item in pulses],
            )
            ut_check(
                "M-ERROR-ADDRESS",
                expected=[expected_error_address(request)] * len(pulses),
                actual=[item["error_address"] for item in pulses],
            )


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "No independent legal tagErr/dataErr injection contract is staged; a clean "
        "real-DUT request verifies observability only and cannot prove error triggering."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-ERROR-INJECT",
)
@pytest.mark.scenario("SC-ERROR-INJECT")
async def test_template_error_inject(slice2_pin_env):
    """Execute a legal clean control while retaining the error-injection gap."""
    slice2_env = slice2_pin_env
    request = ARequest(
        opcode=4,
        param=0,
        size=6,
        source=0x53,
        address=0x0000_1234_5000,
    )
    async with asyncio.timeout(120):
        await reset_dut(slice2_env)
        await offer_until_ready(slice2_env, "in_a", request.bits())
        observations = await observe_cycles(slice2_env, ("status",), cycles=12)
    assert len(observations) == 12
    assert all("error_bits_valid" in obs.channels["status"] for obs in observations)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-HINT-SOURCE")
async def test_template_hint_source(slice2_pin_env, ut_check):
    """Trigger four clean GET-miss hints and check source-derived identity."""
    slice2_env = slice2_pin_env
    sources = (0x40, 0x63, 0x64, 0x7F)
    observed_source_ids: list[int] = []
    observed_is_dcache: list[int] = []
    observed_has_data: list[int] = []
    delivery_counts: list[int] = []
    stability: list[bool] = []

    async def trigger_hint(source: int, index: int) -> None:
        address = 0x0000_1234_5000 + (index << 18)
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=source,
            address=address,
            user_needHint=1,
        )
        slice2_env.drive("l1_hint", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        txn_id = None
        for _ in range(64):
            await FallingEdge(slice2_env.clock)
            tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
            if tx["valid"] == 1:
                txn_id = tx["txnID"]
                slice2_env.drive("out_tx_req", {"ready": 1})
                await RisingEdge(slice2_env.clock)
                break
            await RisingEdge(slice2_env.clock)
        if txn_id is None:
            raise TimeoutError("GET miss produced no tx_req for hint")
        await complete_mshr(
            slice2_env,
            txn_id,
            data=0x1000 + index,
            second_data=0x2000 + index,
        )

    async with asyncio.timeout(240):
        await reset_dut(slice2_env)
        for index, source in enumerate(sources):
            await trigger_hint(source, index)
            held: list[dict[str, int]] = []
            for _ in range(48):
                await CombStable()
                hint = slice2_env.sample("l1_hint").channel("l1_hint")
                if hint["valid"] == 1:
                    held.append(hint)
                    break
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)
            if not held:
                raise TimeoutError(f"no L1 hint observed for source {source:#x}")
            for _ in range(2):
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)
                await CombStable()
                held.append(slice2_env.sample("l1_hint").channel("l1_hint"))

            held_payloads = [
                {
                    "sourceId": item["sourceId"],
                    "isKeyword": item["isKeyword"],
                    "hasData": item["hasData"],
                    "isDcache": item["isDcache"],
                }
                for item in held
            ]
            stability.append(
                held_payloads == [held_payloads[0]] * len(held_payloads)
            )
            observed_source_ids.append(held[0]["sourceId"])
            observed_is_dcache.append(held[0]["isDcache"])
            observed_has_data.append(held[0]["hasData"])

            release, saw_one = await observe_until(
                slice2_env,
                ("l1_hint",),
                lambda values: (
                    values["l1_hint"]["valid"] == 1
                    and values["l1_hint"]["ready"] == 1
                ),
                max_cycles=24,
                before_rising=lambda _index: slice2_env.drive("l1_hint", {"ready": 1}),
            )
            quiet = await observe_cycles(slice2_env, ("l1_hint",), cycles=4)
            handshakes = output_handshakes(release + quiet, "l1_hint")
            ut_check(
                "M-HINT-BACKPRESSURE",
                expected=True,
                actual=saw_one,
            )
            ut_check(
                "M-HINT-BACKPRESSURE",
                expected=1,
                actual=len(handshakes),
            )
            delivery_counts.append(len(handshakes))
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("l1_hint", {"ready": 0})

        ut_check(
            "M-HINT-SOURCEID",
            expected=[source - 0x40 for source in sources],
            actual=observed_source_ids,
        )
        ut_check(
            "M-HINT-ISDCACHE",
            expected=[1, 1, 0, 0],
            actual=observed_is_dcache,
        )
        ut_check(
            "M-HINT-HASDATA",
            expected=[1] * len(sources),
            actual=observed_has_data,
        )
        ut_check(
            "M-HINT-BACKPRESSURE",
            expected=[True] * len(sources),
            actual=stability,
        )
        ut_check(
            "M-HINT-BACKPRESSURE",
            expected=[1] * len(sources),
            actual=delivery_counts,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-HINT-BACKPRESSURE")
async def test_template_hint_backpressure(slice2_pin_env, ut_check):
    """Queue four distinct hints under ready-low, then deliver each exactly once."""
    slice2_env = slice2_pin_env
    sources = (0x40, 0x41, 0x63, 0x64)

    async def trigger_hint(source: int, index: int) -> None:
        address = 0x0000_2345_0000 + (index << 18)
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=source,
            address=address,
            user_needHint=1,
        )
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        txn_id = None
        for _ in range(64):
            await FallingEdge(slice2_env.clock)
            tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
            if tx["valid"] == 1:
                txn_id = tx["txnID"]
                slice2_env.drive("out_tx_req", {"ready": 1})
                await RisingEdge(slice2_env.clock)
                break
            await RisingEdge(slice2_env.clock)
        if txn_id is None:
            raise TimeoutError("GET miss produced no tx_req for hint queue")
        await complete_mshr(
            slice2_env,
            txn_id,
            data=0x3000 + index,
            second_data=0x4000 + index,
        )
        for _ in range(8):
            await RisingEdge(slice2_env.clock)

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        slice2_env.drive("l1_hint", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        for index, source in enumerate(sources):
            await trigger_hint(source, index)

        held: list[dict[str, int]] = []
        for _ in range(3):
            await FallingEdge(slice2_env.clock)
            await CombStable()
            hint = slice2_env.sample("l1_hint").channel("l1_hint")
            held.append(hint)
            await RisingEdge(slice2_env.clock)
        held_payloads = [
            {
                "sourceId": item["sourceId"],
                "isKeyword": item["isKeyword"],
                "hasData": item["hasData"],
                "isDcache": item["isDcache"],
            }
            for item in held
        ]
        ut_check(
            "M-HINT-BP-COUNT",
            expected=[held_payloads[0]] * len(held_payloads),
            actual=held_payloads,
        )

        seen = 0

        def four_hints(values):
            nonlocal seen
            if values["l1_hint"]["valid"] == 1 and values["l1_hint"]["ready"] == 1:
                seen += 1
            return seen >= len(sources)

        released, saw_four = await observe_until(
            slice2_env,
            ("l1_hint",),
            four_hints,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("l1_hint", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("l1_hint",), cycles=8)
        handshakes = output_handshakes(released + quiet, "l1_hint")
        ut_check("M-HINT-BP-COUNT", expected=True, actual=saw_four)
        ut_check(
            "M-HINT-BP-COUNT",
            expected=len(sources),
            actual=len(handshakes),
        )
        ut_check(
            "M-HINT-BP-COUNT",
            expected=sorted(source - 0x40 for source in sources),
            actual=sorted(item["sourceId"] for item in handshakes),
        )
        ut_check(
            "M-HINT-BP-COUNT",
            expected=[1] * len(sources),
            actual=[item["hasData"] for item in handshakes],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-PREFETCH-TRAIN-OTHER")
async def test_template_prefetch_train_other(slice2_pin_env, ut_check):
    """Check acquire/get needHint training fields and a needHint=0 control."""
    slice2_env = slice2_pin_env
    requests = (
        (
            ARequest(
                opcode=4,
                param=0,
                size=6,
                source=0x71,
                address=0x0000_1234_5000,
                user_reqSource=0x0A,
                user_alias=2,
                user_vaddr=0x111_1111,
                user_needHint=1,
            ),
            True,
            0,
        ),
        (
            ARequest(
                opcode=7,
                param=0,
                size=6,
                source=0x72,
                address=0x0000_5678_9000,
                user_reqSource=0x08,
                user_alias=1,
                user_vaddr=0x222_2222,
                user_needHint=1,
            ),
            True,
            0,
        ),
        (
            ARequest(
                opcode=4,
                param=0,
                size=6,
                source=0x73,
                address=0x0000_9ABC_D000,
                user_reqSource=0x09,
                user_vaddr=0x333_3333,
                user_needHint=0,
            ),
            False,
            1,
        ),
    )
    counts: list[int] = []
    positive_fields: list[dict[str, int]] = []
    negative_count = 0

    async with asyncio.timeout(240):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        for request, positive, expected_need_t in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())
            if positive:
                head, _ = await observe_until(
                    slice2_env,
                    ("prefetch_train",),
                    lambda values: values["prefetch_train"]["valid"] == 1,
                    max_cycles=40,
                )
                tail = await observe_cycles(slice2_env, ("prefetch_train",), cycles=4)
                pulses = output_valids(head + tail, "prefetch_train")
                counts.append(len(pulses))
                for pulse in pulses:
                    positive_fields.append(
                        {
                            "tag": pulse["tag"],
                            "set": pulse["set"],
                            "needT": pulse["needT"],
                            "source": pulse["source"],
                            "vaddr": pulse["vaddr"],
                            "hit": pulse["hit"],
                            "prefetched": pulse["prefetched"],
                            "reqsource": pulse["reqsource"],
                            "cdp_vpn_train_valid": pulse[
                                "cdp_vpn_train_valid"
                            ],
                            "is_cdp_train": pulse["is_cdp_train"],
                            "is_other_train": pulse["is_other_train"],
                        }
                    )
            else:
                observations = await observe_cycles(
                    slice2_env,
                    ("prefetch_train",),
                    cycles=16,
                )
                negative_count = len(
                    output_valids(observations, "prefetch_train")
                )

    expected_fields = []
    for request, positive, expected_need_t in requests:
        if not positive:
            continue
        fields = split_address(request.address)
        expected_fields.append(
            {
                "tag": fields.tag,
                "set": fields.set_index,
                "needT": expected_need_t,
                "source": request.source,
                "vaddr": request.user_vaddr,
                "hit": 0,
                "prefetched": 0,
                "reqsource": request.user_reqSource,
                "cdp_vpn_train_valid": 1,
                "is_cdp_train": 1,
                "is_other_train": 1,
            }
        )
    ut_check(
        "M-PREFETCH-TRAIN-VALID",
        expected=[1, 1],
        actual=counts,
    )
    ut_check(
        "M-PREFETCH-TRAIN-FIELDS",
        expected=expected_fields,
        actual=positive_fields,
    )
    ut_check(
        "M-PREFETCH-TRAIN-NEG",
        expected=0,
        actual=negative_count,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-PREFETCH-RESP-QUEUE")
async def test_template_prefetch_resp_queue(slice2_pin_env, ut_check):
    """Fill the prefetch-response queue under backpressure and check controls."""
    slice2_env = slice2_pin_env
    prefetch_requests = tuple(
        (
            ((index + 1) << 18) | ((index + 1) << 8),
            0x80 + index,
            8 if index % 2 == 0 else 9,
            index % 4,
        )
        for index in range(10)
    )
    negative_prefetch_address = 0x0000_A000_0000
    negative_get = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x91,
        address=0x0000_B000_0000,
    )
    queue_count_probe = (
        "Slice_2Dut_top.Slice_2.grantBuf.pftRespQueue.io_count"
    )
    block_probe = (
        "Slice_2Dut_top.Slice_2.grantBuf.io_toReqArb_blockMSHRReqEntrance"
    )

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(1200):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        slice2_env.drive("prefetch_resp", {"ready": 0})

        tx_records = []
        for address, source, pf_source, depth in prefetch_requests:
            payload = prefetch_request_bits(
                address,
                source=source,
                pf_source=pf_source,
                cdp_pf_depth=depth,
                need_t=0,
            )
            await offer_until_ready(slice2_env, "prefetch_req", payload)
            tx_records.append(await capture_held_tx())

        for index, tx_record in enumerate(tx_records):
            await complete_mshr(
                slice2_env,
                tx_record["txnID"],
                data=0x1000 + index,
                second_data=0x2000 + index,
            )
            target_count = min(index + 1, 9)
            for _ in range(60):
                await RisingEdge(slice2_env.clock)
                await FallingEdge(slice2_env.clock)
                if slice2_env.probe_int(queue_count_probe) >= target_count:
                    break
            else:
                raise TimeoutError(
                    f"prefetch response queue did not reach {target_count}"
                )

        held = await observe_cycles(
            slice2_env,
            ("prefetch_resp",),
            cycles=4,
        )
        held_handshakes = output_handshakes(held, "prefetch_resp")
        held_valids = output_valids(held, "prefetch_resp")
        full_count = slice2_env.probe_int(queue_count_probe)
        blocked = slice2_env.probe_int(block_probe)
        ut_check(
            "M-PREFETCH-RESP-BP",
            expected=[True, 1, 0, 1],
            actual=[
                full_count > 0,
                1 if held_valids else 0,
                len(held_handshakes),
                blocked,
            ],
        )

        delivered = 0

        def ten_deliveries(values):
            nonlocal delivered
            response = values["prefetch_resp"]
            if response["valid"] == 1 and response["ready"] == 1:
                delivered += 1
            return delivered >= 10

        released, saw_ten = await observe_until(
            slice2_env,
            ("prefetch_resp",),
            ten_deliveries,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive(
                "prefetch_resp",
                {"ready": 1},
            ),
        )
        quiet = await observe_cycles(
            slice2_env,
            ("prefetch_resp",),
            cycles=6,
        )
        delivered_handshakes = output_handshakes(
            released + quiet,
            "prefetch_resp",
        )
        ut_check(
            "M-PREFETCH-RESP-COUNT",
            expected=True,
            actual=saw_ten,
        )
        ut_check(
            "M-PREFETCH-RESP-COUNT",
            expected=10,
            actual=len(delivered_handshakes),
        )

        negative_payload = prefetch_request_bits(
            negative_prefetch_address,
            source=0x90,
            pf_source=0x10,
            cdp_pf_depth=1,
            need_t=0,
        )
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "prefetch_req", negative_payload)
        negative_prefetch_tx = await capture_held_tx()
        await complete_mshr(
            slice2_env,
            negative_prefetch_tx["txnID"],
            data=0x3000,
        )
        negative_prefetch_obs = await observe_cycles(
            slice2_env,
            ("prefetch_resp",),
            cycles=20,
        )
        negative_prefetch_count = len(
            output_valids(negative_prefetch_obs, "prefetch_resp")
        )

        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", negative_get.bits())
        negative_get_tx = await capture_held_tx()
        await complete_mshr(
            slice2_env,
            negative_get_tx["txnID"],
            data=0x4000,
        )
        negative_d_seen = 0

        def negative_get_done(values):
            nonlocal negative_d_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                negative_d_seen += 1
            return negative_d_seen >= 2

        negative_get_head, _ = await observe_until(
            slice2_env,
            ("in_d", "prefetch_resp"),
            negative_get_done,
            max_cycles=100,
        )
        negative_get_tail = await observe_cycles(
            slice2_env,
            ("in_d", "prefetch_resp"),
            cycles=8,
        )
        negative_get_observations = negative_get_head + negative_get_tail
        negative_get_prefetch_count = len(
            output_valids(
                negative_get_observations,
                "prefetch_resp",
            )
        )
        negative_get_d = output_handshakes(
            negative_get_observations,
            "in_d",
        )
        if negative_get_d:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": negative_get_d[0]["sink"]},
            )

        ut_check(
            "M-PREFETCH-RESP-NEG",
            expected=[0, 0],
            actual=[
                negative_prefetch_count,
                negative_get_prefetch_count,
            ],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-CDP-HIT-REFILL")
async def test_template_cdp_hit_refill(slice2_pin_env, ut_check):
    """Exercise CDP refill and hit triggers with an opcode negative control."""
    slice2_env = slice2_pin_env
    address = 0x0000_1234_5000
    first_data = 0x1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111
    second_data = 0x2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222
    line_data = (second_data << 256) | first_data
    fields = split_address(address)
    prefetch_payload = {
        "tag": (fields.tag << 2) | (fields.set_index >> 8),
        "set": (fields.set_index & 0xFF) << 2,
        "vaddr": address,
        "needT": 1,
        "source": 0x51,
        "pfSource": 0x10,
        "cdpPfDepth": 2,
    }
    cdp_channels = (
        "cdp_triggers",
        "prefetch_train",
        "l1_hint",
        "in_d",
        "out_tx_req",
    )

    def cdp_valids(observations):
        return output_valids(observations, "cdp_triggers")

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 1})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "prefetch_req", prefetch_payload)

        tx_head, saw_tx = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: (
                values["out_tx_req"]["valid"] == 1
                and values["out_tx_req"]["ready"] == 1
            ),
            max_cycles=80,
        )
        tx_handshakes = output_handshakes(tx_head, "out_tx_req")
        if not saw_tx or not tx_handshakes:
            raise TimeoutError("prefetch miss produced no tx_req handshake")
        txn_id = tx_handshakes[0]["txnID"]

        await complete_mshr(
            slice2_env,
            txn_id,
            data=first_data,
            second_data=second_data,
        )

        refill_cdp_seen = 0

        def refill_done(values):
            nonlocal refill_cdp_seen
            if values["cdp_triggers"]["valid"] == 1:
                refill_cdp_seen += 1
            return refill_cdp_seen >= 1

        refill_head, saw_refill = await observe_until(
            slice2_env,
            cdp_channels,
            refill_done,
            max_cycles=100,
        )
        refill_tail = await observe_cycles(slice2_env, cdp_channels, cycles=6)
        refill_observations = refill_head + refill_tail
        refill_cdp = cdp_valids(refill_observations)

        hit_request = ARequest(
            opcode=5,
            param=1,
            size=6,
            source=0x52,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", hit_request.bits())
        hit_head, _saw_hit = await observe_until(
            slice2_env,
            cdp_channels,
            lambda values: values["cdp_triggers"]["valid"] == 1,
            max_cycles=40,
        )
        hit_tail = await observe_cycles(slice2_env, cdp_channels, cycles=6)
        hit_observations = hit_head + hit_tail
        hit_cdp = cdp_valids(hit_observations)
        hit_tx = output_handshakes(hit_observations, "out_tx_req")

        negative_request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x53,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", negative_request.bits())
        negative_d_seen = 0

        def negative_done(values):
            nonlocal negative_d_seen
            if (
                values["in_d"]["valid"] == 1
                and values["in_d"]["ready"] == 1
            ):
                negative_d_seen += 1
            return negative_d_seen >= 2

        negative_head, _ = await observe_until(
            slice2_env,
            cdp_channels,
            negative_done,
            max_cycles=100,
        )
        negative_tail = await observe_cycles(slice2_env, cdp_channels, cycles=8)
        negative_observations = negative_head + negative_tail
        negative_cdp = cdp_valids(negative_observations)
        negative_tx = output_handshakes(negative_observations, "out_tx_req")
        negative_d = output_handshakes(negative_observations, "in_d")
        if negative_d:
            await send_valid_only(slice2_env, "in_e", {"sink": negative_d[0]["sink"]})

        refill_flags = [item["isHit"] for item in refill_cdp]
        refill_pairs = [(item["isHit"], item["data"]) for item in refill_cdp]
        hit_pairs = [(item["isHit"], item["data"]) for item in hit_cdp]
        ut_check("M-CDP-REFILL", expected=True, actual=saw_refill)
        ut_check(
            "M-CDP-REFILL",
            expected=[1, 0],
            actual=[len(refill_cdp), refill_flags[0] if refill_flags else None],
        )
        ut_check(
            "M-CDP-NEG",
            expected=[0, 0],
            actual=[len(negative_cdp), len(negative_tx)],
        )
        ut_check(
            "M-CDP-DATA",
            expected=[0],
            actual=[len(hit_tx)],
        )
        ut_check(
            "M-CDP-DATA",
            expected=[(0, line_data)],
            actual=refill_pairs,
        )
        ut_check(
            "M-CDP-DATA",
            expected=[(1, line_data)],
            actual=hit_pairs,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-B-RESP-ADDR-DATA")
async def test_template_b_resp_addr_data(slice2_pin_env, ut_check):
    """Trigger two B responses through refilled hits and compare address/alias."""
    slice2_env = slice2_pin_env
    cases = (
        (0x0000_1234_5000, 2, 0x21, 0x234),
        (0x0000_5678_9000, 1, 0x22, 0x235),
    )
    async with asyncio.timeout(120):
        await reset_dut(slice2_env)
        for address, alias, source, snoop_txnid in cases:
            await acquire_and_fill_line(
                slice2_env,
                address,
                source=source,
                alias=alias,
                data=0x1234 + alias,
            )
            fields = split_address(address)
            expected_address = (fields.tag << 16) | (fields.set_index << 6)
            expected_data = alias << 1

            slice2_env.drive("in_b", {"ready": 0})
            await send_valid_only(
                slice2_env,
                "out_rx_snp",
                {
                    "qos": 0,
                    "srcID": 0x155,
                    "txnID": snoop_txnid,
                    "fwdNID": 0x156,
                    "fwdTxnID": snoop_txnid + 1,
                    "opcode": 5,
                    "addr": address >> 3,
                    "ns": 0,
                    "doNotGoToSD": 0,
                    "retToSrc": 0,
                    "traceTag": 0,
                    "mpam_perfMonGroup": 0,
                    "mpam_partID": 0,
                    "mpam_mpamNS": 0,
                },
            )

            first_valid, found = await observe_until(
                slice2_env,
                ("in_b",),
                lambda values: values["in_b"]["valid"] == 1,
                max_cycles=80,
            )
            held_tail = await observe_cycles(slice2_env, ("in_b",), cycles=3)
            held = output_valids(first_valid + held_tail, "in_b")
            ut_check("M-B-BP", expected=True, actual=found)
            held_stable = [
                {
                    "address": item["address"],
                    "data": item["data"],
                    "ready": item["ready"],
                }
                for item in held
            ]
            ut_check(
                "M-B-BP",
                expected=[{"address": expected_address, "data": expected_data, "ready": 0}]
                * len(held_stable),
                actual=held_stable,
            )
            ut_check(
                "M-B-ADDR",
                expected=expected_address,
                actual=held[0]["address"] if held else None,
            )
            ut_check(
                "M-B-DATA",
                expected=expected_data,
                actual=held[0]["data"] if held else None,
            )

            release, saw_handshake = await observe_until(
                slice2_env,
                ("in_b",),
                lambda values: (
                    values["in_b"]["valid"] == 1 and values["in_b"]["ready"] == 1
                ),
                max_cycles=16,
                before_rising=lambda _index: slice2_env.drive("in_b", {"ready": 1}),
            )
            quiet = await observe_cycles(slice2_env, ("in_b",), cycles=6)
            handshakes = output_handshakes(release + quiet, "in_b")
            ut_check("M-B-COUNT", expected=True, actual=saw_handshake)
            ut_check("M-B-COUNT", expected=1, actual=len(handshakes))
            ut_check(
                "M-B-ADDR",
                expected=expected_address,
                actual=handshakes[0]["address"] if handshakes else None,
            )
            ut_check(
                "M-B-DATA",
                expected=expected_data,
                actual=handshakes[0]["data"] if handshakes else None,
            )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-D-RESP-BASIC")
async def test_template_d_resp_basic(slice2_pin_env, ut_check):
    """Produce two clean data-bearing D responses and hold/release backpressure."""
    slice2_env = slice2_pin_env
    requests = (
        (
            ARequest(opcode=4, param=1, size=6, source=0x21, address=0x0000_1234_5000),
            0x1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111,
            0x2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222,
        ),
        (
            ARequest(opcode=4, param=1, size=6, source=0x22, address=0x0000_5678_9000),
            0x3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333_3333,
            0x4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444_4444,
        ),
    )

    async def send_miss_and_capture_tx(request: ARequest) -> int:
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        for _ in range(64):
            await FallingEdge(slice2_env.clock)
            tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
            if tx["valid"] == 1:
                slice2_env.drive("out_tx_req", {"ready": 1})
                await RisingEdge(slice2_env.clock)
                return tx["txnID"]
            await RisingEdge(slice2_env.clock)
        raise TimeoutError("A GET miss produced no tx_req handshake")

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        slice2_env.drive("in_d", {"ready": 0})
        txn_ids = []
        for request, data0, data1 in requests:
            txn_id = await send_miss_and_capture_tx(request)
            txn_ids.append((txn_id, data0, data1))
        for txn_id, data0, data1 in txn_ids:
            await complete_mshr(
                slice2_env,
                txn_id,
                data=data0,
                second_data=data1,
            )

        held = await observe_cycles(slice2_env, ("in_d",), cycles=4)
        held_valids = output_valids(held, "in_d")
        ut_check("M-D-HANDSHAKE", expected=True, actual=bool(held_valids))
        if held_valids:
            stable = [
                {
                    key: item[key]
                    for key in (
                        "opcode",
                        "param",
                        "source",
                        "sink",
                        "denied",
                        "echo_isKeyword",
                        "data",
                        "corrupt",
                    )
                }
                for item in held_valids
            ]
            ut_check(
                "M-D-HANDSHAKE",
                expected=[stable[0]] * len(stable),
                actual=stable,
            )

        seen = 0

        def four_handshakes(values):
            nonlocal seen
            if values["in_d"]["valid"] == 1 and values["in_d"]["ready"] == 1:
                seen += 1
            return seen >= 4

        released, saw_four = await observe_until(
            slice2_env,
            ("in_d",),
            four_handshakes,
            max_cycles=80,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=6)
        handshakes = output_handshakes(released + quiet, "in_d")
        ut_check("M-D-COUNT", expected=True, actual=saw_four)
        ut_check("M-D-COUNT", expected=4, actual=len(handshakes))
        expected_by_source = {
            request.source: [data0, data1] for request, data0, data1 in requests
        }
        actual_by_source: dict[int, list[int]] = {}
        for item in handshakes:
            actual_by_source.setdefault(item["source"], []).append(item["data"])
        ut_check(
            "M-D-SOURCE",
            expected={source: 2 for source in expected_by_source},
            actual={source: len(values) for source, values in actual_by_source.items()},
        )
        ut_check(
            "M-D-DATA",
            expected=expected_by_source,
            actual=actual_by_source,
        )
        ut_check(
            "M-D-ERROR",
            expected=[(0, 0)] * len(handshakes),
            actual=[(item["corrupt"], item["denied"]) for item in handshakes],
        )

        if handshakes:
            await send_valid_only(slice2_env, "in_e", {"sink": handshakes[0]["sink"]})
            post_e = await observe_cycles(slice2_env, ("in_d",), cycles=4)
            ut_check(
                "M-D-COUNT",
                expected=0,
                actual=len(output_handshakes(post_e, "in_d")),
            )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-E-ACK-NO-SPURIOUS")
async def test_template_e_ack_no_spurious(slice2_pin_env, ut_check):
    """Send matched and unpaired E pulses without creating D side effects."""
    slice2_env = slice2_pin_env
    first = ARequest(opcode=4, param=1, size=6, source=0x31, address=0x0000_1111_0000)
    second = ARequest(opcode=4, param=1, size=6, source=0x32, address=0x0000_2222_0000)
    first_data = (
        0x5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555_5555,
        0x6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666_6666,
    )
    second_data = (
        0x7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777_7777,
        0x8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888_8888,
    )

    async def send_miss(request: ARequest) -> int:
        slice2_env.drive("out_tx_req", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        for _ in range(64):
            await FallingEdge(slice2_env.clock)
            tx = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
            if tx["valid"] == 1:
                slice2_env.drive("out_tx_req", {"ready": 1})
                await RisingEdge(slice2_env.clock)
                return tx["txnID"]
            await RisingEdge(slice2_env.clock)
        raise TimeoutError("GET miss produced no tx_req")

    async def collect_response(
        expected_source: int,
        expected_data: tuple[int, int],
    ) -> list[dict[str, int]]:
        count = 0

        def done(values):
            nonlocal count
            if values["in_d"]["valid"] == 1 and values["in_d"]["ready"] == 1:
                count += 1
            return count >= 2

        observations, saw_two = await observe_until(
            slice2_env,
            ("in_d",),
            done,
            max_cycles=80,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        handshakes = output_handshakes(observations, "in_d")
        ut_check("M-E-NO-SPURIOUS", expected=True, actual=saw_two)
        ut_check(
            "M-E-NO-SPURIOUS",
            expected=expected_source,
            actual=handshakes[0]["source"] if handshakes else None,
        )
        ut_check(
            "M-E-NO-SPURIOUS",
            expected=list(expected_data),
            actual=[item["data"] for item in handshakes],
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_d", {"ready": 0})
        return handshakes

    async with asyncio.timeout(180):
        await reset_dut(slice2_env)
        slice2_env.drive("in_d", {"ready": 0})
        txn_first = await send_miss(first)
        txn_second = await send_miss(second)

        await complete_mshr(
            slice2_env,
            txn_first,
            data=first_data[0],
            second_data=first_data[1],
        )
        first_handshakes = await collect_response(first.source, first_data)
        allocated_sink = first_handshakes[0]["sink"]

        await send_valid_only(slice2_env, "in_e", {"sink": allocated_sink})
        await send_valid_only(slice2_env, "in_e", {"sink": allocated_sink ^ 1})
        post_e = await observe_cycles(slice2_env, ("in_d",), cycles=4)
        ut_check(
            "M-E-NO-SPURIOUS",
            expected=0,
            actual=sum(
                1
                for obs in post_e
                if obs.channels["in_d"]["valid"] == 1
            ),
        )

        await complete_mshr(
            slice2_env,
            txn_second,
            data=second_data[0],
            second_data=second_data[1],
        )
        await collect_response(second.source, second_data)
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=4)
        ut_check(
            "M-E-NO-SPURIOUS",
            expected=0,
            actual=sum(
                1
                for obs in quiet
                if obs.channels["in_d"]["valid"] == 1
            ),
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-TX-REQ-MISS-BACKPRESSURE")
async def test_template_tx_req_miss_backpressure(slice2_pin_env, ut_check):
    """Hold two miss requests behind tx_req backpressure, then release both."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x71,
            address=0x0000_1234_5000,
        ),
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x72,
            address=0x0000_5678_9000,
        ),
    )

    def expected_tx_address(address: int) -> int:
        return (address & ~0xC0) | (2 << 6)

    def stable_tx(item: dict[str, int]) -> tuple[int, ...]:
        return (
            item["valid"],
            item["addr"],
            item["txnID"],
            item["returnTxnID"],
            item["opcode"],
            item["order"],
            item["pCrdType"],
        )

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        for request in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())

        _, saw_first = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        held = await observe_cycles(slice2_env, ("out_tx_req",), cycles=4)
        held_valids = output_valids(held, "out_tx_req")
        held_stable = [stable_tx(item) for item in held_valids]

        handshake_count = 0

        def two_tx(values: dict[str, dict[str, int]]) -> bool:
            nonlocal handshake_count
            tx = values["out_tx_req"]
            if tx["valid"] == 1 and tx["ready"] == 1:
                handshake_count += 1
            return handshake_count >= 2

        released, saw_two = await observe_until(
            slice2_env,
            ("out_tx_req",),
            two_tx,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("out_tx_req", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("out_tx_req",), cycles=6)
        handshakes = output_handshakes(released + quiet, "out_tx_req")
        extra_handshakes = output_handshakes(quiet, "out_tx_req")

        ut_check(
            "M-TXREQ-HANDSHAKE",
            expected={"first_valid": True, "second_handshake": True},
            actual={"first_valid": saw_first, "second_handshake": saw_two},
        )
        ut_check(
            "M-TXREQ-HANDSHAKE",
            expected=2,
            actual=len(handshakes),
        )
        ut_check(
            "M-TXREQ-ADDR",
            expected=sorted(
                expected_tx_address(request.address) for request in requests
            ),
            actual=sorted(item["addr"] for item in handshakes),
        )
        ut_check(
            "M-TXREQ-ADDR",
            expected=2,
            actual=len({item["txnID"] for item in handshakes}),
        )
        ut_check(
            "M-TXREQ-BP",
            expected={"observed": True, "stable": True},
            actual={
                "observed": bool(held_valids),
                "stable": bool(held_stable)
                and all(item == held_stable[0] for item in held_stable),
            },
        )
        ut_check(
            "M-TXREQ-COUNT",
            expected={"handshakes": 2, "after_quiet_window": 0},
            actual={
                "handshakes": len(handshakes),
                "after_quiet_window": len(extra_handshakes),
            },
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-TX-RSP-HANDSHAKE")
async def test_template_tx_rsp_handshake(slice2_pin_env, ut_check):
    """Generate two MSHR responses, hold tx_rsp low, then release both."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x73,
            address=0x0000_1234_5000,
        ),
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x74,
            address=0x0000_5678_9000,
        ),
    )
    data = (
        0x1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111_1111,
        0x2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222_2222,
    )

    def stable_rsp(item: dict[str, int]) -> tuple[int, ...]:
        return (
            item["valid"],
            item["tgtID"],
            item["txnID"],
            item["opcode"],
            item["respErr"],
            item["resp"],
            item["fwdState"],
            item["cBusy"],
            item["dbID"],
            item["pCrdType"],
            item["tagOp"],
            item["traceTag"],
        )

    async with asyncio.timeout(400):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 1})
        slice2_env.drive("out_tx_rsp", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        slice2_env.drive("l1_hint", {"ready": 1})
        slice2_env.drive("prefetch_resp", {"ready": 1})

        txn_ids: list[int] = []
        for request in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())
            tx_obs, _ = await observe_until(
                slice2_env,
                ("out_tx_req",),
                lambda values: (
                    values["out_tx_req"]["valid"] == 1
                    and values["out_tx_req"]["ready"] == 1
                ),
                max_cycles=80,
            )
            tx_handshakes = output_handshakes(tx_obs, "out_tx_req")
            if not tx_handshakes:
                ut_check("M-TXRSP-HANDSHAKE", expected=True, actual=False)
                return
            txn_ids.append(tx_handshakes[0]["txnID"])

        for txn_id, value in zip(txn_ids, data):
            await complete_mshr(
                slice2_env,
                txn_id,
                data=value,
                second_data=value,
            )

        _, saw_first = await observe_until(
            slice2_env,
            ("out_tx_rsp",),
            lambda values: values["out_tx_rsp"]["valid"] == 1,
            max_cycles=120,
        )
        held = await observe_cycles(slice2_env, ("out_tx_rsp",), cycles=4)
        held_valids = output_valids(held, "out_tx_rsp")
        held_stable = [stable_rsp(item) for item in held_valids]

        rsp_seen = 0

        def two_rsp(values: dict[str, dict[str, int]]) -> bool:
            nonlocal rsp_seen
            response = values["out_tx_rsp"]
            if response["valid"] == 1 and response["ready"] == 1:
                rsp_seen += 1
            return rsp_seen >= 2

        released, saw_two = await observe_until(
            slice2_env,
            ("out_tx_rsp",),
            two_rsp,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("out_tx_rsp", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("out_tx_rsp",), cycles=6)
        handshakes = output_handshakes(released + quiet, "out_tx_rsp")
        extra_handshakes = output_handshakes(quiet, "out_tx_rsp")
        expected_ids = sorted(
            (
                0x120 + (txn_id & 0xFF),
                0x440 + (txn_id & 0xFF),
            )
            for txn_id in txn_ids
        )

        ut_check(
            "M-TXRSP-HANDSHAKE",
            expected={"first_valid": True, "second_handshake": True},
            actual={"first_valid": saw_first, "second_handshake": saw_two},
        )
        ut_check(
            "M-TXRSP-HANDSHAKE",
            expected=2,
            actual=len(handshakes),
        )
        ut_check(
            "M-TXRSP-ID",
            expected=expected_ids,
            actual=sorted(
                (item["tgtID"], item["txnID"]) for item in handshakes
            ),
        )
        ut_check(
            "M-TXRSP-BP",
            expected={"observed": True, "stable": True},
            actual={
                "observed": bool(held_valids),
                "stable": bool(held_stable)
                and all(item == held_stable[0] for item in held_stable),
            },
        )
        ut_check(
            "M-TXRSP-COUNT",
            expected={"handshakes": 2, "after_quiet_window": 0},
            actual={
                "handshakes": len(handshakes),
                "after_quiet_window": len(extra_handshakes),
            },
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-TX-DAT-MULTIBEAT")
async def test_template_tx_dat_multibeat(slice2_pin_env, ut_check):
    """Return two data beats for a matched snoop under tx_dat backpressure."""
    slice2_env = slice2_pin_env
    address = 0x0000_1234_5000
    low_data = 0x1111_2222_3333_4444_5555_6666_7777_8888_9999_AAAA_BBBB_CCCC_DDDD_EEEE_FFFF_0001
    high_data = 0xF0F0_0F0F_AAAA_5555_1234_5678_9ABC_DEF0_0FED_CBA9_8765_4321_DEAD_BEEF_CAFE_BABE
    snoop_src = 0x155
    snoop_txn = 0x321

    async def capture_fill_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            ut_check("M-TXDAT-HANDSHAKE", expected=True, actual=False)
            raise AssertionError("fill request produced no tx_req")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = (await sample_after_comb(slice2_env, "out_tx_req"))["out_tx_req"]
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot

    def stable_dat(item: dict[str, int]) -> tuple[int, ...]:
        return (
            item["valid"],
            item["tgtID"],
            item["txnID"],
            item["homeNID"],
            item["opcode"],
            item["respErr"],
            item["resp"],
            item["dataSource"],
            item["dataID"],
            item["be"],
            item["data"],
            item["poison"],
        )

    async def complete_dirty_fill(txn_id: int) -> None:
        mshr_id = txn_id & 0xFF

        async def inject_data(data_id: int, beat: int) -> None:
            await send_valid_only(
                slice2_env,
                "out_rx_dat",
                {
                    "txnID": txn_id,
                    "homeNID": 0x120 + mshr_id,
                    "opcode": 4,
                    "respErr": 0,
                    "resp": 6,
                    "dbID": 0x440 + mshr_id,
                    "dataID": data_id,
                    "traceTag": 0,
                    "data": beat,
                    "dataCheck": expected_rx_data_check(beat),
                    "poison": 0,
                },
            )

        await inject_data(0, low_data)
        await send_valid_only(
            slice2_env,
            "out_rx_rsp",
            {
                "srcID": 0x120 + mshr_id,
                "txnID": txn_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        await inject_data(2, high_data)

        d_seen = 0

        def two_d(values: dict[str, dict[str, int]]) -> bool:
            nonlocal d_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                d_seen += 1
            return d_seen >= 2

        d_obs, _ = await observe_until(
            slice2_env,
            ("in_d",),
            two_d,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("in_d", {"ready": 1}),
        )
        for sink in sorted(
            {item["sink"] for item in output_handshakes(d_obs, "in_d")}
        ):
            await send_valid_only(slice2_env, "in_e", {"sink": sink})
        for _ in range(3):
            await RisingEdge(slice2_env.clock)

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("out_tx_dat", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        slice2_env.drive("in_b", {"ready": 1})

        fill_request = ARequest(
            opcode=6,
            param=0,
            size=6,
            source=0x51,
            address=address,
        )
        await offer_until_ready(slice2_env, "in_a", fill_request.bits())
        fill_tx = await capture_fill_tx()
        await complete_dirty_fill(fill_tx["txnID"])

        snoop_payload = {
            "qos": 0,
            "srcID": snoop_src,
            "txnID": snoop_txn,
            "fwdNID": 0x156,
            "fwdTxnID": 0x322,
            "opcode": 5,
            "addr": address >> 3,
            "ns": 0,
            "doNotGoToSD": 0,
            "retToSrc": 1,
            "traceTag": 0,
            "mpam_perfMonGroup": 0,
            "mpam_partID": 0,
            "mpam_mpamNS": 0,
        }
        await offer_until_ready(
            slice2_env,
            "out_rx_snp",
            snoop_payload,
            max_cycles=80,
        )
        b_obs, saw_b = await observe_until(
            slice2_env,
            ("in_b",),
            lambda values: (
                values["in_b"]["valid"] == 1
                and values["in_b"]["ready"] == 1
            ),
            max_cycles=120,
        )
        ut_check(
            "M-TXDAT-HANDSHAKE",
            expected=True,
            actual=saw_b,
        )

        for beat in (low_data, high_data):
            await send_beat(
                slice2_env,
                "in_c",
                {
                    "opcode": 5,
                    "param": 0,
                    "size": 6,
                    "source": 0x55,
                    "address": address,
                    "data": beat,
                    "corrupt": 0,
                },
                max_cycles=80,
            )

        _, saw_dat = await observe_until(
            slice2_env,
            ("out_tx_dat",),
            lambda values: values["out_tx_dat"]["valid"] == 1,
            max_cycles=120,
        )
        held = await observe_cycles(slice2_env, ("out_tx_dat",), cycles=4)
        held_valids = output_valids(held, "out_tx_dat")
        held_stable = [stable_dat(item) for item in held_valids]

        dat_seen = 0

        def two_dat(values: dict[str, dict[str, int]]) -> bool:
            nonlocal dat_seen
            data_item = values["out_tx_dat"]
            if data_item["valid"] == 1 and data_item["ready"] == 1:
                dat_seen += 1
            return dat_seen >= 2

        released, saw_two = await observe_until(
            slice2_env,
            ("out_tx_dat",),
            two_dat,
            max_cycles=120,
            before_rising=lambda _index: slice2_env.drive("out_tx_dat", {"ready": 1}),
        )
        quiet = await observe_cycles(slice2_env, ("out_tx_dat",), cycles=6)
        handshakes = output_handshakes(released + quiet, "out_tx_dat")
        extra_handshakes = output_handshakes(quiet, "out_tx_dat")

        ut_check(
            "M-TXDAT-HANDSHAKE",
            expected=2,
            actual=len(handshakes),
        )
        ut_check(
            "M-TXDAT-DATA",
            expected=[
                {"data": low_data, "be": 0xFFFF_FFFF, "poison": 0},
                {"data": high_data, "be": 0xFFFF_FFFF, "poison": 0},
            ],
            actual=[
                {
                    "data": item["data"],
                    "be": item["be"],
                    "poison": item["poison"],
                }
                for item in handshakes
            ],
        )
        ut_check(
            "M-TXDAT-BP",
            expected={"observed": True, "stable": True},
            actual={
                "observed": bool(held_valids),
                "stable": bool(held_stable)
                and all(item == held_stable[0] for item in held_stable),
            },
        )
        ut_check(
            "M-TXDAT-COUNT",
            expected={
                "saw_data": True,
                "handshakes": 2,
                "after_quiet_window": 0,
                "identity_pairs": [[snoop_src, snoop_txn], [snoop_src, snoop_txn]],
            },
            actual={
                "saw_data": saw_dat,
                "handshakes": len(handshakes),
                "after_quiet_window": len(extra_handshakes),
                "identity_pairs": [
                    [item["tgtID"], item["txnID"]] for item in handshakes
                ],
            },
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-RX-RSP-MATCH")
async def test_template_rx_rsp_match(slice2_pin_env, ut_check):
    """Match one rx_rsp to its MSHR and verify one-pulse field propagation."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x61,
            address=0x0000_1234_5000,
        ),
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x62,
            address=0x0000_5678_9000,
        ),
    )
    first_data = 0x1234_5678
    second_data = 0x9ABC_DEF0
    rxrsp_prefix = "Slice_2Dut_top.Slice_2.rxrsp."

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async def send_dat(txn_id: int, data_id: int, data: int) -> None:
        mshr_id = txn_id & 0xFF
        await send_valid_only(
            slice2_env,
            "out_rx_dat",
            {
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": data_id,
                "traceTag": 0,
                "data": data,
                "dataCheck": expected_rx_data_check(data),
                "poison": 0,
            },
        )

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})

        tx_records = []
        for request in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())
            tx_records.append(await capture_held_tx())

        first_txn = tx_records[0]["txnID"]
        second_txn = tx_records[1]["txnID"]
        first_mshr = first_txn & 0xFF
        second_mshr = second_txn & 0xFF

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "out_rx_rsp",
            {
                "valid": 1,
                "srcID": 0x345,
                "txnID": 0x0FFE,
                "opcode": 0x0A,
                "respErr": 0,
                "resp": 3,
                "dbID": 0x678,
                "pCrdType": 0x9,
                "traceTag": 1,
            },
        )
        await CombStable()
        rxrsp_probe = {
            "valid": slice2_env.probe_int(rxrsp_prefix + "io_in_valid"),
            "mshrId": slice2_env.probe_int(rxrsp_prefix + "io_in_mshrId"),
            "chiOpcode": slice2_env.probe_int(
                rxrsp_prefix + "io_in_respInfo_chiOpcode"
            ),
            "srcID": slice2_env.probe_int(rxrsp_prefix + "io_in_respInfo_srcID"),
            "dbID": slice2_env.probe_int(rxrsp_prefix + "io_in_respInfo_dbID"),
            "resp": slice2_env.probe_int(rxrsp_prefix + "io_in_respInfo_resp"),
            "pCrdType": slice2_env.probe_int(
                rxrsp_prefix + "io_in_respInfo_pCrdType"
            ),
            "respErr": slice2_env.probe_int(
                rxrsp_prefix + "io_in_respInfo_respErr"
            ),
            "traceTag": slice2_env.probe_int(
                rxrsp_prefix + "io_in_respInfo_traceTag"
            ),
        }
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_rx_rsp", {"valid": 0})

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "out_rx_rsp",
            {
                "valid": 1,
                "srcID": 0x120 + first_mshr,
                "txnID": first_txn,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + first_mshr,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        await CombStable()
        matching_rxrsp_valid = slice2_env.probe_int(
            rxrsp_prefix + "io_in_valid"
        )
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_rx_rsp", {"valid": 0})

        ut_check(
            "M-RXRSP-OPCODE",
            expected={
                "valid": 1,
                "mshrId": 0xFE,
                "chiOpcode": 0x0A,
                "srcID": 0x345,
                "dbID": 0x678,
                "resp": 3,
                "pCrdType": 0x9,
                "respErr": 0,
                "traceTag": 1,
            },
            actual=rxrsp_probe,
        )

        await send_dat(first_txn, 0, first_data)
        await send_dat(first_txn, 2, second_data)
        first_seen = 0

        def first_two(values):
            nonlocal first_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                first_seen += 1
            return first_seen >= 2

        first_obs, _ = await observe_until(
            slice2_env,
            ("in_d",),
            first_two,
            max_cycles=100,
        )
        first_handshakes = output_handshakes(first_obs, "in_d")
        if first_handshakes:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": first_handshakes[0]["sink"]},
            )

        second_still_active = slice2_env.probe_int(
            "Slice_2Dut_top.Slice_2.mshrCtl."
            f"mshrs_{second_mshr}.io_status_valid"
        )
        second_response = await complete_and_drain_mshr(
            slice2_env,
            second_txn,
            source=requests[1].source,
            data=0xABCD,
        )

        ut_check(
            "M-RXRSP-MATCH",
            expected=[0x61, 0x61],
            actual=[item["source"] for item in first_handshakes],
        )
        ut_check(
            "M-RXRSP-MATCH",
            expected=1,
            actual=second_still_active,
        )
        ut_check(
            "M-RXRSP-MATCH",
            expected=[0x62, 0x62],
            actual=[item["source"] for item in second_response],
        )
        ut_check(
            "M-RXRSP-NO-READY",
            expected=[1, 2],
            actual=[matching_rxrsp_valid, len(first_handshakes)],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-RX-DAT-MULTIBEAT")
async def test_template_rx_dat_multibeat(slice2_pin_env, ut_check):
    """Inject first, middle, and last beats and compare RXDAT events and D data."""
    slice2_env = slice2_pin_env
    request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x71,
        address=0x0000_1234_5000,
    )
    first_data = 0x1111_2222
    middle_data = 0x3333_4444
    last_data = 0x5555_6666
    rxdat_prefix = "Slice_2Dut_top.Slice_2.rxdat."

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async def drive_dat_and_probe(
        txn_id: int,
        data_id: int,
        data: int,
        *,
        opcode: int = 4,
    ) -> dict[str, int]:
        mshr_id = txn_id & 0xFF
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "out_rx_dat",
            {
                "valid": 1,
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": opcode,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": data_id,
                "traceTag": 0,
                "data": data,
                "dataCheck": expected_rx_data_check(data),
                "poison": 0,
            },
        )
        await CombStable()
        probe = {
            "in_valid": slice2_env.probe_int(rxdat_prefix + "io_in_valid"),
            "last": slice2_env.probe_int(rxdat_prefix + "io_in_respInfo_last"),
            "refill_write": slice2_env.probe_int(
                rxdat_prefix + "io_refillBufWrite_valid"
            ),
            "beatMask": slice2_env.probe_int(
                rxdat_prefix + "io_refillBufWrite_bits_beatMask"
            ),
        }
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_rx_dat", {"valid": 0})
        return probe

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        tx_record = await capture_held_tx()
        txn_id = tx_record["txnID"]
        mshr_id = txn_id & 0xFF

        first_probe = await drive_dat_and_probe(txn_id, 0, first_data)
        middle_probe = await drive_dat_and_probe(
            txn_id,
            1,
            middle_data,
        )
        await send_valid_only(
            slice2_env,
            "out_rx_rsp",
            {
                "srcID": 0x120 + mshr_id,
                "txnID": txn_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        last_probe = await drive_dat_and_probe(
            txn_id,
            2,
            last_data,
            opcode=4,
        )

        d_seen = 0

        def two_d(values):
            nonlocal d_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                d_seen += 1
            return d_seen >= 2

        d_obs, _ = await observe_until(
            slice2_env,
            ("in_d",),
            two_d,
            max_cycles=100,
        )
        d_handshakes = output_handshakes(d_obs, "in_d")
        if d_handshakes:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": d_handshakes[0]["sink"]},
            )

        ut_check(
            "M-RXDAT-FIRST-LAST",
            expected=[
                {"in_valid": 1, "last": 0, "beatMask": 1},
                {"in_valid": 1, "last": 1, "beatMask": 2},
            ],
            actual=[
                {
                    "in_valid": first_probe["in_valid"],
                    "last": first_probe["last"],
                    "beatMask": first_probe["beatMask"],
                },
                {
                    "in_valid": last_probe["in_valid"],
                    "last": last_probe["last"],
                    "beatMask": last_probe["beatMask"],
                },
            ],
        )
        ut_check(
            "M-RXDAT-MIDDLE",
            expected={
                "in_valid": 0,
                "last": 0,
                "refill_write": 1,
                "beatMask": 0,
            },
            actual=middle_probe,
        )
        ut_check(
            "M-RXDAT-DATA",
            expected=[first_data, last_data],
            actual=[item["data"] for item in d_handshakes],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-RX-DAT-ERROR")
async def test_template_rx_dat_error(slice2_pin_env, ut_check):
    """Propagate clean, respErr, and poison cases into their D responses."""
    slice2_env = slice2_pin_env
    cases = (
        {
            "name": "clean",
            "source": 0x71,
            "address": 0x0000_1234_5000,
            "first_resp_err": 0,
            "second_resp_err": 0,
            "first_poison": 0,
            "second_poison": 0,
        },
        {
            "name": "respErr",
            "source": 0x72,
            "address": 0x0000_5678_9000,
            "first_resp_err": 2,
            "second_resp_err": 0,
            "first_poison": 0,
            "second_poison": 0,
        },
        {
            "name": "poison",
            "source": 0x73,
            "address": 0x0000_9ABC_D000,
            "first_resp_err": 0,
            "second_resp_err": 0,
            "first_poison": 0,
            "second_poison": 1,
        },
    )

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async def send_dat(
        txn_id: int,
        data_id: int,
        data: int,
        *,
        resp_err: int,
        poison: int,
    ) -> None:
        mshr_id = txn_id & 0xFF
        await send_valid_only(
            slice2_env,
            "out_rx_dat",
            {
                "txnID": txn_id,
                "homeNID": 0x120 + mshr_id,
                "opcode": 4,
                "respErr": resp_err,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "dataID": data_id,
                "traceTag": 0,
                "data": data,
                "dataCheck": expected_rx_data_check(data),
                "poison": poison,
            },
        )

    async def run_case(case: dict[str, int | str]):
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=int(case["source"]),
            address=int(case["address"]),
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())
        tx_record = await capture_held_tx()
        txn_id = tx_record["txnID"]
        mshr_id = txn_id & 0xFF
        await send_dat(
            txn_id,
            0,
            0x1111_0000 + int(case["source"]),
            resp_err=int(case["first_resp_err"]),
            poison=int(case["first_poison"]),
        )
        await send_valid_only(
            slice2_env,
            "out_rx_rsp",
            {
                "srcID": 0x120 + mshr_id,
                "txnID": txn_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + mshr_id,
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        await send_dat(
            txn_id,
            2,
            0x2222_0000 + int(case["source"]),
            resp_err=int(case["second_resp_err"]),
            poison=int(case["second_poison"]),
        )
        seen = 0

        def two_d(values):
            nonlocal seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                seen += 1
            return seen >= 2

        observations, _ = await observe_until(
            slice2_env,
            ("in_d",),
            two_d,
            max_cycles=100,
        )
        responses = output_handshakes(observations, "in_d")
        if responses:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": responses[0]["sink"]},
            )
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=4)
        return (
            [item["corrupt"] for item in responses],
            [item["source"] for item in responses],
            len(output_handshakes(quiet, "in_d")),
        )

    async with asyncio.timeout(900):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        results = {}
        for case in cases:
            results[str(case["name"])] = await run_case(case)

    clean_corrupt, clean_source, clean_extra = results["clean"]
    resp_corrupt, resp_source, resp_extra = results["respErr"]
    poison_corrupt, poison_source, poison_extra = results["poison"]

    ut_check(
        "M-RXDAT-CLEAN",
        expected=[0, 0],
        actual=clean_corrupt,
    )
    ut_check(
        "M-RXDAT-RESPERR",
        expected=[1, 1],
        actual=resp_corrupt,
    )
    ut_check(
        "M-RXDAT-POISON",
        expected=[1, 1],
        actual=poison_corrupt,
    )
    ut_check(
        "M-RXDAT-ERR-ONCE",
        expected=[0, 0],
        actual=[resp_extra, poison_extra],
    )
    ut_check(
        "M-RXDAT-ERR-ONCE",
        expected=[
            [cases[1]["source"], cases[1]["source"]],
            [cases[2]["source"], cases[2]["source"]],
        ],
        actual=[resp_source, poison_source],
    )
    ut_check(
        "M-RXDAT-CLEAN",
        expected=[cases[0]["source"], cases[0]["source"]],
        actual=clean_source,
    )
    ut_check(
        "M-RXDAT-CLEAN",
        expected=0,
        actual=clean_extra,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-RX-SNP-HANDSHAKE")
async def test_template_rx_snp_handshake(slice2_pin_env, ut_check):
    """Fill the snoop queue behind a C blocker and verify stalled recovery."""
    slice2_env = slice2_pin_env
    active_request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x71,
        address=0x0000_1234_5000,
    )

    def snoop_payload(address: int, txn_id: int, opcode: int):
        return {
            "qos": 0,
            "srcID": 0x155,
            "txnID": txn_id,
            "fwdNID": 0x156,
            "fwdTxnID": txn_id + 1,
            "opcode": opcode,
            "addr": address >> 3,
            "ns": 0,
            "doNotGoToSD": 0,
            "retToSrc": 0,
            "traceTag": 0,
            "mpam_perfMonGroup": 0,
            "mpam_partID": 0,
            "mpam_mpamNS": 0,
        }

    snoops = tuple(
        snoop_payload(active_request.address, 0x300 + index, index)
        for index in range(4)
    )

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 0})
        await offer_until_ready(slice2_env, "in_a", active_request.bits())
        active_tx = await capture_held_tx()
        await complete_mshr(
            slice2_env,
            active_tx["txnID"],
            data=0x1234_5678,
        )
        _, d_pending = await observe_until(
            slice2_env,
            ("in_d",),
            lambda values: values["in_d"]["valid"] == 1,
            max_cycles=80,
        )
        if not d_pending:
            raise TimeoutError("completed miss produced no pending D response")

        def snoop_ready() -> int:
            return slice2_env.sample("out_rx_snp").channel("out_rx_snp")["ready"]

        snoop_handshake_delays: list[int] = []
        for snoop in snoops:
            await FallingEdge(slice2_env.clock)
            slice2_env.drive("out_rx_snp", {"valid": 1, **snoop})
            delay = 0
            while True:
                await CombStable()
                ready = snoop_ready()
                await RisingEdge(slice2_env.clock)
                if ready == 1:
                    break
                delay += 1
                await FallingEdge(slice2_env.clock)
            snoop_handshake_delays.append(delay)
            slice2_env.drive("out_rx_snp", {"valid": 0})

    pre_backpressure_ready = [
        int(delay == 0) for delay in snoop_handshake_delays[:3]
    ]
    backpressured = snoop_handshake_delays[3] > 0
    ut_check(
        "M-RXSNP-HANDSHAKE",
        expected={
            "accepted_transactions": 4,
            "accepted_without_wait": [1, 1, 1],
            "stalled_payload_accepted_after_ready": 1,
        },
        actual={
            "accepted_transactions": len(snoop_handshake_delays),
            "accepted_without_wait": pre_backpressure_ready,
            "stalled_payload_accepted_after_ready": int(backpressured),
        },
    )
    ut_check(
        "M-RXSNP-BACKPRESSURE",
        expected={"ready_low_observed": True, "recovered_handshake": 1},
        actual={
            "ready_low_observed": backpressured,
            "recovered_handshake": int(len(snoop_handshake_delays) == 4),
        },
    )


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "The candidate RetryAck encoding and credit timing are not independently "
        "specified; this test checks query ownership and grant-gated tx issuance."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-PCRD-QUERY-GRANT",
)
@pytest.mark.scenario("SC-PCRD-QUERY-GRANT")
async def test_template_pcrd_query_grant(slice2_pin_env, ut_check):
    """Check two MSHR credit queries and grant-gated tx_req reissues."""
    slice2_env = slice2_pin_env
    requests = (
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x71,
            address=0x0000_1234_5000,
        ),
        ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x72,
            address=0x0000_5678_9000,
        ),
    )
    p_crd_types = (5, 6)
    credit_channels = tuple(f"pCrd_{index}" for index in range(16))
    observed_channels = credit_channels + ("out_tx_req", "in_d")
    mismatches: list[Exception] = []

    def record_check(cell: str, *, expected, actual) -> None:
        try:
            ut_check(cell, expected=expected, actual=actual)
        except Exception as error:
            mismatches.append(error)

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    def active_ports(observation) -> list[int]:
        return [
            index
            for index in range(16)
            if observation.channels[f"pCrd_{index}"]["query_valid"] == 1
        ]

    async with asyncio.timeout(900):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})

        initial_tx = []
        for request in requests:
            await offer_until_ready(slice2_env, "in_a", request.bits())
            initial_tx.append(await capture_held_tx())

        slice2_env.drive("out_tx_req", {"ready": 1})
        for tx_record, p_crd_type in zip(initial_tx, p_crd_types):
            await send_retry_response(slice2_env, tx_record["txnID"], p_crd_type)

        expected_ports = sorted(tx["txnID"] & 0xFF for tx in initial_tx)
        query_head, saw_both = await observe_until(
            slice2_env,
            observed_channels,
            lambda values: all(
                values[f"pCrd_{port}"]["query_valid"] == 1
                for port in expected_ports
            ),
            max_cycles=100,
        )
        if not saw_both:
            raise TimeoutError("both retry requests did not query pCrd")

        query_observation = query_head[-1]
        query_port_records = {}
        for port in expected_ports:
            snapshot = query_observation.channels[f"pCrd_{port}"]
            query_port_records[port] = {
                "pCrdType": snapshot["query_pCrdType"],
                "srcID": snapshot["query_srcID"],
            }

        expected_query = {
            tx["txnID"] & 0xFF: {
                "pCrdType": p_crd_type,
                "srcID": 0x120 + (tx["txnID"] & 0xFF),
            }
            for tx, p_crd_type in zip(initial_tx, p_crd_types)
        }

        pre_grant = await observe_cycles(
            slice2_env,
            observed_channels,
            cycles=6,
        )
        pre_grant_tx = output_handshakes(pre_grant, "out_tx_req")

        first_port = expected_ports[0]
        second_port = expected_ports[1]
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{first_port}", {"grant": 1})
        first_head, saw_first = await observe_until(
            slice2_env,
            observed_channels,
            lambda values: (
                values["out_tx_req"]["valid"] == 1
                and values["out_tx_req"]["ready"] == 1
            ),
            max_cycles=80,
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{first_port}", {"grant": 0})
        first_tx = output_handshakes(first_head, "out_tx_req")
        between = await observe_cycles(
            slice2_env,
            observed_channels,
            cycles=6,
        )
        between_tx = output_handshakes(between, "out_tx_req")
        between_active = (
            active_ports(between[-1]) if between else []
        )

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{second_port}", {"grant": 1})
        second_head, saw_second = await observe_until(
            slice2_env,
            observed_channels,
            lambda values: (
                values["out_tx_req"]["valid"] == 1
                and values["out_tx_req"]["ready"] == 1
            ),
            max_cycles=80,
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive(f"pCrd_{second_port}", {"grant": 0})
        second_tx = output_handshakes(second_head, "out_tx_req")
        final_tail = await observe_cycles(
            slice2_env,
            observed_channels,
            cycles=6,
        )
        final_extra_tx = output_handshakes(final_tail, "out_tx_req")

        record_check(
            "M-PCRD-QUERY",
            expected=expected_query,
            actual=query_port_records,
        )
        record_check(
            "M-PCRD-PORT",
            expected=expected_ports,
            actual=sorted(active_ports(query_observation)),
        )
        record_check(
            "M-PCRD-PORT",
            expected=[second_port],
            actual=between_active,
        )
        record_check(
            "M-PCRD-GRANT",
            expected=0,
            actual=len(pre_grant_tx),
        )
        record_check(
            "M-PCRD-GRANT",
            expected=[True, True],
            actual=[saw_first, saw_second],
        )
        record_check(
            "M-PCRD-GRANT",
            expected=[initial_tx[0]["txnID"], initial_tx[1]["txnID"]],
            actual=[
                first_tx[0]["txnID"] if first_tx else None,
                second_tx[0]["txnID"] if second_tx else None,
            ],
        )
        record_check(
            "M-PCRD-GRANT",
            expected=[initial_tx[0]["addr"], initial_tx[1]["addr"]],
            actual=[
                first_tx[0]["addr"] if first_tx else None,
                second_tx[0]["addr"] if second_tx else None,
            ],
        )
        record_check(
            "M-PCRD-GRANT",
            expected=0,
            actual=len(between_tx) + len(final_extra_tx),
        )

    if mismatches:
        raise mismatches[0]


@pytest.mark.asyncio
@pytest.mark.scenario("SC-STAT-REFILL-TRIGGER")
async def test_template_stat_refill_trigger(slice2_pin_env, ut_check):
    """Measure the refill trigger, latency low bits, and non-trigger controls."""
    slice2_env = slice2_pin_env
    request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x71,
        address=0x0000_1234_5000,
    )
    first_data = 0x1111_2222
    middle_data = 0x3333_4444
    last_data = 0x5555_6666

    def dat_payload(
        txn_id: int,
        data_id: int,
        data: int,
        *,
        opcode: int = 4,
    ) -> dict[str, int]:
        mshr_id = txn_id & 0xFF
        return {
            "txnID": txn_id,
            "homeNID": 0x120 + mshr_id,
            "opcode": opcode,
            "respErr": 0,
            "resp": 0,
            "dbID": 0x440 + mshr_id,
            "dataID": data_id,
            "traceTag": 0,
            "data": data,
            "dataCheck": expected_rx_data_check(data),
            "poison": 0,
        }

    async def drive_beat_and_sample(
        payload: dict[str, int],
        *,
        cycle: int,
    ) -> tuple[dict[str, int], int]:
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_rx_dat", {"valid": 1, **payload})
        await CombStable()
        status = slice2_env.sample("status").channel("status")
        await RisingEdge(slice2_env.clock)
        cycle += 1
        slice2_env.drive("out_rx_dat", {"valid": 0})
        return status, cycle

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 1})
        slice2_env.drive("in_d", {"ready": 1})

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("in_a", {"valid": 1, **request.bits()})
        cycle = 0
        alloc_cycle = None
        accepted = False
        txn_id = None
        for _ in range(80):
            snapshot = await sample_after_comb(slice2_env, "in_a", "out_tx_req")
            mshr_valids = [
                slice2_env.probe_int(
                    f"Slice_2Dut_top.Slice_2.mshrCtl.mshrs_{index}.io_status_valid"
                )
                for index in range(16)
            ]
            if alloc_cycle is None and any(mshr_valids):
                alloc_cycle = cycle
            if (
                snapshot["out_tx_req"]["valid"] == 1
                and snapshot["out_tx_req"]["ready"] == 1
            ):
                txn_id = snapshot["out_tx_req"]["txnID"]
            await RisingEdge(slice2_env.clock)
            cycle += 1
            if snapshot["in_a"]["ready"] == 1 and not accepted:
                accepted = True
                slice2_env.drive("in_a", {"valid": 0})
            if txn_id is not None and alloc_cycle is not None:
                break
            await FallingEdge(slice2_env.clock)
        if alloc_cycle is None or txn_id is None:
            raise TimeoutError("miss did not allocate an MSHR and issue tx_req")

        pre_grant_status, cycle = await drive_beat_and_sample(
            dat_payload(txn_id, 0, first_data),
            cycle=cycle,
        )
        pre_grant_tail = await observe_cycles(
            slice2_env,
            ("status",),
            cycles=2,
        )
        cycle += len(pre_grant_tail)

        await FallingEdge(slice2_env.clock)
        slice2_env.drive(
            "out_rx_rsp",
            {
                "valid": 1,
                "srcID": 0x120 + (txn_id & 0xFF),
                "txnID": txn_id,
                "opcode": 4,
                "respErr": 0,
                "resp": 0,
                "dbID": 0x440 + (txn_id & 0xFF),
                "pCrdType": 0,
                "traceTag": 0,
            },
        )
        await RisingEdge(slice2_env.clock)
        cycle += 1
        slice2_env.drive("out_rx_rsp", {"valid": 0})

        middle_status, cycle = await drive_beat_and_sample(
            dat_payload(txn_id, 1, middle_data),
            cycle=cycle,
        )
        middle_tail = await observe_cycles(
            slice2_env,
            ("status",),
            cycles=3,
        )
        cycle += len(middle_tail)

        first_status, first_cycle = await drive_beat_and_sample(
            dat_payload(txn_id, 0, first_data),
            cycle=cycle,
        )
        between_tail = await observe_cycles(
            slice2_env,
            ("status",),
            cycles=2,
        )
        cycle += len(between_tail)

        last_status, cycle = await drive_beat_and_sample(
            dat_payload(txn_id, 2, last_data, opcode=0xB),
            cycle=cycle,
        )
        last_tail = await observe_cycles(
            slice2_env,
            ("status",),
            cycles=4,
        )

        d_seen = 0

        def two_d(values):
            nonlocal d_seen
            response = values["in_d"]
            if response["valid"] == 1 and response["ready"] == 1:
                d_seen += 1
            return d_seen >= 2

        d_obs, saw_d = await observe_until(
            slice2_env,
            ("in_d",),
            two_d,
            max_cycles=100,
        )
        d_handshakes = output_handshakes(d_obs, "in_d")
        if d_handshakes:
            await send_valid_only(
                slice2_env,
                "in_e",
                {"sink": d_handshakes[0]["sink"]},
            )

        pre_grant_refill_values = [
            pre_grant_status["dataRefill_valid"],
            *(
                observation.channels["status"]["dataRefill_valid"]
                for observation in pre_grant_tail
            ),
        ]
        middle_refill_values = [
            middle_status["dataRefill_valid"],
            *(
                observation.channels["status"]["dataRefill_valid"]
                for observation in middle_tail
            ),
        ]
        between_refill_values = [
            observation.channels["status"]["dataRefill_valid"]
            for observation in between_tail
        ]
        last_refill_values = [
            last_status["dataRefill_valid"],
            *(
                observation.channels["status"]["dataRefill_valid"]
                for observation in last_tail
            ),
        ]
        expected_latency = (first_cycle - alloc_cycle) & 0xFFFF
        total_refill_pulses = (
            int(first_status["dataRefill_valid"] == 1)
            + sum(
                int(value == 1)
                for value in (
                    pre_grant_refill_values
                    + middle_refill_values
                    + between_refill_values
                    + last_refill_values
                )
            )
        )

        ut_check(
            "M-REFILL-TRIGGER",
            expected=[1, 0],
            actual=[
                first_status["dataRefill_valid"],
                last_status["dataRefill_valid"],
            ],
        )
        ut_check(
            "M-REFILL-NO-MIDDLE",
            expected=[0, 0],
            actual=[
                max(pre_grant_refill_values),
                max(middle_refill_values),
            ],
        )
        ut_check(
            "M-REFILL-LATENCY",
            expected=expected_latency,
            actual=first_status["dataRefill_latency"],
        )
        ut_check(
            "M-REFILL-ONCE",
            expected=1,
            actual=total_refill_pulses,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-STAT-MISS-SOURCE")
async def test_template_stat_miss_source(slice2_pin_env, ut_check):
    """Check l2Miss source filtering, OR aggregation, and release clearing."""
    slice2_env = slice2_pin_env
    requests = (
        (
            ARequest(
                opcode=4,
                param=1,
                size=6,
                source=0x61,
                address=0x0000_1234_5000,
                user_reqSource=0x04,
            ),
            0,
        ),
        (
            ARequest(
                opcode=4,
                param=1,
                size=6,
                source=0x62,
                address=0x0000_2345_6000,
                user_reqSource=0x02,
            ),
            1,
        ),
        (
            ARequest(
                opcode=4,
                param=1,
                size=6,
                source=0x63,
                address=0x0000_3456_7000,
                user_reqSource=0x03,
            ),
            1,
        ),
    )

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(900):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})

        tx_records = []
        await offer_until_ready(slice2_env, "in_a", requests[0][0].bits())
        tx_records.append(await capture_held_tx())
        other_obs = await observe_cycles(slice2_env, ("status",), cycles=3)
        ut_check(
            "M-MISS-OTHER",
            expected=[0, 0, 0],
            actual=[
                observation.channels["status"]["l2Miss"]
                for observation in other_obs
            ],
        )

        await offer_until_ready(slice2_env, "in_a", requests[1][0].bits())
        tx_records.append(await capture_held_tx())
        src2_obs = await observe_cycles(slice2_env, ("status",), cycles=3)
        ut_check(
            "M-MISS-SRC2-3",
            expected=1,
            actual=src2_obs[-1].channels["status"]["l2Miss"],
        )

        await offer_until_ready(slice2_env, "in_a", requests[2][0].bits())
        tx_records.append(await capture_held_tx())
        src3_obs = await observe_cycles(slice2_env, ("status",), cycles=3)
        ut_check(
            "M-MISS-SRC2-3",
            expected=1,
            actual=src3_obs[-1].channels["status"]["l2Miss"],
        )
        ut_check(
            "M-MISS-OR",
            expected=[1, 1, 1],
            actual=[
                observation.channels["status"]["l2Miss"]
                for observation in src3_obs
            ],
        )

        await complete_and_drain_mshr(
            slice2_env,
            tx_records[1]["txnID"],
            source=requests[1][0].source,
            data=0x2222,
        )
        await complete_and_drain_mshr(
            slice2_env,
            tx_records[2]["txnID"],
            source=requests[2][0].source,
            data=0x3333,
        )
        clear_obs = await observe_cycles(slice2_env, ("status",), cycles=4)
        ut_check(
            "M-MISS-CLEAR",
            expected=[0, 0, 0, 0],
            actual=[
                observation.channels["status"]["l2Miss"]
                for observation in clear_obs
            ],
        )

        await complete_and_drain_mshr(
            slice2_env,
            tx_records[0]["txnID"],
            source=requests[0][0].source,
            data=0x1111,
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-STAT-PERF-OBSERVE")
async def test_template_stat_perf_observe(slice2_pin_env, ut_check):
    """Observe 6-bit perf outputs across an idle point and a legal miss event."""
    slice2_env = slice2_pin_env
    request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x71,
        address=0x0000_1234_5000,
    )

    async with asyncio.timeout(300):
        await reset_dut(slice2_env)
        await FallingEdge(slice2_env.clock)
        before = (await sample_after_comb(slice2_env, "perf"))["perf"]
        midcycle = (await sample_after_comb(slice2_env, "perf"))["perf"]

        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "in_a", request.bits())
        _, event_seen = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        observations = await observe_cycles(slice2_env, ("perf",), cycles=5)

    all_snapshots = [before, midcycle] + [
        observation.channels["perf"] for observation in observations
    ]
    all_values = [
        value for snapshot in all_snapshots for value in snapshot.values()
    ]
    ut_check(
        "M-PERF-RANGE-CLOCK",
        expected=[True, True, True],
        actual=[
            all(0 <= value <= 0x3F for value in all_values),
            before == midcycle,
            event_seen,
        ],
    )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-BORE-CTRL-PASSTHROUGH")
async def test_template_bore_ctrl_passthrough(slice2_pin_env, ut_check):
    """Vary all SRAM control inputs and check they cause no extra transactions."""
    slice2_env = slice2_pin_env
    suffixes = (
        "ram_hold",
        "ram_bypass",
        "ram_bp_clken",
        "ram_aux_clk",
        "ram_aux_ckbp",
        "ram_mcp_hold",
        "cgen",
    )

    def controls(seed: int) -> dict[str, int]:
        return {
            f"bank{bank}_{suffix}": (bank + bit + seed) & 1
            for bank in range(18)
            for bit, suffix in enumerate(suffixes)
        }

    channels = (
        "in_b",
        "in_d",
        "l1_hint",
        "prefetch_train",
        "prefetch_resp",
        "status",
        "out_tx_req",
        "out_tx_rsp",
        "out_tx_dat",
        "cdp_triggers",
    )
    handshake_channels = (
        "in_b",
        "in_d",
        "l1_hint",
        "prefetch_resp",
        "out_tx_req",
        "out_tx_rsp",
        "out_tx_dat",
    )

    def activity(values: dict[str, dict[str, int]]) -> int:
        count = sum(
            1
            for name in handshake_channels
            if values[name]["valid"] == 1 and values[name]["ready"] == 1
        )
        count += int(values["prefetch_train"]["valid"])
        count += int(values["cdp_triggers"]["valid"])
        count += int(values["status"]["dataRefill_valid"])
        return count

    async with asyncio.timeout(90):
        await reset_dut(slice2_env)
        slice2_env.drive("sram_control", controls(0))
        idle_zero = await observe_cycles(slice2_env, channels, cycles=4)
        slice2_env.drive("sram_control", controls(1))
        idle_varied = await observe_cycles(slice2_env, channels, cycles=4)

        zero_activity = sum(activity(obs.channels) for obs in idle_zero)
        varied_activity = sum(activity(obs.channels) for obs in idle_varied)
        ut_check("M-BORE-CTRL-NO-SPURIOUS", expected=0, actual=zero_activity)
        ut_check("M-BORE-CTRL-NO-SPURIOUS", expected=0, actual=varied_activity)
        ut_check(
            "M-BORE-CTRL-NO-SPURIOUS",
            expected=[0, 0],
            actual=[
                max(obs.channels["status"]["error_valid"] for obs in idle_zero),
                max(obs.channels["status"]["l2Miss"] for obs in idle_varied),
            ],
        )

        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        request = ARequest(
            opcode=4,
            param=0,
            size=6,
            source=0x31,
            address=0x0000_0A34_5000,
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())
        normal_head, saw_tx = await observe_until(
            slice2_env,
            channels,
            lambda values: (
                values["out_tx_req"]["valid"] == 1
                and values["out_tx_req"]["ready"] == 1
            ),
            max_cycles=64,
            before_rising=lambda _index: slice2_env.drive("out_tx_req", {"ready": 1}),
        )
        normal_tail = await observe_cycles(slice2_env, channels, cycles=6)
        normal_activity = sum(
            activity(obs.channels) for obs in normal_head + normal_tail
        )
        ut_check("M-BORE-CTRL-NO-SPURIOUS", expected=True, actual=saw_tx)
        ut_check("M-BORE-CTRL-NO-SPURIOUS", expected=1, actual=normal_activity)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-MBIST-DIR-DATA")
async def test_template_mbist_dir_data(slice2_pin_env, ut_check):
    """Check bore request registration, DataStorage output, and range rejection."""
    slice2_env = slice2_pin_env
    probe_prefix = "Slice_2Dut_top.Slice_2.mbistPl."
    probe_fields = (
        "reqReg",
        "arrayReg",
        "wenReg",
        "beReg",
        "addrReg",
        "dataInReg",
        "renReg",
        "addrRdReg",
    )
    data_pattern = (
        0x1234_5678_9ABC_DEF0_1122_3344_5566_7788_99AA
        & ((1 << 137) - 1)
    )

    async def pulse_bore(
        payload: dict[str, int],
        *,
        cycles: int = 6,
    ) -> list[dict[str, int]]:
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("bore", {"req": 1, **payload})
        records = []
        for _ in range(cycles):
            await CombStable()
            records.append(slice2_env.sample("bore").channel("bore"))
            await RisingEdge(slice2_env.clock)
            await FallingEdge(slice2_env.clock)
        slice2_env.drive("bore", {"req": 0})
        return records

    async with asyncio.timeout(600):
        await reset_dut(slice2_env)
        register_payload = {
            "array": 0x35,
            "all": 0,
            "writeen": 1,
            "be": 0xA5,
            "addr": 0x12,
            "indata": 0x5A5A_5A5A,
            "readen": 0,
            "addr_rd": 0x34,
        }
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("bore", {"req": 1, **register_payload})
        before = {
            field: slice2_env.probe_int(probe_prefix + field)
            for field in probe_fields
        }
        await RisingEdge(slice2_env.clock)
        await CombStable()
        after = {
            field: slice2_env.probe_int(probe_prefix + field)
            for field in probe_fields
        }
        ut_check(
            "M-MBIST-REQ-REG",
            expected={
                "reqReg": 1,
                "arrayReg": 0x35,
                "wenReg": 1,
                "beReg": 0xA5,
                "addrReg": 0x12,
                "dataInReg": 0x5A5A_5A5A,
                "renReg": 0,
                "addrRdReg": 0x34,
            },
            actual=after,
        )
        ut_check(
            "M-MBIST-REQ-REG",
            expected=0,
            actual=before["reqReg"],
        )

        _, saw_ack = await observe_until(
            slice2_env,
            ("bore",),
            lambda values: values["bore"]["ack"] == 1,
            max_cycles=20,
        )
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("bore", {"req": 0})
        await observe_cycles(slice2_env, ("bore",), cycles=3)
        ut_check("M-MBIST-DIR-ACK", expected=True, actual=saw_ack)

        write_records = await pulse_bore(
            {
                "array": 0x3F,
                "all": 0,
                "writeen": 1,
                "be": 1,
                "addr": 0x15,
                "indata": data_pattern,
                "readen": 0,
                "addr_rd": 0x15,
            },
            cycles=5,
        )
        await observe_cycles(slice2_env, ("bore",), cycles=3)
        read_records = await pulse_bore(
            {
                "array": 0x3F,
                "all": 0,
                "writeen": 0,
                "be": 0,
                "addr": 0x15,
                "indata": 0,
                "readen": 1,
                "addr_rd": 0x15,
            },
            cycles=6,
        )
        low_mask = (1 << 137) - 1
        low_values = [
            record["outdata"] & low_mask for record in read_records
        ]
        write_low = write_records[-1]["outdata"] & low_mask
        ut_check(
            "M-MBIST-DATA-OUT",
            expected=[True, True, True, True],
            actual=[
                any(record["ack"] == 1 for record in write_records),
                all((record["outdata"] >> 137) == 0 for record in read_records),
                len(set(low_values)) == 1 and low_values[-1] != 0,
                low_values[-1] == write_low,
            ],
        )

        await CombStable()
        before_invalid = slice2_env.sample("bore").channel("bore")
        invalid_records = await pulse_bore(
            {
                "array": 0x20,
                "all": 0,
                "writeen": 1,
                "be": 0xFF,
                "addr": 0x1,
                "indata": 0x55AA,
                "readen": 1,
                "addr_rd": 0x1,
            },
            cycles=5,
        )
        ut_check(
            "M-MBIST-OUT-RANGE",
            expected=[0, 0],
            actual=[
                sum(record["ack"] for record in invalid_records),
                sum(
                    int(record["outdata"] != before_invalid["outdata"])
                    for record in invalid_records
                ),
            ],
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-RESET-IDLE-RELEASE")
async def test_template_reset_idle_release(slice2_pin_env, ut_check):
    """Check reset outputs, post-release acceptance, and SRAM line persistence."""
    slice2_env = slice2_pin_env
    line_address = 0x0000_1234_5000
    line_data = 0xABCD_EF01

    async def pulse_reset(
        *,
        cycles: int = 2,
        settle_cycles: int = 1025,
        observe: bool = False,
    ):
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("clock_reset", {"reset": 1})
        for _ in range(cycles):
            await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        snapshot = None
        if observe:
            snapshot = await sample_after_comb(
                slice2_env,
                "in_b",
                "in_d",
                "l1_hint",
                "prefetch_resp",
                "prefetch_train",
                "out_tx_req",
                "out_tx_rsp",
                "out_tx_dat",
                "cdp_triggers",
                "status",
                "bore",
            )
        slice2_env.drive("clock_reset", {"reset": 0})
        for _ in range(settle_cycles):
            await RisingEdge(slice2_env.clock)
        return snapshot

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(600):
        reset_snapshot = await pulse_reset(observe=True)
        reset_valids = [
            reset_snapshot["in_b"]["valid"],
            reset_snapshot["in_d"]["valid"],
            reset_snapshot["l1_hint"]["valid"],
            reset_snapshot["prefetch_resp"]["valid"],
            reset_snapshot["prefetch_train"]["valid"],
            reset_snapshot["out_tx_req"]["valid"],
            reset_snapshot["out_tx_rsp"]["valid"],
            reset_snapshot["out_tx_dat"]["valid"],
            reset_snapshot["cdp_triggers"]["valid"],
            reset_snapshot["status"]["dataRefill_valid"],
            reset_snapshot["status"]["error_valid"],
            reset_snapshot["bore"]["ack"],
        ]
        ut_check(
            "M-RESET-OUTPUTS",
            expected=[0] * len(reset_valids),
            actual=reset_valids,
        )

        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        fill_request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x71,
            address=line_address,
        )
        await offer_until_ready(slice2_env, "in_a", fill_request.bits())
        fill_tx = await capture_held_tx()
        ut_check(
            "M-RESET-IDLE-ACCEPT",
            expected=True,
            actual=fill_tx["valid"] == 1,
        )
        await complete_and_drain_mshr(
            slice2_env,
            fill_tx["txnID"],
            source=fill_request.source,
            data=line_data,
        )
        for _ in range(8):
            await RisingEdge(slice2_env.clock)

        await pulse_reset()
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 0})
        request = ARequest(
            opcode=4,
            param=1,
            size=6,
            source=0x72,
            address=line_address,
        )
        await offer_until_ready(slice2_env, "in_a", request.bits())
        post_reset_head, saw_post_reset_tx = await observe_until(
            slice2_env,
            ("in_d", "out_tx_req"),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        post_reset_tail = await observe_cycles(
            slice2_env,
            ("in_d", "out_tx_req"),
            cycles=4,
        )
        d_handshakes = output_handshakes(
            post_reset_head + post_reset_tail,
            "in_d",
        )

        # Reset sweeps directory metadata while leaving raw SRAM arrays intact.
        # The original line is therefore logically invalid, not a post-reset hit.
        ut_check(
            "M-RESET-SRAM-PERSIST",
            expected={
                "data": [],
                "tx_seen": True,
            },
            actual={
                "data": [item["data"] for item in d_handshakes],
                "tx_seen": saw_post_reset_tx,
            },
        )


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "The reset/cancel terminal contract remains OPEN; this test checks the "
        "safety invariant that old responses are not attributed to a new source."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-RESET-CANCEL-INFLIGHT",
)
@pytest.mark.scenario("SC-RESET-CANCEL-INFLIGHT")
async def test_template_reset_cancel_inflight(slice2_pin_env, ut_check):
    """Reset an in-flight miss, then verify stale data cannot alias a new source."""
    slice2_env = slice2_pin_env
    old_request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x81,
        address=0x0000_1234_5000,
    )
    new_request = ARequest(
        opcode=4,
        param=1,
        size=6,
        source=0x82,
        address=0x0000_5678_9000,
    )

    async def capture_held_tx() -> dict[str, int]:
        _, found = await observe_until(
            slice2_env,
            ("out_tx_req",),
            lambda values: values["out_tx_req"]["valid"] == 1,
            max_cycles=80,
        )
        if not found:
            raise TimeoutError("expected tx_req did not become valid")
        await FallingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 1})
        snapshot = await sample_after_comb(slice2_env, "out_tx_req")
        await RisingEdge(slice2_env.clock)
        slice2_env.drive("out_tx_req", {"ready": 0})
        return snapshot["out_tx_req"]

    async with asyncio.timeout(900):
        await reset_dut(slice2_env)
        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "in_a", old_request.bits())
        old_tx = await capture_held_tx()
        old_mshr = old_tx["txnID"] & 0xFF

        await FallingEdge(slice2_env.clock)
        slice2_env.drive("clock_reset", {"reset": 1})
        for _ in range(2):
            await RisingEdge(slice2_env.clock)
        await FallingEdge(slice2_env.clock)
        old_valid_after_reset = slice2_env.probe_int(
            "Slice_2Dut_top.Slice_2.mshrCtl."
            f"mshrs_{old_mshr}.io_status_valid"
        )
        slice2_env.drive("clock_reset", {"reset": 0})
        for _ in range(1025):
            await RisingEdge(slice2_env.clock)

        await complete_mshr(slice2_env, old_tx["txnID"], data=0xDEAD_BEEF)
        stale_observations = await observe_cycles(
            slice2_env,
            ("in_d",),
            cycles=8,
        )
        stale_d = output_handshakes(stale_observations, "in_d")

        slice2_env.drive("out_tx_req", {"ready": 0})
        slice2_env.drive("in_d", {"ready": 1})
        await offer_until_ready(slice2_env, "in_a", new_request.bits())
        new_tx = await capture_held_tx()
        new_response = await complete_and_drain_mshr(
            slice2_env,
            new_tx["txnID"],
            source=new_request.source,
            data=0xCAFE_BABE,
        )
        quiet = await observe_cycles(slice2_env, ("in_d",), cycles=6)

        ut_check(
            "M-RESET-CANCEL-MISATTRIB",
            expected=[0, 0, 2, 0],
            actual=[
                old_valid_after_reset,
                sum(1 for item in stale_d if item["source"] == 0x81),
                sum(
                    1
                    for item in new_response
                    if item["source"] == new_request.source
                ),
                len(output_handshakes(quiet, "in_d")),
            ],
        )
        ut_check(
            "M-RESET-CANCEL-MISATTRIB",
            expected=[0xCAFE_BABE, 0xCAFE_BABE],
            actual=[item["data"] for item in new_response],
        )


@pytest.mark.asyncio
@pytest.mark.uncertain(
    reason=(
        "No independent CHI, prefetch, credit, MBIST, or bore legal-domain contract "
        "is staged; only a protocol-safe default transaction is recorded."
    ),
    reference="ut_project/docs/spec/verification/slice2.md#SC-LEGAL-DOMAIN-BOUNDARY",
)
@pytest.mark.scenario("SC-LEGAL-DOMAIN-BOUNDARY")
async def test_template_legal_domain_boundary(slice2_pin_env):
    """Run a protocol-safe default control without asserting an open domain."""
    slice2_env = slice2_pin_env
    async with asyncio.timeout(240):
        await reset_dut(slice2_env)
        txn_id, sink = await acquire_and_fill_line(
            slice2_env,
            0x0000_1234_5000,
            source=0x71,
            alias=1,
            data=0x1234_5678,
        )
        idle = await observe_cycles(
            slice2_env,
            ("in_b", "in_d", "l1_hint", "prefetch_resp", "out_tx_req"),
            cycles=4,
        )

    assert txn_id >= 0
    assert sink >= 0
    assert len(idle) == 4
    assert all(
        "valid" in observation.channels["out_tx_req"]
        for observation in idle
    )
