"""Native Toffee Bundle bindings for the seven CK-SIDE-SAMPLE interrupt paths."""

from contextlib import contextmanager
from weakref import WeakKeyDictionary

from toffee import Bundle

from suites.cache.l2.testbenches.l2top.coverage import IRQ_LANE_NAMES, IRQ_PORT_BINDINGS


class IrqBundle:
    """Bind each public Tile input and core-side output by business lane."""

    _claims = WeakKeyDictionary()

    def __init__(self, dut):
        self._dut = dut
        seen = {}
        self._input_names = {}
        output_names = {}
        for lane, family, suffix in IRQ_PORT_BINDINGS:
            self._input_names[lane] = f"auto_inner_{family}_in_{suffix}"
            output_names[lane] = f"auto_inner_{family}_out_{suffix}"
        # The fixture owns clock, reset, and DFT controls.
        self._source = Bundle({
            lane: self._bind(field, "In", seen)
            for lane, field in self._input_names.items()
        }, path="l2top.irq_source")
        self._sink = Bundle({
            lane: self._bind(field, "Out", seen)
            for lane, field in output_names.items()
        }, path="l2top.irq_sink")

    def _bind(self, field, direction, seen):
        try:
            signal = getattr(self._dut, field)
            actual_direction = signal.mIOType
            actual_width = signal.mWidth
            expected_direction = getattr(signal, direction)
        except AttributeError as exc:
            raise ValueError(f"IRQ bundle: missing native field or metadata for {field}") from exc
        if actual_direction != expected_direction:
            raise ValueError(f"IRQ bundle: {field} expected direction {direction}, got {actual_direction}")
        # XData uses width 0 to represent scalar HDL ports.
        if actual_width not in (0, 1):
            raise ValueError(f"IRQ bundle: {field} expected width 1, got {actual_width}")
        if id(signal) in seen:
            raise ValueError(f"IRQ bundle: duplicate native signal for {field} and {seen[id(signal)]}")
        seen[id(signal)] = field
        return signal

    @contextmanager
    def claim_inputs(self, owner):
        """Give one driver on this DUT the seven input handles until it closes."""
        if self._dut in self._claims:
            field = next(iter(self._input_names.values()))
            existing = self._claims[self._dut]
            raise RuntimeError(f"IRQ input claim conflict on {field}: {owner!r} vs {existing!r}")
        self._claims[self._dut] = owner
        try:
            yield tuple(self._source.values())
        finally:
            del self._claims[self._dut]

    def snapshot(self):
        """Read values and sampled widths for all public pairs in one phase."""
        source = self._source.sample()
        sink = self._sink.sample()
        return (
            tuple(int(source[lane]) for lane in IRQ_LANE_NAMES),
            tuple(int(sink[lane]) for lane in IRQ_LANE_NAMES),
            tuple(int(source[lane].width) for lane in IRQ_LANE_NAMES),
            tuple(int(sink[lane].width) for lane in IRQ_LANE_NAMES),
        )

    def sample(self):
        """Read all input and output levels in a single simulator phase."""
        inputs, outputs, _, _ = self.snapshot()
        return inputs, outputs



class ColdBundle:
    """Public RN0 and TileLink signals. No internal SinkA ID translation."""

    def __init__(self, dut):
        lane = "auto_inner_l1_l2_fabric_in_2_"
        names = {s: lane + s for s in ("a_ready", "a_valid", "d_ready", "d_valid")}
        for ch, fields in (
            ("a", "opcode param size source address user_alias user_reqSource corrupt"),
            ("d", "opcode param size source sink denied data corrupt"),
        ):
            for field in fields.split():
                names[ch + "_" + field] = lane + ch + "_bits_" + field
        for client in ("l1_l2_fabric_in_0", "l1_l2_fabric_in_1", "ptw_to_l2_buffer_in"):
            for ch in ("a", "d"):
                names[client + "_" + ch] = "auto_inner_" + client + "_" + ch + "_valid"
        for field in (
            "tx_linkactivereq tx_linkactiveack rx_linkactivereq rx_linkactiveack "
            "syscoreq syscoack rxsactive txsactive tx_req_lcrdv tx_rsp_lcrdv "
            "tx_dat_lcrdv tx_req_flitv tx_req_flit tx_rsp_flitv tx_dat_flitv "
            "rx_dat_lcrdv rx_dat_flitpend rx_dat_flitv rx_dat_flit"
        ).split():
            names[field] = "io_chi_" + field
        names["node"] = "io_nodeID"
        self.signals = {k: getattr(dut, v) for k, v in names.items()}
        self.inputs = {k: p for k, p in self.signals.items() if p.mIOType == p.In}
        self.snapshot = Bundle(self.signals, path="l2top.cold")
