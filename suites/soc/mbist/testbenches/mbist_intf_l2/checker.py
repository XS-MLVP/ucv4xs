"""Full-width comparisons and stable-window accounting for the MBIST leaf."""

from toffee import Scoreboard

from suites.soc.mbist.testbenches.mbist_intf_l2.coverage import CHECKPOINT_TO_POINT, FIELD_CHECKPOINTS
from suites.soc.mbist.testbenches.mbist_intf_l2.model import expected_outputs
from suites.soc.mbist.testbenches.mbist_intf_l2.transactions import FIELD_WIDTHS, StableSnapshot


class WindowError(AssertionError):
    """The planned drive, observation, or completion contract was violated."""


class WindowChecker:
    def __init__(self, windows):
        self._planned = {window.window_id: window.levels for window in windows}
        if len(self._planned) != len(windows):
            raise WindowError("duplicate planned window identity")
        self._observed = set()
        self._compared = {}
        self._scoreboard = Scoreboard("mbist_intf_l2.fields")

    def observe(self, expected_id: int, snapshot: StableSnapshot | None):
        """Check input evidence and settle all output comparisons for one observation."""
        if snapshot is None:
            raise WindowError(f"missing snapshot for window {expected_id}")
        observed_id = snapshot.window_id
        if observed_id not in self._planned:
            raise WindowError(f"unexpected snapshot window {observed_id}, expected {expected_id}")
        if observed_id in self._observed:
            raise WindowError(f"duplicate snapshot for window {observed_id}")
        if observed_id != expected_id:
            raise WindowError(f"wrong snapshot window {observed_id}, expected {expected_id}")

        self._observed.add(observed_id)
        self._validate_fields(observed_id, "input", snapshot.inputs)
        self._validate_fields(observed_id, "output", snapshot.outputs)
        levels = self._planned[expected_id]
        expected_inputs = levels.as_fields()
        for field, expected in expected_inputs.items():
            actual = snapshot.inputs[field]
            if actual != expected:
                raise WindowError(
                    f"window {expected_id} input readback {field}: expected {expected:#x}, "
                    f"actual {actual:#x}, differing bits {(expected ^ actual):#x}; "
                    f"planned inputs={expected_inputs}, actual inputs={dict(snapshot.inputs)}"
                )

        expected = expected_outputs(levels)
        successful = self._compared.setdefault(expected_id, set())
        errors = []
        for checkpoint in FIELD_CHECKPOINTS:
            if checkpoint in successful:
                raise WindowError(f"window {expected_id}: duplicate comparison {checkpoint}")
            field = CHECKPOINT_TO_POINT[checkpoint]
            wanted = expected[field]
            actual = snapshot.outputs[field]
            try:
                self._scoreboard.check(expected=wanted, actual=actual)
            except AssertionError as error:
                error.add_note(
                    f"window {expected_id} {checkpoint} {field}[{FIELD_WIDTHS[field]} bits]: "
                    f"expected {wanted:#x}, actual {actual:#x}, differing bits {(wanted ^ actual):#x}; "
                    f"inputs={expected_inputs}"
                )
                errors.append(error)
            else:
                successful.add(checkpoint)
        if errors:
            for later in errors[1:]:
                for note in later.__notes__:
                    errors[0].add_note(note)
            raise errors[0]
        self._check_comparisons(expected_id)
        return frozenset(successful)

    @staticmethod
    def _validate_fields(window_id, side, fields):
        missing = FIELD_WIDTHS.keys() - fields.keys()
        unexpected = fields.keys() - FIELD_WIDTHS.keys()
        if missing or unexpected:
            raise WindowError(
                f"window {window_id} {side} fields: missing={sorted(missing)}, "
                f"unexpected={sorted(unexpected)}"
            )
        for field, value in fields.items():
            if type(value) is not int or not 0 <= value < (1 << FIELD_WIDTHS[field]):
                raise WindowError(
                    f"window {window_id} {side} {field} is not an unsigned "
                    f"{FIELD_WIDTHS[field]}-bit value: {value!r}"
                )

    def _check_comparisons(self, window_id):
        successful = self._compared.get(window_id, set())
        missing = CHECKPOINT_TO_POINT.keys() - successful
        unexpected = successful - CHECKPOINT_TO_POINT.keys()
        if missing or unexpected:
            raise WindowError(
                f"window {window_id} comparisons: missing={sorted(missing)}, "
                f"unexpected={sorted(unexpected)}"
            )

    def finish(self):
        """Reconcile the entire plan without taking any further observations."""
        missing = self._planned.keys() - self._observed
        if missing:
            raise WindowError(f"missing snapshots for windows {sorted(missing)}")
        for window_id in self._planned:
            self._check_comparisons(window_id)
