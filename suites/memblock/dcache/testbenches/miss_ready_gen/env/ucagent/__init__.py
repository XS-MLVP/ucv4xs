from copy import deepcopy

from toffee import Bundle, CombStable, Execution, XCommClockBackend

from suites.memblock.dcache.testbenches.miss_ready_gen.coverage.ucagent import (
    sample_channel,
    sample_field,
    sample_independence,
    sample_zero_state,
)
from suites.memblock.dcache.testbenches.miss_ready_gen.env.ucagent.bundle import (
    CH0_BITS,
    CH123_BITS,
    bind_bundles,
    build_input_schema,
    build_output_schema,
    channel_bits,
)
from suites.memblock.dcache.testbenches.miss_ready_gen.transactions.ucagent import (
    ChannelRequest,
    ChannelResponse,
    validate_channel_bits,
)


def zero_bits(channel):
    return {name: 0 for name in channel_bits(channel)}


def zero_stimulus():
    return {
        f"ch{ch}": {
            "in_valid": 0,
            "in_bits": zero_bits(ch),
            "queryMQ_ready": 0,
        }
        for ch in range(4)
    }


def _shape(value, width):
    if value == 0:
        return "zero"
    if value == (1 << width) - 1:
        return "ones"
    if value.bit_count() == 1:
        return "walking"
    return "random"


def _channel_shape(bits):
    widths = channel_bits_for(bits)
    values = [bits[name] for name in widths]
    if all(value == 0 for value in values):
        return "zero"
    if all(value == (1 << width) - 1 for value, width in zip(values, widths.values())):
        return "ones"
    if sum(value.bit_count() for value in values) == 1:
        return "walking"
    return "random"


def channel_bits_for(bits):
    if "pf_source" in bits:
        return CH0_BITS
    return CH123_BITS


def _field_category(channel, name):
    if channel == 0:
        if name == "store_data":
            return "ch0_store_data"
        if name == "store_mask":
            return "ch0_store_mask"
        if name == "amo_data":
            return "ch0_amo_data"
        if name == "amo_cmp":
            return "ch0_amo_cmp"
        if name == "amo_mask":
            return "ch0_amo_mask"
        if name in ("addr", "vaddr"):
            return "ch0_addr_vaddr"
        return "ch0_control"
    return f"ch123_{name}"


def _valid_pattern(valid_bits):
    count = sum(valid_bits)
    if count == 0:
        return "none"
    if count == 1:
        return "single"
    if count == 4:
        return "all_four"
    return "multi"


def _iter_leaf_pins(bundle):
    for value in bundle.values():
        if isinstance(value, Bundle):
            yield from _iter_leaf_pins(value)
        else:
            yield value


class MissReadyGenEnv:
    def __init__(self, dut, ut_check):
        self.dut = dut
        self.check = ut_check
        self.inputs, self.outputs = bind_bundles(dut)
        for pin in _iter_leaf_pins(self.inputs):
            pin.AsImmWrite()
        self._previous = None
        self._previous_previous = None
        self._current = zero_stimulus()
        self._pending = None
        self.stats = {"offered": 0, "accepted": 0, "responded": 0, "completed": 0}

    def _validate(self, stimulus):
        if not isinstance(stimulus, dict) or set(stimulus) != {f"ch{i}" for i in range(4)}:
            raise ValueError("stimulus must contain exactly ch0..ch3")
        for ch in range(4):
            channel = stimulus[f"ch{ch}"]
            if not isinstance(channel, dict) or set(channel) != {"in_valid", "in_bits", "queryMQ_ready"}:
                raise ValueError(f"ch{ch} must contain in_valid, in_bits, queryMQ_ready")
            if type(channel["in_valid"]) is not int or channel["in_valid"] not in (0, 1):
                raise ValueError(f"ch{ch}.in_valid must be 0 or 1")
            if type(channel["queryMQ_ready"]) is not int or channel["queryMQ_ready"] not in (0, 1):
                raise ValueError(f"ch{ch}.queryMQ_ready must be 0 or 1")
            validate_channel_bits(ch, channel["in_bits"])

    def reset(self):
        if self._pending is not None:
            raise RuntimeError("cannot reset with an unsettled offer")
        self._previous = None
        self._previous_previous = None
        self._current = zero_stimulus()
        self.stats = {"offered": 0, "accepted": 0, "responded": 0, "completed": 0}

    def offer(self, request):
        if not isinstance(request, ChannelRequest):
            raise TypeError("offer expects ChannelRequest")
        if self._pending is not None:
            raise RuntimeError("previous offer has not been evaluated")
        self._current = deepcopy(self._current)
        channel = self._current[f"ch{request.channel}"]
        channel["in_valid"] = request.valid
        channel["in_bits"] = dict(request.bits)
        channel["queryMQ_ready"] = request.downstream_ready
        self._pending = request

    async def accept_and_respond(self, matrix_id="M-001"):
        if self._pending is None:
            raise RuntimeError("no offered request to evaluate")
        request = self._pending
        actual = await self.evaluate(self._current, matrix_id)
        observed = actual[f"ch{request.channel}"]
        self._pending = None
        return ChannelResponse(
            channel=request.channel,
            offered=bool(request.valid),
            accepted=bool(request.valid and observed["in_ready"]),
            responded=bool(observed["queryMQ_valid"]),
            in_ready=observed["in_ready"],
            queryMQ_valid=observed["queryMQ_valid"],
            bits=dict(observed["queryMQ_bits"]),
        )

    async def send(self, request, matrix_id="M-001"):
        self.offer(request)
        return await self.accept_and_respond(matrix_id)

    def finish(self):
        if self._pending is not None:
            raise AssertionError("offered request was not evaluated")
        return dict(self.stats)

    def _expected(self, stimulus):
        expected = {}
        for ch in range(4):
            channel = stimulus[f"ch{ch}"]
            expected[f"ch{ch}"] = {
                "in_ready": channel["queryMQ_ready"],
                "queryMQ_valid": channel["in_valid"],
                "queryMQ_bits": dict(channel["in_bits"]),
            }
        return expected

    def _sample_outputs(self):
        snapshot = self.outputs.sample()
        actual = {}
        for ch in range(4):
            node = snapshot[f"ch{ch}"]
            widths = channel_bits(ch)
            in_ready = node["in_ready"]
            query_valid = node["queryMQ_valid"]
            if in_ready.width != 1 or query_valid.width != 1:
                raise AssertionError(f"ch{ch} control output width mismatch")
            bits_node = node["queryMQ_bits"]
            actual_bits = {}
            for name, width in widths.items():
                leaf = bits_node[name]
                if leaf.width != width:
                    raise AssertionError(
                        f"ch{ch} queryMQ_bits.{name} width {leaf.width} != spec {width}"
                    )
                actual_bits[name] = leaf.as_int()
            actual[f"ch{ch}"] = {
                "in_ready": in_ready.as_int(),
                "queryMQ_valid": query_valid.as_int(),
                "queryMQ_bits": actual_bits,
            }
        return actual

    def _history_mode(self, stimulus):
        if self._previous is not None and stimulus == self._previous:
            return "hold"
        if self._previous_previous is not None and stimulus == self._previous_previous:
            return "replay"
        return "change"

    def _sample_coverage(self, stimulus, history_mode):
        valid_bits = [stimulus[f"ch{ch}"]["in_valid"] for ch in range(4)]
        ready_bitmap = sum(stimulus[f"ch{ch}"]["queryMQ_ready"] << ch for ch in range(4))
        pattern = _valid_pattern(valid_bits)
        if sum(valid_bits) == 1:
            single_channel = f"ch{valid_bits.index(1)}"
        else:
            single_channel = "none"
        sample_independence(pattern, ready_bitmap, single_channel)
        for ch in range(4):
            channel = stimulus[f"ch{ch}"]
            bits = channel["in_bits"]
            sample_channel(
                ch,
                channel["in_valid"],
                channel["queryMQ_ready"],
                _channel_shape(bits),
            )
            for name, value in bits.items():
                width = channel_bits(ch)[name]
                sample_field(_field_category(ch, name), _shape(value, width))
        sample_zero_state(history_mode)

    def compare(self, actual, expected, matrix_id):
        self.check(matrix_id, expected=expected, actual=actual)

    async def evaluate(self, stimulus, matrix_id="M-001"):
        self._validate(stimulus)
        expected = self._expected(stimulus)
        backend = XCommClockBackend(self.dut.GetXClock())
        try:
            async with Execution(backend):
                self.inputs.drive(stimulus)
                await CombStable()
                actual = self._sample_outputs()
                self.compare(actual, expected, matrix_id)
                history_mode = self._history_mode(stimulus)
                self._sample_coverage(stimulus, history_mode)
                self.stats["offered"] += sum(
                    stimulus[f"ch{ch}"]["in_valid"] for ch in range(4)
                )
                self.stats["accepted"] += sum(
                    1
                    for ch in range(4)
                    if stimulus[f"ch{ch}"]["in_valid"] and actual[f"ch{ch}"]["in_ready"]
                )
                self.stats["responded"] += sum(
                    actual[f"ch{ch}"]["queryMQ_valid"] for ch in range(4)
                )
                self.stats["completed"] += 4
                self._previous_previous = self._previous
                self._previous = deepcopy(stimulus)
                return actual
        finally:
            backend.close()
