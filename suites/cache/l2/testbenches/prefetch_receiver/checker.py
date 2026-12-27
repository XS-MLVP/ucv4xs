"""Complete a stable-window obligation against independently supplied values."""

from toffee import Scoreboard

from .transactions import StableWindow, WindowInputs, WindowOutputs


class StableWindowChecker:
    def __init__(self):
        self._scoreboard = Scoreboard("prefetch_receiver.stable_window")

    def check(
        self, index: int, request: WindowInputs, expected: WindowOutputs, window: StableWindow
    ) -> None:
        if window.index != index:
            raise AssertionError(f"Window {index}: monitor returned stale window {window.index}")

        for field in ("enable", "recv_valid", "address", "source"):
            self._check_field(index, "input", field, getattr(request, field), getattr(window, field))
        for field in WindowOutputs._fields:
            self._check_field(
                index, "output", field, getattr(expected, field), getattr(window.observed, field)
            )

    def _check_field(self, index, direction, field, expected, actual):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as error:
            raise AssertionError(
                f"Window {index} {direction} {field}: expected {expected:#x}, got {actual!r}"
            ) from error

    async def close(self):
        await self._scoreboard.aclose()
