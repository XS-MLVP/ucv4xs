"""Shared legal-stimulus and independent-observation helpers for scenarios.

These helpers build width-legal ``EnqRequest`` payloads and drive only the
documented transaction API (``Env.request``/``Env.respond``/``Env.wait``) plus
the owned static input bank for wakeup/cancel/flush.  Expected values are
reconstructed from the test-side accepted history; the helpers never read DUT
internals to build an expectation.

A source is made float-wakeable by setting ``srcType[i][1]`` (the documented
``fpRen`` bit); a source is left not-ready with ``srcState_i=0`` and later woken
through the ``fpWbM2Vec`` group.  When several live entries share the same
``psrc_0`` one M2 writeback hit readies them together, which lets the arbiter be
observed with several simultaneous candidates.
"""

from __future__ import annotations

import asyncio

from .transactions import EnqRequest, IssueSample

__all__ = [
    "DEFAULT_PSRC0",
    "accept_one",
    "collect_valid",
    "fields",
    "make_request",
    "not_ready_request",
    "rob_values",
    "wake_m2",
]

DEFAULT_PSRC0 = 0x60


def fields(**overrides: int) -> dict[str, int]:
    """A full, width-legal payload whose sources are float-wakeable and ready."""
    data: dict[str, int] = {
        "fuType": 0x0000_0001,
        "opcode": 0x100,
        "src12Rev": 0,
        "srcType_0": 0b0010,
        "srcType_1": 0b0010,
        "srcType_2": 0b0010,
        "uopIdx": 0,
        "lastUop": 1,
        "fpWen": 1,
        "frm": 0,
        "fflagsWen": 1,
        "latency": 1,
        "robIdx_flag": 0,
        "robIdx_value": 1,
        "robIdx_isFormer": 0,
        "chanelIdx": 1,
        "psrc_0": 0x50,
        "psrc_1": 0x51,
        "psrc_2": 0x52,
        "pdest": 0x40,
        "srcState_0": 1,
        "srcState_1": 1,
        "srcState_2": 1,
    }
    data.update(overrides)
    return data


def make_request(tag: str, **overrides: int) -> EnqRequest:
    return EnqRequest.from_fields(fields(**overrides), tag=tag)


def not_ready_request(tag: str, rob: int, *, psrc0: int = DEFAULT_PSRC0,
                      **overrides: int) -> EnqRequest:
    """One legal entry whose source 0 is not ready (others ready)."""
    base = fields(robIdx_value=rob, psrc_0=psrc0, srcState_0=0,
                  srcState_1=1, srcState_2=1)
    base.update(overrides)
    return EnqRequest.from_fields(base, tag=tag)


async def accept_one(env, request: EnqRequest, slot: int = 0):
    """Offer one legal request and require acceptance; return the outcome."""
    outcome = await env.request(request, slot=slot)
    assert outcome.accepted is True, f"{request.tag!r} was not accepted"
    assert outcome.masked is False
    return outcome


async def _dual_accept(env, slot0: EnqRequest, slot1: EnqRequest):
    """Accept two entries on the same rising edge through the two channels."""
    return await asyncio.gather(env.request(slot0, slot=0),
                                env.request(slot1, slot=1))


def collect_valid(env) -> list[IssueSample]:
    """Take all valid egress samples captured so far and clear the buffer."""
    return [sample for sample in env.take_issues() if sample.valid]


def rob_values(samples: list[IssueSample]) -> list[int]:
    return [int(sample.bits["robIdx_value"]) for sample in samples]


async def wake_m2(env, *, index: int = 0, pdest: int = DEFAULT_PSRC0,
                  edges: int = 1) -> None:
    """Pulse one fpWbM2Vec port for ``edges`` rising edges, then release it."""
    env.pin_bank.set_wakeup("fpWbM2Vec", index, wen=1, pdest=pdest, is_load=0)
    try:
        await env.wait(edges)
    finally:
        env.pin_bank.clear_wakeup("fpWbM2Vec", index)
