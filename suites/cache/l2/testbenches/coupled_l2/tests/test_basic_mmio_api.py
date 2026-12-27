"""Complete one MMIO read through the public API on the real native DUT."""

import pytest

from suites.cache.l2.testbenches.coupled_l2.model import mmio_memory_word
from suites.cache.l2.testbenches.coupled_l2.transactions import MMIORequest, MMIOResponseExpectation


@pytest.mark.api
@pytest.mark.scenario("S-MMIO-RESP-NORMAL")
async def test_single_mmio_read_completes_with_independent_data(coupled_l2_env, ut_check):
    address = 0x80200008
    source = 0x1F
    request = MMIORequest.read(source=source, address=address, size=3)
    line_base = address - address % 32
    peer_payload = mmio_memory_word(line_base, 32)
    expected_data = mmio_memory_word(address, 8)

    async with coupled_l2_env:
        peer = coupled_l2_env.enable_basic_chi_read_peer(payload=peer_payload)
        offer = await coupled_l2_env.offer(request)
        accepted = await coupled_l2_env.wait_accepted(offer, timeout_cycles=64)
        assert accepted.request == request
        assert accepted.accepted_cycle >= accepted.offered_cycle

        response = await coupled_l2_env.wait_response(accepted, timeout_cycles=256)
        MMIOResponseExpectation.from_offer(offer, clean=True).check(response)
        assert response.uid == offer.uid
        assert response.beat_index == 0

        assert peer.request is not None
        assert peer.request.address == request.address
        assert peer.request.size == request.size

        ut_check("M-MMIO-RESP-SOURCE", expected=request.source, actual=response.source)
        ut_check("M-MMIO-RESP-DATA", expected=expected_data, actual=response.data)

        finished = await coupled_l2_env.finish(timeout_cycles=64, observe_cycles=2)
        peer.check_completed()
        ut_check(
            "M-MMIO-RESP-ONE",
            expected=(1, 1, 1, 0, 2),
            actual=(
                finished.offered,
                finished.accepted,
                finished.responded,
                len(coupled_l2_env.pending_acceptances),
                finished.observe_cycles,
            ),
        )
