"""Offline transaction-contract self-checks; no native DUT construction."""
from __future__ import annotations

import pytest

from suites.memblock.mmu.testbenches.shared.tests.transaction_helpers import Signal, _dut
from suites.memblock.mmu.testbenches.ptwfilter.env.ptw import FilterEnv
from suites.memblock.mmu.testbenches.ptwfilter.transactions import Req

pytestmark = pytest.mark.selftest


async def test_offer_is_a_single_valid_pulse_not_an_allocation_ack():
    env = FilterEnv.__new__(FilterEnv)
    env.req_valid = Signal()
    env.req_vpn = Signal()
    env.req_s2 = Signal()
    env.req_getgpa = Signal()
    samples = []

    async def edge():
        samples.append((env.req_valid.value, env.req_vpn.value, env.req_s2.value, env.req_getgpa.value))

    env.edge = edge
    assert await env.offer_request(Req(0x20000, 3, 1)) is None
    assert samples == [(1, 0x20000, 3, 1)]
    assert env.req_valid.value == 0


def test_structural_ptw_response_is_a_named_channel_operation():
    env = FilterEnv.__new__(FilterEnv)
    env.ptw_resp_pins = {name: Signal() for name in
                         ("s2xlate", "s1_entry_tag", "s1_entry_ppn",
                          "s2_entry_tag", "s2_entry_ppn", "s1_entry_asid")}
    env.ptw_resp_valid = Signal()
    env.dut = _dut()
    env.drive_structural_ptw_response(
        s2xlate=3, s1_entry_tag=7, s1_entry_ppn=9, s2_entry_tag=11,
        s2_entry_ppn=13)
    assert env.ptw_resp_pins["s1_entry_asid"].value == 0
    assert {name for name, pin in env.ptw_resp_pins.items() if pin.value} == {
        "s2xlate", "s1_entry_tag", "s1_entry_ppn", "s2_entry_tag",
        "s2_entry_ppn"}
    # Unspecified leaves keep their current stress value; filling selected
    # payload bits must not silently drop the rest of the all-ones endpoint.
    for name in ("s1_entry_asid", "s2xlate", "s1_entry_tag", "s1_entry_ppn",
                 "s2_entry_tag", "s2_entry_ppn"):
        env.ptw_resp_pins[name].Set(1)
    env.drive_structural_ptw_response(s2xlate=0)
    assert env.ptw_resp_pins["s2xlate"].value == 0
    assert all(env.ptw_resp_pins[name].value == 1 for name in
               ("s1_entry_asid", "s1_entry_tag", "s1_entry_ppn",
                "s2_entry_tag", "s2_entry_ppn"))
    # Releasing valid keeps the payload stress levels.
    env.drive_ptw_response_valid(1)
    env.clear_ptw_response()
    assert env.ptw_resp_valid.value == 0
    assert env.ptw_resp_pins["s1_entry_asid"].value == 1
    assert env.ptw_resp_pins["s2_entry_ppn"].value == 1
