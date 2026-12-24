"""Directed dynamic probe for static candidate SR-02 (MemCtrl_RTL/SSIT.sv:1166).

The static review hypothesises that a non-load-only SSIT update arriving while
the post-reset valid scrub is running replaces the scrub write address
(`valid_array_io_waddr_0 = _GEN_4 ? ldpc : state ? resetStepCounter : 0`,
SSIT.sv:1165-1166) while the scrub write enable is still forced high by
`state` (SSIT.sv:10560).  The address that `resetStepCounter` is pointing at on
that edge would then never receive the required `valid=0` write and could keep
its pre-reset valid bit.

Independent expectation (R-RESET, design/MemCtrl.md:421-424 and
provided P-RESET-RECOVERY:279-283)
    After reset release the 11-bit resetStepCounter walks 0..0x3FF and writes
    valid=0 once per address across 1024 edges; when the window ends every
    SSIT valid bit is 0.  A legal update inside the window only writes the two
    addresses it names, and those addresses are still later in the sweep, so
    the sweep must clear them too.  The expected post-window state is
    therefore all-zero; nothing in these tests reads a DUT-internal value.

Stimulus legality
    Reset is released with the clock running (P-RESET-RECOVERY stimulus
    condition).  The injected update is a normal registered mempred update
    driven through the existing transaction API with stable 10-bit ldpc/stpc
    values; both addresses were written valid before the reset so the update
    takes the "both sides assigned" path rather than depending on random
    uninitialised state.  The exact reset-release sequence remains an open
    item of R-LEGAL-INPUT/OPEN-ENV-01 and is recorded with the result.

Pairing
    `test_sr02_scrub_control_all_preset_entries_cleared` is the no-injection
    control on the same preset set.  `..._update_in_scrub_window` injects the
    update.  A residual valid=1 in the sentinel set is a DUT failure under the
    confirmed R-RESET scrub rule and must stay FAIL, not be relaxed.
"""

#: Sentinel addresses: all low enough to be swept inside the first 16 edges,
#: so whichever scrub slot the update steals is in this set.
SENTINELS = tuple(range(0x001, 0x011))

#: Two addresses preset to valid=1 before reset so the injected update is
#: unambiguously "both sides assigned" (_GEN == 2'b11).  They are outside the
#: sentinel set and are swept much later than the injection edge.
PAIR = (0x020, 0x021)


async def _zero_csr(env):
    await env.set_csr(
        lvpred_disable=0,
        no_spec_load=0,
        storeset_wait_store=0,
        lvpred_timeout=0,
    )
    await env.advance(1)


async def _preset(env, addresses):
    for address in addresses:
        await env.update(valid=1, ldpc=address, stpc=address)
        await env.advance(5)


async def _read_valid(env, address):
    receipt = await env.read(lane=0, ren=1, raddr=address)
    assert receipt.response is not None
    assert receipt.response.latency_edges == 1
    return receipt.response.results[0]["valid"]


async def _check_sentinels(env, expected, context):
    observed = {}
    for address in SENTINELS:
        observed[address] = await _read_valid(env, address)
    mismatched = {address: value for address, value in observed.items() if value != expected}
    assert not mismatched, (
        "%s: independent scrub model expects valid=%d for every sentinel after "
        "the 1024-edge sweep; observed mismatches %s"
        % (context, expected, {hex(address): value for address, value in mismatched.items()})
    )
    return observed


async def _seed_and_confirm(env):
    """Known table state: a completed scrub, then preset sentinels + pair."""

    await env.reset(cycles=2)
    await env.advance(1024)  # first, known post-reset sweep
    await _zero_csr(env)
    addresses = SENTINELS + PAIR
    await _preset(env, addresses)
    # Independent pre-state evidence: every preset address reads valid=1.
    for address in addresses:
        assert await _read_valid(env, address) == 1, (
            "SR-02 precondition: preset address %s did not read valid=1" % hex(address)
        )
    return addresses


async def test_sr02_scrub_control_all_preset_entries_cleared(env):
    """Control arm: no update during the post-reset scrub; all sentinels clear."""

    await _seed_and_confirm(env)
    await env.reset(cycles=2)  # release edge is the first sweep edge
    await env.advance(1030)  # more than the full 1024-edge sweep
    await _check_sentinels(env, 0, "SR-02 control")
    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0


async def test_sr02_scrub_update_in_window(env):
    """Injection arm: one non-load-only update inside the 1024-edge sweep."""

    await _seed_and_confirm(env)
    await env.reset(cycles=2)
    # Both PAIR addresses are still valid, so _GEN == 2'b11: port0 writes
    # ldpc and port1 writes stpc, and the scrub address selector is replaced
    # on the edge where this registered update reaches s2.
    await env.update(valid=1, ldpc=PAIR[0], stpc=PAIR[1])
    await env.advance(1030)
    await _check_sentinels(env, 0, "SR-02 injection")
    await env.advance(2)
    status = await env.finish(timeout_cycles=8, observe_cycles=2)
    assert status.failed == 0
    assert not status.violations
    assert status.pending_reads == 0
