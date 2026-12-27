"""The single writer of the leaf's data and control inputs."""

from toffee import SignalDriver

from .bundle import INPUTS


class CreditDriver(SignalDriver):
    """Commit a full input image that remains stable across the rising edge."""

    def __init__(self, bundle):
        self._bundle = bundle
        self._closed = True
        names = tuple(port.name for port in INPUTS)
        pins = bundle.claim(self, names)
        try:
            super().__init__(pins, name="lc2d.driver")
        except BaseException:
            bundle.release(self)
            raise
        self._closed = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                super().close()
            finally:
                self._bundle.release(self)

    async def send(self, *, reset, link_state, ready, offer):
        """Drive the image; the checker attributes the sampled edge events."""
        self._bundle.drive(
            self,
            reset=int(reset),
            io_state_state=link_state,
            io_out_ready=int(ready),
            io_in_flitv=int(offer is not None),
            io_in_flit=0 if offer is None else offer.flit.word,
        )
