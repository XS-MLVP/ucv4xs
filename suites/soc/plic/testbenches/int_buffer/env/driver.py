"""Single level driver; the Execution backend owns all clock transitions."""

from toffee import CombStable, FallingEdge, RisingEdge

from suites.soc.plic.testbenches.int_buffer.transactions import EventKind


class LevelDriver:
    def __init__(self, bundle, clock):
        self._bundle = bundle
        self._clock = clock
        bundle.claim(self, "reset", "auto_in_0")

    async def apply(self, event):
        if event.kind is EventKind.DATA:
            self._bundle.write(self, "auto_in_0", event.data)
        elif event.kind is EventKind.ASSERT_RESET:
            self._bundle.write(self, "reset", 1)
        elif event.kind is EventKind.RELEASE_RESET:
            self._bundle.write(self, "reset", 0)
        elif event.kind is EventKind.RISE:
            await RisingEdge(self._clock)
        elif event.kind is EventKind.FALL:
            await FallingEdge(self._clock)
        # Await the same Execution's settled phase, with no manual native Step.
        await CombStable()
