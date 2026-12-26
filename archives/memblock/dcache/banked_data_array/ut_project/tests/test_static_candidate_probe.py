"""Targeted dynamic probes for static review candidates (selftest / characterization).

These nodes are static-candidate characterization probes, not DUT functional
scenario credit and not an independent contract for open semantics.  Each probe
records real observed behavior for a specific hypothesis from
`ut_project/docs/reviews/BankedDataArray-static-review.md`.
"""

from __future__ import annotations

import pytest

from transactions import ReadRequest, WriteRequest, low_addr, way_en_for


def _read_req(port, *, set_index, base, way, bank_mask):
    addr = low_addr(set_index) | ((base // 8) << 4)
    return ReadRequest(
        port=port,
        addr=addr,
        addr_dup=addr,
        way_en=way_en_for(way),
        bank_mask=bank_mask,
        lqidx_flag=0,
        lqidx_value=0,
    )


@pytest.mark.selftest
async def test_static_probe_blocked_read_updates_shared_bank(env):
    """S-BDA-RD-SIDEEFF characterization.

    Static candidate: read_enable is derived from io_read_*_valid and
    bankMask without gating by ready/fire, so a read beat blocked by the
    previous-beat write mask still issues SRAM reads for banks in its bankMask
    and changes the shared bank output.  The shared-bank hold contract is open
    (BDA-READ-HOLD), so this probe records the factual side effect only; it is
    not a DUT pass/fail oracle.
    """
    await env.idle(1)
    await env.write(WriteRequest.single_bank(0, low_addr(10), 0, 0x1010))
    await env.write(WriteRequest.single_bank(1, low_addr(11), 0, 0x1111))
    await env.write(WriteRequest.single_bank(1, low_addr(12), 0, 0x1212))
    await env.write(WriteRequest.single_bank(0, low_addr(14), 0, 0x1414))
    await env.idle(1)

    # Establish observable shared-bank outputs through legal reads.
    r0 = await env.read(_read_req(0, set_index=10, base=0, way=0, bank_mask=1 << 0))
    assert r0.accepted == (True, False, False)
    assert env.read_response(0).slots[0] == 0x1010
    r1 = await env.read(_read_req(0, set_index=11, base=0, way=0, bank_mask=1 << 1))
    assert r1.accepted == (True, False, False)
    assert env.read_response(0).slots[1] == 0x1111
    await env.idle(1)

    # Write valid beat to bank 0 (set 14) without advancing to commit yet.
    pending = await env.write(
        WriteRequest.single_bank(0, low_addr(14), 0, 0x9999), wait_commit=False
    )
    assert pending.valid is True
    assert pending.committed is False

    # Blocked beat: port 0 bankMask includes the written bank 0, so ready=0.
    # The same bankMask also selects bank 1 with set 12 (unwritten by the mask).
    blocked = await env.read_cycle(
        [
            _read_req(
                0, set_index=12, base=0, way=0, bank_mask=(1 << 0) | (1 << 1)
            ),
            None,
            None,
        ]
    )
    assert blocked == [False, False, False]

    # Next legal read on port 1 selects only bank 0 at set 14 (new value); its
    # unselected slot 1 exposes the shared bank 1 output after the blocked beat.
    r2 = await env.read(_read_req(1, set_index=14, base=0, way=0, bank_mask=1 << 0))
    assert r2.accepted == (False, True, False)
    resp = env.read_response(1)
    assert resp is not None
    assert resp.slots[0] == 0x9999
    # Factual side effect: blocked port0 read still updated shared bank1 from
    # 0x1111 to set12 bank1 = 0x1212.  Open hold semantics stay unconfirmed.
    assert resp.slots[1] == 0x1212

    await env.finish()
