"""Strict binding of the verified PBestOffsetPrefetch top-level ports."""

from dataclasses import dataclass

from toffee import Bundle, Field


@dataclass(frozen=True)
class Port:
    name: str
    width: int = 1
    driven: bool = True


def control_ports(index):
    suffix = "" if index == 0 else f"_{index}"
    bore = f"boreChildrenBd_bore{suffix}_"
    sram = f"sigFromSrams_bore{suffix}_"
    addr, word, mask = (9, 13, 1) if index == 0 else (6, 64, 64)
    array = (1, 1, 2, 2, 3, 3, 3, 3, 4)[index]
    return {
        "addr": Port(bore + "addr", addr),
        "addr_rd": Port(bore + "addr_rd", addr),
        "wdata": Port(bore + "wdata", word),
        "wmask": Port(bore + "wmask", mask),
        "re": Port(bore + "re"),
        "we": Port(bore + "we"),
        "rdata": Port(bore + "rdata", word, driven=False),
        "ack": Port(bore + "ack"),
        "selected_oh": Port(bore + "selectedOH"),
        "array": Port(bore + "array", array),
        **{field: Port(sram + field) for field in (
            "ram_hold", "ram_bypass", "ram_bp_clken", "ram_aux_clk",
            "ram_aux_ckbp", "ram_mcp_hold", "cgen",
        )},
    }


PORTS = {
    "platform": {"clock": Port("clock"), "reset": Port("reset")},
    "config": {
        "enable": Port("io_enable"),
        "delay": Port("io_pfCtrlOfDelayLatency", 10),
        "feedback": Port("io_fdbkDegree", 2),
    },
    "train": {
        "ready": Port("io_train_ready", driven=False),
        "valid": Port("io_train_valid"),
        "tag": Port("io_train_bits_tag", 32),
        "set": Port("io_train_bits_set", 10),
        "need_t": Port("io_train_bits_needT"),
        "source": Port("io_train_bits_source", 8),
    },
    "req": {
        "ready": Port("io_req_ready"),
        "valid": Port("io_req_valid", driven=False),
        "tag": Port("io_req_bits_tag", 32, driven=False),
        "set": Port("io_req_bits_set", 10, driven=False),
        "vaddr": Port("io_req_bits_vaddr", 44, driven=False),
        "need_t": Port("io_req_bits_needT", driven=False),
        "source": Port("io_req_bits_source", 8, driven=False),
        "pf_source": Port("io_req_bits_pfSource", 5, driven=False),
        "cdp_pf_depth": Port("io_req_bits_cdpPfDepth", 2, driven=False),
    },
    **{f"bank{index}": control_ports(index) for index in range(9)},
}


class PrefetchBundle:
    """Bind all top-level pins and expose one set for the transaction driver.

    The native backend owns clock. Every other input has exactly one Bundle
    field and is claimed through the transaction driver once Execution starts.
    Outputs and the clock have no transaction-driver claim.
    """

    def __init__(self, dut):
        self._xport = dut.GetXPort()
        declared = [port.name for group in PORTS.values() for port in group.values()]
        if len(set(declared)) != len(declared):
            raise ValueError("duplicate pin in PBestOffsetPrefetch Bundle")
        native = set(self._xport.GetKeys())
        missing, extra = set(declared) - native, native - set(declared)
        if missing or extra:
            raise ValueError(f"native port map differs: missing={sorted(missing)}, extra={sorted(extra)}")

        pins = {}
        for group in PORTS.values():
            for port in group.values():
                pin = self._xport.Get(port.name)
                if (bool(pin.IsInIO()), bool(pin.IsOutIO())) != (port.driven, not port.driven):
                    raise ValueError(f"{port.name}: expected DUT {'input' if port.driven else 'output'}")
                # Picker uses XData(0, ...) for a scalar bit.
                if (int(pin.W()) or 1) != port.width:
                    raise ValueError(f"{port.name}: expected {port.width} bits, got {pin.W()}")
                pins[port.name] = pin
        self.channels = Bundle({
            name: Bundle.bind(dut, {
                field: Field(port.name, width=port.width)
                for field, port in group.items()
            }, path=name)
            for name, group in PORTS.items()
        }, path="prefetch")
        self.driven = tuple(pins[p.name] for group in PORTS.values() for p in group.values()
                            if p.driven and p.name != "clock")
