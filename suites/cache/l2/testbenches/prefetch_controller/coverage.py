"""Declarative public-port coverage for PrefetchController.

Descriptions link to the design checkpoints. Sampling uses observed input history
and observed, stable output frames. The verification spec owns the comparison and
completion obligations and the residual internal-observation gaps.
"""

from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef, CrossDef


DEGREE_PORTS = tuple(
    f"io_l2PfFbCtrl_{name}Degree"
    for name in ("stream", "stride", "berti", "sms", "vbop", "pbop")
)

RESET_PHASES = ("assert_stable", "release_stable")
DEGREE_PHASES = (*RESET_PHASES, "reset_edge_stable", "normal_edge_stable")
WINDOW_HISTORIES = ("continuous", "interrupted")
WINDOW_POSITIONS = ("before", "boundary", "after")
MASK_CLASSES = ("none", "one", "multiple")
BASE_PAYLOAD = (40, 80, 120, 160)
THRESHOLD_VALUES = (499, 500, 501)
RAW_SUM_VALUES = (65535, 65536, 65537, 65540)
HALF_INPUT_VALUES = (199, 200, 201)
FEEDBACK_OFFSETS = ("feedback", "next_edge", "second_next_edge")
HALF_HISTORY_POSITIONS = {
    254: "first_feedback", 256: "first_candidate_boundary", 257: "intervening_low",
    511: "second_feedback", 512: "next_edge", 513: "second_candidate_boundary",
    514: "final_idle",
}
ACTIVE_SCENARIOS = (
    "SC-RESET-START", "SC-RESET-BOUNDARY", "SC-DEMAND-WINDOW", "SC-DEMAND-WAIT",
    "SC-FEEDBACK-MASK", "SC-FEEDBACK-THRESHOLD", "SC-LATENCY-WRAP", "SC-LATENCY-MIX",
    "SC-LATENCY-HALF", "SC-UPDATE-ZERO-HISTORY", "SC-DEGREE-FRAMES",
)
MIX_STEPS = (
    ("single_lane_prime", {"mask": 1, "latency": (400, 0, 0, 0)}),
    ("prime_empty", {}),
    ("mixed_mask", {"mask": 5, "latency": (500, 65535, 501, 40)}),
    *((f"empty_{i}", {}) for i in range(1, 5)),
)


def _point(name, bins, description):
    return CoverPointDef(
        name, {label: Bin.values(value) for label, value in bins.items()},
        description=description,
    )


def _categories(name, values, description):
    return _point(name, {value: value for value in values}, description)


# G-RESET / P-RESET. SC-RESET-START and SC-RESET-BOUNDARY.
RESET_COVERAGE = CoverGroupDef("reset", (
    _categories("observed_phase", (*RESET_PHASES, "reset_high_edge"),
                "COV-RESET CK-RESET: observed reset transitions and high clock sample"),
    _categories("window_history", (
        "no_reset", "async_only", "one_empty", "one_lane0_320", "two_last_empty",
    ), "COV-RESET CK-RESET CK-BOUNDARY: near-window public reset and feedback history"),
))

# G-DEMAND / P-DEMAND. SC-DEMAND-WINDOW and SC-DEMAND-WAIT.
DEMAND_COVERAGE = CoverGroupDef("demand", (
    _categories("window_history", WINDOW_HISTORIES, "COV-BOUNDARY CK-BOUNDARY"),
    _categories("position", WINDOW_POSITIONS,
                "COV-BOUNDARY CK-BOUNDARY: input-relative position"),
    _categories("mask_class", MASK_CLASSES,
                "COV-BOUNDARY CK-BOUNDARY CK-INPUT"),
    _categories("progress", ("high_254", "high_255", "high_256", "next_first_high", "low_after_255"),
                "CK-INPUT CK-BOUNDARY: count of observed high samples"),
    _point("wait_fork", {"continued_wait": 0, "candidate_high": 1},
           "CK-INPUT CK-BOUNDARY: observed fork after 255 high and 3 low"),
), crosses=(
    CrossDef("window_position_by_mask",
             ("window_history", "position", "mask_class"),
             description="COV-BOUNDARY CK-BOUNDARY"),
))

# G-FEEDBACK / P-FEEDBACK. SC-FEEDBACK-MASK and SC-FEEDBACK-THRESHOLD.
FEEDBACK_COVERAGE = CoverGroupDef("feedback", (
    _point("mask", {f"mask_{mask:x}": mask for mask in range(16)}, "COV-MASK CK-MASK CK-INPUT"),
    _point("training", {"low": 0, "high": 1}, "COV-MASK CK-MASK CK-INPUT"),
    _categories("payload_control", (
        *(f"lane_{lane}_{kind}" for lane in range(4) for kind in ("invalid_payload", "valid_flip")),
        "all_invalid_payloads",
    ), "COV-MASK CK-MASK: observed lane-specific payload/valid controls"),
    _categories("threshold_prefix", ("first_after_prefix", "primed_400_then_empty"),
                "COV-STATS CK-MASK CK-LATENCY: observed input prefix"),
    _point("threshold_payload", {str(value): value for value in THRESHOLD_VALUES},
           "COV-STATS CK-MASK CK-LATENCY: actual 16-bit threshold inputs"),
    _categories("threshold_offset", FEEDBACK_OFFSETS, "COV-STATS CK-LATENCY: sampled history offset"),
), crosses=(
    CrossDef("mask_by_training", ("mask", "training"), description="COV-MASK CK-MASK"),
    CrossDef("threshold_by_prefix_and_offset", ("threshold_prefix", "threshold_payload", "threshold_offset"),
             description="COV-STATS CK-MASK CK-LATENCY"),
))

# G-LATENCY / P-LATENCY. SC-LATENCY-WRAP, SC-LATENCY-MIX and SC-LATENCY-HALF.
LATENCY_COVERAGE = CoverGroupDef("latency", (
    _point("raw_payload_sum", {str(value): value for value in RAW_SUM_VALUES},
           "COV-STATS CK-LATENCY: sum of sampled payloads before any RTL arithmetic"),
    _categories("wrap_offset", FEEDBACK_OFFSETS, "COV-STATS CK-LATENCY: sampled history offset"),
    _categories("mix_position", (phase for phase, _ in MIX_STEPS), "COV-STATS CK-LATENCY CK-MASK: observed staggered and empty feedback rounds"),
    _point("second_window_payload", {str(value): value for value in HALF_INPUT_VALUES},
           "COV-STATS CK-LATENCY CK-BOUNDARY: actual second-window feedback encoding"),
    _categories("half_history_position", HALF_HISTORY_POSITIONS.values(),
                "COV-STATS CK-LATENCY CK-BOUNDARY: sampled positions in the two-window replay"),
), crosses=(
    CrossDef("raw_sum_by_offset", ("raw_payload_sum", "wrap_offset"),
             description="COV-STATS CK-LATENCY"),
    CrossDef("half_input_by_history_position", ("second_window_payload", "half_history_position"),
             description="COV-STATS CK-LATENCY CK-BOUNDARY"),
))

# G-UPDATE / P-UPDATE. SC-UPDATE-ZERO-HISTORY and shared window/reset replays.
UPDATE_COVERAGE = CoverGroupDef("update", (
    _categories("input_context", (
        "ordinary_training", "ordinary_idle", "low_after_255", "candidate_boundary", "near_window_reset",
    ), "CK-UPDATE CK-INPUT CK-BOUNDARY CK-RESET: observed inputs in the six-route update histories"),
))

# G-DEGREE / P-DEGREE. SC-DEGREE-FRAMES and public observations in all active replays.
DEGREE_COVERAGE = CoverGroupDef("degree", (
    _categories("phase", DEGREE_PHASES, "CK-DEGREE CK-RESET: stable phase of the actual six-pin frame"),
    *(_point(pin, {"code_01": 1}, "CK-DEGREE: observed complete 2-bit port value") for pin in DEGREE_PORTS),
))

COMPLETION_COVERAGE = CoverGroupDef("completion", (
    _categories("compared_window", ACTIVE_SCENARIOS, "CK-INPUT CK-DEGREE: checker explicitly settled the scheduled input and output obligations"),
))

COVERAGE_DEFINITIONS = {
    "reset": RESET_COVERAGE,
    "demand": DEMAND_COVERAGE,
    "feedback": FEEDBACK_COVERAGE,
    "latency": LATENCY_COVERAGE,
    "update": UPDATE_COVERAGE,
    "degree": DEGREE_COVERAGE,
    "completion": COMPLETION_COVERAGE,
}


CHECKPOINT_COVERAGE = {
    "CK-RESET": (("reset", "observed_phase"), ("reset", "window_history"), ("degree", "phase")),
    "CK-INPUT": (("feedback", "training"), ("demand", "progress"), ("completion", "compared_window")),
    "CK-BOUNDARY": (
        ("demand", "window_history"), ("demand", "progress"), ("demand", "wait_fork"),
        ("demand", "window_position_by_mask"),
    ),
    "CK-MASK": (("feedback", "mask_by_training"), ("feedback", "payload_control")),
    "CK-LATENCY": (
        ("feedback", "threshold_by_prefix_and_offset"), ("latency", "raw_sum_by_offset"),
        ("latency", "mix_position"), ("latency", "half_input_by_history_position"),
    ),
    "CK-UPDATE": (("update", "input_context"),),
    "CK-DEGREE": (("degree", "phase"), ("completion", "compared_window"),
                  *(("degree", pin) for pin in DEGREE_PORTS)),
}

# Open checkpoints stay in the traceability inventory, with no synthetic bins.
OPEN_CHECKPOINTS = {
    "CK-PROTOCOL": "Approved producer histories and sampling permission",
    "CK-PARENT": "Same-baseline source, leaf and consumer bindings and sampling",
    "CK-PHYSICAL": "Latency units, encoding and actual consumer behavior",
    "CK-POLICY": "Independent window, reset, arithmetic and update rules",
    "CK-REACH": "Proof or lawful witness for nonzero, inactive, level and code 00",
    "CK-APPLICABILITY": "System responsibilities and completion contract",
    "CK-OBSERVABILITY": "Distinguishing observations for state and equal-valued lanes",
    "CK-ORACLE": "Approved expected values and discriminating controls",
    "CK-ENV": "Run-bound real observations, simulator phase and comparison evidence",
}


@dataclass(frozen=True)
class _InputEdge:
    reset: int
    training: int
    valid: tuple[int, ...]
    latency: tuple[int, ...]

    @property
    def mask(self):
        return sum(valid << lane for lane, valid in enumerate(self.valid))


def _uint(value, width, field):
    if not isinstance(value, int) or not 0 <= value < (1 << width):
        raise ValueError(f"{field} must be a known unsigned {width}-bit value")
    return value


def _match(edge, *, reset=0, training=0, mask=0, latency=None):
    return (
        edge.reset == reset and edge.training == training and edge.mask == mask
        and (latency is None or edge.latency == latency)
    )


def _idle_edges(edges):
    return all(_match(edge) for edge in edges)


class PrefetchCoverage:
    """Create one set of Toffee groups per test and a window per reset-prefixed replay."""

    def __init__(self, *, capture=True):
        namespace = "prefetch_controller" if capture else "prefetch_controller.selftest"
        self.groups = {
            name: definition.instantiate(f"{namespace}.{name}", capture=capture)
            for name, definition in COVERAGE_DEFINITIONS.items()
        }

    def window(self, scenario):
        """The scenario identifies the intended replay family, never the sampled bin."""
        if scenario not in ACTIVE_SCENARIOS:
            raise ValueError(f"unknown executable scenario: {scenario}")
        return CoverageWindow(self.groups, scenario)


class CoverageWindow:
    """Consume observed low/high clock pairs, reset transitions and stable DUT frames."""

    def __init__(self, groups, scenario):
        self.scenario = scenario
        self._groups = groups
        self._events = {}
        self._outputs = {}
        self._reset_phase = None
        self._edges = []
        self._last_tick = -1
        self._closed = False
        self._completed = False

    def _sample(self, group, *, event=None, stable_tick=None, **fields):
        # Toffee expects all point source fields in each sample. None has no bin.
        sample = dict.fromkeys(point.name for point in COVERAGE_DEFINITIONS[group].points)
        sample.update(fields)
        metadata = {"scenario": self.scenario}
        if event is not None:
            metadata["event"], metadata["event_tick"] = event
        if stable_tick is not None:
            metadata["stable_tick"] = stable_tick
        self._groups[group].sample(sample, metadata=metadata)

    def _add_event(self, key, value):
        if self._closed or key in self._events or key[1] <= self._last_tick:
            raise ValueError(f"duplicate, out-of-order or closed input event: {key}")
        self._events[key] = value
        self._last_tick = key[1]

    def observe_edge(self, *, before_tick, rise_tick, clock_before, clock_after,
                     reset, training, valid, latency):
        """Record the actual k- frame at a witnessed low-to-high clock transition."""
        if (clock_before, clock_after) != (0, 1) or not self._last_tick <= before_tick < rise_tick:
            raise ValueError("input requires a stable pre-edge frame and a subsequent rising clock")
        valid, latency = tuple(valid), tuple(latency)
        if len(valid) != 4 or len(latency) != 4:
            raise ValueError("the input frame requires all four feedback lanes")
        edge = _InputEdge(
            _uint(reset, 1, "reset"), _uint(training, 1, "training"),
            tuple(_uint(value, 1, f"valid[{lane}]") for lane, value in enumerate(valid)),
            tuple(_uint(value, 16, f"latency[{lane}]") for lane, value in enumerate(latency)),
        )
        # The separately observed reset transition and the sampled reset pin must agree.
        if self._reset_phase is not None and edge.reset != int(self._reset_phase == "assert_stable"):
            raise ValueError("sampled reset disagrees with the last observed transition")
        key = ("edge", rise_tick)
        self._add_event(key, edge)
        self._edges.append((key, edge))
        if edge.reset:
            self._sample("reset", event=key, observed_phase="reset_high_edge")
        return key

    def observe_reset(self, *, tick, clock, reset_before, reset_after):
        """Record an actual asynchronous change while the sampled clock is low."""
        if clock != 0 or (reset_before, reset_after) not in ((0, 1), (1, 0)):
            raise ValueError("reset requires a binary transition with the clock low")
        phase = "assert_stable" if reset_after else "release_stable"
        if (self._reset_phase is None and not reset_after) or self._reset_phase == phase:
            raise ValueError(f"unexpected reset transition: {phase}")
        key = (phase, tick)
        self._add_event(key, None)
        self._reset_phase = phase
        self._sample("reset", event=key, observed_phase=phase)
        return key

    def observe_degree(self, event, *, stable_tick, pins):
        """Record all actual 2-bit values after propagation, before the next event."""
        if (self._closed or self._reset_phase is None or event not in self._events or event in self._outputs
                or event != next(reversed(self._events)) or stable_tick < self._last_tick):
            raise ValueError(f"missing, displaced or duplicate degree observation: {event}")
        if set(pins) != set(DEGREE_PORTS):
            raise ValueError("the degree frame requires exactly the six named output ports")
        actual = {pin: _uint(pins[pin], 2, pin) for pin in DEGREE_PORTS}
        phase = event[0]
        if phase == "edge":
            phase = "reset_edge_stable" if self._events[event].reset else "normal_edge_stable"
        self._sample("degree", event=event, stable_tick=stable_tick, phase=phase, **actual)
        self._outputs[event] = stable_tick
        self._last_tick = stable_tick

    def finish_observation(self):
        """Classify actual histories, also on a checker failure, without completion credit."""
        if self._closed:
            raise ValueError("coverage observation was already finalized")
        self._closed = True
        prefix = list(self._events)[:3]
        if (
            tuple(key[0] for key in prefix) != ("assert_stable", "edge", "release_stable")
            or not _match(self._events[prefix[1]], reset=1)
        ):
            return
        records = self._edges[1:]
        if not records:
            return
        prefix_release_tick = prefix[2][1]
        if self.scenario in ("SC-RESET-BOUNDARY", "SC-UPDATE-ZERO-HISTORY"):
            self._sample_reset_window(prefix_release_tick, records)
        next_reset = next((tick for phase, tick in self._events
                           if phase == "assert_stable" and tick > prefix_release_tick), None)
        initial_history = [(key, edge) for key, edge in records
                           if next_reset is None or key[1] < next_reset]
        if not initial_history:
            return
        if self.scenario in ("SC-DEMAND-WINDOW", "SC-DEMAND-WAIT", "SC-UPDATE-ZERO-HISTORY"):
            self._sample_demand(initial_history)
        if self.scenario == "SC-FEEDBACK-MASK":
            self._sample_mask(initial_history)
        if self.scenario == "SC-FEEDBACK-THRESHOLD":
            self._sample_threshold(initial_history)
        if self.scenario in ("SC-LATENCY-WRAP", "SC-LATENCY-MIX", "SC-LATENCY-HALF"):
            self._sample_latency(initial_history, [edge for _, edge in initial_history])

    def complete(self, *, expected_inputs, checked_inputs, expected_outputs, compared_pins):
        """Record a window only after the checker has settled its independent ledger.

        Expected event keys come from the schedule. Checked input keys and the
        per-output-event compared port sets come from successful comparisons.
        """
        if not self._closed or self._completed:
            raise ValueError("completion requires one finalized observation window")
        expected_inputs, checked_inputs = tuple(expected_inputs), tuple(checked_inputs)
        expected_outputs = tuple(expected_outputs)
        if (not expected_inputs or tuple(self._events) != expected_inputs
                or checked_inputs != expected_inputs):
            raise ValueError("input and reset event obligations are incomplete")
        if (not expected_outputs or tuple(compared_pins) != expected_outputs
                or tuple(self._outputs) != expected_outputs
                or any(len(pins) != len(DEGREE_PORTS) or set(pins) != set(DEGREE_PORTS)
                       for pins in compared_pins.values())):
            raise ValueError("stable output frame or six-port comparison obligations are incomplete")
        final_event = expected_outputs[-1]
        self._sample("completion", event=final_event, stable_tick=self._outputs[final_event],
                     compared_window=self.scenario)
        self._completed = True

    def _sample_mask(self, records):
        if len(records) < 3 or not _idle_edges([edge for _, edge in records[1:3]]):
            return
        key, edge = records[0]
        if edge.reset:
            return
        if edge.latency == BASE_PAYLOAD:
            self._sample("feedback", event=key, mask=edge.mask, training=edge.training)
            return
        changes = [lane for lane, value in enumerate(edge.latency) if value != BASE_PAYLOAD[lane]]
        if edge.mask == 0 and edge.latency == (65535,) * 4:
            control = "all_invalid_payloads"
        elif len(changes) == 1 and edge.latency[changes[0]] == 65535:
            lane = changes[0]
            kind = "valid_flip" if edge.valid[lane] else "invalid_payload"
            control = f"lane_{lane}_{kind}"
        else:
            return
        self._sample("feedback", event=key, payload_control=control)

    def _sample_threshold(self, records):
        samples = [edge for _, edge in records]
        primed = (
            len(samples) >= 2 and _match(samples[0], mask=15, latency=(400,) * 4)
            and _match(samples[1])
        )
        index = 2 if primed else 0
        if len(samples) < index + 3 or not _idle_edges(samples[index + 1:index + 3]):
            return
        edge = samples[index]
        value = edge.latency[0]
        if value in THRESHOLD_VALUES and _match(edge, mask=15, latency=(value,) * 4):
            prefix = "primed_400_then_empty" if primed else "first_after_prefix"
            for offset, (key, _) in zip(FEEDBACK_OFFSETS, records[index:index + 3]):
                self._sample("feedback", event=key, threshold_prefix=prefix,
                             threshold_payload=value, threshold_offset=offset)

    def _sample_latency(self, records, edges):
        if self.scenario == "SC-LATENCY-WRAP":
            edge = edges[0]
            if (len(edges) >= 3 and _match(edge, mask=15) and _idle_edges(edges[1:3])
                    and edge.latency[1:] == (16384,) * 3 and sum(edge.latency) in RAW_SUM_VALUES):
                for offset, (key, _) in zip(FEEDBACK_OFFSETS, records[:3]):
                    self._sample("latency", event=key, raw_payload_sum=sum(edge.latency),
                                 wrap_offset=offset)
        elif self.scenario == "SC-LATENCY-MIX":
            for row, (key, edge) in enumerate(records[:7]):
                phase, options = MIX_STEPS[row]
                if not _match(edge, **options):
                    break
                self._sample("latency", event=key, mix_position=phase)
        elif len(edges) >= 514:
            second = edges[510].latency[0]
            if second not in HALF_INPUT_VALUES:
                return
            for index, edge in enumerate(edges[:514], 1):
                payload = {254: (400,) * 4, 511: (second,) * 4}.get(index)
                if not _match(edge, training=int(index not in (257, 514)),
                              mask=15 if payload else 0, latency=payload):
                    return
            for position, label in HALF_HISTORY_POSITIONS.items():
                self._sample("latency", event=records[position - 1][0],
                             second_window_payload=second, half_history_position=label)

    def _sample_demand(self, before_reset):
        high = 0
        waited = False
        for i, (key, edge) in enumerate(before_reset):
            if not edge.training:
                if high == 255:
                    self._sample("demand", event=key, progress="low_after_255")
                if high < 256:
                    waited = True
                continue
            high += 1
            progress = {
                254: "high_254", 255: "high_255", 256: "high_256", 257: "next_first_high",
            }.get(high)
            if progress:
                self._sample("demand", event=key, progress=progress)
            if high == 256 and 0 < i < len(before_reset) - 1 and self.scenario == "SC-DEMAND-WINDOW":
                history = "interrupted" if waited else "continuous"
                for position, (near_key, near_edge) in zip(WINDOW_POSITIONS, before_reset[i - 1:i + 2]):
                    mask_class = MASK_CLASSES[min(near_edge.mask.bit_count(), 2)]
                    self._sample("demand", event=near_key, window_history=history,
                                 position=position, mask_class=mask_class)
            if high == 257:
                break
        if self.scenario == "SC-DEMAND-WAIT":
            self._sample_wait_fork(before_reset)

    def _sample_wait_fork(self, records):
        if (len(records) < 260
                or not all(_match(edge, training=1) for _, edge in records[:255])
                or not _idle_edges([edge for _, edge in records[255:258]])
                or not _match(records[259][1])):
            return
        key, edge = records[258]
        if _match(edge, training=edge.training):
            self._sample("demand", event=key, wait_fork=edge.training)

    def _sample_reset_window(self, prefix_release_tick, records):
        edges = [edge for _, edge in records]
        transitions = [key for key in self._events if key[0] in RESET_PHASES and key[1] > prefix_release_tick]
        if self.scenario == "SC-UPDATE-ZERO-HISTORY":
            self._sample_update(records, transitions)
        if len(edges) <= 256 or not all(_match(edge, training=1) for edge in edges[:254]):
            return
        after_255 = records[254][0][1]
        next_rise = records[255][0][1]
        edge_255, edge_256, edge_257 = edges[254:257]
        last_lane0 = _match(edge_255, training=1, mask=1, latency=(320, 0, 0, 0))
        if last_lane0 and _match(edge_256, training=1):
            if not transitions:
                history = "no_reset"
            elif (len(transitions) == 2
                  and after_255 < transitions[0][1] < transitions[1][1] < next_rise):
                history = "async_only"
            else:
                return
        elif (_match(edge_255, training=1) and len(transitions) == 2
              and after_255 < transitions[0][1] < next_rise < transitions[1][1]):
            if _match(edge_256, reset=1, training=1) and _match(edge_257, training=1):
                history = "one_empty"
            elif _match(edge_256, reset=1, training=1, mask=1, latency=(320, 0, 0, 0)):
                if _match(edge_257, training=1):
                    history = "one_lane0_320"
                elif (len(edges) > 257 and _match(edge_257, reset=1, training=1)
                      and _match(edges[257], training=1)):
                    history = "two_last_empty"
                else:
                    return
            else:
                return
        else:
            return
        self._sample("reset", event=records[255][0], window_history=history)

    def _sample_update(self, records, transitions):
        high = 0
        latest_reset = iter(key[1] for key in transitions if key[0] == "assert_stable")
        reset_tick = next(latest_reset, None)
        for key, edge in records:
            if reset_tick is not None and reset_tick < key[1]:
                if high == 255 and edge.reset and edge.training:
                    self._sample("update", event=key, input_context="near_window_reset")
                high = 0
                while reset_tick is not None and reset_tick < key[1]:
                    reset_tick = next(latest_reset, None)
            if edge.reset:
                continue
            if edge.training:
                high += 1
                context = "candidate_boundary" if high == 256 else "ordinary_training"
                high %= 256
            else:
                context = "low_after_255" if high == 255 else "ordinary_idle"
            self._sample("update", event=key, input_context=context)
