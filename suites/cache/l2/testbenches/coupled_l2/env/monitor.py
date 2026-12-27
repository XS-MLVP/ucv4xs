"""Decode every public channel from a single settled pre-edge Bundle sample."""

from ..transactions import ChannelSample, CreditSample, EdgeSnapshot, ReadyMarkers
from .bundle import PUBLIC_FIELDS


def _tl_channels():
    for lane in range(4):
        for channel in "abcde":
            yield f"l1.{lane}.{channel}", f"auto_in_{lane}_{channel}", channel != "e"
    for channel in "ad":
        yield f"mmio.{channel}", f"auto_mmioBridge_mmio_in_{channel}", True


def _payload(name, prefix, *, handshake=False):
    if name in ("prefetch", "l3_prefetch"):
        return tuple(
            (field.name[len(prefix) + 1:], field.name)
            for field in PUBLIC_FIELDS
            if field.name.startswith(prefix + "_") and field.name != prefix + "_addr_valid"
        )
    stem = prefix + ("_bits_" if handshake else "_")
    return tuple(
        (field.name[len(stem):], field.name)
        for field in PUBLIC_FIELDS if field.name.startswith(stem) and field.name != prefix + "_valid"
    )


_FIELD_WIDTHS = {field.name: field.width for field in PUBLIC_FIELDS}

_TL = tuple(
    (name, prefix + "_valid", prefix + "_ready" if has_ready else None,
     _payload(name, prefix, handshake=True))
    for name, prefix, has_ready in _tl_channels()
)
_NOTICES = tuple(
    (name, prefix + valid, None, _payload(name, prefix, handshake=bits))
    for name, prefix, valid, bits in (
        ("hint.0", "io_l2_hint_0", "_valid", True),
        ("hint.1", "io_l2_hint_1", "_valid", True),
        ("tlb.request", "io_l2_tlb_req_req", "_valid", True),
        ("tlb.response", "io_l2_tlb_req_resp", "_valid", True),
        ("prefetch", "auto_pf_recv_in", "_addr_valid", False),
        ("l3_prefetch", "auto_l3_pf_recv_in", "_addr_valid", False),
        ("error", "io_error", "_valid", False),
    )
)
_CHI = tuple(
    (f"{side}.{channel}", f"io_lcreditCHI_{side}_{channel}")
    for side, channels in (("tx", ("req", "rsp", "dat")), ("rx", ("rsp", "dat", "snp")))
    for channel in channels
)

_LEVELS = (
    ("miss", "io_l2Miss"),
    ("translation.pmp_load", "io_l2_tlb_req_pmp_resp_ld"),
    ("translation.pmp_mmio", "io_l2_tlb_req_pmp_resp_mmio"),
    ("chi.tx_active", "io_lcreditCHI_txsactive"),
    ("chi.rx_active", "io_lcreditCHI_rxsactive"),
    ("chi.tx_link_request", "io_lcreditCHI_tx_linkactivereq"),
    ("chi.tx_link_ack", "io_lcreditCHI_tx_linkactiveack"),
    ("chi.rx_link_request", "io_lcreditCHI_rx_linkactivereq"),
    ("chi.rx_link_ack", "io_lcreditCHI_rx_linkactiveack"),
    ("chi.system_request", "io_lcreditCHI_syscoreq"),
    ("chi.system_ack", "io_lcreditCHI_syscoack"),
    *((field.name.removeprefix("io_"), field.name) for field in PUBLIC_FIELDS
      if field.name.startswith(("io_dft_", "io_perf_", "io_l2_fdbk_", "io_pfCtrlFromCore_"))),
    ("chi.node_id", "io_nodeID"),
)


def _bit(pins, name):
    value = pins[name]
    if value not in (0, 1):
        raise ValueError(f"{name}: unknown sampled control")
    return value


def ready_markers(pins):
    return ReadyMarkers(_bit(pins, "auto_in_0_b_ready"), _bit(pins, "auto_in_3_d_ready"))


def _channels(pins, specs):
    channels = []
    for name, valid, ready, payload in specs:
        channels.append(ChannelSample(
            name,
            _bit(pins, valid),
            _bit(pins, ready) if ready else None,
            tuple((key, pins[signal]) for key, signal in payload),
            tuple((key, _FIELD_WIDTHS[signal]) for key, signal in payload),
        ))
    return tuple(channels)


def decode_edge(pins, cycle):
    """Credit and valid-only notices are independent of TL ready/valid fires."""
    if _bit(pins, "clock") != 0:
        raise ValueError("edge inputs and payloads must come from settled low phase")
    return EdgeSnapshot(
        cycle, _bit(pins, "reset"), ready_markers(pins),
        _channels(pins, _TL),
        tuple(
            CreditSample(name, _bit(pins, prefix + "_flitpend"), _bit(pins, prefix + "_flitv"),
                         pins[prefix + "_flit"], _bit(pins, prefix + "_lcrdv"))
            for name, prefix in _CHI
        ),
        _channels(pins, _NOTICES),
        tuple((name, pins[signal]) for name, signal in _LEVELS),
    )


def cdp_observations(native):
    """Read real output handshakes and their stable payloads in the same phase."""
    translation = None
    if native.io_l2_tlb_req_req_valid.value:
        translation = (native.io_l2_tlb_req_req_bits_vaddr.value,
                       native.io_l2_tlb_req_req_bits_isPrefetch.value)
    flit = int(native.io_lcreditCHI_tx_req_flit.value) if native.io_lcreditCHI_tx_req_flitv.value else None
    return translation, flit
