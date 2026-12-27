"""Compare a complete observed window and account for its local obligation."""

from dataclasses import fields

from toffee import Scoreboard, ScoreboardMismatch

from suites.soc.mbist.testbenches.l2_slice1_pipeline.coverage import ComparedWindow
from suites.soc.mbist.testbenches.l2_slice1_pipeline.env.bundle import DRIVEN_PORTS, OUTPUT_PORTS, PORTS
from suites.soc.mbist.testbenches.l2_slice1_pipeline.transactions import Forward, Phase


_READBACK = "mbist_outdata"
_FIXED_OUTPUTS = OUTPUT_PORTS - {_READBACK}
_FORWARD_CHECKS = frozenset(("CK-SELECT", "CK-MISS", "CK-PAYLOAD", "CK-WIDTH", "CK-REQ", "CK-ACK"))
_RETURN_CHECKS = frozenset(("CK-RETURN", "CK-EMPTY", "CK-COVER-EMPTY", "CK-RESET", "CK-RECOVERY"))


class WindowMismatch(AssertionError):
    """Actual timing, drive or response differed at the named checkpoint."""


class OutstandingWindows(AssertionError):
    """An offered observation window has no successful comparison."""


def _output_fields(expected):
    return {
        **{f"toNextPipeline_{lane}_{field.name}": getattr(forward, field.name)
           for lane, forward in enumerate((expected.lane0, expected.lane1))
           for field in fields(Forward)},
        "mbist_ack": expected.ack,
        **({_READBACK: expected.readback} if expected.readback is not None else {}),
    }


class WindowChecker:
    """Keep only local windows pending. The leaf has no acceptance/commit tag."""

    def __init__(self, coverage):
        self._coverage = coverage
        self._scoreboard = Scoreboard("l2_slice1_pipeline.window")
        self._serial = 0
        self._pending = {}
        self._readback_known = False
        self._finished = False

    def offer(self, phase):
        if self._finished or self._pending:
            raise OutstandingWindows("new window requires an active checker with no pending window")
        self._serial += 1
        self._pending[self._serial] = phase
        return self._serial

    def _check(self, label, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except ScoreboardMismatch as error:
            raise WindowMismatch(f"{label}: expected {expected!r}, actual {actual!r}") from error

    def compare(self, serial, before, after, drive, expected):
        phase = self._pending[serial]
        label = f"window {serial}/{phase}"
        levels = {
            Phase.RISING: (0, 1, 1, 0),
            Phase.BETWEEN_EDGES: (0, 0, 0, 0),
            Phase.RESET_ASSERT: (0, 0, 0, 1),
            Phase.RESET_RELEASE: (0, 0, 0, -1),
        }
        self._check(f"{label} CK-STABLE.phase", levels[phase], (
            before["clock"], after["clock"], after.rises - before.rises,
            after["reset"] - before["reset"],
        ))
        for edge, snapshot, record in (
            ("before", before, drive.before), ("after", after, drive.after)
        ):
            self._check(f"{label} CK-STABLE.{edge}.drive",
                        dict(record), {name: snapshot[name] for name in DRIVEN_PORTS})

        outputs = _output_fields(expected)
        if not _FIXED_OUTPUTS <= outputs.keys():
            raise ValueError(f"{label}: incomplete forward/ACK expectation")
        for name, value in outputs.items():
            if type(value) is not int or not 0 <= value < 1 << PORTS[name].width:
                raise ValueError(f"{label}: invalid {name} expectation {value!r}")
        known_readback = _READBACK in outputs
        supported = _FORWARD_CHECKS | (_RETURN_CHECKS if known_readback else frozenset())
        if expected.checkpoints - supported or (self._readback_known and not known_readback):
            raise ValueError(f"{label}: checkpoints require a valid expectation for each field")
        for name, value in outputs.items():
            field = "CK-RETURN.word" if name == _READBACK else name
            self._check(f"{label} {field}", value, after[name])

        receipt = ComparedWindow(
            serial, before, after, expected.checkpoints | {"CK-STABLE"}, frozenset(outputs),
        )
        del self._pending[serial]
        try:
            self._coverage.sample(receipt)
        except BaseException:
            self._pending[serial] = phase
            raise
        self._readback_known |= known_readback
        return receipt

    def finish(self):
        if self._pending:
            pending = ", ".join(f"{serial}/{phase}" for serial, phase in self._pending.items())
            raise OutstandingWindows(f"local comparison outstanding: {pending}")
        if self._serial == 0:
            raise OutstandingWindows("finish requires at least one compared window")
        self._finished = True
