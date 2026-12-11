"""Known-bit local contrasts for the independently rebuilt native package."""

from dataclasses import replace

import pytest

from ..coverage import Dat
from ..transactions import Offer
from .test_txdat_local_opcode import check_path


@pytest.mark.parametrize("path", ["direct", "stored"])
@pytest.mark.parametrize("bit", [6, 7])
async def test_transaction_id_bit_aba(txdat_env, path, bit):
    async with txdat_env as agent:
        await agent.reset()
        for index, txn_id in enumerate((0, 1 << bit, 0)):
            sequence = index * (2 if path == "stored" else 1) + 1
            offer = Offer.local(f"id-{path}-{bit}-{sequence}", (1 << 511) | 1,
                off=0x20, corrupt=0, tgtID=0x421, txnID=txn_id, homeNID=0x335,
                dbID=0x817, chiOpcode=3, resp=1, fwdState=5, traceTag=1)
            low = Dat(tgtID=0x421, txnID=txn_id, homeNID=0x335, opcode=3,
                respErr=0, resp=1, dataSource=5, dbID=0x817, ccID=2, dataID=0,
                traceTag=1, be=0xFFFFFFFF, data=1, dataCheck=0xFFFFFFFE, poison=0)
            high = replace(low, dataID=2, data=1 << 255, dataCheck=0x7FFFFFFF)
            await check_path(agent, offer, (low, high), path, sequence)


async def test_quiet_first_evaluation_then_reset(txdat_quiet_start_env):
    async with txdat_quiet_start_env as agent:
        await agent.reset()
        offer = Offer.local("quiet-start", 1, off=0x20, corrupt=0,
            tgtID=1, txnID=2, homeNID=3, dbID=4, chiOpcode=3,
            resp=1, fwdState=5, traceTag=0)
        low = Dat(tgtID=1, txnID=2, homeNID=3, opcode=3, respErr=0,
            resp=1, dataSource=5, dbID=4, ccID=2, dataID=0, traceTag=0,
            be=0xFFFFFFFF, data=1, dataCheck=0xFFFFFFFE, poison=0)
        high = replace(low, dataID=2, data=0, dataCheck=0xFFFFFFFF)
        await check_path(agent, offer, (low, high), "direct", 1)
