"""Compare one public snapshot and track local, bounded observation obligations."""

from dataclasses import dataclass

from toffee import Scoreboard

from suites.soc.mbist.testbenches.l2_slice3_pipeline.coverage import ComparedSnapshot, Phase, Snapshot


class IncompleteObservation(AssertionError):
    """A planned capture or field comparison never completed."""


@dataclass
class ObservationRecord:
    uid: str
    phase: Phase
    rises: int
    state: str = "offered"
    snapshot: Snapshot | None = None
    evidence: ComparedSnapshot | None = None
    source: str | None = None
    error: str | None = None


class SliceChecker:
    def __init__(self):
        self._scoreboard = Scoreboard("slice3 public fields")
        self.records: dict[str, ObservationRecord] = {}

    def offer(self, uid, phase, rises):
        if not isinstance(uid, str) or not uid.strip() or uid in self.records:
            raise ValueError(f"Duplicate or invalid observation UID {uid!r}")
        self.records[uid] = ObservationRecord(uid, phase, rises)

    def compare(self, uid, snapshot, inputs, expected):
        record = self.records[uid]
        if record.state != "offered":
            raise AssertionError(f"{uid}: duplicate sample after {record.state}")
        record.snapshot = snapshot
        fields = dict(inputs)
        fields["clock"] = int(record.phase == Phase.AFTER_EDGE)
        if expected is not None:
            record.source = f"{expected.basis.value} / {expected.source}"
            fields.update(expected.output_fields())

        try:
            if (snapshot.phase, snapshot.rises) != (record.phase, record.rises):
                raise AssertionError(
                    f"expected {record.phase.value}/{record.rises}, "
                    f"observed {snapshot.phase.value}/{snapshot.rises}"
                )
            if expected is not None:
                if expected.phase is not None and expected.phase != record.phase:
                    raise AssertionError(
                        f"model expects phase {expected.phase.value}, "
                        f"observation offers {record.phase.value}"
                    )
                for name, planned in expected.input_fields.items():
                    if inputs.get(name) != planned:
                        raise AssertionError(
                            f"model input {name}: planned {planned}, "
                            f"driver offered {inputs.get(name)!r}"
                        )
            sampled_inputs = {name: snapshot.pins[name] for name in inputs}
            if sampled_inputs != inputs:
                self._scoreboard.check(
                    expected=dict(inputs), actual=sampled_inputs
                )
            if snapshot.pins["clock"] != fields["clock"]:
                raise AssertionError(
                    f"clock expected {fields['clock']}, "
                    f"observed {snapshot.pins['clock']}"
                )
            record.state = "captured"
            actual = {name: snapshot.pins[name] for name in fields}
            self._scoreboard.check(expected=fields, actual=actual)
        except AssertionError as error:
            record.state = "failed"
            record.error = str(error)
            raise AssertionError(
                f"{uid} {snapshot.phase.value} rise={snapshot.rises} "
                f"ordinal={snapshot.ordinal} source={record.source}: {error}"
            ) from error

        record.evidence = ComparedSnapshot(snapshot, actual)
        record.state = "completed"
        return record.evidence

    def finish(self):
        if not self.records:
            raise IncompleteObservation("No observation was offered")
        open_records = [
            f"{uid} ({record.phase.value}, rise={record.rises}, {record.state})"
            for uid, record in self.records.items()
            if record.state != "completed"
        ]
        if open_records:
            raise IncompleteObservation(
                "Unsettled observations: " + ", ".join(open_records)
            )
        if not any(record.source is not None for record in self.records.values()):
            raise IncompleteObservation("No output comparison was performed")
