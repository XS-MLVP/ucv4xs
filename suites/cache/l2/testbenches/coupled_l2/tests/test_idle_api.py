"""Exercise C-SAMPLE through the public idle transaction on native CoupledL2."""

import pytest

from suites.cache.l2.testbenches.coupled_l2.transactions import IdleCycle, IdlePlan, ReadyMarkers


@pytest.mark.api
@pytest.mark.scenario("SC-SAMPLE-IDLE")
async def test_idle_sampling_contract(coupled_l2_env):
    plan = IdlePlan(cycles=(
        IdleCycle(1, ReadyMarkers(0, 0)),
        IdleCycle(1, ReadyMarkers(1, 1)),
        IdleCycle(0, ReadyMarkers(1, 0)),
        IdleCycle(0, ReadyMarkers(0, 1), after_rise=ReadyMarkers(1, 0)),
    ))

    async with coupled_l2_env:
        result = await coupled_l2_env.execute_idle(plan)
        assert coupled_l2_env.pending_idle_cycles == ()

    assert result.plan is plan
    observed = result.observations
    edges = tuple(sample.rise for sample in observed)
    # Fixed answers from SC-SAMPLE-IDLE, independent of the plan and the model.
    assert tuple(
        (edge.cycle, edge.reset, edge.ready.lane0_probe, edge.ready.lane3_response)
        for edge in edges
    ) == ((0, 1, 0, 0), (1, 1, 1, 1), (2, 0, 1, 0), (3, 0, 0, 1))
    assert tuple(sample.after_rise for sample in observed) == (
        None, None, None, ReadyMarkers(1, 0),
    )
    rise_ticks = tuple(sample.rise_tick for sample in observed)
    first_rise = rise_ticks[0]
    assert first_rise % 2 == 1
    assert rise_ticks == (first_rise, first_rise + 2, first_rise + 4, first_rise + 6)
    assert result.finish_tick == first_rise + 7

    tl_names = (
        *(f"l1.{lane}.{channel}" for lane in range(4) for channel in "abcde"),
        "mmio.a", "mmio.d",
    )
    chi_names = ("rx.dat", "rx.rsp", "rx.snp", "tx.dat", "tx.req", "tx.rsp")
    notice_names = (
        "error", "hint.0", "hint.1", "l3_prefetch", "prefetch", "tlb.request", "tlb.response",
    )
    for sample in observed:
        edge = sample.rise
        assert tuple(sorted(channel.name for channel in edge.tl)) == tl_names
        assert tuple(sorted(channel.name for channel in edge.chi)) == chi_names
        assert tuple(sorted(channel.name for channel in edge.notices)) == notice_names
        assert edge.tl_input_offers == ()
        assert edge.tl_input_handshakes == ()
        assert edge.input_events == ()

        # Public outputs are observed here. Active response timing and contents
        # have their own protocol scenarios and require accepted traffic.
        d_offers = tuple(
            (response.name, response.occurred, response.payload)
            for response in edge.tl_d_responses
        )
        print(
            f"SC-SAMPLE-IDLE cycle={edge.cycle} rise_tick={sample.rise_tick} "
            f"reset={edge.reset} ready={edge.ready} high_phase={sample.after_rise} "
            f"offers={len(edge.tl_input_offers)} accepted={len(edge.tl_input_handshakes)} "
            f"input_events={len(edge.input_events)} D_offers={d_offers}"
        )

    print(f"SC-SAMPLE-IDLE finish_tick={result.finish_tick} pending={coupled_l2_env.pending_idle_cycles}")
