"""Functional coverage sampled from real IMSIC transactions."""

from toffee import Bin, CoverGroupDef, CoverPointDef


PRIORITY = CoverGroupDef("machine_priority", (
    CoverPointDef("mtopei", {
        "empty": Bin.values(0),
        "only_37": Bin.values(0x00250025),
        "winner_5": Bin.values(0x00050005),
    }, description="[CK-PRIORITY] Complete observed M-file topei at the comparison edge"),
))

WRITE_OPERATIONS = CoverGroupDef("write_operation", (
    CoverPointDef("operation", {
        "no_write": Bin.values(0),
        "write": Bin.values(1),
        "set_bits": Bin.values(2),
        "clear_bits": Bin.values(3),
    }, description="[CK-WRITE] CSR write operation accepted by the selected file"),
))

FILE_ROUTES = CoverGroupDef("file_route", (
    CoverPointDef("file_index", {
        "m": Bin.values(0),
        "s": Bin.values(1),
        "vs1": Bin.values(2),
        "vs2": Bin.values(3),
        "vs3": Bin.values(4),
        "vs4": Bin.values(5),
        "vs5": Bin.values(6),
        "vs6": Bin.values(7),
        "vs7": Bin.values(8),
    }, description="[CK-MSI, CK-CSR] Observed target file for CSR and MSI traffic"),
))

CLAIM_ROUTES = CoverGroupDef("claim_route", (
    CoverPointDef("file_index", {
        "m": Bin.values(0),
        "s": Bin.values(1),
        "vs1": Bin.values(2),
        "vs2": Bin.values(3),
        "vs3": Bin.values(4),
        "vs4": Bin.values(5),
        "vs5": Bin.values(6),
        "vs6": Bin.values(7),
        "vs7": Bin.values(8),
    }, description="[CK-CLAIM] Claim applied to the selected interrupt file"),
))

RESET_KINDS = CoverGroupDef("reset_kind", (
    CoverPointDef("kind", {
        "idle": Bin.values(0),
        "msi_inflight": Bin.values(1),
    }, description="[CK-RESET] Functional reset with idle and in-flight MSI state"),
))


class PriorityCoverage:
    def __init__(self):
        self.group = PRIORITY.instantiate("imsic.machine_priority")

    def observe(self, mtopei):
        self.group.sample({"mtopei": mtopei})


class ProtocolCoverage:
    def __init__(self):
        self.write = WRITE_OPERATIONS.instantiate("imsic.write_operation")
        self.route = FILE_ROUTES.instantiate("imsic.file_route")
        self.claim = CLAIM_ROUTES.instantiate("imsic.claim_route")
        self.reset = RESET_KINDS.instantiate("imsic.reset_kind")

    def observe_write(self, operation):
        self.write.sample({"operation": operation})

    def observe_route(self, file_index):
        self.route.sample({"file_index": file_index})

    def observe_claim(self, file_index):
        self.claim.sample({"file_index": file_index})

    def observe_reset(self, kind):
        self.reset.sample({"kind": kind})
