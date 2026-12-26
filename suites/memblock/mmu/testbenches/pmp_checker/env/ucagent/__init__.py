"""Transaction environment for the combinational PMPChecker DUT.

The environment owns one Bundle binding to the real ports, a single input
driver, one response monitor and the independent model/checker.  A transaction
is one stable input group: all inputs are driven together, the combinational
network is allowed to settle, and all five response bits are sampled together
into one immutable snapshot that also records the sampled port widths.

Public transaction API:

* ``send_request`` issues a validated request and marks it accepted once every
  input pin is written and the combinational network is stable;
* ``wait_response`` samples all five outputs once and returns the immutable
  :class:`Response` with its sampled widths;
* ``finish`` verifies that every issued transaction was accepted and produced
  exactly one response, with no outstanding work;
* ``transact``/``evaluate`` run one complete transaction and optionally compare
  the returned response with the independent expectation.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import CombStable, Execution, XCommClockBackend

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.bundle import (
    bind_ports,
    bind_spec_widths,
    input_port_names,
    input_widths,
    output_port_names,
    output_widths,
)
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.coverage_adapter import sample_group
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.driver import PMPDriver
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.monitor import ResponseMonitor
from suites.memblock.mmu.testbenches.pmp_checker.checker import response_tuple
from suites.memblock.mmu.testbenches.pmp_checker.model import compute_state
from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.transactions import (
    EnvironmentConfig,
    FinishReport,
    MINIMAL_CONFIG,
    MINIMAL_EXPECTED,
    MINIMAL_REQUEST,
    PMAEntry,
    PMPEntry,
    RESPONSE_NAMES,
    RESPONSE_WIDTHS,
    Response,
    Request,
    SPEC_RESPONSE_WIDTHS,
    Transaction,
    TransactionStateError,
    build_config,
    minimal_transaction,
)


@dataclass(frozen=True)
class Evaluation:
    """One sampled input group with its independent expectation."""

    request: Request
    config: EnvironmentConfig
    actual: Response
    expected: dict
    state: dict
    expected_widths: tuple = SPEC_RESPONSE_WIDTHS

    def width_matches_spec(self):
        """Report whether this run's sampled widths equal the spec widths."""
        return self.actual.widths == self.expected_widths

    def check(self, ut_check, matrix_id):
        """Compare the observed snapshot with the independent model value."""
        if ut_check is None:
            raise RuntimeError("ut_check fixture is required for comparison")
        ut_check(
            matrix_id,
            expected=response_tuple(self.expected),
            actual=response_tuple(self.actual),
        )
        return self


class PMPCheckerEnv:
    """Public transaction API over the real PMPChecker port Bundle."""

    def __init__(self, dut, ut_check=None, *, sample_coverage=True):
        self.dut = dut
        self._ut_check = ut_check
        self._inputs, self._outputs = bind_ports(dut)
        self._driver = PMPDriver(self._inputs)
        self._driver.claim("env")
        self._monitor = ResponseMonitor(self._outputs)
        self._sample_coverage = bool(sample_coverage)
        self._previous_signature = None
        self._transactions = []
        self._active = None
        self._execution = None
        self._backend = None

    def spec_widths(self):
        """Return the declared specification widths of inputs and outputs."""
        return input_widths(), output_widths()

    def port_widths(self):
        """Read the actual widths from one snapshot of both bound bundles."""
        input_snapshot = self._inputs.sample()
        output_snapshot = self._outputs.sample()
        return (
            {
                name: input_snapshot[name].width
                for name in input_port_names()
            },
            {
                name: output_snapshot[name].width
                for name in output_port_names()
            },
        )

    def bind_spec_widths(self):
        """Bind with specification widths to verify the real port metadata."""
        return bind_spec_widths(self.dut)

    def _input_values(self, config, request):
        values = {
            "mode": config.mode,
            "debug": config.debug,
            "req_addr": request.addr,
            "req_cmd": request.cmd,
        }
        for index, entry in enumerate(config.pmp):
            for name in ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask"):
                values[f"pmp_{index}_{name}"] = getattr(entry, name)
        for index, entry in enumerate(config.pma):
            for name in (
                "cfg_c",
                "cfg_atomic",
                "cfg_a",
                "cfg_x",
                "cfg_w",
                "cfg_r",
                "addr",
                "mask",
            ):
                values[f"pma_{index}_{name}"] = getattr(entry, name)
        return values

    @staticmethod
    def _coerce_request(request):
        if isinstance(request, Request):
            return request
        if isinstance(request, dict):
            return Request.from_mapping(request)
        raise TypeError("request must be a Request or a field mapping")

    @staticmethod
    def _coerce_config(config):
        if config is None:
            return EnvironmentConfig()
        if isinstance(config, EnvironmentConfig):
            return config
        if isinstance(config, dict):
            return EnvironmentConfig.from_mapping(config)
        raise TypeError("config must be an EnvironmentConfig or a field mapping")

    async def _ensure_execution(self):
        if self._execution is not None:
            return self._execution
        backend = XCommClockBackend(self.dut)
        execution = Execution(backend)
        try:
            await execution.__aenter__()
        except BaseException:
            backend.close()
            raise
        self._backend = backend
        self._execution = execution
        return execution

    async def _close_execution(self):
        execution = self._execution
        backend = self._backend
        self._execution = None
        self._backend = None
        try:
            if execution is not None:
                await execution.__aexit__(None, None, None)
        finally:
            if backend is not None:
                backend.close()

    def _require_active(self, transaction=None):
        tx = self._active if transaction is None else transaction
        if tx is None or tx is not self._active:
            raise TransactionStateError("no matching active transaction")
        return tx

    async def send_request(self, request, config=None):
        """Issue a validated request and accept it into the stable DUT group.

        PMPChecker has no valid/ready handshake; acceptance means the complete
        input group passed range/field validation, was written to every input
        pin, and the combinational network settled.  The response is not
        returned until ``wait_response``.
        """
        if self._active is not None and not self._active.finished:
            raise TransactionStateError(
                "previous transaction must be finished before sending another request"
            )
        request = self._coerce_request(request)
        config = self._coerce_config(config)
        values = self._input_values(config, request)
        self._driver.validate(values)
        transaction = Transaction(request=request, config=config)
        self._transactions.append(transaction)
        try:
            await self._ensure_execution()
            self._driver.drive(values)
            await CombStable()
        except BaseException:
            await self._close_execution()
            raise
        transaction.mark_accepted()
        self._active = transaction
        return transaction

    async def wait_response(self, transaction=None, *, sample_coverage=None):
        """Sample all five outputs once and return the immutable Response."""
        tx = self._require_active(transaction)
        if not tx.accepted:
            raise TransactionStateError(
                "cannot wait for response before request acceptance"
            )
        if tx.responded:
            raise TransactionStateError(
                "response already returned for this stable input group"
            )
        if self._execution is None:
            raise TransactionStateError(
                "no active execution for the accepted transaction"
            )
        try:
            snapshot = self._monitor.snapshot()
            response = self._monitor.decode(snapshot)
        finally:
            await self._close_execution()
        state = compute_state(
            tx.config.mode,
            tx.config.debug,
            tx.config.pmp,
            tx.config.pma,
            tx.request.addr,
            tx.request.cmd,
        )
        tx.expected = state["response"]
        tx.state = state
        tx.mark_responded(response)
        do_coverage = (
            self._sample_coverage if sample_coverage is None else sample_coverage
        )
        if do_coverage:
            self._previous_signature = sample_group(
                tx.config,
                tx.request,
                response,
                state,
                self._previous_signature,
            )
        return response

    async def finish(self, transaction=None):
        """Verify every issued transaction was accepted and answered once."""
        if transaction is not None:
            tx = self._require_active(transaction)
            if not tx.responded:
                await self._close_execution()
                raise TransactionStateError(
                    "cannot finish before response is returned"
                )
        await self._close_execution()
        incomplete = [
            item
            for item in self._transactions
            if not (item.accepted and item.responded)
        ]
        if incomplete:
            raise TransactionStateError(
                f"{len(incomplete)} transaction(s) outstanding at finish: "
                f"issued={len(self._transactions)} "
                f"accepted={sum(item.accepted for item in self._transactions)} "
                f"responded={sum(item.responded for item in self._transactions)}"
            )
        for item in self._transactions:
            if item.responded and not item.finished:
                item.mark_finished()
        self._active = None
        return FinishReport(
            issued=len(self._transactions),
            accepted=sum(item.accepted for item in self._transactions),
            responded=sum(item.responded for item in self._transactions),
            finished=sum(item.finished for item in self._transactions),
            outstanding=0,
            ok=True,
        )

    async def close(self):
        """Release the active execution without requiring a completed response."""
        await self._close_execution()
        self._active = None

    async def transact(
        self,
        request,
        config=None,
        *,
        matrix_ids=None,
        sample_coverage=None,
    ):
        """Run send -> wait -> finish and return the Evaluation."""
        tx = await self.send_request(request, config)
        response = await self.wait_response(tx, sample_coverage=sample_coverage)
        await self.finish(tx)
        evaluation = Evaluation(
            request=tx.request,
            config=tx.config,
            actual=response,
            expected=tx.expected,
            state=tx.state,
        )
        if matrix_ids is not None:
            if isinstance(matrix_ids, str):
                matrix_ids = (matrix_ids,)
            for matrix_id in matrix_ids:
                evaluation.check(self._ut_check, matrix_id)
        return evaluation

    async def evaluate(
        self,
        request,
        config=None,
        *,
        matrix_ids=None,
        sample_coverage=None,
    ):
        """Drive one stable input group, sample once and compare if asked."""
        return await self.transact(
            request,
            config,
            matrix_ids=matrix_ids,
            sample_coverage=sample_coverage,
        )

    async def check(
        self, *, addr, cmd, config=None, matrix_ids=None, sample_coverage=None
    ):
        """Convenience wrapper evaluating Request(addr=addr, cmd=cmd)."""
        return await self.evaluate(
            Request(addr=addr, cmd=cmd),
            config,
            matrix_ids=matrix_ids,
            sample_coverage=sample_coverage,
        )


__all__ = [
    "EnvironmentConfig",
    "Evaluation",
    "FinishReport",
    "MINIMAL_CONFIG",
    "MINIMAL_EXPECTED",
    "MINIMAL_REQUEST",
    "PMAEntry",
    "PMPCheckerEnv",
    "PMPEntry",
    "RESPONSE_NAMES",
    "RESPONSE_WIDTHS",
    "Response",
    "Request",
    "SPEC_RESPONSE_WIDTHS",
    "Transaction",
    "TransactionStateError",
    "build_config",
    "minimal_transaction",
]
