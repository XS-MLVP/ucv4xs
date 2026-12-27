"""Port-cut transactions (not system MBIST request/response identities)."""

from dataclasses import asdict, dataclass
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

# Physical precision from the fixed port observation contract. Binding and drive
# validation independently reject any change in the actual generated interface.
_COMMAND_FIELDS = (
    "array",
    "all",
    "req",
    "writeen",
    "readen",
    "be",
    "addr",
    "indata",
    "addr_rd",
)
_COMMAND_WIDTHS = {
    "upstream": (7, 1, 1, 1, 1, 64, 13, 256, 13),
    "lane0": (5, 1, 1, 1, 1, 64, 9, 256, 9),
    "lane1": (6, 1, 1, 1, 1, 8, 13, 148, 13),
    "lane2": (6, 1, 1, 1, 1, 8, 13, 148, 13),
    "lane3": (7, 1, 1, 1, 1, 8, 13, 148, 13),
    "lane4": (7, 1, 1, 1, 1, 8, 13, 148, 13),
}


def _coverage_module():
    # The registered coverage.py is not the third-party pytest coverage package.
    name = "l2_cache_pipeline_coverage"
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    previous = sys.modules.get(name)
    if previous is not None:
        if Path(previous.__file__).resolve() != path:
            raise ImportError(f"{name} is not the registered DUT coverage module")
        return previous
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[name]
        raise
    return module


_cov = _coverage_module()
Command = _cov.Command
Snapshot = _cov.Snapshot
CoverageObserver = _cov.CoverageObserver
LOCAL_CHECKS = frozenset(
    _cov.CHECKPOINT_REQUIREMENTS.keys() - _cov.OBSERVATION_GAPS.keys()
)
IDLE = Command(0, 0, 0, 0, 0, 0, 0, 0, 0)


def level(value, width, label):
    if type(value) is not int or not 0 <= value < 1 << width:
        raise ValueError(
            f"{label}: expected unsigned {width}-bit level, got {value!r}"
        )
    return value


def command_levels(command, group="upstream"):
    if type(command) is not Command:
        raise TypeError("a complete Command is required")
    if group not in _COMMAND_WIDTHS:
        raise ValueError(f"unknown command group: {group}")
    values = asdict(command)
    return {
        name: level(values[name], width, f"{group}.{name}")
        for name, width in zip(
            _COMMAND_FIELDS, _COMMAND_WIDTHS[group], strict=True
        )
    }


def validate_single_request(command):
    """Check the local single-target request domain in the verification spec."""
    command_levels(command)
    if command.req != 1 or command.all != 0:
        raise ValueError("single request requires req=1 and all=0")
    if command.array > 0x58:
        raise ValueError("single request array must hit 0x00..0x58")
    if command.readen + command.writeen != 1:
        raise ValueError("single request requires exactly one read/write enable")


@dataclass(frozen=True)
class Feedback:
    """One lane's pin levels. Ack is not a completion event."""

    ack: int
    outdata: int


def feedback_levels(feedback):
    if not isinstance(feedback, tuple) or len(feedback) != 5:
        raise ValueError("feedback must be a tuple of five simultaneous lanes")
    for i, item in enumerate(feedback):
        if type(item) is not Feedback:
            raise TypeError(f"lane{i}: expected Feedback")
        yield {
            "ack": level(item.ack, 1, f"lane{i}.ack"),
            "outdata": level(
                item.outdata,
                _COMMAND_WIDTHS[f"lane{i}"][7],
                f"lane{i}.outdata",
            ),
        }


@dataclass(frozen=True)
class PortsExpected:
    """Independent fixed vector/property result at one named stable boundary.

    Data may be excluded before the first known write to the return register.
    No field of a missing binding is fabricated. Coverage needs checked pre/post
    outputs; a partial expectation cannot make a coverage claim.
    """

    lanes: tuple[Command, ...]
    ack: int
    data: int | None

    def __post_init__(self):
        if not isinstance(self.lanes, tuple) or len(self.lanes) != 5:
            raise ValueError("expected command outputs for all five lanes")
        for i, lane in enumerate(self.lanes):
            command_levels(lane, f"lane{i}")
        level(self.ack, 1, "expected upstream ack")
        if self.data is not None:
            level(self.data, 256, "expected upstream data")


@dataclass(frozen=True)
class Expectation:
    outputs: PortsExpected
    source: str
    checked: frozenset[str] = frozenset()

    def __post_init__(self):
        if not isinstance(self.outputs, PortsExpected):
            raise TypeError("expected PortsExpected")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError("an independent expectation source is required")
        if not isinstance(self.checked, frozenset) or not self.checked <= LOCAL_CHECKS:
            raise ValueError("only local compared checkpoints can receive coverage")
        if self.checked and self.outputs.data is None:
            raise ValueError("partial output expectation cannot claim coverage")
