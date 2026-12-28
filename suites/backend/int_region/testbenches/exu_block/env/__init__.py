"""Transaction environment for the real ExuBlock DUT."""

from __future__ import annotations

from typing import Any, Callable, Mapping

from toffee import Execution, RisingEdge, XCommClockBackend

from suites.backend.int_region.testbenches.exu_block.coverage import instantiate_groups, sample_event
from .bundle import CHANNELS, INPUT_KEYS, OUTPUT_KEYS, bind_inputs, bind_outputs


READY_CHANNELS = frozenset({"0_0", "1_0"})


class ExuBlockEnv:
    """Drive legal channel transactions and sample immutable output snapshots."""

    def __init__(self, dut: Any) -> None:
        self.dut = dut
        self.inputs = bind_inputs(dut)
        self.outputs = bind_outputs(dut)
        self.coverage = instantiate_groups()
        self.cycle = 0
        self.last_widths: dict[str, int] = {}
        self.clock = dut.GetXClock()
        self.backend: XCommClockBackend | None = None
        self.execution: Execution | None = None

    async def __aenter__(self) -> "ExuBlockEnv":
        self.backend = XCommClockBackend(self.clock)
        self.execution = Execution(self.backend)
        await self.execution.__aenter__()
        try:
            await self.reset()
        except BaseException as exc:
            await self.execution.__aexit__(type(exc), exc, exc.__traceback__)
            self.backend.close()
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> bool:
        try:
            return bool(
                await self.execution.__aexit__(exc_type, exc, traceback)
            )
        finally:
            self.backend.close()

    def clear_inputs(self) -> None:
        self.inputs.drive({key: 0 for key in INPUT_KEYS})

    async def reset(self, cycles: int = 2) -> None:
        self.clear_inputs()
        self.dut.reset.value = 1
        for _ in range(cycles):
            await RisingEdge(self.clock)
            self.cycle += 1
        self.dut.reset.value = 0
        await RisingEdge(self.clock)
        self.cycle += 1

    def _sample_outputs(self) -> dict[str, int]:
        snapshot = self.outputs.sample()
        self.last_widths = {key: snapshot[key].width for key in OUTPUT_KEYS}
        return {key: snapshot[key].as_int() for key in OUTPUT_KEYS}

    def _channel_payload(
        self,
        channel: str,
        fields: Mapping[str, int],
        *,
        valid: int,
    ) -> dict[str, int]:
        if channel not in CHANNELS:
            raise KeyError(f"unknown ExuBlock channel {channel!r}")
        prefix = f"in_{channel}_"
        payload = {key: 0 for key in INPUT_KEYS}
        payload[f"{prefix}valid"] = valid
        for field, value in fields.items():
            key = f"{prefix}{field}"
            if key not in payload:
                raise KeyError(f"port field {key!r} is not bound for channel {channel}")
            payload[key] = int(value)
        return payload

    def _response_present(self, channel: str, snapshot: Mapping[str, int]) -> bool:
        valid_key = f"out_{channel}_valid"
        if valid_key in snapshot:
            return bool(snapshot[valid_key])
        rob_key = f"out_{channel}_bits_toRob_valid"
        if rob_key in snapshot:
            return bool(snapshot[rob_key])
        redirect_key = f"out_{channel}_bits_redirect_valid"
        return bool(snapshot.get(redirect_key, 0))

    async def offer(
        self,
        channel: str,
        fields: Mapping[str, int],
        *,
        timeout_cycles: int = 32,
    ) -> dict[str, int]:
        """Drive one valid request; honor ready on channels that export it."""
        self.clear_inputs()
        payload = self._channel_payload(channel, fields, valid=1)
        self.inputs.drive(payload)
        ready_key = f"io_in_{channel}_ready"
        if channel in READY_CHANNELS:
            for _ in range(timeout_cycles):
                before = self._sample_outputs()
                if before[ready_key]:
                    break
                await RisingEdge(self.clock)
                self.cycle += 1
            else:
                self.clear_inputs()
                raise TimeoutError(f"channel {channel} did not assert ready")
        await RisingEdge(self.clock)
        self.cycle += 1
        immediate = self._sample_outputs()
        self.clear_inputs()
        return immediate

    async def wait_response(
        self,
        channel: str,
        *,
        timeout_cycles: int = 64,
        predicate: Callable[[Mapping[str, int]], bool] | None = None,
        initial: Mapping[str, int] | None = None,
    ) -> dict[str, int]:
        """Return the first contract-valid output snapshot or fail by timeout."""
        snapshot = dict(initial) if initial is not None else self._sample_outputs()
        for _ in range(timeout_cycles + 1):
            if predicate is not None:
                if predicate(snapshot):
                    return snapshot
            elif self._response_present(channel, snapshot):
                return snapshot
            await RisingEdge(self.clock)
            self.cycle += 1
            snapshot = self._sample_outputs()
        raise TimeoutError(
            f"channel {channel} produced no response within {timeout_cycles} cycles"
        )

    async def send_and_wait(
        self,
        channel: str,
        fields: Mapping[str, int],
        *,
        timeout_cycles: int = 64,
        predicate: Callable[[Mapping[str, int]], bool] | None = None,
    ) -> dict[str, int]:
        """Offer one transaction and return its first valid response snapshot."""
        immediate = await self.offer(channel, fields, timeout_cycles=timeout_cycles)
        if predicate is not None:
            if predicate(immediate):
                return immediate
        elif self._response_present(channel, immediate):
            return immediate
        return await self.wait_response(
            channel,
            timeout_cycles=timeout_cycles,
            predicate=predicate,
            initial=immediate,
        )

    async def execute(
        self,
        request: Any,
        *,
        timeout_cycles: int = 64,
        predicate: Callable[[Mapping[str, int]], bool] | None = None,
    ) -> Any:
        """Execute a validated public ChannelRequest and retain sampled widths."""
        from suites.backend.int_region.testbenches.exu_block.transactions import ChannelResponse

        values = await self.send_and_wait(
            request.channel,
            request.to_fields(),
            timeout_cycles=timeout_cycles,
            predicate=predicate,
        )
        return ChannelResponse(
            channel=request.channel,
            cycle=self.cycle,
            values=values,
            widths=dict(self.last_widths),
        )

    async def drive_shared(self, fields: Mapping[str, int]) -> None:
        payload = {key: 0 for key in INPUT_KEYS}
        for key, value in fields.items():
            if key not in payload:
                raise KeyError(f"shared port field {key!r} is not bound")
            payload[key] = int(value)
        self.inputs.drive(payload)

    async def drive_flush(
        self,
        *,
        rob_value: int,
        level: int = 1,
        rob_flag: int = 0,
        is_former: int = 0,
    ) -> None:
        """Drive a shared flush transaction using semantic arguments."""
        await self.drive_shared({
            "io_flush_valid": 1,
            "io_flush_bits_level": level,
            "io_flush_bits_robIdx_flag": rob_flag,
            "io_flush_bits_robIdx_value": rob_value,
            "io_flush_bits_robIdx_isFormer": is_former,
        })

    def cross_i2f_wakeup(self, snapshot: Mapping[str, int]) -> dict[str, int]:
        """Project the cross-I2F wakeup output into semantic fields."""
        return {
            "valid": snapshot["io_cross_I2FWakeupOut_valid"],
            "fpWen": snapshot["io_cross_I2FWakeupOut_bits_fpWen"],
            "pdest": snapshot["io_cross_I2FWakeupOut_bits_pdest"],
        }

    async def drive_f2i_forward(self, pdest: int, data: int) -> None:
        """Drive one F2I cross-region forwarding transaction."""
        await self.drive_shared({
            "io_cross_F2IDataIn_valid": 1,
            "io_cross_F2IDataIn_pdest": pdest,
            "io_cross_F2IDataIn_data": data,
        })

    async def wait_for_integer_valid(
        self,
        channel: str,
        *,
        timeout_cycles: int = 20,
    ) -> Any:
        """Wait for a channel response that asserts its integer write-valid bit."""
        from suites.backend.int_region.testbenches.exu_block.transactions import ChannelResponse

        values = await self.wait_response(
            channel,
            timeout_cycles=timeout_cycles,
            predicate=lambda snapshot: bool(
                snapshot.get(f"out_{channel}_bits_toIntRf_valid")
            ),
        )
        return ChannelResponse(
            channel=channel,
            cycle=self.cycle,
            values=values,
            widths=dict(self.last_widths),
        )

    async def advance(self, cycles: int = 1) -> None:
        for _ in range(cycles):
            await RisingEdge(self.clock)
            self.cycle += 1

    async def observe_quiet(
        self,
        *,
        cycles: int = 3,
        exclude: frozenset[tuple[str, int]] = frozenset(),
    ) -> list[tuple[str, int, dict[str, int]]]:
        """Collect unexpected channel responses over a bounded quiet window."""
        unexpected: list[tuple[str, int, dict[str, int]]] = []
        for _ in range(cycles):
            snapshot = self._sample_outputs()
            for channel in CHANNELS:
                if (channel, self.cycle) in exclude:
                    continue
                if self._response_present(channel, snapshot):
                    unexpected.append((channel, self.cycle, snapshot))
            await RisingEdge(self.clock)
            self.cycle += 1
        return unexpected

    def sample_event(self, group_name: str, event: str) -> None:
        sample_event(self.coverage[group_name], event, metadata={"cycle": self.cycle})


__all__ = ["CHANNELS", "ExuBlockEnv", "READY_CHANNELS"]
