"""Independent reference model for TlbStorageWrapper_3.

The model is derived only from the confirmed statements in
``TlbStorageWrapper_3/component_spec.md``:

- a read is sampled at a rising edge and its response is the next-cycle
  snapshot for that request;
- entries match on s2xlate, ASID/VMID identity (global entries exempt ASID),
  valid subpage bit, and aligned tag/level/N fields;
- level 1/2/3 hits take PPN bits [8:0]/[17:0]/[26:0] from the read VPN;
- N=1 zero-level entries take PPN[3:0] from the read VPN; ordinary zero-level
  entries take PPN[2:0] from the selected ``ppn_low`` subpage field.

It never reads DUT internals or copies actual output values.  Replacement-tree
victim choice is intentionally not modelled; callers only query entries whose
visibility is established by the scenario precondition.
"""

from __future__ import annotations

from dataclasses import replace

from .transactions import CsrContext, ExpectedPort


class TlbReferenceModel:
    """Transactional expectation source for driven writes and CSR context."""

    def __init__(self):
        self.csr = CsrContext()
        self.entries = []

    def reset(self):
        self.csr = CsrContext()
        self.entries = []

    def set_context(self, **kwargs):
        unknown = sorted(set(kwargs) - set(CsrContext.__dataclass_fields__))
        if unknown:
            raise ValueError(f"unknown CSR context fields: {unknown}")
        self.csr = replace(self.csr, **kwargs)
        return self.csr

    def write(self, entry):
        """Record one legal write whose target way does not overwrite a queried key."""
        self.entries.append(entry)
        return entry

    def write_same_way(self, entry):
        """Record a write established to overwrite the most recent same-way entry."""
        if not self.entries:
            raise RuntimeError("same-way overwrite has no previous entry")
        self.entries[-1] = entry
        return entry

    def clear_entries(self):
        """Record plain global sfence invalidation."""
        self.entries = []

    def _entry_hits(self, entry, vpn, s2xlate):
        if not entry.s1_v:
            return False
        if entry.s2xlate != s2xlate:
            return False
        has_s2 = s2xlate != 0
        if has_s2 and s2xlate == 2:
            asid_ok = True
        elif entry.s1_perm_g:
            asid_ok = True
        else:
            expected_asid = self.csr.vsatp_asid if has_s2 else self.csr.satp_asid
            asid_ok = entry.s1_asid == expected_asid
        if not asid_ok:
            return False
        if has_s2 and entry.s1_vmid != self.csr.hgatp_vmid:
            return False
        if (
            has_s2
            and s2xlate != 1
            and entry.s1_level == 0
            and entry.s1_n == 0
            and not entry.s1_pteidx[vpn & 0x7]
        ):
            return False

        tag = (vpn >> 3) & 0x7FFFFFFFF
        etag = entry.s1_tag
        level = entry.s1_level
        if (etag >> 24) != (tag >> 24):
            return False
        if level != 3 and ((etag >> 15) & 0x1FF) != ((tag >> 15) & 0x1FF):
            return False
        if level < 2 and ((etag >> 6) & 0x1FF) != ((tag >> 6) & 0x1FF):
            return False
        if level == 0:
            if entry.s1_n:
                if ((etag >> 1) & 0x1F) != ((tag >> 1) & 0x1F):
                    return False
            elif (etag & 0x3F) != (tag & 0x3F):
                return False
        if not entry.s1_valididx[vpn & 0x7]:
            return False
        return True

    @staticmethod
    def _entry_ppn(entry, vpn):
        ppn = (entry.s1_ppn & 0x1FFFFFFFF) << 3
        if entry.s1_level > 0:
            mask = (1 << (9 * entry.s1_level)) - 1
            ppn = (ppn & ~mask) | (vpn & mask)
        elif entry.s1_n:
            ppn = (ppn & ~0xF) | (vpn & 0xF)
        else:
            ppn = (ppn & ~0x7) | entry.s1_ppn_low[vpn & 0x7]
        return ppn & 0xFFFFFFFFF

    def expected_read(self, vpn, s2xlate=0):
        matches = [
            entry
            for entry in self.entries
            if self._entry_hits(entry, vpn, s2xlate)
        ]
        if not matches:
            return ExpectedPort(hit=0)
        if len(matches) > 1:
            raise RuntimeError(
                f"model multi-hit for vpn={vpn:#x} s2xlate={s2xlate}: {len(matches)} entries"
            )
        entry = matches[0]
        return ExpectedPort(hit=1, ppn_0=self._entry_ppn(entry, vpn))
