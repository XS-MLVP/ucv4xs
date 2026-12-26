"""Agent/environment facade for SelectOldest.

The environment exposes a transaction-level API for the purely combinational
SelectOldest DUT.  Tests use only this facade; they never write physical pins
directly and there is no Execution/Step loop for this clockless DUT.

Transaction lifecycle (explicitly separated):
  * `emit(request)` validates the complete 4-lane vector (unknown/missing
    fields, widths, valid encoding) before any pin write and drives it through
    the unique driver claim;
  * `accept(handle)` performs the single combinational settle
    (`RefreshComb`) -- acceptance is immediate because the DUT has no
    ready/valid handshake, clock or reset;
  * `response(handle)` captures one immutable same-settle output snapshot
    (`SelectResponse`) after acceptance;
  * `complete(handle, expected=None)` compares that snapshot against the
    independent expected (caller-supplied or candidate model) and discharges
    the completion obligation;
  * `submit(request)`/`send(request)` runs the four steps and returns the
    transaction handle; `finish()` verifies no request is outstanding and
    releases ownership.

Legacy convenience methods `reset`/`apply`/`observe`/`expected_for`
remain available for existing environment self-checks.
"""

from __future__ import annotations

from typing import Dict, Mapping, Optional

try:
    from .bundle import PAYLOAD_FIELDS, SelectOldestBundle
    from .checker import SelectOldestChecker
    from .driver import Driver, SelectOldestDriver
    from .monitor import CombSample, Monitor, SelectOldestMonitor
except ImportError:  # pragma: no cover
    from env.bundle import PAYLOAD_FIELDS, SelectOldestBundle
    from env.checker import SelectOldestChecker
    from env.driver import Driver, SelectOldestDriver
    from env.monitor import CombSample, Monitor, SelectOldestMonitor

try:
    from coverage import SelectOldestCoverage
except Exception:  # pragma: no cover
    SelectOldestCoverage = None


def _transactions():
    """Import transaction types lazily to avoid package import cycles."""
    try:
        import transactions as txn
    except ImportError:  # pragma: no cover
        from .. import transactions as txn
    return txn


class SelectOldestEnv:
    """Transaction-level combinational environment bound to one real DUT."""

    def __init__(self, dut, coverage=None):
        self._dut = dut
        self.dut = dut
        self.bundle = SelectOldestBundle()
        self.bundle.bind(dut)
        self.driver = Driver(self.bundle, owner="selectoldest.driver")
        self.monitor = Monitor(self.bundle, owner="selectoldest.monitor")
        self.checker = SelectOldestChecker()
        self.scoreboard = self.checker
        self.execution = None
        if coverage is not None:
            self.coverage = coverage
        elif SelectOldestCoverage is not None:
            self.coverage = SelectOldestCoverage()
        else:
            self.coverage = None
        self._applied_samples = 0
        self._checked_samples = 0
        self._finished = False
        self._closed = False
        self._last_sample: Optional[CombSample] = None
        self._previous_input_key = None
        self._transactions = []
        self._transaction_samples: Dict[int, CombSample] = {}
        self._next_transaction_id = 1
        self._settle()

    @property
    def last_sample(self) -> Optional[CombSample]:
        return self._last_sample

    @property
    def applied_samples(self) -> int:
        return self._applied_samples

    @property
    def checked_samples(self) -> int:
        return self._checked_samples

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def transactions(self):
        return tuple(self._transactions)

    @property
    def outstanding(self):
        return tuple(h for h in self._transactions if h.outstanding)

    @property
    def outstanding_count(self) -> int:
        return len(self.outstanding)

    def _require_open(self):
        if self._closed:
            raise RuntimeError("SelectOldestEnv is closed")

    def _settle(self):
        self._dut.RefreshComb()

    @staticmethod
    def _input_vector_key(inputs):
        """Canonical identity of the four input lanes for interface history."""
        lanes = list(inputs)[:4]
        return tuple(
            (int(lane.get("valid", 0)),)
            + tuple(int(lane.get(field, 0)) for field in PAYLOAD_FIELDS)
            for lane in lanes
        )

    def _coverage_snapshot(self, sample: CombSample):
        """Attach interface history observations to the captured snapshot.

        `repeat_same_input` is 1 only when the current captured input vector is
        identical to the immediately preceding captured vector (a repeated
        evaluation of the same stable input); `input_switch` is 0 for the first
        captured vector and 1 when the current vector differs from the previous
        one.  Both flags are derived from real captured pin snapshots in the
        same consumption path as the independent checker.
        """
        snapshot = sample.to_dict()
        key = self._input_vector_key(snapshot["inputs"])
        if self._previous_input_key is None:
            repeat_same_input = 0
            input_switch = 0
        elif key == self._previous_input_key:
            repeat_same_input = 1
            input_switch = 0
        else:
            repeat_same_input = 0
            input_switch = 1
        self._previous_input_key = key
        snapshot["repeat_same_input"] = repeat_same_input
        snapshot["input_switch"] = input_switch
        return snapshot

    def _coerce_vector(self, request):
        txn = _transactions()
        if isinstance(request, txn.SelectVector):
            return request
        try:
            return txn.SelectVector(tuple(request))
        except TypeError as exc:
            raise txn.PayloadEncodingError(
                "request must be a SelectVector or an iterable of four lanes"
            ) from exc

    def _require_handle(self, handle):
        txn = _transactions()
        if not isinstance(handle, txn.SelectTransaction):
            raise TypeError(
                "handle must be a SelectTransaction returned by this environment"
            )
        if not any(existing is handle for existing in self._transactions):
            raise ValueError("transaction handle does not belong to this environment")

    def _pending_response_handles(self):
        return [h for h in self._transactions if h.emitted and not h.responded]

    def _require_no_pending_response(self, action: str):
        pending = self._pending_response_handles()
        if pending:
            ids = ", ".join(str(h.transaction_id) for h in pending)
            raise RuntimeError(
                f"cannot {action} while transaction(s) [{ids}] are emitted/accepted "
                "but have no captured response; accept and capture response first"
            )

    def _record_sample(self, sample: CombSample, check: bool, sample_coverage: bool):
        self._last_sample = sample
        if sample_coverage and self.coverage is not None:
            self.coverage.sample(self._coverage_snapshot(sample))
        if check:
            self.checker.check_sample(sample.to_dict())
            self._checked_samples += 1
        return sample

    # -- transaction API ---------------------------------------------------

    def emit(self, request):
        """Validate and drive a complete 4-lane request (emission only)."""
        self._require_open()
        self._require_no_pending_response("emit a new request")
        vector = self._coerce_vector(request)
        txn = _transactions()
        handle = txn.SelectTransaction(
            transaction_id=self._next_transaction_id,
            request=vector,
        )
        self.driver.drive_lanes(vector.as_mappings())
        handle.emitted = True
        self._next_transaction_id += 1
        self._transactions.append(handle)
        return handle

    def accept(self, handle):
        """Settle the emitted combinational vector (no handshake to wait for)."""
        self._require_open()
        self._require_handle(handle)
        if not handle.emitted:
            raise RuntimeError("transaction has not been emitted")
        if handle.accepted:
            return handle
        self._settle()
        handle.accepted = True
        return handle

    def response(self, handle, *, sample_coverage: bool = True):
        """Capture one immutable same-settle response snapshot after accept."""
        self._require_open()
        self._require_handle(handle)
        if not handle.accepted:
            raise RuntimeError("transaction must be accepted before reading a response")
        if handle.responded:
            return handle.response
        sample = self.monitor.capture()
        txn = _transactions()
        response = txn.SelectResponse(valid=sample.out_valid, payload=sample.out_bits)
        handle.response = response
        handle.responded = True
        self._transaction_samples[handle.transaction_id] = sample
        self._applied_samples += 1
        self._last_sample = sample
        if sample_coverage and self.coverage is not None:
            self.coverage.sample(self._coverage_snapshot(sample))
        return response

    def response_of(self, handle):
        self._require_handle(handle)
        if not handle.responded or handle.response is None:
            raise RuntimeError("transaction has no captured response yet")
        return handle.response

    def complete(self, handle, expected=None):
        """Compare the captured response with independent expected and close it."""
        self._require_open()
        self._require_handle(handle)
        if not handle.responded:
            raise RuntimeError("transaction must have a response before completion")
        sample = self._transaction_samples[handle.transaction_id]
        if expected is None:
            expected = self.expected_for(handle.request)
        if not isinstance(expected, Mapping) or "valid" not in expected:
            raise ValueError("expected must be a mapping containing at least 'valid'")
        handle.expected = expected
        self.checker.check_sample(sample.to_dict(), expected=expected)
        self._checked_samples += 1
        handle.checked = True
        handle.completed = True
        return sample

    def submit(self, request, *, check: bool = True, sample_coverage: bool = True):
        """Run emit -> accept -> response (-> complete) and return the handle."""
        handle = self.emit(request)
        self.accept(handle)
        self.response(handle, sample_coverage=sample_coverage)
        if check:
            self.complete(handle)
        return handle

    def send(self, request, *, check: bool = True, sample_coverage: bool = True):
        """Alias for `submit` (transaction-level request entry)."""
        return self.submit(request, check=check, sample_coverage=sample_coverage)

    # -- legacy convenience API -------------------------------------------

    def reset(self, *, check: bool = True) -> CombSample:
        self._require_open()
        self._require_no_pending_response("reset the inputs")
        self.driver.idle()
        self._settle()
        sample = self.monitor.capture()
        self._applied_samples += 1
        return self._record_sample(sample, check=check, sample_coverage=True)

    def apply(self, lanes, *, check: bool = True, sample_coverage: bool = True) -> CombSample:
        handle = self.submit(lanes, check=check, sample_coverage=sample_coverage)
        return self._transaction_samples[handle.transaction_id]

    def observe(self, *, check: bool = True, sample_coverage: bool = True) -> CombSample:
        self._require_open()
        self._require_no_pending_response("observe the outputs")
        self._settle()
        sample = self.monitor.capture()
        self._applied_samples += 1
        return self._record_sample(sample, check=check, sample_coverage=sample_coverage)

    def expected_for(self, lanes):
        vector = self._coerce_vector(lanes)
        try:
            from model import expected_from_inputs
        except ImportError:  # pragma: no cover
            from env_model import expected_from_inputs
        return expected_from_inputs(vector.as_mappings())

    def finish(self, *, require_all_checked: bool = True):
        if self._closed:
            if require_all_checked and self._finished:
                return
            raise RuntimeError("SelectOldestEnv is closed")
        try:
            if require_all_checked:
                outstanding = list(self.outstanding)
                if outstanding:
                    ids = ", ".join(str(h.transaction_id) for h in outstanding)
                    raise AssertionError(
                        "completion obligation not met: "
                        f"{len(outstanding)} outstanding transaction(s) [{ids}]"
                    )
                self.checker.assert_all_compared(self._applied_samples)
                if self._checked_samples != self._applied_samples:
                    raise AssertionError(
                        f"checked samples {self._checked_samples} != applied {self._applied_samples}"
                    )
        finally:
            self.close()
        self._finished = True

    def close(self):
        if self._closed:
            return
        try:
            self.driver.release()
        finally:
            try:
                self.monitor.release()
            finally:
                self.bundle.unbound()
                self._closed = True

    # Context-manager fixture lifecycle: entering returns the bound environment;
    # leaving releases driver/monitor claims and pin references exactly once.
    def __enter__(self):
        self._require_open()
        return self

    def __exit__(self, exc_type, exc, tb):
        if not self._closed:
            self.finish(require_all_checked=exc_type is None)
        return False

    async def __aenter__(self):
        return self.__enter__()

    async def __aexit__(self, exc_type, exc, tb):
        return self.__exit__(exc_type, exc, tb)


def create_env(dut, coverage=None):
    return SelectOldestEnv(dut, coverage=coverage)


Agent = SelectOldestEnv
Env = SelectOldestEnv
SelectOldestAgent = SelectOldestEnv
Bundle = SelectOldestBundle

__all__ = ["Agent", "Bundle", "Env", "SelectOldestAgent", "SelectOldestEnv", "create_env"]
