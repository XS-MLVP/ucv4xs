"""Replayable random payload/routing and directed wake-source stress."""
import os

import random

from types import SimpleNamespace

import pytest

from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.checker import check_issue_payload, check_issue_routing
from suites.backend.int_region.testbenches.iq_alu_div_brh_njmp.transactions import (
    FU_ALU,
    FU_BRH,
    FU_DIV,
    FU_NJMP,
    SRC_BUSY,
    SRC_IMM,
    SRC_RDY,
    SRC_REG,
    make_uop,
)


@pytest.mark.random
@pytest.mark.asyncio
@pytest.mark.scenario("SC-PAYLOAD", "SC-FU-ROUTING")
async def test_random_legal_payload_routing_roundtrip(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check, request):
    """Generate replayable legal uops, compare routing/payload, and retire each."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    seed = int(os.environ.get("UCV_SEED", "1"))
    rng = random.Random(seed)
    fu_types = (FU_ALU, FU_DIV, FU_BRH, FU_NJMP)
    port_names = {
        FU_ALU: "alu_0",
        FU_DIV: "div_0",
        FU_BRH: "brh_1",
        FU_NJMP: "njmp_1",
    }

    for index in range(32):
        fu_type = rng.choice(fu_types)
        src_type_0 = rng.choice((SRC_IMM, SRC_REG))
        src_type_1 = rng.choice((SRC_IMM, SRC_REG))
        uop = make_uop(
            rob=0xC0 + index,
            fu_type=fu_type,
            fu_op_type=rng.randrange(0, 1 << 12),
            chan=rng.randrange(0, 8),
            is_rvc=rng.randrange(0, 2),
            pred_taken=rng.randrange(0, 2),
            ftq_flag=rng.randrange(0, 2),
            ftq_value=rng.randrange(0, 1 << 6),
            ftq_offset=rng.randrange(0, 1 << 5),
            src_type_0=src_type_0,
            src_type_1=src_type_1,
            src_state_0=SRC_RDY,
            src_state_1=SRC_RDY,
            psrc_0=rng.randrange(0, 1 << 8),
            psrc_1=rng.randrange(0, 1 << 8),
            rf_wen=rng.randrange(0, 2),
            pdest=rng.randrange(0, 1 << 8),
            sel_imm=rng.randrange(0, 1 << 4),
            imm=rng.randrange(0, 1 << 32),
            rob_flag=rng.randrange(0, 2),
            rob_is_former=rng.randrange(0, 2),
            ras_action=rng.randrange(0, 4),
            use_reg_cache_0=rng.randrange(0, 2),
            use_reg_cache_1=rng.randrange(0, 2),
            reg_cache_idx_0=rng.randrange(0, 1 << 6),
            reg_cache_idx_1=rng.randrange(0, 1 << 6),
            dep_0_0=rng.randrange(0, 4),
            dep_0_1=rng.randrange(0, 4),
            dep_0_2=rng.randrange(0, 4),
            dep_1_0=rng.randrange(0, 4),
            dep_1_1=rng.randrange(0, 4),
            dep_1_2=rng.randrange(0, 4),
        )
        print(f"seed={seed} iteration={index} rob={uop.rob:#x} fu={uop.fu_type:#x}")

        offered = await env.send(uop)
        assert offered.accepted
        observation = await env.receive(uop.rob, ports=(0, 1), timeout_cycles=12)
        env.coverage.sample_fu_port(port_names[uop.fu_type])
        env.coverage.sample_issue_output(
            "payload_port0" if observation.port == 0 else "payload_port1"
        )
        check_issue_routing(ut_check, uop, observation)
        check_issue_payload(ut_check, uop, observation)
        await env.tick()
        if observation.port == 0:
            await env.pulse_responses(og1_0_finalSuccess=1)
        else:
            await env.pulse_responses(og1_1_finalSuccess=1)


@pytest.mark.asyncio
@pytest.mark.scenario("SC-SOURCE-READY", "SC-WAKEUP")
async def test_all_iq_wakeup_sources_after_transfer(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Exercise every IQ wakeup source against ALU/BRH entries outside enq slots."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    fillers = [
        make_uop(
            rob=0x20 + idx,
            fu_type=FU_ALU,
            src_type_0=SRC_REG,
            src_state_0=SRC_BUSY,
            psrc_0=0x30 + idx,
            src_type_1=SRC_IMM,
            src_state_1=SRC_RDY,
        )
        for idx in range(10)
    ]
    for fill_complex in (False, True):
        for source in range(9):
            await env.reset()
            if fill_complex:
                # Fill the 10 complex slots first so the armed pair is forced
                # into the six simple-entry instances before its IQ wakeup.
                for pair_index in range(5):
                    await env.offer_pair(
                        fillers[2 * pair_index],
                        fillers[2 * pair_index + 1],
                    )
                await env.ticks(2)

            psrc = 0x90 + source
            alu = make_uop(
                rob=0x40 + source,
                fu_type=FU_ALU,
                src_type_0=SRC_REG,
                src_state_0=SRC_BUSY,
                psrc_0=psrc,
                src_type_1=SRC_REG,
                src_state_1=SRC_BUSY,
                psrc_1=psrc,
            )
            brh = make_uop(
                rob=0x60 + source,
                fu_type=FU_BRH,
                src_type_0=SRC_REG,
                src_state_0=SRC_BUSY,
                psrc_0=psrc,
                src_type_1=SRC_REG,
                src_state_1=SRC_BUSY,
                psrc_1=psrc,
            )
            await env.offer_pair(alu, brh)
            await env.ticks(2)

            assert not env.observe_current().deq_valid(0)
            assert not env.observe_current().deq_valid(1)
            await env.pulse_iq_wakeup(
                source,
                psrc ^ 0xFF,
                rf_wen=1,
                rc_dest=0x3F,
                load_dependencies=(3, 3, 3),
                is0_lat=1,
            )
            assert not env.observe_current().deq_valid(0)
            assert not env.observe_current().deq_valid(1)
            await env.pulse_iq_wakeup(
                source,
                psrc,
                rf_wen=1,
                rc_dest=source,
                load_dependencies=(source & 3, (source + 1) & 3, (source + 2) & 3),
                is0_lat=source & 1,
            )

            observed = {}
            for _ in range(8):
                sample = env.observe_current()
                for port in (0, 1):
                    if sample.deq_valid(port):
                        rob = sample.deq(port, "robIdx_value")
                        if rob in (alu.rob, brh.rob):
                            observed[(port, rob)] = sample
                if (0, alu.rob) in observed and (1, brh.rob) in observed:
                    break
                await env.tick()

            ut_check(
                "M-SRC-WAKE-READY",
                expected={"ports": [(0, alu.rob), (1, brh.rob)]},
                actual={"ports": sorted(observed)},
            )
            await env.tick()
            await env.pulse_responses(
                og1_0_finalSuccess=1,
                og1_1_finalSuccess=1,
            )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-SOURCE-READY", "SC-WAKEUP")
async def test_delayed_wakeup_sources_and_toggle_patterns(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Drive delayed IQ/WB wakeups while entries are in the enqueue delay path."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    for source in range(9):
        await env.reset()
        odd = source & 1
        psrc = 0xAA if odd else 0x55
        uop = make_uop(
            rob=0x70 + source,
            fu_type=FU_ALU,
            imm=0xFFFFFFFF if odd else 0,
            fu_op_type=0xFFF if odd else 0,
            chan=7 if odd else 0,
            is_rvc=odd,
            pred_taken=odd,
            ftq_flag=odd,
            ftq_value=0x3F if odd else 0,
            ftq_offset=0x1F if odd else 0,
            src_type_0=SRC_REG,
            src_state_0=SRC_BUSY,
            psrc_0=psrc,
            src_type_1=SRC_REG,
            src_state_1=SRC_BUSY,
            psrc_1=psrc,
            rf_wen=odd,
            pdest=0xFF if odd else 0,
            sel_imm=0xF if odd else 0,
            rob_flag=odd,
            rob_is_former=odd,
            ras_action=3 if odd else 0,
            use_reg_cache_0=odd,
            use_reg_cache_1=odd,
            reg_cache_idx_0=0x3F if odd else 0,
            reg_cache_idx_1=0x3F if odd else 0,
            dep_0_0=3 if odd else 0,
            dep_0_1=3 if odd else 0,
            dep_0_2=3 if odd else 0,
            dep_1_0=3 if odd else 0,
            dep_1_1=3 if odd else 0,
            dep_1_2=3 if odd else 0,
        )
        await env.send(uop)
        await env.pulse_iq_wakeup_delayed(
            source,
            psrc,
            rf_wen=1,
            rc_dest=0x3F if odd else 0,
            load_dependencies=(3, 3, 3) if odd else (0, 0, 0),
            is0_lat=odd,
        )
        observation = await env.receive(uop.rob, ports=(0,), timeout_cycles=10)
        ut_check(
            "M-SRC-WAKE-READY",
            expected={"rob": uop.rob, "delayed_source": source},
            actual={"rob": observation.rob, "delayed_source": source},
        )
        await env.tick()
        await env.pulse_responses(og1_0_finalSuccess=1)

        await env.reset()
        max_uop = make_uop(
            rob=0x90 + source,
            fu_type=FU_ALU,
            src_type_0=SRC_REG,
            src_state_0=SRC_BUSY,
            psrc_0=0xFF,
            src_type_1=SRC_IMM,
            src_state_1=SRC_RDY,
        )
        await env.send(max_uop)
        await env.pulse_iq_wakeup_delayed(
            source,
            0xFF,
            rf_wen=1,
            rc_dest=0x3F,
            load_dependencies=(3, 3, 3),
            is0_lat=1,
        )
        max_obs = await env.receive(max_uop.rob, ports=(0,), timeout_cycles=10)
        ut_check(
            "M-SRC-WAKE-READY",
            expected={"rob": max_uop.rob, "max_delayed_source": source},
            actual={"rob": max_obs.rob, "max_delayed_source": source},
        )

    await env.reset()
    wb_uop = make_uop(
        rob=0x7F,
        fu_type=FU_ALU,
        src_type_0=SRC_REG,
        src_state_0=SRC_BUSY,
        psrc_0=0xA5,
        src_type_1=SRC_IMM,
        src_state_1=SRC_RDY,
    )
    await env.send(wb_uop)
    await env.pulse_wb_wakeup_delayed(0xA5)
    wb_obs = await env.receive(wb_uop.rob, ports=(0,), timeout_cycles=10)
    ut_check(
        "M-SRC-WAKE-READY",
        expected={"wb_delayed_rob": wb_uop.rob},
        actual={"wb_delayed_rob": wb_obs.rob},
    )

    for delayed in (False, True):
        await env.reset()
        max_wb = make_uop(
            rob=0x8F,
            fu_type=FU_ALU,
            src_type_0=SRC_REG,
            src_state_0=SRC_BUSY,
            psrc_0=0xFF,
            src_type_1=SRC_IMM,
            src_state_1=SRC_RDY,
        )
        await env.send(max_wb)
        if delayed:
            await env.pulse_wb_wakeup_delayed(0xFF)
        else:
            await env.pulse_wb_wakeup(0xFF)
        max_wb_obs = await env.receive(max_wb.rob, ports=(0,), timeout_cycles=10)
        ut_check(
            "M-SRC-WAKE-READY",
            expected={"max_wb_rob": max_wb.rob, "delayed": delayed},
            actual={"max_wb_rob": max_wb_obs.rob, "delayed": delayed},
        )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-WAKEUP")
async def test_exu_wakeup_sideband_roundtrip(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """An external wakeup must propagate its written destination in bounded time."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    await env.reset()
    first = await env.pulse_exu_wakeup(0xFF, rf_wen=1)
    trace = [first, *await env.ticks(3)]
    emitted = [
        sample
        for sample in trace
        if sample.int("wakeupToIQ_0_valid")
    ]
    actual = {
        "observed": bool(emitted),
        "rfWen": emitted[0].int("wakeupToIQ_0_rfWen") if emitted else None,
        "pdest": emitted[0].int("wakeupToIQ_0_pdest") if emitted else None,
    }
    ut_check(
        "M-WAKE-NORMAL",
        expected={"observed": True, "rfWen": 1, "pdest": 0xFF},
        actual=actual,
    )


@pytest.mark.asyncio
@pytest.mark.scenario("SC-CAPACITY", "SC-PAYLOAD", "SC-FU-ROUTING", "SC-AGE-ORDER")
async def test_all_slots_zero_and_max_payload_swing(iq_alu_div_brh_njmp_env, iq_alu_div_brh_njmp_check):
    """Write two complementary payload patterns through all 18 slots."""
    env = iq_alu_div_brh_njmp_env
    ut_check = iq_alu_div_brh_njmp_check
    for high in (False, True):
        await env.reset()
        psrc = 0xAA if high else 0x55
        items = []
        for slot in range(18):
            port_slot = slot // 2
            channel = slot % 2
            if channel == 0:
                fu_type = FU_DIV if port_slot & 1 else FU_ALU
            else:
                fu_type = FU_NJMP if port_slot & 1 else FU_BRH
            items.append(
                make_uop(
                    rob=(0xE0 + slot) if high else slot,
                    fu_type=fu_type,
                    fu_op_type=0xFFF if high else 0,
                    chan=7 if high else 0,
                    is_rvc=int(high),
                    pred_taken=int(high),
                    ftq_flag=int(high),
                    ftq_value=0x3F if high else 0,
                    ftq_offset=0x1F if high else 0,
                    src_type_0=SRC_REG,
                    src_state_0=SRC_BUSY,
                    psrc_0=psrc,
                    src_type_1=SRC_REG,
                    src_state_1=SRC_BUSY,
                    psrc_1=psrc,
                    rf_wen=int(high),
                    pdest=0xFF if high else 0,
                    sel_imm=0xF if high else 0,
                    imm=0xFFFFFFFF if high else 0,
                    rob_flag=int(high),
                    rob_is_former=int(high),
                    ras_action=3 if high else 0,
                    use_reg_cache_0=int(high),
                    use_reg_cache_1=int(high),
                    reg_cache_idx_0=0x3F if high else 0,
                    reg_cache_idx_1=0x3F if high else 0,
                    dep_0_0=3 if high else 0,
                    dep_0_1=3 if high else 0,
                    dep_0_2=3 if high else 0,
                    dep_1_0=3 if high else 0,
                    dep_1_1=3 if high else 0,
                    dep_1_2=3 if high else 0,
                )
            )

        for pair_index in range(9):
            await env.offer_pair(
                items[2 * pair_index],
                items[2 * pair_index + 1],
                max_cycles=10,
            )
        await env.ticks(2)
        await env.pulse_wb_wakeup(psrc, rf_wen=1)

        by_rob = {item.rob: item for item in items}
        observed = []
        for _ in range(40):
            sample = env.observe_current()
            for port in (0, 1):
                if sample.deq_valid(port):
                    rob = sample.deq(port, "robIdx_value")
                    if rob in by_rob and (port, rob) not in observed:
                        observation = SimpleNamespace(port=port, sample=sample)
                        check_issue_routing(ut_check, by_rob[rob], observation)
                        check_issue_payload(ut_check, by_rob[rob], observation)
                        observed.append((port, rob))
            if len(observed) == len(items):
                break
            await env.tick()

        ut_check(
            "M-AGE-ORDER",
            expected={"issued_count": 18},
            actual={"issued_count": len(observed)},
        )
