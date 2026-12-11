"""Native API check for the specified minimal local single read."""

import pytest

from ..transactions import Command, Expectation, Feedback, IDLE, PortsExpected

SOURCE = (
    'docs/spec/verification/l2_cache_pipeline.md#基础事务-api-与最小局部单读; '
    'inputs/rtl2spec/L2Cache_design_document_zh.md:129-149,165-175,185-203 '
    '(inferred local port relations; fixed input history)'
)


@pytest.mark.api
@pytest.mark.scenario('S-INGRESS-HIT', 'S-PAYLOAD-SINGLE', 'S-DISPATCH-EDGE')
async def test_sample_single_request_native(env, reference_model):
    """Compare the first local sample of a lane-0 read and check local closure."""
    command = Command(array=0x10, all=0, req=1, writeen=0, readen=1,
                      be=0, addr=0, indata=0, addr_rd=0x24)
    peers = (Feedback(ack=0, outdata=0),) * 5
    before = Expectation(PortsExpected((IDLE,) * 5, ack=0, data=None), SOURCE)
    selected = Command(array=0x10, all=0, req=1, writeen=0, readen=1,
                       be=0, addr=0, indata=0, addr_rd=0x24)
    unselected = Command(array=0, all=0, req=1, writeen=0, readen=0,
                         be=0, addr=0, indata=0, addr_rd=0)
    # The fixture's ingress reset supplies the known old lane. The oracle
    # reads the scripted feedback, before any live DUT observation.
    return_data = reference_model(previous_lane=0, feedback=peers)
    after = Expectation(PortsExpected((selected,) + (unselected,) * 4,
                                      ack=0, data=return_data), SOURCE)

    async with env() as agent:
        offered, sampled = await agent.sample_single_request(
            command, feedback=peers, before=before, after=after,
        )
        assert (offered.phase, offered.tick, offered.uid) == ('interedge', 0, None)
        assert (offered.snapshot.clock, offered.snapshot.reset) == (0, 0)
        # The backend consumes an initial low-to-low barrier at tick 1.
        assert (sampled.phase, sampled.tick, sampled.uid) == ('rise', 2, 1)
        assert (sampled.snapshot.clock, sampled.snapshot.reset) == (1, 0)

        # One bounded hold observation, with no further request or positive edge.
        held = await agent.fall(after)
        assert (held.phase, held.tick, held.uid) == ('fall', 3, None)
        assert held.snapshot.clock == 0
        agent.finish()

    cut = sampled.snapshot
    print(
        f't-=stable tick {offered.tick}; first t+=stable tick {sampled.tick}, '
        f'local UID {sampled.uid} compared; '
        f'lane 0 array=0x{cut.lanes[0].array:02x} readen={cut.lanes[0].readen} '
        f'addr_rd=0x{cut.lanes[0].addr_rd:03x}, '
        f'req={tuple(lane.req for lane in cut.lanes)}, '
        f'ack={cut.ack}, outdata=0x{cut.data:064x}; '
        f'hold checked at tick {held.tick}; local finish complete'
    )
