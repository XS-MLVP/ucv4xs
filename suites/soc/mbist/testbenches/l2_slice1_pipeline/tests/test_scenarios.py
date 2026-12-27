"""Directed native L2Slice_1 windows with input-side expected history.

The model is advanced from transactions before each real native observation. Its
five functional relations remain inferred. Cut-point probes are explicitly
marked and do not assert production reachability or acceptance.
"""

import pytest
from dataclasses import replace

from suites.soc.mbist.testbenches.l2_slice1_pipeline.model import PipelineModel
from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Command, ExpectedWindow, Feedback, Inputs, Phase


def cmd(array=0, *, all=0, req=0, write=0, read=0, be=0, addr=0,
        data=0, addr_rd=0):
    return Command(array=array, all=all, req=req, writeen=write, readen=read,
                   be=be, addr=addr, indata=data, addr_rd=addr_rd)


class Windows:
    def __init__(self, l2_slice1_pipeline_env):
        self.env = l2_slice1_pipeline_env
        self.model = PipelineModel()
        self.count = 0
        self.rises = 0
        self.inputs = Inputs()

    async def see(self, inputs=Inputs(), phase=Phase.BETWEEN_EDGES, *,
                  checkpoints=(), probe=False):
        expected = self.model.predict(phase, inputs, checkpoints=frozenset(checkpoints))
        if probe:
            result = await self.env.probe(phase, inputs, expected)
        elif phase is Phase.RESET_ASSERT:
            result = await self.env.assert_reset(expected)
        elif phase is Phase.RESET_RELEASE:
            result = await self.env.release_reset(expected)
        elif phase is Phase.RISING:
            result = await self.env.offer(inputs, expected)
        else:
            result = await self.env.drive(inputs, expected)
        self.count += 1
        self.rises += phase is Phase.RISING
        self.inputs = inputs
        assert (result.serial, result.phase, result.rises) == (
            self.count, phase, self.rises,
        )
        return result

    async def reset(self):
        await self.see(replace(self.inputs, reset=1), Phase.RESET_ASSERT, probe=True)
        await self.see(replace(self.inputs, reset=0), Phase.RESET_RELEASE, probe=True)

    def finish(self, windows, rises):
        assert (self.count, self.rises) == (windows, rises)
        self.env.finish()


def inp(command, a0=Feedback(), a1=Feedback()):
    return Inputs(command=command, lane0=a0, lane1=a1)


def fb(data0=0, data1=0, ack0=0, ack1=0):
    return Feedback(ack=ack0, data=data0), Feedback(ack=ack1, data=data1)


@pytest.mark.scenario("S-DOMAINS")
async def test_single_domain_boundary_and_interior_samples(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    pairs = ((0x23, 0), (0x28, 1), (0x2C, 2),
             (0x2D, 3), (0x30, 4), (0x34, 5))
    for index, (array, _) in enumerate(pairs):
        write = index % 2
        command = cmd(array, req=1, write=write, read=1-write,
                      be=0xA5, addr=0x1A55, data=(1 << 147) | index + 1,
                      addr_rd=0x15A3)
        await w.see(inp(command), Phase.RISING, checkpoints=("CK-SELECT", "CK-PAYLOAD", "CK-WIDTH"))
    await w.see(inp(cmd(0x28, req=1, be=0x5A, addr=0x123,
                        data=(1 << 136) | 0x55, addr_rd=0x456)),
                Phase.RISING, checkpoints=("CK-SELECT", "CK-PAYLOAD"))
    selected = cmd(0x2C, req=1, write=1, be=0x33, addr=0x1A55,
                   data=0x12345, addr_rd=0x15A3)
    changed = cmd(0x23, req=0, all=0, read=1, be=0xCC, addr=0x0123,
                  data=(1 << 137) | 0x987, addr_rd=0x0456)
    await w.see(inp(changed), checkpoints=("CK-SELECT",))
    await w.see(inp(selected), Phase.RISING, checkpoints=("CK-SELECT",))
    await w.see(inp(changed), checkpoints=("CK-SELECT",))
    w.finish(10, 8)


@pytest.mark.scenario("S-ALL")
async def test_all_select_in_each_region_and_withdrawal(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    for array in (0x28, 0x30, 0x35):
        await w.see(inp(cmd(array, all=1, be=0xA5, addr=0x1555,
                            data=(1 << 147) | 0x123, addr_rd=0x1111)),
                    Phase.RISING, checkpoints=("CK-SELECT", "CK-MISS"), probe=array == 0x35)
    for array in (0x28, 0x30):
        await w.see(inp(cmd(array, req=1, read=1, addr=0x123,
                            data=0x456, addr_rd=0x234)), Phase.RISING,
                    checkpoints=("CK-SELECT",))
    # Restore a visible broadcast after the single-lane controls.
    await w.see(inp(cmd(0x35, all=1, write=1, be=0xA5, addr=0x123,
                        data=0x765, addr_rd=0x234)), Phase.RISING,
                checkpoints=("CK-SELECT",), probe=True)
    withdrawal = inp(cmd(0x34, be=0x5A, addr=0x1555,
                          data=0x321, addr_rd=0x1111))
    await w.see(withdrawal, checkpoints=("CK-MISS",))
    await w.see(withdrawal, Phase.RISING, checkpoints=("CK-MISS",))
    await w.see(inp(cmd(0x30, req=1, read=1, be=0x11, addr=0x456,
                        data=0x765, addr_rd=0x234)), Phase.RISING,
                checkpoints=("CK-SELECT",))
    w.finish(9, 8)


@pytest.mark.scenario("S-IDLE")
async def test_low_request_holds_when_the_same_command_would_select_on_high(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    await w.see(inp(cmd(0x23, req=1, write=1, be=0xA5, addr=0x155,
                        data=(1 << 147) | 0x31, addr_rd=0x123)), Phase.RISING)
    await w.see(inp(cmd(0x30, req=0, read=1, be=0x5A, addr=0x1A55,
                        data=0x12345, addr_rd=0x15A3)), Phase.RISING,
                checkpoints=("CK-MISS",))
    await w.see(inp(cmd(0x30, req=1, read=1, be=0x5A, addr=0x1A55,
                        data=0x12345, addr_rd=0x15A3)), Phase.RISING,
                checkpoints=("CK-SELECT", "CK-REQ"))
    w.finish(3, 3)


@pytest.mark.scenario("S-MISS")
@pytest.mark.parametrize(
    ("miss", "neighbor", "history"),
    [(0x22, 0x23, "empty"), (0x22, 0x23, "single"), (0x22, 0x23, "all"),
     (0x35, 0x34, "empty"), (0x35, 0x34, "single"), (0x35, 0x34, "all")],
    ids=("below-empty", "below-single", "below-all", "above-empty", "above-single", "above-all"),
)
async def test_misses_hold_empty_and_selected_history(l2_slice1_pipeline_env, miss, neighbor, history):
    w = Windows(l2_slice1_pipeline_env)
    if history == "empty":
        await w.see(inp(cmd(0x23, req=1, write=1, data=0x31),
                        *fb(0x12345, 0x23456)), Phase.RISING)
        await w.see(inp(cmd(0x23, req=1, write=1, data=0x31),
                        *fb(0x12345, 0x23456)), Phase.RISING)
        await w.reset()
    else:
        setup = cmd(0x28, all=1, write=1, read=0, be=0xA5,
                    addr=0x1555, data=(1 << 147) | 0x123, addr_rd=0x1111) if history == "all" else cmd(
                    0x28, req=1, write=1, be=0xA5, addr=0x1555,
                    data=(1 << 147) | 0x123, addr_rd=0x1111)
        await w.see(inp(setup, *fb(0x12345, 0x23456)), Phase.RISING)
        # The first rise selected D0. The second establishes a nonzero return.
        await w.see(inp(setup, *fb(0x12345, 0x23456)), Phase.RISING)
    a0, a1 = fb(0x12345, 0x23456)
    miss_command = cmd(miss, req=1, be=0x5A, addr=0x1A55,
                       data=(1 << 136) | 0xABC, addr_rd=0x15A3)
    for phase, data in ((Phase.RISING, (0x34567, 0x45678)),
                        (Phase.BETWEEN_EDGES, (0x56789, 0x6789A)),
                        (Phase.RISING, (0x789AB, 0x89ABC))):
        held = await w.see(inp(miss_command, *fb(*data)), phase,
                           checkpoints=("CK-MISS", "CK-REQ"), probe=True)
        assert (held.readback, held.ack) == (0x12345, 0)
    await w.see(inp(cmd(neighbor, req=1, read=1, be=0x33, addr=0x1555,
                        data=0x7654321, addr_rd=0x1111), a0, a1), Phase.RISING,
                checkpoints=("CK-SELECT",))
    w.finish(8 if history == "empty" else 6, 5)


@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
async def test_all_select_captures_all_payload_fields_for_each_enable(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    cases = (
        (0x1555, 0x123, 0x08, sum(1 << b for b in (0, 136, 137, 147))),
        (0x0555, 0x1AAA, 0xF7, sum(1 << b for b in (0, 136, 137, 147)) ^ ((1 << 148)-1)),
        (0x03FF, 0x0400, 0x01, 1),
        (0x0400, 0x03FF, 0x80, 1 << 147),
        (0x0000, 0x1FFF, 0xFF, (1 << 148)-1),
        (0x1FFF, 0x0000, 0x10, 1 << 136),
    )
    for write, read in ((1, 0), (0, 1), (1, 1)):
        for addr, addr_rd, be, data in cases:
            command = cmd(0x30, all=1, write=write, read=read, addr=addr,
                          addr_rd=addr_rd, be=be, data=data)
            await w.see(inp(command), checkpoints=("CK-PAYLOAD",), probe=write and read)
            await w.see(inp(command), Phase.RISING,
                        checkpoints=("CK-PAYLOAD", "CK-WIDTH"), probe=write and read)
    w.finish(36, 18)


@pytest.mark.scenario("S-PAYLOAD-HOLD")
async def test_payload_holds_across_non_capture_windows_and_route_changes(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    initial = cmd(0x28, all=1, write=1, be=0x81, addr=0x1555,
                  data=(1 << 147) | (1 << 136) | 0x123, addr_rd=0x1AAA)
    await w.see(inp(initial), Phase.RISING, checkpoints=("CK-PAYLOAD",))
    changed = cmd(0x28, all=1, write=1, be=0x7E, addr=0x0AAA,
                  data=(1 << 137) | 0x456, addr_rd=0x0555)
    await w.see(inp(changed), checkpoints=("CK-PAYLOAD",))
    for array in (0x23, 0x30):
        await w.see(inp(cmd(array, req=1, be=0, addr=0, data=0,
                            addr_rd=0)), Phase.RISING,
                    checkpoints=("CK-PAYLOAD", "CK-WIDTH"))
    await w.see(inp(cmd(0x23, req=0, write=1, be=0xA5, addr=0x123,
                        data=0x789, addr_rd=0x456)), Phase.RISING,
                checkpoints=("CK-PAYLOAD",))
    recapture = cmd(0x30, req=1, write=1, be=0x5A, addr=0x1A55,
                    data=(1 << 147) | 0xABC, addr_rd=0x15A3)
    await w.see(inp(recapture), Phase.RISING, checkpoints=("CK-PAYLOAD",))
    w.finish(6, 5)


@pytest.mark.scenario("S-REQ")
async def test_sampled_request_tracks_edges_independent_of_selection(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    await w.see(inp(cmd(0x23, req=1, write=1, be=0xA5, addr=0x155,
                        data=(1 << 147) | 0x31, addr_rd=0x123)), Phase.RISING)
    await w.see(inp(cmd(0x23, req=0, write=1, be=0xA5, addr=0x155,
                        data=(1 << 147) | 0x31, addr_rd=0x123),
                    Feedback(ack=1, data=0x55)), Phase.RISING)
    for raw in (1, 0):
        await w.see(inp(cmd(0x23, req=raw, write=1, be=0xA5,
                            addr=0x155, data=(1 << 147) | 0x31,
                            addr_rd=0x123), Feedback(ack=1, data=0x55)),
                    checkpoints=("CK-REQ",))
        await w.see(inp(cmd(0x23, req=raw, write=1, be=0xA5,
                            addr=0x155, data=(1 << 147) | 0x31,
                            addr_rd=0x123), Feedback(ack=1, data=0x55)),
                    Phase.RISING, checkpoints=("CK-REQ",))
    await w.see(inp(cmd(0x22, req=1), Feedback(ack=1, data=0x55)),
                Phase.RISING, checkpoints=("CK-REQ",), probe=True)
    await w.see(inp(cmd(0x30, all=1, req=0), Feedback(ack=1, data=0x55)),
                Phase.RISING, checkpoints=("CK-REQ",), probe=True)
    w.finish(8, 6)


@pytest.mark.scenario("S-ACK")
async def test_ack_truth_table_and_stable_exchange_paths(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    await w.see(inp(cmd(0x23, req=1, write=1, be=0xA5,
                        addr=0x155, data=(1 << 147) | 0x31, addr_rd=0x123)),
                Phase.RISING)
    for req in (0, 1):
        base = inp(cmd(0x23, req=req, write=1, be=0xA5, addr=0x155,
                       data=(1 << 147) | 0x31, addr_rd=0x123))
        await w.see(base, Phase.RISING, checkpoints=("CK-REQ",))
        for ack0, ack1 in ((0, 0), (0, 1), (1, 0), (1, 1)):
            inputs = inp(base.command, Feedback(ack=ack0), Feedback(ack=ack1))
            result = await w.see(inputs, checkpoints=("CK-REQ", "CK-ACK"), probe=bool(ack1))
            assert (result.lane0.req, result.lane1.req, result.ack) == (
                req, req, (0, 1, 1, 1)[2 * ack0 + ack1] if req else 0,
            )
    for path in (((1, 0), (1, 1), (0, 1)), ((1, 0), (0, 0), (0, 1))):
        for ack0, ack1 in path:
            await w.see(inp(cmd(0x23, req=1, write=1, be=0xA5,
                                addr=0x155, data=(1 << 147) | 0x31,
                                addr_rd=0x123), Feedback(ack=ack0),
                        Feedback(ack=ack1)), checkpoints=("CK-ACK",),
                        probe=bool(ack1))
    await w.see(inp(cmd(0x23, req=0, write=1), Feedback(ack=1)),
                checkpoints=("CK-REQ",))
    await w.see(inp(cmd(0x23, req=0, write=1), Feedback(ack=1)), Phase.RISING,
                checkpoints=("CK-REQ",))
    for pair in ((1, 0), (0, 1)):
        for both in (0, 1):
            command = cmd(0x30, all=1, req=1, write=both, read=both)
            active = inp(command, Feedback(ack=pair[0]), Feedback(ack=pair[1]))
            await w.see(active, Phase.RISING, checkpoints=("CK-ACK",), probe=bool(both))
            # Change only the live feedback with request and enables sampled.
            checks = ("CK-ACK", "CK-REQ")
            quiet = await w.see(inp(command), checkpoints=checks, probe=bool(both))
            high = await w.see(active, checkpoints=checks, probe=bool(both))
            assert (quiet.ack, high.ack) == (0, 1)
    w.finish(31, 8)


@pytest.mark.scenario("S-RETURN-SWITCH")
async def test_adjacent_route_switches_capture_edge_specific_old_target_data(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    await w.see(inp(cmd(0x2C, req=1, write=1, be=0xA5, addr=0x155,
                        data=(1 << 147) | 3, addr_rd=0x123),
                    *fb(0x11, 0x22)), Phase.RISING,
                checkpoints=("CK-RETURN",))
    for array, data0, data1, expected_word in (
        (0x2D, (1 << 147) | 3, (1 << 136) | 8, (1 << 147) | 3),
        (0x2C, (1 << 147) | 5, (1 << 136) | 16, (1 << 136) | 16),
    ):
        a0, a1 = fb(data0, data1)
        command = cmd(array, req=1, read=1, addr=0x155, data=0xABC, addr_rd=0x123)
        switched = await w.see(inp(command, a0, a1), Phase.RISING,
                               checkpoints=("CK-RETURN",))
        assert switched.readback == expected_word
    await w.see(inp(cmd(0x2C, req=1, read=1, addr=0x155,
                        data=0xABC, addr_rd=0x123),
                    *fb((1 << 147) | 3, (1 << 136) | 16)),
                checkpoints=("CK-RETURN",))
    await w.see(inp(cmd(0x2C, req=1, read=1, addr=0x155,
                        data=0xABC, addr_rd=0x123),
                    *fb(0x55, 0x66)), Phase.RISING,
                checkpoints=("CK-RETURN",))
    w.finish(5, 4)


@pytest.mark.scenario("S-RETURN-GATES")
async def test_all_select_captures_but_data_only_and_miss_windows_hold(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    await w.see(inp(cmd(0x2C, req=1, write=1, be=0xA5,
                        addr=0x155, data=0x31, addr_rd=0x123),
                    *fb(0x101, 0x202)), Phase.RISING)
    await w.see(inp(cmd(0x2C, all=1), *fb(0x101, 0x202)), Phase.RISING,
                checkpoints=("CK-RETURN",))
    await w.see(inp(cmd(0x2D, req=1, read=1), *fb(0x404, 0x808)),
                Phase.RISING, checkpoints=("CK-RETURN",))
    await w.see(inp(cmd(0x2D, req=1, read=1), *fb(0x111, 0x222)),
                checkpoints=("CK-RETURN",))
    await w.see(inp(cmd(0x35, req=1), *fb(0x1000, 0x2000, ack0=1)),
                checkpoints=("CK-MISS", "CK-RETURN"), probe=True)
    miss = await w.see(inp(cmd(0x35, req=1), *fb(0x3000, 0x4000, ack0=1)),
                       Phase.RISING, checkpoints=("CK-MISS", "CK-RETURN"), probe=True)
    assert (miss.readback, miss.ack) == (0x404, 1)
    w.finish(6, 4)


@pytest.mark.scenario("S-EMPTY")
async def test_empty_old_domain_holds_nonzero_then_writes_zero(l2_slice1_pipeline_env):
    w = Windows(l2_slice1_pipeline_env)
    a0, a1 = fb(0x123456, 0x654321)
    await w.see(inp(cmd(0x2C, req=1, write=1, data=0x31), a0, a1),
                Phase.RISING)
    await w.see(inp(cmd(0x35, all=1), a0, a1), Phase.RISING,
                checkpoints=("CK-EMPTY",), probe=True)
    await w.see(inp(cmd(0x35), a0, a1), checkpoints=("CK-EMPTY",))
    await w.see(inp(cmd(0x35), a0, a1), Phase.RISING,
                checkpoints=("CK-EMPTY", "CK-COVER-EMPTY"))
    await w.see(inp(cmd(0x35, all=1), a0, a1), Phase.RISING,
                checkpoints=("CK-EMPTY", "CK-COVER-EMPTY"), probe=True)
    w.finish(5, 4)


@pytest.mark.scenario("S-RETURN-ZERO")
@pytest.mark.parametrize(("array", "lane"), [(0x2C, 0), (0x2D, 1)], ids=("d0", "d1"))
async def test_selected_target_zero_looks_like_empty_domain_zero(l2_slice1_pipeline_env, array, lane):
    w = Windows(l2_slice1_pipeline_env)
    a0, a1 = fb(0x12345, 0x23456)
    for _ in range(2):
        await w.see(inp(cmd(array, req=1, write=1, data=0x31), a0, a1),
                    Phase.RISING)
    await w.see(inp(cmd(array, req=1, read=1, data=0x31),
                    *fb(0x12345 if lane else 0, 0x23456 if lane == 0 else 0)),
                Phase.RISING, checkpoints=("CK-EMPTY",))
    w.finish(3, 3)


@pytest.mark.scenario("S-RECOVERY")
@pytest.mark.parametrize("clear_while_reset", [False, True], ids=("preserve", "clear"))
async def test_high_reset_preserve_and_clear_histories_then_recover(l2_slice1_pipeline_env, clear_while_reset):
    w = Windows(l2_slice1_pipeline_env)
    hit = cmd(0x23, req=1, write=1, read=0, be=0xA5, addr=0x155,
              data=(1 << 147) | 0x35, addr_rd=0x123)
    a0, a1 = fb((1 << 147) | 0x35, (1 << 136) | 0x55)
    await w.see(inp(hit, a0, a1), Phase.RISING)
    initial = cmd(0x30, all=1, req=1, write=1, read=1, be=0xA5,
                  addr=0x1A55, data=(1 << 147) | (1 << 136) | 0x123,
                  addr_rd=0x15A3)
    await w.see(inp(initial, Feedback(ack=1, data=a0.data), a1), Phase.RISING,
                checkpoints=("CK-RECOVERY",), probe=True)
    await w.see(replace(w.inputs, reset=1), Phase.RESET_ASSERT,
                checkpoints=("CK-RESET",), probe=True)
    inactive = Inputs(command=cmd(), lane0=Feedback(ack=1, data=0x300),
                      lane1=Feedback(data=0x400), reset=1)
    await w.see(inactive, Phase.RISING,
                checkpoints=("CK-RESET", "CK-RECOVERY"), probe=True)
    if clear_while_reset:
        await w.see(Inputs(command=cmd(0x30, all=1), lane0=Feedback(ack=1, data=0x500),
                           lane1=Feedback(data=0x600), reset=1),
                    Phase.RISING, checkpoints=("CK-RESET",), probe=True)
        release_state = Inputs(command=cmd(0x30, all=1, req=1), lane0=Feedback(ack=1, data=0x500),
                               lane1=Feedback(data=0x600), reset=1)
    else:
        release_state = Inputs(command=cmd(0x30, all=1, req=1), lane0=Feedback(ack=1, data=0x300),
                               lane1=Feedback(data=0x400), reset=1)
    await w.see(release_state, checkpoints=("CK-RESET",), probe=True)
    await w.see(replace(release_state, reset=0), Phase.RESET_RELEASE,
                checkpoints=("CK-RESET", "CK-RECOVERY"), probe=True)
    await w.see(inp(cmd(), *fb(0x900, 0xA00)), Phase.RISING,
                checkpoints=("CK-RECOVERY",))
    recovery = inp(cmd(0x23, req=1, write=1, be=0xA5, addr=0x155,
                      data=0x123, addr_rd=0x456),
                  Feedback(ack=1, data=0xB00), Feedback(data=0xC00))
    await w.see(recovery, Phase.RISING,
                checkpoints=("CK-RECOVERY",), probe=True)
    await w.see(inp(recovery.command, *fb(0xD00, 0xE00)), Phase.RISING,
                checkpoints=("CK-RECOVERY",))
    w.finish(9 + clear_while_reset, 6 + clear_while_reset)


@pytest.mark.scenario("S-PAYLOAD-CAPTURE")
async def test_all_select_single_write_isolated_payload_contrasts(l2_slice1_pipeline_env):
    """Isolate width boundaries with adjacent ordinary all-select leaf writes."""
    w = Windows(l2_slice1_pipeline_env)
    command = cmd(0x30, all=1, req=0, write=1, read=0, addr=0x1A55,
                  addr_rd=0x15A3, be=0x81, data=(1 << 147) | (1 << 137) | (1 << 136) | 1)
    feedback = fb(3, 8)
    checks = ("CK-PAYLOAD", "CK-WIDTH", "CK-RETURN")
    baseline = await w.see(inp(command, *feedback), Phase.RISING, checkpoints=checks)
    assert (baseline.ack, baseline.readback) == (0, 0)

    # Carry every other field forward, including across address, BE and data groups.
    changes = (
        ("addr", 0x400), ("addr", 1),
        ("addr_rd", 0x400), ("addr_rd", 1),
        ("be", 1), ("be", 0x80),
        ("indata", 1), ("indata", 1 << 136),
        ("indata", 1 << 137), ("indata", 1 << 147),
    )
    for field, mask in changes:
        command = replace(command, **{field: getattr(command, field) ^ mask})
        result = await w.see(inp(command, *feedback), Phase.RISING, checkpoints=checks)
        assert (result.ack, result.readback) == (0, 8), (field, mask)
    w.finish(11, 11)
