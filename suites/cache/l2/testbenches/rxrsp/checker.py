"""RXRSP checks for planned excitation, observation, and sample conservation."""

from dataclasses import dataclass, fields

from suites.cache.l2.testbenches.rxrsp.transactions import Drive, RxrspResponse


class RxrspComparisonError(AssertionError):
    """A preissued expectation disagrees with a field in a native snapshot."""


@dataclass(frozen=True, slots=True)
class RxrspLedger:
    planned: int
    driven: int
    observed: int
    settled: int
    sampled: int
    response_checks: int
    response_failures: int


class RxrspChecker:
    def __init__(self, coverage, scoreboard):
        self._coverage = coverage
        self._scoreboard = scoreboard
        self._plans = []
        self._settled = []
        self._sampled = []
        self._response_checks = 0
        self._response_failures = 0

    def plan(self, request, expected, *, idle=False):
        if not idle and not isinstance(expected, RxrspResponse):
            raise TypeError("RXRSP exchange requires a complete, preissued RxrspResponse expectation")
        drive = Drive(len(self._plans), request)
        self._plans.append((drive.request, expected, idle))
        return drive

    def _compare(self, phase, position, field, expected, actual):
        try:
            result = self._scoreboard.check(expected=expected, actual=actual)
            if result is False:
                raise AssertionError("Toffee scoreboard comparison failed")
        except AssertionError as error:
            raise RxrspComparisonError(
                f"RXRSP position {position} {phase}.{field}: expected {expected!r}, actual {actual!r}"
            ) from error

    def consume(self, snapshot):
        position = snapshot.position
        if position != len(self._settled) or position >= len(self._plans):
            raise AssertionError(f"RXRSP unexpected or duplicate snapshot: {position}")
        request, expected, idle = self._plans[position]

        # Physical names are checked against the stimulus sealed before driving.
        # This is independent of the input adapter's field lookup and DUT outputs.
        expected_inputs = {
            "io_out_valid": request.valid,
            "io_out_bits_srcID": request.src_id,
            "io_out_bits_txnID": request.txn_id,
            "io_out_bits_opcode": request.opcode,
            "io_out_bits_respErr": request.resp_err,
            "io_out_bits_resp": request.resp,
            "io_out_bits_dbID": request.db_id,
            "io_out_bits_pCrdType": request.pcrd_type,
            "io_out_bits_traceTag": request.trace_tag,
        }
        if expected_inputs.keys() != snapshot.inputs.keys():
            raise AssertionError(f"RXRSP position {position}: incomplete input readback")
        for pin, value in expected_inputs.items():
            self._compare("input", position, pin, value, snapshot.inputs[pin])

        if idle:
            self._settled.append(position)
            return

        # The actual stable observation is sampled exactly once, including when
        # a supplied candidate data relationship fails the subsequent comparison.
        self._coverage.sample(inputs=snapshot.inputs, outputs=snapshot.outputs)
        self._sampled.append(position)
        self._response_checks += 1

        try:
            for field in fields(RxrspResponse):
                self._compare(
                    "response", position, field.name,
                    getattr(expected, field.name), getattr(snapshot.response, field.name),
                )
        except RxrspComparisonError:
            self._response_failures += 1
            raise
        finally:
            self._settled.append(position)

    def finish(self, driven, observed):
        """Reconcile planned, driven, observed, and checked software positions."""
        planned = tuple(range(len(self._plans)))
        settled = tuple(self._settled)
        if not planned == driven == observed == settled:
            raise AssertionError(
                f"RXRSP unsettled positions: planned={planned}, driven={driven}, "
                f"observed={observed}, settled={settled}"
            )
        sampled = tuple(position for position, (_, _, idle) in enumerate(self._plans) if not idle)
        if tuple(self._sampled) != sampled or self._response_checks != len(sampled):
            raise AssertionError(
                f"RXRSP coverage/comparison mismatch: samples={self._sampled}, "
                f"checks={self._response_checks}, expected={sampled}"
            )
        return RxrspLedger(
            len(planned), len(driven), len(observed), len(settled),
            len(sampled), self._response_checks, self._response_failures,
        )
