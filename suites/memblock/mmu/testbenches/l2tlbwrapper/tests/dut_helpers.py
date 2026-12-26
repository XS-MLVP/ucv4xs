"""Shared legal-stimulus helpers for L2TLBWrapper scenario tests."""

import pytest


async def configure_sv39(env, *, satp_ppn=0x2000, satp_asid=0):
    """Configure PMP/PMA and an Sv39 root table; settle the flush delay."""
    await env.configure_pmp_allow_all()
    await env.pulse_fence(cycles=1, rs1=0, rs2=0, addr=0, id=0, hv=0, hg=0)
    await env.run_cycles(4)
    env.set_csr(
        satp_mode=8,
        satp_asid=satp_asid,
        satp_ppn=satp_ppn,
        vsatp_mode=0,
        vsatp_asid=0,
        vsatp_ppn=0,
        hgatp_mode=0,
        hgatp_vmid=0,
        hgatp_ppn=0,
    )
    env.set_csr(satp_changed=1)
    await env.run_cycles(1)
    env.set_csr(satp_changed=0)
    await env.run_cycles(3)


def make_pte(ppn, *, v=1, r=0, w=0, x=0, u=0, g=0, a=0, d=0, pbmt=0, n=0):
    """Build a 64-bit RISC-V Sv39 PTE from its fields."""
    pte = v & 1
    pte |= (r & 1) << 1
    pte |= (w & 1) << 2
    pte |= (x & 1) << 3
    pte |= (u & 1) << 4
    pte |= (g & 1) << 5
    pte |= (a & 1) << 6
    pte |= (d & 1) << 7
    pte |= (pbmt & 0x3) << 61
    pte |= (n & 0x1) << 63
    pte |= (ppn & ((1 << 44) - 1)) << 10
    return pte


def single_high_half_actual_outcome(payload):
    """Summarize the R0 leaf outcome for a single-beat high-half PTE return."""
    if int(payload["s1_pf"]):
        return ("fault",)
    return (
        "leaf",
        int(payload["s1_entry_ppn"]),
        int(payload["s1_entry_level"]),
        int(payload["s1_entry_perm_r"]),
        int(payload["s1_entry_perm_w"]),
        int(payload["s1_entry_perm_x"]),
    )


def single_high_half_outcome_ok(payload, current_pte):
    """Accept only a fault or the current PTE leaf, never the stale high half."""
    outcome = single_high_half_actual_outcome(payload)
    if outcome == ("fault",):
        return True
    current_ppn = ((int(current_pte) >> 10) & ((1 << 44) - 1)) >> 3
    return outcome == ("leaf", current_ppn, 0, 1, 1, 1)


def vpn_slice(vpn, level):
    """Return the 9-bit VPN slice used at Sv39 level 2/1/0."""
    shift = {2: 18, 1: 9, 0: 0}[level]
    return (vpn >> shift) & 0x1FF


def pte_slot(vpn, level):
    """Return the 8-byte PTE index 0..7 inside the 64-byte cache line."""
    return vpn_slice(vpn, level) & 0x7


def aligned_line(ppn, vpn_slice_value):
    """Return the 64-byte aligned A request address for a PTE table line."""
    return ((ppn << 12) | (vpn_slice_value << 3)) & ~0x3F


async def pulse_flush(env, source):
    """Drive one single-cycle legal flush/configuration-change event."""
    if source == "f_valid":
        await env.pulse_fence(cycles=1, rs1=0, rs2=0, addr=0, id=0, hv=0, hg=0)
        return
    field = {
        "satp_changed": "satp_changed",
        "vsatp_changed": "vsatp_changed",
        "hgatp_changed": "hgatp_changed",
        "virt_changed": "priv_virtChanged",
    }[source]
    env.set_csr(**{field: 1})
    await env.run_cycles(1)
    env.set_csr(**{field: 0})


async def wait_a_valid(env, *, timeout_cycles=200):
    """Wait with a_ready=0 until an A request is presented; return snapshot."""
    env.set_a_ready(0)
    for _ in range(timeout_cycles):
        snap = await env.run_cycles(1)
        if snap.ch("a_out")["valid"]:
            return snap
    raise TimeoutError("A valid not observed within bounded window")


async def wait_first_a_handshake(env, *, timeout_cycles=200):
    """Enable a_ready and wait for one A handshake; return the ledger event."""
    seen = len(env.a_accepted_events)
    env.set_a_ready(1)
    for _ in range(timeout_cycles):
        await env.run_cycles(1)
        if len(env.a_accepted_events) > seen:
            return env.a_accepted_events[seen]
    raise TimeoutError("A handshake not observed within bounded window")
