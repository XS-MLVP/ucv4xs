"""Exercise the native arbiter through its bounded history API."""

import pytest

from suites.cache.l2.testbenches.arbiter.transactions import InputFrame, SampleKind


# Fixed answers from docs/spec/verification/arbiter.md, Stage 9 API-test seed.
# These characterize the settled two-state leaf, not production CHI legality.
DISTRACTOR = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
OFFER = (0x421, 0xA53, 2, 1, 3, 1, 0x80000000,
         (1 << 255) | 0xA5, 0x80000003, 0xD)
IDLE_RAW = (0x152, 0x604, 1, 2, 0, 0, 0x01000001,
            (1 << 254) | 0x5A, 0x41200004, 0x2)
UID = "lane15-first"
# Expected: ingress ready mask, out valid, raw DAT, ingress accepts,
# egress accept, delivered UID. Do not compute these from the live sample.
PLAN = (
    (InputFrame(0x8000, 0, (DISTRACTOR,) * 15 + (OFFER,)), {15: UID},
     (0x0000, 1, OFFER, (), False, None)),
    (InputFrame(0x8000, 1, (DISTRACTOR,) * 15 + (OFFER,)), {15: UID},
     (0xFFFF, 1, OFFER, (15,), True, UID)),
    (InputFrame(0, 1, (DISTRACTOR,) * 15 + (IDLE_RAW,)), {},
     (0xFFFF, 0, IDLE_RAW, (), False, None)),
    (InputFrame(0, 1, (DISTRACTOR,) * 15 + (IDLE_RAW,)), {},
     (0xFFFF, 0, IDLE_RAW, (), False, None)),
)
PHASES = ("stall", "release", "idle-1", "idle-2")


@pytest.mark.api
@pytest.mark.scenario("S-SINGLE")
async def test_lane15_stall_release_and_idle(arbiter_env):
    """The first response is the shared leaf handoff at release, not a later event."""
    deliveries = []
    async with arbiter_env(sample_budget=4) as arbiter:
        for seq, (phase, (frame, offers, expected)) in enumerate(zip(PHASES, PLAN, strict=True)):
            step = f"S-SINGLE sample {seq} ({phase})"
            checked = await arbiter.evaluate(frame, kind=SampleKind.HISTORY, offers=offers)
            obs = checked.observation
            assert obs.settled is True, step
            assert (obs.sequence, obs.series) == (seq, 0), step
            assert (obs.valid_mask, obs.ready, obs.lane_payloads) == (
                frame.valid_mask, frame.ready, frame.lane_payloads
            ), f"{step}: full input readback"

            # Decode the two actual handshake predicates from the same snapshot.
            ingress_fire_mask = obs.valid_mask & obs.ingress_ready_mask
            ingress_accepts = tuple(lane for lane in range(16) if ingress_fire_mask & (1 << lane))
            egress_accept = bool(obs.out_valid and obs.ready)
            actual = (obs.ingress_ready_mask, obs.out_valid, obs.out_payload,
                      ingress_accepts, egress_accept, checked.accepted_uid)
            assert actual == expected, f"{step}: ready mask, valid, raw DAT, both accepts, UID"
            if checked.accepted_uid is not None:
                deliveries.append((obs.sequence, checked.accepted_uid))
            print(f"{step}: settled inputs matched; ready=0x{obs.ingress_ready_mask:04x}, "
                  f"out_valid={obs.out_valid}, ingress={ingress_accepts}, "
                  f"egress={egress_accept}, uid={checked.accepted_uid!r}, full DAT matched")

        # Sample 1 is the first (and only) contract response at this leaf.
        assert deliveries == [(1, UID)], "exactly one same-sample lane-15 handoff at release"
        arbiter.finish()
    print("S-SINGLE finish: budget 4, one lane15-first handoff, two checked ready-high idles")
