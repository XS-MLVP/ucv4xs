"""Immutable transaction types for TlbStorageWrapper_3.

Field ranges follow the exported port widths in
``TlbStorageWrapper_3/component_spec.md`` and the unit semantics documented in
``ut_project/docs/spec/design/TlbStorageWrapper_3.md``.

Construction validates required fields, legal value ranges, page alignment of
large-page tags and unknown keys.  Requests are separate from accepted-cycle
records and response snapshots so the four stages (offer, accept, respond,
finish) stay distinguishable.
"""

from __future__ import annotations

from dataclasses import dataclass, field

_MISSING = object()


def _require(name, value):
    if value is _MISSING:
        raise TypeError(f"missing required field: {name}")


def _check_range(name, value, width):
    if type(value) is not int or not 0 <= value < (1 << width):
        raise ValueError(f"{name} must be an unsigned {width}-bit integer, got {value!r}")


def _check_bits(name, values, count, width):
    if not isinstance(values, (tuple, list)):
        raise TypeError(f"{name} must be a tuple or list of {count} values")
    if len(values) != count:
        raise ValueError(f"{name} must have {count} elements, got {len(values)}")
    for index, value in enumerate(values):
        _check_range(f"{name}[{index}]", value, width)


_LARGE_PAGE_TAG_LOW_BITS = {1: 6, 2: 15, 3: 24}


def _check_tag_alignment(level, tag):
    low_bits = _LARGE_PAGE_TAG_LOW_BITS.get(level)
    if low_bits is not None:
        mask = (1 << low_bits) - 1
        if tag & mask:
            raise ValueError(
                f"s1_tag must be aligned to the level={level} large-page boundary "
                f"(low {low_bits} bits zero), got {tag:#x}"
            )


@dataclass(frozen=True)
class WriteEntry:
    """One shared write-port payload; every unspecified input is zero.

    Required core fields are ``s1_tag``, ``s1_asid``, ``s1_level``, ``s1_n``,
    ``s1_v``, ``s1_ppn``, ``s1_ppn_low`` and ``s1_valididx``.  Other fields keep
    the specification's unspecified-input-zero convention.  Unknown keywords
    are rejected by the dataclass constructor.
    """

    s2xlate: int = 0
    s1_tag: int = _MISSING
    s1_asid: int = _MISSING
    s1_vmid: int = 0
    s1_n: int = _MISSING
    s1_pbmt: int = 0
    s1_perm_d: int = 0
    s1_perm_a: int = 0
    s1_perm_g: int = 0
    s1_perm_u: int = 0
    s1_perm_x: int = 0
    s1_perm_w: int = 0
    s1_perm_r: int = 0
    s1_level: int = _MISSING
    s1_v: int = _MISSING
    s1_ppn: int = _MISSING
    s1_ppn_low: tuple = _MISSING
    s1_valididx: tuple = _MISSING
    s1_pteidx: tuple = field(default_factory=lambda: (0,) * 8)
    s1_pf: int = 0
    s1_af: int = 0
    s2_tag: int = 0
    s2_vmid: int = 0
    s2_n: int = 0
    s2_pbmt: int = 0
    s2_ppn: int = 0
    s2_perm_d: int = 0
    s2_perm_a: int = 0
    s2_perm_x: int = 0
    s2_perm_w: int = 0
    s2_perm_r: int = 0
    s2_level: int = 0
    s2_gpf: int = 0
    s2_gaf: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self):
        for name in (
            "s1_tag",
            "s1_asid",
            "s1_n",
            "s1_level",
            "s1_v",
            "s1_ppn",
            "s1_ppn_low",
            "s1_valididx",
        ):
            _require(name, getattr(self, name))
        _check_range("s2xlate", self.s2xlate, 2)
        _check_range("s1_tag", self.s1_tag, 35)
        _check_range("s1_asid", self.s1_asid, 16)
        _check_range("s1_vmid", self.s1_vmid, 14)
        _check_range("s1_n", self.s1_n, 1)
        _check_range("s1_pbmt", self.s1_pbmt, 2)
        for name in (
            "s1_perm_d",
            "s1_perm_a",
            "s1_perm_g",
            "s1_perm_u",
            "s1_perm_x",
            "s1_perm_w",
            "s1_perm_r",
            "s1_v",
            "s1_pf",
            "s1_af",
            "s2_n",
            "s2_perm_d",
            "s2_perm_a",
            "s2_perm_x",
            "s2_perm_w",
            "s2_perm_r",
            "s2_gpf",
            "s2_gaf",
            "from_hw_prefetch",
        ):
            _check_range(name, getattr(self, name), 1)
        _check_range("s1_level", self.s1_level, 2)
        _check_range("s1_ppn", self.s1_ppn, 41)
        _check_bits("s1_ppn_low", self.s1_ppn_low, 8, 3)
        _check_bits("s1_valididx", self.s1_valididx, 8, 1)
        _check_bits("s1_pteidx", self.s1_pteidx, 8, 1)
        _check_range("s2_tag", self.s2_tag, 38)
        _check_range("s2_vmid", self.s2_vmid, 14)
        _check_range("s2_pbmt", self.s2_pbmt, 2)
        _check_range("s2_ppn", self.s2_ppn, 38)
        _check_range("s2_level", self.s2_level, 2)
        _check_tag_alignment(self.s1_level, self.s1_tag)
        if self.s1_n == 1 and self.s1_level != 0:
            raise ValueError(
                "s1_n=1 is only legal for a zero-level (level=0) entry, "
                f"got level={self.s1_level}"
            )

    def pin_fields(self):
        """Encode the write payload onto the exact exported pin names."""
        fields = {
            "io_w_valid": 1,
            "io_w_bits_data_s2xlate": self.s2xlate,
            "io_w_bits_data_s1_entry_tag": self.s1_tag,
            "io_w_bits_data_s1_entry_asid": self.s1_asid,
            "io_w_bits_data_s1_entry_vmid": self.s1_vmid,
            "io_w_bits_data_s1_entry_n": self.s1_n,
            "io_w_bits_data_s1_entry_pbmt": self.s1_pbmt,
            "io_w_bits_data_s1_entry_perm_d": self.s1_perm_d,
            "io_w_bits_data_s1_entry_perm_a": self.s1_perm_a,
            "io_w_bits_data_s1_entry_perm_g": self.s1_perm_g,
            "io_w_bits_data_s1_entry_perm_u": self.s1_perm_u,
            "io_w_bits_data_s1_entry_perm_x": self.s1_perm_x,
            "io_w_bits_data_s1_entry_perm_w": self.s1_perm_w,
            "io_w_bits_data_s1_entry_perm_r": self.s1_perm_r,
            "io_w_bits_data_s1_entry_level": self.s1_level,
            "io_w_bits_data_s1_entry_v": self.s1_v,
            "io_w_bits_data_s1_entry_ppn": self.s1_ppn,
            "io_w_bits_data_s1_pf": self.s1_pf,
            "io_w_bits_data_s1_af": self.s1_af,
            "io_w_bits_data_s2_entry_tag": self.s2_tag,
            "io_w_bits_data_s2_entry_vmid": self.s2_vmid,
            "io_w_bits_data_s2_entry_n": self.s2_n,
            "io_w_bits_data_s2_entry_pbmt": self.s2_pbmt,
            "io_w_bits_data_s2_entry_ppn": self.s2_ppn,
            "io_w_bits_data_s2_entry_perm_d": self.s2_perm_d,
            "io_w_bits_data_s2_entry_perm_a": self.s2_perm_a,
            "io_w_bits_data_s2_entry_perm_x": self.s2_perm_x,
            "io_w_bits_data_s2_entry_perm_w": self.s2_perm_w,
            "io_w_bits_data_s2_entry_perm_r": self.s2_perm_r,
            "io_w_bits_data_s2_entry_level": self.s2_level,
            "io_w_bits_data_s2_gpf": self.s2_gpf,
            "io_w_bits_data_s2_gaf": self.s2_gaf,
            "io_w_bits_data_fromHwPrefetch": self.from_hw_prefetch,
        }
        for index in range(8):
            fields[f"io_w_bits_data_s1_ppn_low_{index}"] = self.s1_ppn_low[index]
            fields[f"io_w_bits_data_s1_valididx_{index}"] = self.s1_valididx[index]
            fields[f"io_w_bits_data_s1_pteidx_{index}"] = self.s1_pteidx[index]
        return fields


@dataclass(frozen=True)
class ReadRequest:
    """Read payload for one of the three independent read ports.

    ``vpn`` is required; the low 3 bits select the subpage and the upper 35 bits
    are the tag.  ``s2xlate`` and ``from_hw_prefetch`` default to zero as
    unspecified inputs.
    """

    vpn: int
    s2xlate: int = 0
    from_hw_prefetch: int = 0

    def __post_init__(self):
        _check_range("vpn", self.vpn, 38)
        _check_range("s2xlate", self.s2xlate, 2)
        _check_range("from_hw_prefetch", self.from_hw_prefetch, 1)

    def pin_fields(self, port):
        return {
            f"io_r_req_{port}_valid": 1,
            f"io_r_req_{port}_bits_vpn": self.vpn,
            f"io_r_req_{port}_bits_s2xlate": self.s2xlate,
            f"io_r_req_{port}_bits_fromHwPrefetch": self.from_hw_prefetch,
        }


@dataclass(frozen=True)
class SfenceRequest:
    """Sfence request payload; normal global encoding is rs1=rs2=1, hv=hg=0."""

    rs1: int
    rs2: int
    addr: int = 0
    identifier: int = 0
    hv: int = 0
    hg: int = 0

    def __post_init__(self):
        _check_range("rs1", self.rs1, 1)
        _check_range("rs2", self.rs2, 1)
        _check_range("addr", self.addr, 50)
        _check_range("identifier", self.identifier, 16)
        _check_range("hv", self.hv, 1)
        _check_range("hg", self.hg, 1)

    @classmethod
    def plain_global(cls):
        return cls(rs1=1, rs2=1, addr=0, identifier=0, hv=0, hg=0)

    @property
    def is_plain_global(self):
        return (
            self.rs1 == 1
            and self.rs2 == 1
            and self.addr == 0
            and self.identifier == 0
            and self.hv == 0
            and self.hg == 0
        )

    def pin_fields(self):
        return {
            "io_sfence_valid": 1,
            "io_sfence_bits_rs1": self.rs1,
            "io_sfence_bits_rs2": self.rs2,
            "io_sfence_bits_addr": self.addr,
            "io_sfence_bits_id": self.identifier,
            "io_sfence_bits_hv": self.hv,
            "io_sfence_bits_hg": self.hg,
        }


@dataclass(frozen=True)
class CsrContext:
    """Persistent CSR identity and control context driven on every cycle."""

    satp_asid: int = 0
    vsatp_asid: int = 0
    hgatp_vmid: int = 0
    mbmc_BME: int = 0
    mbmc_CMODE: int = 0
    priv_fenceVirt: int = 0
    pfRefresh_enable: int = 0

    def __post_init__(self):
        _check_range("satp_asid", self.satp_asid, 16)
        _check_range("vsatp_asid", self.vsatp_asid, 16)
        _check_range("hgatp_vmid", self.hgatp_vmid, 16)
        for name in (
            "mbmc_BME",
            "mbmc_CMODE",
            "priv_fenceVirt",
            "pfRefresh_enable",
        ):
            _check_range(name, getattr(self, name), 1)

    def pin_fields(self):
        return {
            "io_csr_satp_asid": self.satp_asid,
            "io_csr_vsatp_asid": self.vsatp_asid,
            "io_csr_hgatp_vmid": self.hgatp_vmid,
            "io_csr_mbmc_BME": self.mbmc_BME,
            "io_csr_mbmc_CMODE": self.mbmc_CMODE,
            "io_csr_priv_fenceVirt": self.priv_fenceVirt,
            "io_csr_pfRefresh_enable": self.pfRefresh_enable,
        }


PERM_0_FIELDS = ("pf", "af", "v", "d", "a", "u", "x", "w", "r")
G_PERM_0_FIELDS = ("pf", "af", "d", "a", "x", "w", "r")


@dataclass(frozen=True)
class PortResponse:
    """Decoded response for one read port from the per-cycle snapshot.

    ``field_widths`` records the sampled width of every decoded output leaf for
    this cycle; ``ppn_width`` is kept as the dedicated PPN width check.
    """

    hit: int
    ppn_0: int
    ppn_width: int
    pbmt_0: int
    g_pbmt_0: int
    perm_0: dict
    g_perm_0: dict
    field_widths: dict

    @classmethod
    def from_snapshot(cls, snapshot, port):
        prefix = f"io_r_resp_{port}_bits_"
        widths = {}

        def read(field_name):
            leaf = snapshot[f"{prefix}{field_name}"]
            widths[field_name] = int(leaf.width)
            return leaf.as_int()

        hit = read("hit")
        ppn_0 = read("ppn_0")
        pbmt_0 = read("pbmt_0")
        g_pbmt_0 = read("g_pbmt_0")
        perm = {name: read(f"perm_0_{name}") for name in PERM_0_FIELDS}
        g_perm = {name: read(f"g_perm_0_{name}") for name in G_PERM_0_FIELDS}
        return cls(
            hit=hit,
            ppn_0=ppn_0,
            ppn_width=widths["ppn_0"],
            pbmt_0=pbmt_0,
            g_pbmt_0=g_pbmt_0,
            perm_0=perm,
            g_perm_0=g_perm,
            field_widths=widths,
        )


@dataclass(frozen=True)
class CycleResponse:
    """One sampled rising-edge response snapshot for the whole DUT."""

    tick: int
    snapshot: object
    ports: tuple
    multi_hit: int

    @classmethod
    def from_transfer(cls, transfer):
        snapshot = transfer.value
        ports = tuple(PortResponse.from_snapshot(snapshot, port) for port in range(3))
        event = getattr(transfer, "event", None)
        tick = getattr(event, "tick", -1)
        return cls(
            tick=tick,
            snapshot=snapshot,
            ports=ports,
            multi_hit=snapshot["io_multiHit"].as_int(),
        )


@dataclass(frozen=True)
class AcceptedTransaction:
    """Record of one request offered and sampled at a rising edge.

    The DUT has no ready/valid handshake: a request is accepted when its valid
    bit is driven for the rising edge.  ``accepted`` records whether a normal
    transaction (read, write or sfence) was sampled; the matching response is
    returned separately by the environment.
    """

    tick: int
    reads: tuple
    write: object
    sfence: object
    csr: CsrContext
    reset: int
    accepted: bool
    matrix_prefix: str = ""

    @property
    def read_ports(self):
        return tuple(port for port, _ in self.reads)


@dataclass(frozen=True)
class ExpectedPort:
    """Independent expected fields for one read port.

    ``hit`` is always compared.  Fields are compared only when supplied and,
    except for the always-visible hit bit, only when the expected hit is 1;
    miss cycles do not consume payload residue.  Expected values keep the
    specification width regardless of the sampled output width.
    """

    hit: int
    ppn_0: int | None = None
    pbmt_0: int | None = None
    g_pbmt_0: int | None = None
    perm_0: dict | None = None
    g_perm_0: dict | None = None

    def __post_init__(self):
        _check_range("hit", self.hit, 1)
        if self.ppn_0 is not None:
            _check_range("ppn_0", self.ppn_0, 36)
        if self.pbmt_0 is not None:
            _check_range("pbmt_0", self.pbmt_0, 2)
        if self.g_pbmt_0 is not None:
            _check_range("g_pbmt_0", self.g_pbmt_0, 2)
        for name, values, known in (
            ("perm_0", self.perm_0, PERM_0_FIELDS),
            ("g_perm_0", self.g_perm_0, G_PERM_0_FIELDS),
        ):
            if values is None:
                continue
            if not isinstance(values, dict):
                raise TypeError(f"{name} must be a dict, got {type(values)!r}")
            unknown = sorted(set(values) - set(known))
            if unknown:
                raise ValueError(f"{name} has unknown fields: {unknown}")
            for key, value in values.items():
                _check_range(f"{name}.{key}", value, 1)


SECTOR_LEAF_ASID = 3
SECTOR_LEAF_TAG = 0x2468
SECTOR_LEAF_PPN_PORT = 0x34560 >> 3
SECTOR_LEAF_VALIDIDX = (0, 0, 1, 0, 0, 0, 0, 0)
SECTOR_LEAF_PPN_LOW = (0, 0, 5, 0, 0, 0, 0, 0)
SECTOR_HIT_VPN = 0x12342
SECTOR_MISS_VPN = 0x12343
SECTOR_EXPECTED_PPN = 0x34565


def minimal_leaf_context():
    """Persistent CSR context for the minimal CK-SECTOR leaf transaction."""
    return CsrContext(satp_asid=SECTOR_LEAF_ASID)


def minimal_leaf_write():
    """Minimal legal 4 KiB leaf write from component_spec.md CK-SECTOR."""
    return WriteEntry(
        s2xlate=0,
        s1_tag=SECTOR_LEAF_TAG,
        s1_asid=SECTOR_LEAF_ASID,
        s1_level=0,
        s1_n=0,
        s1_v=1,
        s1_ppn=SECTOR_LEAF_PPN_PORT,
        s1_ppn_low=SECTOR_LEAF_PPN_LOW,
        s1_valididx=SECTOR_LEAF_VALIDIDX,
        s1_perm_r=1,
        s1_perm_a=1,
        s1_perm_x=1,
    )


def expected_cold_response():
    """Fixed independent expected for a cold query after reset."""
    return ExpectedPort(hit=0)


def expected_minimal_leaf(vpn):
    """Independent fixed oracle for the minimal CK-SECTOR leaf transaction.

    Derived only from the confirmed component_spec statement: tag 0x2468,
    valididx bit 2 only, entry ppn 0x34560>>3 and ppn_low[2]=5 combine to
    ppn_0=0x34565 for subpage 2; every other subpage or tag misses.
    """
    _check_range("vpn", vpn, 38)
    if (vpn >> 3) == SECTOR_LEAF_TAG and (vpn & 0x7) == 2:
        return ExpectedPort(hit=1, ppn_0=SECTOR_EXPECTED_PPN)
    return ExpectedPort(hit=0)
