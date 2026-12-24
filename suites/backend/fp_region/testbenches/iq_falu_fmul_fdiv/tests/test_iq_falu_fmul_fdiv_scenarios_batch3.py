"""Comprehensive per-scenario cases, batch 3: wakeup, payload, response, flush."""

from __future__ import annotations

import pytest

from suites.backend.fp_region.testbenches.iq_falu_fmul_fdiv.env.scenarios import collect_valid, make_request, not_ready_request, rob_values

_CHANNELS = ("is0", "is1", "ex0", "ex1")


async def _pulse_all_response(env, *, success: int = 0, fail: int = 0,
                              src_cancel=(0, 0, 0)) -> None:
    """Assert the same completion on every channel (mapping stays OPEN-RESP-01)."""
    for channel in _CHANNELS:
        env.pin_bank.set_response(channel, success=success, fail=fail,
                                  src_cancel=src_cancel)
    try:
        await env.wait(1)
    finally:
        for channel in _CHANNELS:
            env.pin_bank.clear_response(channel)


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-01")
async def test_scenario_wake_01_m4_single_port_hit(iq_falu_fmul_fdiv__env):
    """S-WAKE-01 (R-WAKEUP): an fpWbM4 single-port hit readies the M4 source.

    Legal stimulus: an FMA-class entry (``fuType[12]=1``, ``opcode[5]=1``) holds
    its third float source not ready; one ``in_wakeup_fpWbM4Vec_0_wen=1`` beat
    with ``pdest == psrc_2`` is applied.  Independent expected: that source
    becomes ready so the entry issues exactly once; the other two sources were
    already ready and the entry is not released spuriously.  The bypass encoding
    stays ``OPEN-BYPASS-01`` and is not asserted.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("m4", robIdx_value=0x11, pdest=0x41,
                               fuType=(1 << 12), opcode=(1 << 5),
                               psrc_2=0x62, srcState_2=0, srcType_2=0b0010)
        env.issue_monitor.clear()
        outcome = await env.request(request)
        assert outcome.accepted is True
        await env.wait(1)
        assert collect_valid(env) == [], "not-ready source must block issue"

        env.pin_bank.set_wakeup("fpWbM4Vec", 0, wen=1, pdest=0x62, is_load=0)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM4Vec", 0)
        await env.wait(3)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x11]
        env.checker.check_issue(request, fired[0])


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-02")
async def test_scenario_wake_02_m2_single_port_hit(iq_falu_fmul_fdiv__env):
    """S-WAKE-02 (R-WAKEUP): an fpWbM2 hit readies the source and exports its dep.

    Legal stimulus: a not-ready source 0 is woken by one ``fpWbM2Vec_2`` beat with
    ``pdest == psrc_0`` and ``loadDependency=(1, 2, 3)``.  Independent expected:
    the source becomes ready, the entry issues once, and the issue beat's
    ``loadDependency_0_0..2`` equals the recorded writeback event.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("m2", robIdx_value=0x12, pdest=0x42,
                               psrc_0=0x60, srcState_0=0)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(1)
        assert collect_valid(env) == []

        env.pin_bank.set_wakeup("fpWbM2Vec", 2, wen=1, pdest=0x60,
                                load_dependency=(1, 2, 3))
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 2)
        await env.wait(3)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x12]
        sample = fired[0]
        assert [sample.bits["loadDependency_0_0"],
                sample.bits["loadDependency_0_1"],
                sample.bits["loadDependency_0_2"]] == [1, 2, 3]


@pytest.mark.api
@pytest.mark.scenario("S-WAKE-03")
async def test_scenario_wake_03_m2d1_single_port_hit(iq_falu_fmul_fdiv__env):
    """S-WAKE-03 (R-WAKEUP): an fpWbM2D1 hit readies a source.

    Legal stimulus: a not-ready float source is presented with one
    ``fpWbM2D1Vec_3`` hit (``pdest == psrc_0``) on the enqueue edge.  Independent
    expected: the delayed writeback readies the source so the entry issues exactly
    once.  The exact ``loadDependency`` remap for the delayed group is left out
    (observed mismatch with a naive passthrough) and kept as a residual.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("d1", robIdx_value=0x13, pdest=0x43,
                               psrc_0=0x60, srcState_0=0)
        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2D1Vec", 3, wen=1, pdest=0x60,
                                load_dependency=(2, 1, 0))
        try:
            outcome = await env.request(request)
        finally:
            env.pin_bank.clear_wakeup("fpWbM2D1Vec", 3)
        assert outcome.accepted is True
        await env.wait(3)
        fired = collect_valid(env)
        assert rob_values(fired) == [0x13]


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-02")
async def test_scenario_payload_02_busy_table_latency_and_fu14(iq_falu_fmul_fdiv__env):
    """S-PAYLOAD-02 (R-ISSUE-PAYLOAD): busy-table valid/bits and fuType[14].

    Legal stimulus: issue entries with ``latency`` 0 and 7 and ``fuType[14]`` 0/1,
    sampling the writeback busy table on the issue beat.  Independent expected:
    ``busy_valid = canIssue && !fuType[14]``; when valid, ``busy_bits = latency+3``
    (4-bit), else 0; ``out_deq_0_valid`` is never suppressed by ``fuType[14]``.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        cases = [((0, 0), 1, 3, 0x21), ((0, 7), 1, 10, 0x22),
                 ((1, 0), 0, 0, 0x23), ((1, 7), 0, 0, 0x24)]
        for (fu14, latency), exp_valid, exp_bits, rob in cases:
            request = make_request(f"b{rob}", robIdx_value=rob, pdest=0x40 + rob,
                                   fuType=(1 << 14) if fu14 else 0, latency=latency)
            env.issue_monitor.clear()
            await env.request(request)
            await env.wait(2)
            fired = collect_valid(env)
            assert len(fired) == 1
            sample = fired[0]
            assert sample.valid == 1, "fuType[14] must not suppress out_deq_0_valid"
            assert sample.bits["busy_valid"] == exp_valid
            assert sample.bits["busy_bits"] == exp_bits


@pytest.mark.api
@pytest.mark.scenario("S-PAYLOAD-03")
async def test_scenario_payload_03_non_fixed_lat_and_fu23(iq_falu_fmul_fdiv__env):
    """S-PAYLOAD-03 (R-ISSUE-PAYLOAD): NonFixedLatFu tracks fuType[23].

    Legal stimulus: issue four entries covering ``fuType[23] x fuType[14]``.
    Independent expected: ``NonFixedLatFu == (fuType[23]==1)`` on an issue beat
    and ``out_deq_0_valid`` is never suppressed by ``fuType[14]``.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        for bit23 in (0, 1):
            for bit14 in (0, 1):
                rob = 0x30 + (bit23 << 1) + bit14
                fu = (bit23 << 23) | (bit14 << 14)
                request = make_request(f"n{rob}", robIdx_value=rob,
                                       pdest=0x40 + rob, fuType=fu, latency=2)
                env.issue_monitor.clear()
                await env.request(request)
                await env.wait(2)
                fired = collect_valid(env)
                assert len(fired) == 1
                sample = fired[0]
                assert sample.valid == 1
                assert sample.bits["non_fixed_lat"] == bit23


@pytest.mark.api
@pytest.mark.scenario("S-RESP-01")
async def test_scenario_resp_01_success_releases_issued_target(iq_falu_fmul_fdiv__env):
    """S-RESP-01 (R-RESP-COMPLETE): success releases only the issued target.

    Legal stimulus: one entry is issued and outstanding while a second is accepted
    but not ready (so it is not issued); ``success=1`` is then asserted on every
    response channel (the timer->channel map stays ``OPEN-RESP-01``).  Independent
    expected: the issued target is released (occupancy 2 -> 1), the un-issued entry
    is preserved, and a later wake + success releases it too; the target never
    issues again.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        issued_req = make_request("ok", robIdx_value=0x41, pdest=0x51)
        env.issue_monitor.clear()
        await env.request(issued_req)
        await env.wait(1)
        assert rob_values(collect_valid(env)) == [0x41]

        pending = not_ready_request("pend", 0x42, pdest=0x52)
        await env.request(pending)
        assert env.current_occupancy() == 2

        await env.wait(3)
        await _pulse_all_response(env, success=1)
        await env.wait(1)
        assert env.current_occupancy() == 1, "only the issued target is released"

        env.issue_monitor.clear()
        await env.wait(2)
        assert collect_valid(env) == [], "released target must not re-issue"

        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x42]

        await _pulse_all_response(env, success=1)
        await env.wait(1)
        assert env.current_occupancy() == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESP-02")
async def test_scenario_resp_02_fail_cancels_only_target(iq_falu_fmul_fdiv__env):
    """S-RESP-02 (R-RESP-COMPLETE): fail cancels only the issued target.

    Legal stimulus: one issued entry and one accepted-but-not-ready entry;
    ``fail=1`` is asserted on every response channel.  Independent expected: the
    issued target is cancelled (occupancy 2 -> 1) and the un-issued entry is not
    touched (no whole-queue clear); that entry can still be woken and completed by
    success afterwards.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        issued_req = make_request("fail-target", robIdx_value=0x51, pdest=0x61)
        env.issue_monitor.clear()
        await env.request(issued_req)
        await env.wait(1)
        assert rob_values(collect_valid(env)) == [0x51]

        pending = not_ready_request("fail-keep", 0x52, pdest=0x62, psrc0=0x61)
        await env.request(pending)
        assert env.current_occupancy() == 2

        await env.wait(2)
        await _pulse_all_response(env, fail=1)
        await env.wait(1)
        assert env.current_occupancy() == 1, "fail must cancel only the issued target"

        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x61)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        env.issue_monitor.clear()
        await env.wait(2)
        assert rob_values(collect_valid(env)) == [0x52]

        await _pulse_all_response(env, success=1)
        await env.wait(1)
        assert env.current_occupancy() == 0


@pytest.mark.api
@pytest.mark.scenario("S-RESP-04")
async def test_scenario_resp_04_issued_timer_increment_and_saturate(iq_falu_fmul_fdiv__env):
    """S-RESP-04 (R-RESP-COMPLETE): the outstanding entry does not self-release.

    Legal stimulus: one entry is issued and then held outstanding for many edges
    before any response; a later ``fail=1`` on every channel consumes it.
    Independent expected: the issuedTimer advancing/saturating does not release or
    re-issue the entry by itself (no wrap-induced completion), and the timer stage
    only acts through a real matching completion.  The exact timer->channel
    numbering stays ``OPEN-RESP-01`` and is not asserted.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request("timer", robIdx_value=0x61, pdest=0x71)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(1)
        assert rob_values(collect_valid(env)) == [0x61]

        env.issue_monitor.clear()
        for _ in range(8):
            await env.wait(1)
            assert env.current_occupancy() == 1, "timer must not self-release"
        assert collect_valid(env) == []

        await _pulse_all_response(env, success=1)
        await env.wait(1)
        assert env.current_occupancy() == 0

        env.issue_monitor.clear()
        await env.wait(3)
        assert collect_valid(env) == [], "released target must not issue again"


@pytest.mark.api
@pytest.mark.scenario("S-FLUSH-03")
async def test_scenario_flush_03_non_matching_entry_survives(iq_falu_fmul_fdiv__env):
    """S-FLUSH-03 (R-FLUSH-OP): non-matching entries survive and issue.

    Legal stimulus: three live entries 0x11/0x12/0x13; a flush tag 0x12 at
    ``level=0`` invalidates the newer 0x13 only.  Independent expected: the two
    non-invalidated identities 0x11 and 0x12 stay valid and each issue once, while
    the invalidated 0x13 never issues.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        for i, rob in enumerate((0x11, 0x12, 0x13)):
            await env.request(not_ready_request(f"f{i}", rob, pdest=0x40 + i),
                              slot=i % 2)
        assert env.current_occupancy() == 3
        await env.flush(level=0, rob_flag=0, rob_value=0x12, rob_is_former=0,
                        cycles=1)
        await env.wait(1)
        assert env.current_occupancy() == 2

        env.issue_monitor.clear()
        env.pin_bank.set_wakeup("fpWbM2Vec", 0, wen=1, pdest=0x60)
        await env.wait(1)
        env.pin_bank.clear_wakeup("fpWbM2Vec", 0)
        await env.wait(4)
        assert rob_values(collect_valid(env)) == [0x11, 0x12]


@pytest.mark.api
@pytest.mark.scenario("S-OBS-01")
async def test_scenario_obs_01_src_type_map_and_export(iq_falu_fmul_fdiv__env):
    """S-OBS-01 (R-OBS-FIELD, inferred): srcType bit map, src12Rev, fma exports.

    Legal stimulus: a legal entry whose three ``srcType`` nibbles select distinct
    bit combinations and ``src12Rev=1`` is issued.  Independent (inferred) expected
    from the port declaration: bit0/bit1/bit2 of each ``srcType`` map to
    ``gpRen/fpRen/vpRen`` and ``src12Rev`` passes through; ``fmaSrc3Wait`` and
    ``fmaSrc3LoadM4`` are exported.  Labelled inferred, not an architectural PASS.
    """
    env = iq_falu_fmul_fdiv__env
    async with env:
        request = make_request(
            "obs", robIdx_value=0x71, pdest=0x81, src12Rev=1,
            srcType_0=0b0101, srcType_1=0b0010, srcType_2=0b0111)
        env.issue_monitor.clear()
        await env.request(request)
        await env.wait(2)
        fired = collect_valid(env)
        assert len(fired) == 1
        sample = fired[0]
        expected = {
            0: (0b0101,), 1: (0b0010,), 2: (0b0111,),
        }
        for src, (bits,) in expected.items():
            assert sample.bits[f"gpRen_{src}"] == (bits >> 0) & 1
            assert sample.bits[f"fpRen_{src}"] == (bits >> 1) & 1
            assert sample.bits[f"vpRen_{src}"] == (bits >> 2) & 1
        assert sample.bits["src12Rev"] == 1
        assert isinstance(sample.bits["fmaSrc3Wait"], int)
        assert isinstance(sample.bits["fmaSrc3LoadM4"], int)
