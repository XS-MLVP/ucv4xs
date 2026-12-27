"""Pin binding and exclusive combinational input drive for TXSNP."""

from types import MappingProxyType

from toffee import Bundle, Scoreboard

from suites.cache.llc.testbenches.txsnp.checker import TXSNPChecker
from suites.cache.llc.testbenches.txsnp.coverage import CHECKPOINTS, GROUPS, SELFTEST_GROUP, sample_compared_snapshot
from suites.cache.llc.testbenches.txsnp.transactions import (
    TXSNPCompared,
    TXSNPOutput,
    TXSNPPortProbe,
    TXSNPRequest,
    TXSNPSnapshot,
)


# Native name -> (transaction attribute, unsigned width).
INPUT_PORTS = MappingProxyType({
    "io_task_valid": ("task_valid", 1),
    "io_task_bits_set": ("set_index", 13),
    "io_task_bits_bank": ("bank", 2),
    "io_task_bits_tag": ("tag", 27),
    "io_task_bits_snpVec_0": ("target_mask", 1),
    "io_task_bits_txnID": ("txn_id", 12),
    "io_task_bits_fwdNID": ("fwd_nid", 11),
    "io_task_bits_fwdTxnID": ("fwd_txn_id", 12),
    "io_task_bits_chiOpcode": ("chi_opcode", 7),
    "io_task_bits_retToSrc": ("ret_to_src", 1),
    "io_task_bits_doNotGoToSD": ("do_not_go_to_sd", 1),
    "io_snp_ready": ("snoop_ready", 1),
})
OUTPUT_PORTS = MappingProxyType({
    "io_task_ready": ("task_ready", 1),
    "io_snp_valid": ("snoop_valid", 1),
    "io_snp_bits_txnID": ("txn_id", 12),
    "io_snp_bits_fwdNID": ("fwd_nid", 11),
    "io_snp_bits_fwdTxnID": ("fwd_txn_id", 12),
    "io_snp_bits_opcode": ("opcode", 5),
    "io_snp_bits_addr": ("address", 45),
    "io_snp_bits_doNotGoToSD": ("do_not_go_to_sd", 1),
    "io_snp_bits_retToSrc": ("ret_to_src", 1),
    "io_snpMask_0": ("target_mask", 1),
})


class TXSNPBundle(Bundle):
    """Map the task, snoop and target-mask ports on the exported leaf."""

    @classmethod
    def bind_native(cls, dut):
        """Refuse missing, additional, aliased or incompatible native ports."""
        port_names = set(dut.GetXPort().GetKeys())
        expected = INPUT_PORTS.keys() | OUTPUT_PORTS.keys()
        if port_names != expected:
            raise ValueError(
                f"TXSNP port set mismatch: missing={sorted(expected - port_names)}, "
                f"unexpected={sorted(port_names - expected)}"
            )

        native_pins = {name: getattr(dut, name) for name in sorted(expected)}
        native_ids = set()
        for ports, direction in ((INPUT_PORTS, "input"), (OUTPUT_PORTS, "output")):
            for name, (_, width) in ports.items():
                pin = native_pins[name]
                native_id = pin.CSelf()
                if native_id in native_ids:
                    raise ValueError(f"TXSNP duplicate native pin: {name}")
                native_ids.add(native_id)

                # Picker uses XData width zero for scalar RTL ports.
                actual_width = pin.W() or 1
                has_direction = pin.IsInIO() if direction == "input" else pin.IsOutIO()
                if actual_width != width or not has_direction:
                    raise ValueError(
                        f"TXSNP {name}: expected {direction}[{width}], "
                        f"got input={pin.IsInIO()}, output={pin.IsOutIO()}, "
                        f"width={actual_width}"
                    )
        bundle = cls(native_pins, path="txsnp")
        bundle._input_claims = vars(dut).setdefault("_txsnp_input_claims", {})
        return bundle

    def claim_inputs(self, owner):
        """Grant the sole driver all input pins for this DUT instance."""
        if self._input_claims:
            raise RuntimeError("TXSNP input claim conflict: inputs already owned")
        self._input_claims.update(dict.fromkeys(INPUT_PORTS, owner))
        return MappingProxyType({name: getattr(self, name) for name in INPUT_PORTS})


class TXSNPDriver:
    """The fixture and transaction agent share this one native writer."""

    def __init__(self, bundle):
        self._pins = bundle.claim_inputs(type(self).__name__)
        for pin in self._pins.values():
            pin.AsImmWrite()

    def drive(self, values):
        if values.keys() != self._pins.keys():
            raise ValueError("TXSNP drive requires exactly the 12 input fields")
        for name, (_, width) in INPUT_PORTS.items():
            value = values[name]
            if type(value) is not int or not 0 <= value < (1 << width):
                raise ValueError(f"TXSNP {name} must be an unsigned {width}-bit integer")
        for name, pin in self._pins.items():
            pin.value = values[name]


def initialize_idle(dut):
    """Drive a deterministic inactive vector through the fixture-owned driver."""
    bundle = TXSNPBundle.bind_native(dut)
    driver = TXSNPDriver(bundle)
    driver.drive(dict.fromkeys(INPUT_PORTS, 0))
    dut.RefreshComb()
    return bundle, driver


class TXSNPMonitor:
    """Capture input readback and all outputs before the next vector can drive."""

    def __init__(self, bundle):
        self._pins = {
            name: getattr(bundle, name)
            for name in (*INPUT_PORTS, *OUTPUT_PORTS)
        }
        self._ordinal = 0

    def capture(self):
        pins = MappingProxyType({name: pin.value for name, pin in self._pins.items()})
        self._ordinal += 1
        request = TXSNPRequest(**{
            field: pins[name] for name, (field, _) in INPUT_PORTS.items()
        })
        output = TXSNPOutput(**{
            field: pins[name] for name, (field, _) in OUTPUT_PORTS.items()
        })
        return TXSNPSnapshot(self._ordinal, request, output), pins


class TXSNPEnv:
    """Transaction agent for explicitly ordered combinational probes.

    Each call drives, evaluates and captures one complete phase synchronously.
    The release's Execution/CombStable native sampling adapter aborts when
    converting this Picker build's SWIG result. RefreshComb is the exported
    combinational evaluation and uses the same driver as idle initialization.
    """

    def __init__(self, dut, *, functional_coverage):
        bundle, self._driver = dut._txsnp_binding
        self._refresh = dut.RefreshComb
        self._monitor = TXSNPMonitor(bundle)
        self._checker = TXSNPChecker(Scoreboard("txsnp.vector"))
        self._closed = False
        self._submitted = 0
        self._phase = "idle"
        self._request = None
        self._expected = None
        self._checkpoints = ()
        self._snapshot = None
        self._groups = (
            {group.name: group.instantiate(group.name) for group in GROUPS}
            if functional_coverage
            else {
                "txsnp.handoff": SELFTEST_GROUP.instantiate("txsnp.coverage_selftest", capture=False)
            }
        )

    def submit(self, request, expected, *, checkpoints=()):
        """Offer and drive one complete vector, without sampling or implying acceptance."""
        if self._closed:
            raise RuntimeError("TXSNP environment is closed")
        if self._phase != "idle":
            raise RuntimeError("TXSNP previous submission must be sampled and compared first")
        if not isinstance(request, TXSNPRequest):
            raise TypeError("submit requires a complete TXSNPRequest")
        if not isinstance(expected, TXSNPOutput):
            raise TypeError("submit requires a complete TXSNPOutput expected value")

        checkpoints = tuple(checkpoints)
        for checkpoint in checkpoints:
            check = CHECKPOINTS[checkpoint]
            if check["status"] != "active_structural":
                raise ValueError(f"{checkpoint} is open and has no functional bins")
            if check["group"] not in self._groups:
                raise ValueError(f"TXSNP coverage group unavailable for {checkpoint}")

        values = {
            name: getattr(request, field)
            for name, (field, _) in INPUT_PORTS.items()
        }
        self._checker.offer(request, expected)
        self._driver.drive(values)
        self._submitted += 1
        self._request = request
        self._expected = expected
        self._checkpoints = checkpoints
        self._snapshot = None
        self._phase = "submitted"
        return self._submitted

    def submit_port_probe(self, probe, expected, *, checkpoints=()):
        """Submit an explicitly structural port probe with no producer claim."""
        if not isinstance(probe, TXSNPPortProbe):
            raise TypeError("submit_port_probe requires TXSNPPortProbe")
        return self.submit(probe.request, expected, checkpoints=checkpoints)

    def sample(self):
        """Evaluate and capture one complete stable combinational observation."""
        if self._closed:
            raise RuntimeError("TXSNP environment is closed")
        if self._phase != "submitted":
            raise RuntimeError("sample requires one unmatched submission")
        self._refresh()
        snapshot, pins = self._monitor.capture()
        if snapshot.request != self._request:
            raise AssertionError(
                f"TXSNP vector {snapshot.ordinal} input readback differs from submitted request"
            )
        self._snapshot = snapshot
        self._pins = pins
        self._phase = "sampled"
        return snapshot

    @property
    def leaf_permitted(self):
        """Return this sampled vector's combinational valid/ready conjunction."""
        if self._phase != "sampled":
            raise RuntimeError("leaf_permitted is available after sample and before compare")
        return self._snapshot.permitted

    def compare(self):
        """Compare all request and output fields through the shared Checker path."""
        if self._closed:
            raise RuntimeError("TXSNP environment is closed")
        if self._phase != "sampled":
            raise RuntimeError("compare requires one sampled observation")
        snapshot = self._snapshot
        self._checker.observe(snapshot)
        for checkpoint in self._checkpoints:
            sample_compared_snapshot(
                self._groups, checkpoint, self._pins, dict.fromkeys(OUTPUT_PORTS, True),
            )
        compared = TXSNPCompared(snapshot)
        self._phase = "idle"
        self._request = None
        self._expected = None
        self._checkpoints = ()
        self._snapshot = None
        self._pins = None
        return compared

    def probe(self, request, expected, *, checkpoints=()):
        """Compatibility helper for one submit, sample, compare sequence."""
        self.submit(request, expected, checkpoints=checkpoints)
        snapshot = self.sample()
        self.compare()
        return snapshot

    def coverage_report(self, checkpoint):
        """Report local coverage for the group assigned to a checkpoint."""
        return self._groups[CHECKPOINTS[checkpoint]["group"]].report()

    def finish(self, expected_count):
        """Reconcile all offered, sampled, and compared vectors."""
        return self._checker.finish(expected_count)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self._closed = True
