"""Single-owner input driver for the DCacheEccCorrect testbench.

The DUT has no valid/ready handshake.  Its tag path is sampled on a rising
clock edge with an enable pin, while its data path is purely combinational.
Toffee's standard single-cycle driver always advances a clock and therefore
cannot express the same-cycle combinational channel; this driver subclasses
SignalDriver for ownership/lifecycle and uses explicit ClockCycles or
CombStable triggers for the two channels.
"""

from __future__ import annotations

from dataclasses import dataclass

from toffee import ClockCycles, CombStable, FallingEdge, RisingEdge, SignalDriver

from .bundle import DATA_BITS, N_BANKS, N_WAYS, TAG_BITS


@dataclass(frozen=True)
class TagCycleRequest:
    tags: tuple[int, ...]
    masks: tuple[int, ...]
    enable: int = 1
    reset: int = 0


@dataclass(frozen=True)
class DataCycleRequest:
    data: tuple[int, ...]
    masks: tuple[int, ...]
    reset: int | None = None
    tag_enable: int | None = None
    tags: tuple[int, ...] | None = None
    tag_masks: tuple[int, ...] | None = None


@dataclass(frozen=True)
class ControlCycleRequest:
    reset: int | None = None
    tag_enable: int | None = None
    clock_level: int | None = None


def _check_bit(name: str, value: int) -> int:
    if isinstance(value, bool):
        value = int(value)
    if not isinstance(value, int) or value not in (0, 1):
        raise ValueError(f"{name} must be 0 or 1, got {value!r}")
    return value


def _check_vector(name: str, values: object, count: int, width: int) -> tuple[int, ...]:
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{name} must be a sequence of {count} {width}-bit integers")
    try:
        items = tuple(values)  # type: ignore[arg-type]
    except TypeError as error:
        raise ValueError(
            f"{name} must be a sequence of {count} {width}-bit integers"
        ) from error
    if len(items) != count:
        raise ValueError(f"{name} requires {count} values, got {len(items)}")
    checked: list[int] = []
    for index, value in enumerate(items):
        if isinstance(value, bool):
            value = int(value)
        if not isinstance(value, int):
            raise ValueError(f"{name}[{index}] must be an integer, got {value!r}")
        if value < 0 or value >= (1 << width):
            raise ValueError(
                f"{name}[{index}]={value} does not fit in {width} unsigned bits"
            )
        checked.append(value)
    return tuple(checked)


class DCacheEccInputDriver(SignalDriver[None]):
    """Own every non-clock input pin and drive legal transaction values."""

    def __init__(self, bundle, *, clock) -> None:
        control = bundle["control"]
        tag_in = bundle["tag_in"]
        data_in = bundle["data_in"]
        self._clock = clock
        self._reset = control["reset"]
        self._tag_enable = control["tag_enable"]
        self._tag = tuple(tag_in["tag"])
        self._tag_mask = tuple(tag_in["mask"])
        self._data = tuple(data_in["data"])
        self._data_mask = tuple(data_in["mask"])
        self._data_out = tuple(bundle["data_out"]["corrected"])
        signals = (
            self._reset,
            self._tag_enable,
            *self._tag,
            *self._tag_mask,
            *self._data,
            *self._data_mask,
        )
        super().__init__(signals, name="dcache_ecc_input_driver")
        self._started = False

    async def __aenter__(self):
        await super().__aenter__()
        # Immediate writes make combinational data inputs and asynchronous
        # reset visible at the current tick, while clocked tag inputs can still
        # be set up before ClockCycles samples them.
        for signal in self._driven_signals:
            signal.AsImmWrite()
        for signal in self._driven_signals:
            signal.Set(0)
        self._started = True
        return self

    async def __aexit__(self, exc_type, exc, traceback) -> None:
        self._started = False
        await super().__aexit__(exc_type, exc, traceback)

    def _require_started(self) -> None:
        if not self._started:
            raise RuntimeError("DCacheEccInputDriver must be entered first")

    async def send(self, request) -> None:
        """Dispatch a typed cycle request through this single-owner driver."""

        if isinstance(request, TagCycleRequest):
            await self.tag_cycle(
                request.tags,
                request.masks,
                enable=request.enable,
                reset=request.reset,
            )
            return
        if isinstance(request, DataCycleRequest):
            await self.data_cycle(
                request.data,
                request.masks,
                reset=request.reset,
                tag_enable=request.tag_enable,
                tags=request.tags,
                tag_masks=request.tag_masks,
            )
            return
        if isinstance(request, ControlCycleRequest):
            await self.control_cycle(
                reset=request.reset,
                tag_enable=request.tag_enable,
                clock_level=request.clock_level,
            )
            return
        raise TypeError(f"unsupported driver request: {type(request).__name__}")

    async def tag_cycle(
        self,
        tags,
        masks,
        *,
        enable: int = 1,
        reset: int = 0,
    ) -> None:
        """Drive one tag transaction and advance exactly one rising edge."""

        self._require_started()
        tags_t = _check_vector("io_tag", tags, N_WAYS, TAG_BITS)
        masks_t = _check_vector("io_tagErrorMask", masks, N_WAYS, TAG_BITS)
        enable_b = _check_bit("io_tagEnable", enable)
        reset_b = _check_bit("reset", reset)
        for way in range(N_WAYS):
            self._tag[way].Set(tags_t[way])
            self._tag_mask[way].Set(masks_t[way])
        self._tag_enable.Set(enable_b)
        self._reset.Set(reset_b)
        await ClockCycles(self._clock, 1)

    async def data_cycle(
        self,
        data,
        masks,
        *,
        reset: int | None = None,
        tag_enable: int | None = None,
        tags=None,
        tag_masks=None,
    ) -> None:
        """Drive the combinational data channel and settle the current tick."""

        self._require_started()
        data_t = _check_vector("io_data", data, N_BANKS, DATA_BITS)
        masks_t = _check_vector("io_dataErrorMask", masks, N_BANKS, DATA_BITS)
        if reset is not None:
            self._reset.Set(_check_bit("reset", reset))
        if tag_enable is not None:
            self._tag_enable.Set(_check_bit("io_tagEnable", tag_enable))
        if tags is not None:
            tags_t = _check_vector("io_tag", tags, N_WAYS, TAG_BITS)
            for way in range(N_WAYS):
                self._tag[way].Set(tags_t[way])
        if tag_masks is not None:
            masks_tag_t = _check_vector(
                "io_tagErrorMask", tag_masks, N_WAYS, TAG_BITS
            )
            for way in range(N_WAYS):
                self._tag_mask[way].Set(masks_tag_t[way])
        for bank in range(N_BANKS):
            self._data[bank].Set(data_t[bank])
            self._data_mask[bank].Set(masks_t[bank])
        await CombStable()

    async def control_cycle(
        self,
        *,
        reset: int | None = None,
        tag_enable: int | None = None,
        clock_level: int | None = None,
    ) -> None:
        """Drive control inputs (including reset/clock phase) and settle comb."""

        self._require_started()
        if reset is not None:
            self._reset.Set(_check_bit("reset", reset))
        if tag_enable is not None:
            self._tag_enable.Set(_check_bit("io_tagEnable", tag_enable))
        if clock_level is not None:
            target = _check_bit("clock_level", clock_level)
            current = int(self._clock.value)
            if current != target:
                if target == 0:
                    await FallingEdge(self._clock)
                else:
                    await RisingEdge(self._clock)
        await CombStable()
