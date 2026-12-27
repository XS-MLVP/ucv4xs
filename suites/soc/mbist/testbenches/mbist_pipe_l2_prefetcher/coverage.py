"""Functional reach coverage for MbistPipeL2Prefetcher.

One Monitor-owned manual sampling path per group. Each sample must use frozen
native port snapshots from the same comparison path, with production legality
and applicable independent checks established by the caller. Coverage counts
describe observations only; the verification contract retains OPEN obligations.
"""
from toffee import Bin, CoverGroupDef, CoverPointDef


LANES = tuple(range(17))
# Exported widths (addr/addr_rd, wdata/rdata, wmask, array), ports.csv.
WIDTHS = (
    (9, 13, 1, 1),
    (6, 64, 64, 1),
    (6, 64, 64, 2),
    (6, 64, 64, 2),
    (6, 64, 64, 3),
    (6, 64, 64, 3),
    (6, 64, 64, 3),
    (6, 64, 64, 3),
    (6, 64, 64, 4),
    (9, 13, 1, 4),
    (7, 64, 64, 4),
    (7, 64, 64, 4),
    (7, 64, 64, 4),
    (7, 64, 64, 4),
    (7, 100, 4, 4),
    (7, 256, 4, 4),
    (7, 256, 4, 5),
)
COMMAND = ("mbist_req", "mbist_all", "mbist_array", "mbist_readen",
           "mbist_writeen", "mbist_addr", "mbist_addr_rd", "mbist_be",
           "mbist_indata")
LANE_FIELDS = ("addr", "addr_rd", "wdata", "wmask", "re", "we",
               "rdata", "ack", "selectedOH", "array")
PORTS = ("clock", "reset", *COMMAND, "mbist_ack", "mbist_outdata",
         *(f"toSRAM_{i}_{field}" for i in LANES for field in LANE_FIELDS))


def point(name, values, description):
    """Use disjoint exact-value bins, including explicit finite joint bins."""
    return CoverPointDef(name, {str(value): Bin.values(value) for value in values},
                         description=description)


IDENTITY = CoverGroupDef("identity", (
    point("observed_port_count", (183,), "CP-IDENTITY IDENTITY-NATIVE"),
    point("observed_lane_count", (17,), "CP-IDENTITY IDENTITY-NATIVE"),
))
INGRESS = CoverGroupDef("ingress", (
    point("req_transition", ("00", "01", "11", "10"), "CP-INGRESS-CONTRACT INGRESS-ECHO"),
    point("ack_count", (0, 18), "CP-INGRESS-CONTRACT INGRESS-ECHO"),
    point("boundary_code", (0, 16, 17, 31), "CP-INGRESS-CONTRACT INGRESS-PERMIT"),
    point("history_joint", ("single:low", "single:high", "broadcast:low", "broadcast:high"),
          "CP-INGRESS-CONTRACT INGRESS-PERMIT; prior observed drive extent and ack"),
    point("permit_joint", ("unmatched:low:high", "unmatched:high:high", "no_req_broadcast:low"),
          "CP-INGRESS-CONTRACT INGRESS-PERMIT; input class x old/new observed ack"),
))
CAPTURE = CoverGroupDef("capture", (
    point("operation", ("idle", "read", "write", "both"), "CP-CAPTURE-HISTORY CAPTURE-REPLACE CAPTURE-NOOP"),
    point("prior_drive", ("single", "broadcast"), "CP-CAPTURE-HISTORY CAPTURE-HOLD"),
    point("update_joint", ("withdraw:hold", "unmatched:hold", "noop:hold",
                           "read:replace", "write:replace", "both:replace"),
          "CP-CAPTURE-HISTORY CAPTURE-HOLD CAPTURE-NOOP CAPTURE-REPLACE; input class x observed payload change"),
    point("hold_history_joint", (f"{drive}:{cmd}" for drive in ("single", "broadcast")
                               for cmd in ("withdraw", "unmatched")),
          "CP-CAPTURE-HISTORY CAPTURE-HOLD; distinct actual prior drive x suppression input"),
))
EGRESS = CoverGroupDef("egress", (
    point("single_lane", LANES, "CP-EGRESS-CONTRACT EGRESS-SINGLE"),
    point("drive_extent", ("single", "broadcast"), "CP-EGRESS-CONTRACT EGRESS-SINGLE EGRESS-BROADCAST"),
    point("ack_drive_joint", ("low:single", "low:broadcast", "high:single", "high:broadcast"),
          "CP-EGRESS-CONTRACT EGRESS-BROADCAST; ack level x observed drive extent"),
    point("selected_extent", (1, 17), "CP-EGRESS-CONTRACT EGRESS-SINGLE EGRESS-BROADCAST"),
    point("broadcast_joint", ("matching:low", "matching:high", "unmatched:low", "unmatched:high"),
          "CP-EGRESS-CONTRACT EGRESS-BROADCAST; broadcast command code class x observed ack"),
))
FIELD = CoverGroupDef("field_precision", (
    point("address_boundary", (f"{field}:{width}:{side}" for field in ("addr", "addr_rd")
                               for width in (6, 7, 9)
                               for side in (("retained", "above") if width < 9 else ("retained",))),
          "CP-FIELD-PRECISION FIELD-ADDRESS; changed input bit at exported boundary"),
    point("payload_boundary", (f"{field}:{width}:{side}"
                               for field, widths, source_width in (
                                   ("wdata", (13, 64, 100, 256), 256),
                                   ("wmask", (1, 4, 64), 64),
                                   ("array", (1, 2, 3, 4, 5), 5))
                               for width in widths
                               for side in (("retained", "above") if width < source_width else ("retained",))),
          "CP-FIELD-PRECISION FIELD-PAYLOAD; changed input bit at exported boundary"),
    point("lane_drive_joint", (f"{i}:{state}" for i in LANES for state in ("driven", "quiet")),
          "CP-FIELD-PRECISION FIELD-ADDRESS FIELD-PAYLOAD; physical lane x drive"),
    point("lane9_field", ("addr", "addr_rd", "wdata", "wmask", "array"),
          "CP-FIELD-PRECISION FIELD-PAYLOAD FIELD-ADDRESS; lane 9 distinct boundary observation"),
))
READ = CoverGroupDef("read_return", (
    point("perturbed_lane", LANES, "CP-READ-CONTRACT READ-LIVE"),
    point("return_width", (13, 64, 100, 256), "CP-READ-CONTRACT READ-LIVE"),
    point("perturb_effect", ("changed", "stable"), "CP-READ-CONTRACT READ-LIVE; actual output effect"),
    point("lane_effect_joint", (f"{i}:{effect}" for i in LANES for effect in ("changed", "stable")),
          "CP-READ-CONTRACT READ-LIVE; physical identity x observed output effect"),
    point("drive_effect_joint", ("single:changed", "single:stable",
                                 "broadcast:changed", "broadcast:stable"),
          "CP-READ-CONTRACT READ-LIVE; observed drive extent x isolated return effect"),
    point("selection_history_joint", ("matched:hold", "unmatched:hold", "broadcast:zero", "recover:nonzero"),
          "CP-READ-CONTRACT READ-EMPTY; input/history class x actual output"),
))
RESET = CoverGroupDef("reset", (
    point("phase", ("assert", "held_edge", "release", "first_edge"),
          "CP-RESET-CONTRACT RESET-PHASES"),
    point("first_edge_class", ("matching", "unmatched"), "CP-RESET-CONTRACT RESET-PHASES"),
    point("reset_read_effect", ("lane0:changed", "other:stable"),
          "CP-RESET-CONTRACT RESET-PHASES; isolated reset-period return perturbation"),
))

GROUPS = (IDENTITY, INGRESS, CAPTURE, EGRESS, FIELD, READ, RESET)

# Static and out-of-domain obligations stay in the contract. Their local
# observations are associated above; no coverage bin substitutes for receipts,
# target acceptance, actual consumption or integration reset evidence.
CHECKPOINT_SCENARIOS = {
    "CP-IDENTITY": ("IDENTITY-BINDING", "IDENTITY-NATIVE"),
    "CP-INGRESS-CONTRACT": ("INGRESS-ECHO", "INGRESS-PERMIT"),
    "CP-CAPTURE-HISTORY": ("CAPTURE-HOLD", "CAPTURE-NOOP", "CAPTURE-REPLACE"),
    "CP-EGRESS-CONTRACT": ("EGRESS-SINGLE", "EGRESS-BROADCAST", "EGRESS-TARGET"),
    "CP-FIELD-PRECISION": ("FIELD-ADDRESS", "FIELD-PAYLOAD"),
    "CP-READ-CONTRACT": ("READ-LIVE", "READ-EMPTY", "READ-CONSUME"),
    "CP-RESET-CONTRACT": ("RESET-PHASES", "RESET-SYSTEM"),
}


# No sample is inferred from a test name. The Monitor supplies snapshots of
# all 183 exported pins, taken from the same observation used by its checker.
def snapshot(dut):
    """Freeze the stable native port values without advancing the DUT."""
    return {name: int(getattr(dut, name).value) for name in PORTS}


def sample_group(group, **fields):
    """Pass the observations as one sample mapping to the Toffee group."""
    group.sample(fields)


def lane_value(frame, lane, field):
    return frame[f"toSRAM_{lane}_{field}"]


def driven_lanes(frame):
    """Observed nonzero address/enable extent, independent of selectedOH."""
    return tuple(i for i in LANES if any(
        lane_value(frame, i, field) for field in ("addr", "addr_rd", "re", "we")
    ))


def extent(lanes):
    return {1: "single", 17: "broadcast"}.get(len(lanes))


def ack_level(frame):
    count = frame["mbist_ack"] + sum(lane_value(frame, i, "ack") for i in LANES)
    return {0: "low", 18: "high"}.get(count)


def operation(frame):
    return ("idle", "read", "write", "both")[
        frame["mbist_readen"] + 2 * frame["mbist_writeen"]]


def input_class(frame):
    """Candidate input partitions only; the independent producer owns legality."""
    if not frame["mbist_req"] and not frame["mbist_all"]:
        return "withdraw"
    if not frame["mbist_all"] and frame["mbist_array"] not in LANES:
        return "unmatched"
    return "noop" if operation(frame) == "idle" else operation(frame)


def single_return_change(before, after):
    changes = tuple(i for i in LANES if lane_value(before, i, "rdata")
                    != lane_value(after, i, "rdata"))
    return changes[0] if len(changes) == 1 else None


class MbistCoverage:
    """Per-DUT instance owned by the native Monitor.

    Call observe(pre, post, rising=True, eligible=...) once per compared
    rising edge, and observe(before, after, rising=False, eligible=...) for
    separately compared stable inter-edge events. The rising flag comes from
    the Monitor's actual clock event, never from the transaction request.
    Supply only CP IDs whose specific event has a legal stimulus and an
    applicable independent comparison. An unresolved contract can still
    record diagnostic snapshots, with eligible empty, without claiming hits.
    Pass capture=False for isolated auxiliary/selftest groups.
    """

    def __init__(self, *, capture=True):
        self.identity = IDENTITY.instantiate("mbist.identity", capture=capture)
        self.ingress = INGRESS.instantiate("mbist.ingress", capture=capture)
        self.capture = CAPTURE.instantiate("mbist.capture", capture=capture)
        self.egress = EGRESS.instantiate("mbist.egress", capture=capture)
        self.field = FIELD.instantiate("mbist.field_precision", capture=capture)
        self.read = READ.instantiate("mbist.read_return", capture=capture)
        self.reset = RESET.instantiate("mbist.reset", capture=capture)
        self.groups = (self.identity, self.ingress, self.capture, self.egress,
                       self.field, self.read, self.reset)
        self._previous_edge = None
        self._empty_observed = False
        self._released = False
        self._reset_history = False
        self._previous_eligible = frozenset()

    def observe_identity(self, layout, lane_peers):
        """Sample counts from the independently checked native inventory."""
        sample_group(self.identity, observed_port_count=len(layout),
                     observed_lane_count=len(lane_peers))

    def observe(self, before, after, *, rising, eligible=()):
        """Sample compared transaction snapshots at the recorded clock phase."""
        eligible = frozenset(eligible)
        if eligible - CHECKPOINT_SCENARIOS.keys():
            raise ValueError("Unknown checkpoint in coverage eligibility")
        if "CP-IDENTITY" in eligible:
            raise ValueError("CP-IDENTITY requires the native port inventory")
        if set(before) != set(PORTS) or set(after) != set(PORTS):
            raise ValueError("Coverage observation requires every exported pin")
        clocks = (before["clock"], after["clock"])
        expected_clocks = ((0, 1),) if rising else ((0, 0), (1, 1))
        if clocks not in expected_clocks:
            raise ValueError("Coverage observation disagrees with the sampled clock phase")
        if rising and not before["reset"] and not after["reset"]:
            if "CP-INGRESS-CONTRACT" in eligible:
                self._sample_ingress(before, after)
            if "CP-CAPTURE-HISTORY" in eligible:
                self._sample_capture(before, after)
            if "CP-EGRESS-CONTRACT" in eligible:
                self._sample_egress(before, after)
            if "CP-FIELD-PRECISION" in eligible:
                self._sample_fields(before, after)
        if "CP-READ-CONTRACT" in eligible and not after["reset"]:
            self._sample_read(before, after, rising)
        else:
            self._empty_observed = False
        if not rising and not before["reset"] and after["reset"]:
            old_lanes = driven_lanes(before)
            self._reset_history = (
                "CP-RESET-CONTRACT" in eligible
                and any(i != 0 for i in old_lanes)
                and bool(lane_value(before, 16, "wdata"))
                and bool(lane_value(before, 1, "wmask"))
                and any(lane_value(before, i, "rdata") != lane_value(before, 0, "rdata")
                        for i in old_lanes if i != 0)
            )
        if "CP-RESET-CONTRACT" in eligible and self._reset_history:
            self._sample_reset(before, after, rising)
        if before["reset"] or after["reset"]:
            self._previous_edge = None
            self._previous_eligible = frozenset()
            self._empty_observed = False
        elif rising:
            self._previous_edge = dict(before)
            self._previous_eligible = eligible

        # A first-edge bin requires a previously compared, eligible release.
        if after["reset"]:
            self._released = False
        elif before["reset"] and not rising:
            self._released = "CP-RESET-CONTRACT" in eligible
        elif rising:
            self._released = False
            self._reset_history = False

    def _sample_ingress(self, before, after):
        # CP-INGRESS-CONTRACT: prior sampled request, actual 18 ack levels,
        # and prior physical drive extent. pre/post are from the same edge.
        prior = self._previous_edge
        transition = (f"{prior['mbist_req']}{before['mbist_req']}"
                      if prior is not None and "CP-INGRESS-CONTRACT" in self._previous_eligible
                      else None)
        old_extent = extent(driven_lanes(before))
        old_ack = ack_level(before)
        new_ack = ack_level(after)
        permit = None
        if before["mbist_req"] and not before["mbist_all"] and before["mbist_array"] not in LANES:
            if old_extent and old_ack and new_ack:
                permit = f"unmatched:{old_ack}:{new_ack}"
        elif before["mbist_all"] and not before["mbist_req"] and new_ack:
            permit = f"no_req_broadcast:{new_ack}"
        sample_group(
            self.ingress,
            req_transition=transition,
            ack_count=after["mbist_ack"] + sum(lane_value(after, i, "ack") for i in LANES),
            boundary_code=before["mbist_array"],
            history_joint=f"{old_extent}:{old_ack}" if old_extent and old_ack else None,
            permit_joint=permit,
        )

    def _sample_capture(self, before, after):
        # CP-CAPTURE-HISTORY: compare observed ungated full-width payloads,
        # alongside the independent checker of both addresses and all lanes.
        prior_drive = extent(driven_lanes(before))
        payload_changed = any(lane_value(before, lane, field)
                              != lane_value(after, lane, field)
                              for lane, field in ((16, "wdata"), (1, "wmask")))
        # Require distinct old/new input payload to distinguish hold/replace.
        old_payload = (lane_value(before, 16, "wdata"), lane_value(before, 1, "wmask"))
        new_payload = (before["mbist_indata"], before["mbist_be"])
        joint = None
        if prior_drive and any(old_payload) and old_payload != new_payload:
            change = "replace" if payload_changed else "hold"
            joint = f"{input_class(before)}:{change}"
        hold_history = (f"{prior_drive}:{input_class(before)}"
                        if joint in ("withdraw:hold", "unmatched:hold") else None)
        sample_group(self.capture, operation=operation(before), prior_drive=prior_drive,
                     update_joint=joint, hold_history_joint=hold_history)

    def _sample_egress(self, before, after):
        # CP-EGRESS-CONTRACT: reduce simultaneous observations, never use
        # mbist_array or selectedOH as a substitute for physical lane identity.
        lanes = driven_lanes(after)
        drive = extent(lanes)
        ack = ack_level(after)
        broadcast = None
        if before["mbist_all"] and drive == "broadcast" and ack:
            code = "matching" if before["mbist_array"] in LANES else "unmatched"
            broadcast = f"{code}:{ack}"
        sample_group(
            self.egress,
            single_lane=lanes[0] if len(lanes) == 1 else None,
            drive_extent=drive,
            ack_drive_joint=f"{ack}:{drive}" if ack and drive else None,
            selected_extent=sum(lane_value(after, i, "selectedOH") for i in LANES),
            broadcast_joint=broadcast,
        )

    def _sample_fields(self, before, after):
        # CP-FIELD-PRECISION: exercise one changed source bit at a width
        # boundary; Monitor/checker compare the complete actual fields.
        prior = self._previous_edge
        driven = set(driven_lanes(after))
        fields = (("addr", "mbist_addr", 0, 9),
                  ("addr_rd", "mbist_addr_rd", 0, 9),
                  ("wdata", "mbist_indata", 1, 256),
                  ("wmask", "mbist_be", 2, 64),
                  ("array", "mbist_array", 3, 5))
        for i in LANES:
            # A nonzero input/observed load makes quiet versus driven
            # distinguishable; zero-only observations do not count.
            if driven and (before["mbist_addr"] or before["mbist_addr_rd"]
                           or before["mbist_readen"] or before["mbist_writeen"]):
                sample_group(self.field, address_boundary=None, payload_boundary=None,
                             lane_drive_joint=f"{i}:{'driven' if i in driven else 'quiet'}",
                             lane9_field=None)
            if (prior is None or "CP-FIELD-PRECISION" not in self._previous_eligible
                    or i not in driven or i not in driven_lanes(before)):
                continue
            for field, source, width_index, source_width in fields:
                width = WIDTHS[i][width_index]
                if any(prior[p] != before[p] for p in COMMAND if p != source):
                    continue
                diff = prior[source] ^ before[source]
                side = None
                if diff == 1 << (width - 1):
                    side = "retained"
                elif width < source_width and diff == 1 << width:
                    side = "above"
                if side is None:
                    continue
                # Value taken from DUT, including unchanged bits in an
                # above-width probe. Independent checker owns correctness.
                observed = lane_value(after, i, field)
                if not 0 <= observed < 1 << width:
                    raise ValueError(f"Observed value exceeds port width: lane {i} {field}")
                boundary = f"{field}:{width}:{side}"
                address = field in ("addr", "addr_rd")
                sample_group(self.field, address_boundary=boundary if address else None,
                             payload_boundary=None if address else boundary,
                             lane_drive_joint=None,
                             lane9_field=field if i == 9 else None)

    def _sample_read(self, before, after, rising):
        # CP-READ-CONTRACT: compare one actual lane perturbation at a stable
        # inter-edge point, with every command pin fixed.
        lane = single_return_change(before, after)
        effect = None
        if not rising and lane is not None and all(before[p] == after[p] for p in COMMAND):
            effect = ("changed" if before["mbist_outdata"] != after["mbist_outdata"]
                      else "stable")
        elif lane is not None:
            lane = None
        selection = None
        unchanged = before["mbist_outdata"] == after["mbist_outdata"] != 0
        if not rising and before["mbist_array"] in LANES and after["mbist_array"] not in LANES and unchanged:
            selection = "matched:hold"
        elif rising and input_class(before) == "unmatched" and unchanged:
            selection = "unmatched:hold"
        elif (rising and before["mbist_all"] and before["mbist_array"] not in LANES
              and all(lane_value(after, i, "rdata") for i in LANES)
              and after["mbist_outdata"] == 0):
            selection = "broadcast:zero"
        elif (rising and self._empty_observed and before["mbist_array"] in LANES
              and after["mbist_outdata"] != 0):
            selection = "recover:nonzero"
        if rising:
            self._empty_observed = selection == "broadcast:zero"
        drive = extent(driven_lanes(after))
        if effect is not None or selection is not None:
            sample_group(self.read, perturbed_lane=lane if effect is not None else None,
                         return_width=WIDTHS[lane][1] if effect is not None else None,
                         perturb_effect=effect,
                         lane_effect_joint=f"{lane}:{effect}" if effect else None,
                         drive_effect_joint=f"{drive}:{effect}" if drive and effect else None,
                         selection_history_joint=selection)

    def _sample_reset(self, before, after, rising):
        # CP-RESET-CONTRACT: observed clock/reset transition and actual
        # return changes, with the complete reset comparison in the Monitor.
        phase = None
        first = None
        if not rising and not before["reset"] and after["reset"]:
            phase = "assert"
        elif rising and before["reset"] and after["reset"]:
            phase = "held_edge"
        elif not rising and before["reset"] and not after["reset"]:
            phase = "release"
        elif rising and self._released and not after["reset"]:
            phase = "first_edge"
            if before["mbist_req"] and not before["mbist_all"]:
                if before["mbist_array"] in LANES and operation(before) != "idle":
                    first = "matching"
                elif before["mbist_array"] not in LANES:
                    first = "unmatched"
        effect = None
        if (not rising and before["reset"] and after["reset"]
                and all(before[p] == after[p] for p in COMMAND)):
            lane = single_return_change(before, after)
            changed = before["mbist_outdata"] != after["mbist_outdata"]
            if lane == 0 and changed:
                effect = "lane0:changed"
            elif lane is not None and lane != 0 and not changed:
                effect = "other:stable"
        if phase or effect:
            sample_group(self.reset, phase=phase, first_edge_class=first,
                         reset_read_effect=effect)


def validate_contract_mapping(design, verification):
    """Check bookkeeping against the parsed existing design/verification YAML.

    Intended for the later coverage selftest; it performs no DUT sampling and
    supplies no evidence of legality, functional correctness or test execution.
    """
    requirements = {row["id"] for row in design["requirements"]}
    cp_to_req = {row["id"]: row["requirement"] for row in design["checkpoints"]}
    scenario_to_req = {row["id"]: row["requirement"] for row in verification["scenarios"]}
    mapped = [scenario for scenarios in CHECKPOINT_SCENARIOS.values()
              for scenario in scenarios]
    assert set(cp_to_req) == set(CHECKPOINT_SCENARIOS)
    assert set(cp_to_req.values()) == requirements
    assert len(mapped) == len(set(mapped)) and set(mapped) == set(scenario_to_req)
    for cp, scenarios in CHECKPOINT_SCENARIOS.items():
        assert all(scenario_to_req[s] == cp_to_req[cp] for s in scenarios)
    matrix = verification["behavior_matrix"]
    assert {row["scenario"] for row in matrix} == set(mapped)
    assert len({(row["scenario"], row["outcome"]) for row in matrix}) == len(matrix)
    for row in matrix:
        if row["status"] in ("gap", "na", "out-of-domain"):
            assert row.get("reason"), row
