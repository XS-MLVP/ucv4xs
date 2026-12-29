"""Drive and compare ordinary Directory transactions on the native clock.

For the first API scenario, initialize set 12 with tag 0x2155 and a valid
way-0 metadata profile. Compare a baseline read and drain through E3. Write
different metadata to the same way and offer the same read. Use finish() to
observe E1 through E3, then require_readback() to link the write and response.
Expected set, replacer info, hit, tag, way, wayOH and all metadata come from
the offered request and independent input history. The changed field
distinguishes this readback from a stale response. This exercises the isolated
RequestArb/MainPipe leaf sample in S-LOOKUP-HISTORY and supplies target-only
evidence for S-WRITE-ISOLATION. It leaves the parent producer and consumer
contract (OPEN-002), complete encodings and write permissions (OPEN-003),
and the remaining OPEN items to their specified closure evidence.
"""

from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace

from toffee import CombStable, RisingEdge

from suites.cache.l2.testbenches.directory.checker import DirectoryChecker
from suites.cache.l2.testbenches.directory.coverage import DirectoryCoverage, EdgeSnapshot, ReadComparison, ReleaseDataHistory, WriteIntent
from suites.cache.l2.testbenches.directory.model import DirectoryModel
from suites.cache.l2.testbenches.directory.transactions import (
    ACQUIRE_BLOCK, RELEASE, ColdRefill, ColdRefillInstall, FullSetWindow, Metadata, MetaWrite, ParentColdWindow,
    MultislotHistory, MultislotInstall, MultislotRefill, Read, TagWrite, unsigned, write_intents,
)


ReadUID = tuple[int, int]


@dataclass(frozen=True)
class ReadOffer:
    """One attempted read frame and its observed E0 handshake."""

    edge: EdgeSnapshot

    @property
    def offered_uid(self) -> ReadUID:
        return self.edge.epoch, self.edge.cycle

    @property
    def accepted_uid(self) -> ReadUID | None:
        return self.offered_uid if self.edge.accepted else None


@dataclass(frozen=True)
class ReadResponse:
    """An E1 observation paired with its successful field comparisons."""

    edge: EdgeSnapshot
    payload: Mapping
    comparison: ReadComparison


class DirectoryAgent:
    def __init__(self, driver, monitor, clock, *, capture):
        self.coverage = DirectoryCoverage(capture=capture)
        self._driver = driver
        self._monitor = monitor
        self._checker = DirectoryChecker()
        self._clock = clock
        self._model = DirectoryModel()
        self._epoch = 0
        self._cycle = 0
        self._last_native_tick = None
        self._last_read = None
        self._samples = []
        self._advancing = False
        self._fault = None
        self._auxiliary = not capture
        self._observation_filter = None
        self._observe_refill = False
        self._check_psel = True

    def set_selftest_filter(self, filter_sample):
        """Change one captured observation in an auxiliary comparison-chain test."""
        if not self._auxiliary or self._observation_filter is not None:
            raise RuntimeError("A Directory observation filter requires an unused auxiliary environment")
        self._observation_filter = filter_sample

    def observe_meta_writes(self):
        """Enable read-only observation of both physical metadata banks."""
        self._require_available()
        self._monitor.observe_meta_writes()

    @property
    def position(self):
        return len(self._samples)

    def window(self, start):
        """Return a drained interval tagged with the actual field comparisons."""
        self._require_available()
        self._validate_position(start)
        return self._checker.window(self._samples[start:])

    def _validate_position(self, start):
        if type(start) is not int or not 0 <= start <= self.position:
            raise ValueError("Window start must be a captured sample position")

    def _require_available(self):
        if self._fault is not None:
            raise RuntimeError("The Directory comparison has already failed") from self._fault
        if self._advancing:
            raise RuntimeError("Concurrent Directory transaction advancement")

    async def _tick(self, *, read=None, write=None, valid=True, reset=False, mshr=None,
                    psel_update=None, context=None):
        self._require_available()
        prediction = self._model.expect(read) if read is not None and valid else None
        self._advancing = True
        try:
            self._cycle += 1
            key = self._epoch, self._cycle
            driven = self._driver.drive(read=read, write=write, valid=valid, reset=reset,
                                        mshr=mshr, context=context)
            if read is not None:
                self._checker.offered[key] = (read, valid)
            # Let native combinational ready settle with this same edge's write
            # and read levels, then capture pre-edge handshake and write intent.
            stable = await CombStable()
            before = self._monitor.before_edge(multislot=context is not None)
            meta_writes = self._monitor.meta_writes_before_edge()
            accesses = self._monitor.array_accesses_before_edge()
            for field, expected in driven.items():
                if before[field] != expected:
                    raise AssertionError(f"Directory input {field} did not reach E0={key}")
            # An always-armed SamplingMonitor advances the native clock while
            # pytest hands control from fixture to test. Use a one-shot trigger
            # so there is exactly one native rising edge for each driven frame.
            event = await RisingEdge(self._clock)
            tick = event.tick
            if (tick != stable.tick + 2
                    or (self._last_native_tick is not None and tick != self._last_native_tick + 2)):
                raise AssertionError(
                    f"Unpaired Directory rising edge {key}: previous={self._last_native_tick}, "
                    f"settled={stable.tick}, rising={tick}"
                )
            self._last_native_tick = tick
            sample = self._monitor.after_edge(*key, before, self._monitor.capture_outputs(),
                                              meta_writes, accesses, multislot=context is not None)
            if self._observation_filter is not None:
                sample = self._observation_filter(sample)
            self._samples.append(sample)
            edge = sample.edge
            if context is not None:
                if sample.mshr_context != context:
                    raise AssertionError(f"Observed multi-slot producer frame differs at {key}")
            elif sample.mshr0 != mshr:
                raise AssertionError(
                    f"Observed MSHR0 frame differs at {key}: expected {mshr!r}, got {sample.mshr0!r}"
                )
            self._checker.check(sample)
            if self._observe_refill and self._check_psel:
                expected_psel = self._model.psel if psel_update is None else psel_update
                self._checker.check_psel(sample, expected_psel)
                self._model.psel = expected_psel
            if read is not None:
                if edge.read_valid != valid or edge.read_payload != read.identity:
                    raise AssertionError(f"Observed read frame differs from the offer at {key}")
                self._last_read = edge.cycle
            if edge.accepted:
                if prediction is None:
                    raise AssertionError(f"Unexpected accepted read at {key}")
                candidates = (self._model.refill_candidates(read)
                              if isinstance(read, ColdRefill) and sample.refill_request else None)
                self._checker.expect(edge, *prediction, candidates=candidates,
                                     victims=self._model.refill_victims(read),
                                     refill_id=read.mshr_id if isinstance(read, ColdRefill) else 0)
            self._record_write_intent(edge, write)
            if self._observe_refill and edge.accepted:
                self._checker.check_macro_accesses(sample, read.set_index)
            if isinstance(write, (ColdRefillInstall, MultislotInstall)):
                self._checker.check_macro_accesses(sample, write.refill.set_index, install_way=write.way)
            if read is not None and valid and not edge.accepted:
                raise AssertionError(f"Ordinary offer {key} was not accepted in its planned edge")
            return edge
        except BaseException as error:
            self._fault = error
            raise
        finally:
            self._advancing = False

    def _record_write_intent(self, edge, write):
        intents = write_intents(write)
        expected = tuple(
            WriteIntent(edge.epoch, edge.cycle, "tag" if isinstance(intent, TagWrite) else "meta",
                        intent.set_index, 1 << intent.way,
                        intent.tag if isinstance(intent, TagWrite) else asdict(intent.meta))
            for intent in intents
        )
        if edge.writes != expected:
            raise AssertionError(
                f"Directory write intent mismatch at {(edge.epoch, edge.cycle)}: "
                f"expected {expected!r}, observed {edge.writes!r}"
            )
        for intent in intents:
            self._model.record_write(intent)

    async def replay_cold_refill(self, install: ColdRefillInstall):
        """Replay the reviewed RequestArb/MSHR0 and MainPipe leaf history."""
        self._require_available()
        if not isinstance(install, ColdRefillInstall):
            raise TypeError("Cold refill replay requires a complete reviewed install")
        refill = install.refill
        if refill.parent or not self._check_psel:
            raise ValueError("Reverse-stream replay requires the reviewed reverse history and known PSEL")
        set_index, tag, _ = refill.identity
        self._model.expect(refill)
        if not self._observe_refill:
            self._monitor.observe_refill()
            self._observe_refill = True

        # Upstream strictly pre-edge n+2 sees this leaf's post-E1 sample.
        prior = await self.offer(Read(set_index, tag, ACQUIRE_BLOCK))
        await self.idle(14)
        accepted_frame, pending_frame, write_frame = install.mshr0
        accepted = await self._tick(read=refill, mshr=accepted_frame)
        await self._tick(mshr=pending_frame)
        old_psel = self._model.psel
        new_psel = self._model.predict_cold_refill_psel(refill)
        written = await self._tick(mshr=write_frame, write=install, psel_update=new_psel)
        await self.idle(6)
        readback = await self.offer(Read(set_index, tag, RELEASE))
        await self.finish()

        checked = tuple(self.require_readback(intent, readback.accepted_uid) for intent in written.writes)
        if self.response(prior.accepted_uid).payload["hit"]:
            raise AssertionError("Cold refill history began with a hit")
        assert accepted.cycle == prior.edge.cycle + 15
        return checked[0], old_psel, new_psel

    async def replay_parent_cold(self, window: ParentColdWindow):
        """Replay one source-bound parent miss, write pair, and Release."""
        self._require_available()
        if not isinstance(window, ParentColdWindow):
            raise TypeError("Parent cold replay requires a reviewed producer window")
        install = window.install
        refill = install.refill
        set_index, tag, _ = refill.identity
        self._model.expect(refill)
        if not self._observe_refill:
            self._monitor.observe_refill()
            self._observe_refill = True
        # Only the reverse-stream PSEL sample has a signed independent rule.
        self._check_psel = False

        acquire = Read(set_index, tag, (1, 6, refill.req_source, 0))
        prior = await self.offer(acquire)
        for frame in window.before_refill:
            await self._tick(mshr=frame)
        accept, pending, writing = install.mshr0
        accepted = await self._tick(read=refill, mshr=accept)
        await self._tick(mshr=pending)
        feedback = self._samples[-1].replacement
        # The checker already qualified this selection against the set of
        # invalid ways. Route the install using that accepted feedback.
        routed = replace(install, way=feedback["way"])
        written = await self._tick(mshr=writing, write=routed)
        await self._tick(mshr=window.tail)
        await self.idle(5)
        release = await self.offer(Read(set_index, tag, RELEASE))
        await self.idle()
        release_write = await self.write_intent(MetaWrite(set_index, routed.way, window.release_meta))
        await self.finish()

        release_uid = release.accepted_uid
        for intent in written.writes:
            self.require_readback(intent, release_uid)
        post_release = await self.offer(acquire)
        await self.finish()
        final = self.require_readback(release_write, post_release.accepted_uid)
        if self.response(prior.accepted_uid).payload["hit"]:
            raise AssertionError("Parent cold refill history began with a hit")
        assert accepted.cycle == prior.edge.cycle + 15
        return final

    async def replay_full_set(self, windows):
        """Check ordered allocations and the ninth, live victim against input history."""
        self._require_available()
        if (len(windows) != 9 or any(not isinstance(window, FullSetWindow) for window in windows)
                or [window.install.refill.ordinal for window in windows] != list(range(9))):
            raise ValueError("Full-set replay requires one reviewed nine-install group")
        set_index = windows[0].install.refill.set_index
        if any(window.install.refill.set_index != set_index for window in windows):
            raise ValueError("Full-set replay cannot mix source groups")
        await self.initialize_set(set_index, {})
        if not self._observe_refill:
            self._monitor.observe_refill()
            self._observe_refill = True
        self._check_psel = False
        written_by_way = {}
        evicted_tag = None
        for window in windows:
            install = window.install
            refill = install.refill
            prior = await self.offer(window.ordinary)
            for frame in window.before_refill:
                await self._tick(mshr=frame)
            accepted = await self._tick(read=refill, mshr=install.mshr0[0])
            await self._tick(mshr=install.mshr0[1])
            feedback = self._samples[-1].replacement
            # Checker qualified the selected free way or verified the live
            # victim against the independently written tag and all metadata.
            if refill.ordinal == 8:
                evicted_tag = written_by_way[feedback["way"]][0].data
            # This is a source-continuation prerequisite after the independent
            # comparison: following MSHRCtl frames contain the parent choice.
            # A different qualified choice needs another producer history.
            if feedback["way"] != install.way:
                raise RuntimeError("Qualified way differs from source continuation; "
                                   "following producer frames cannot be replayed")
            routed = replace(install, way=feedback["way"])
            written = await self._tick(mshr=install.mshr0[2], write=routed)
            written_by_way[routed.way] = written.writes
            for frame in window.tail:
                await self._tick(mshr=frame)
            await self.finish()
            assert accepted.cycle == prior.edge.cycle + 15
            if self.response(prior.accepted_uid).payload["hit"]:
                raise AssertionError("Full-set history began with a hit")
        # Conditional on the qualified actual choice, verify every surviving
        # write and the displaced tag, independent of replacement priority.
        for intents in written_by_way.values():
            readback = await self.offer(Read(set_index, intents[0].data))
            await self.finish()
            for intent in intents:
                self.require_readback(intent, readback.accepted_uid)
        miss = await self.offer(Read(set_index, evicted_tag))
        await self.finish()
        assert not self.response(miss.accepted_uid).payload["hit"]
        return evicted_tag

    async def replay_multislot(self, history: MultislotHistory):
        """Replay the reviewed parent inputs and check every accepted leaf UID."""
        self._require_available()
        if not isinstance(history, MultislotHistory) or history.count not in (14, 15):
            raise TypeError("Expected a reviewed capacity history")
        for index in range(history.count + 1):
            await self.initialize_set(index, {})
        self._driver.enable_multislot()
        if not self._observe_refill:
            self._monitor.observe_refill()
            self._observe_refill = True
        self._check_psel = False

        installed = {}
        read_uids = {}
        for n in range(min(history.reads), max(history.frames) + 2):
            read = history.reads.get(n)
            context = history.frames.get(n, ())
            if installed and installed[0][0].single_way != 0:
                # The B history refers to the line installed by the first A.
                # Retarget that producer snapshot to the qualified native way.
                way = installed[0][0].single_way
                context = tuple((slot, replace(status, way=way) if status.channel == 2 else status)
                                for slot, status in context)
            write = None
            install = history.installs.get(n)
            if install is not None:
                refill, metadata = install
                feedback = self._samples[-1].replacement
                write = MultislotInstall(refill, metadata, feedback["way"])
            elif n == history.invalidate_at:
                write = MetaWrite(0, installed[0][0].single_way, Metadata())
            edge = await self._tick(read=read, write=write, context=context)
            if read is not None:
                read_uids[n] = edge.epoch, edge.cycle
            if install is not None:
                installed[refill.set_index] = edge.writes
        await self.finish()

        # The parent trace has a post-install snoop lookup of the first A and
        # no subsequent lookup for the later A sets. Check those writes here.
        snoop = next(n for n, read in history.reads.items() if read.replacer_info[0] == 2)
        for intent in installed[0]:
            self.require_readback(intent, read_uids[snoop])
        uid_by_set = {}
        for index in range(history.count + 1):
            offer = await self.offer(Read(index, 8200))
            uid_by_set[index] = offer.accepted_uid
        await self.finish()
        assert not self.response(uid_by_set[0]).payload["hit"], "B invalidation did not remove the first A"
        for index, intents in installed.items():
            if index:
                for intent in intents:
                    self.require_readback(intent, uid_by_set[index])
        self.verify_closed()
        print(f"checked {len(read_uids)} source UIDs, {len(installed)} tag/meta installs, "
              f"{len(uid_by_set)} posthistory reads, B invalidation and replacement tail")

    async def reset(self):
        """An idle reset starts a new epoch with unknown storage contents."""
        self._require_available()
        self.verify_closed()
        self._epoch += 1
        self._last_read = None
        self._model = DirectoryModel()
        self._check_psel = True
        await self._tick(reset=True)
        await self._tick(reset=True)
        await self.idle(514)

    async def idle(self, cycles=1):
        self._require_available()
        if type(cycles) is not int or cycles < 0:
            raise ValueError("Idle duration must be a nonnegative cycle count")
        for _ in range(cycles):
            await self._tick()

    async def edge(self, *, read=None, write=None, valid=True):
        """Advance exactly one edge with validated ordinary transaction inputs."""
        if type(valid) is not bool:
            raise TypeError("Directory read valid must be a bool")
        if read is None and not valid:
            raise ValueError("A valid-low control requires an explicit Read payload")
        if read is not None and not isinstance(read, Read):
            raise TypeError("Directory read must be a Read transaction")
        if write is not None and not isinstance(write, (MetaWrite, TagWrite)):
            raise TypeError("Directory write must be a TagWrite or MetaWrite transaction")
        if read is not None and write is not None and not ((read.set_index ^ write.set_index) & 1):
            raise ValueError("Concurrent read and write require different banks")
        return await self._tick(read=read, write=write, valid=valid)

    async def offer(self, read: Read, *, valid=True, write=None) -> ReadOffer:
        """Offer an ordinary read for one edge, optionally with a cross-bank write.

        A valid offer in this slice must be accepted on its planned edge.
        A valid-low control returns its sampled frame without an accepted UID.
        """
        if not isinstance(read, Read):
            raise TypeError("Directory offer requires a Read transaction")
        return ReadOffer(await self.edge(read=read, write=write, valid=valid))

    async def write_intent(self, write: MetaWrite | TagWrite) -> WriteIntent:
        """Drive one single-way write edge and return the sampled intent."""
        if not isinstance(write, (MetaWrite, TagWrite)):
            raise TypeError("Directory write requires a TagWrite or MetaWrite transaction")
        edge = await self.edge(write=write)
        return edge.writes[0]

    async def initialize_set(self, set_index, entries) -> tuple[WriteIntent, ...]:
        """Write a known prestate. Unlisted ways receive explicit invalid metadata.

        Each listed way supplies a (tag or None, Metadata) pair. An active way
        requires a tag. All entries are validated before the first write edge.
        """
        unsigned("set_index", set_index, 10)
        if not isinstance(entries, Mapping):
            raise TypeError("Directory set entries must map ways to (tag, Metadata) pairs")
        for way in entries:
            unsigned("way", way, 3)

        writes = []
        active_tags = set()
        for way in range(8):
            if way in entries:
                pair = entries[way]
                if type(pair) is not tuple or len(pair) != 2:
                    raise TypeError(f"Directory entry for way {way} requires (tag, Metadata)")
                tag, meta = pair
            else:
                tag, meta = None, Metadata()
            metadata_write = MetaWrite(set_index, way, meta)
            if meta.state:
                if tag is None:
                    raise ValueError(f"Valid directory way {way} requires a tag")
                unsigned("tag", tag, 30)
                if tag in active_tags:
                    raise ValueError("Directory initialization requires unique valid tags")
                active_tags.add(tag)
            if tag is not None:
                writes.append(TagWrite(set_index, way, tag))
            writes.append(metadata_write)

        intents = []
        for write in writes:
            intents.append(await self.write_intent(write))
        return tuple(intents)

    def response(self, uid: ReadUID) -> ReadResponse:
        """Return the already compared E1 response for an accepted E0 UID."""
        self._require_available()
        if type(uid) is not tuple or len(uid) != 2 or any(type(part) is not int for part in uid):
            raise TypeError("Directory response requires an (epoch, E0 cycle) UID")
        if uid not in self._checker.accepted:
            raise ValueError(f"Unknown accepted Directory read {uid}")
        if uid not in self._checker.completed:
            raise RuntimeError(f"Directory response for {uid} has yet to be observed")
        # The E1 cycle is one after E0, and sample index zero is cycle one.
        edge = self._samples[uid[1]].edge
        return ReadResponse(edge, edge.ordinary, self._checker.completed[uid])

    def require_readback(self, intent: WriteIntent, uid: ReadUID) -> ReadResponse:
        """Check a later same-target hit against the sampled write projection.

        Use distinct prestate and write values to distinguish a storage change.
        This checks the projection through E1. Call finish() for the E3 tail.
        """
        checked = self.response(uid)
        if not isinstance(intent, WriteIntent):
            raise TypeError("Directory readback requires a sampled WriteIntent")
        if (
            intent.epoch != uid[0]
            or not 0 < intent.cycle < uid[1]
            or intent not in self._samples[intent.cycle - 1].edge.writes
        ):
            raise ValueError("Directory readback requires an earlier write in the same epoch")
        field = intent.channel
        for sample in self._samples[intent.cycle:uid[1]]:
            if any(
                write.channel == field and write.set_index == intent.set_index
                and write.way_mask & intent.way_mask
                for write in sample.edge.writes
            ):
                raise ValueError("Directory readback write was superseded before E0")
        actual = checked.payload
        if (
            not {"set", "hit", "way", field} <= checked.comparison.fields
            or not actual["hit"]
            or actual["set"] != intent.set_index
            or actual["way"] != intent.single_way
            or actual[field] != intent.data
        ):
            raise AssertionError(f"Directory read {uid} does not verify write intent {intent!r}")
        return checked

    def require_error_invariance(self, intent: WriteIntent, before_uid: ReadUID, after_uid: ReadUID):
        """Compare ordinary E1 error before and after a mark-only metadata update."""
        before = self.response(before_uid)
        after = self.require_readback(intent, after_uid)
        if intent.channel != "meta" or before_uid[0] != after_uid[0] or before_uid[1] + 3 >= intent.cycle:
            raise ValueError("A mark comparison needs a drained baseline before the same-epoch meta write")
        if not {"hit", "set", "way", "tag", "meta"} <= before.comparison.fields:
            raise ValueError("A mark comparison needs a checked baseline hit")
        if any(before.payload[field] != after.payload[field] for field in ("set", "way", "tag")):
            raise ValueError("A mark comparison requires the same hit before and after the write")

        old_meta, new_meta = before.payload["meta"], after.payload["meta"]
        changed = {field for field in old_meta if old_meta[field] != new_meta[field]}
        if not changed or not changed <= {"tag_err", "data_err"}:
            raise ValueError("A mark comparison requires a change confined to metadata error marks")
        if any(
            write.channel == "tag" and write.set_index == intent.set_index
            and write.way_mask & intent.way_mask
            for sample in self._samples[before_uid[1] - 1:after_uid[1]]
            for write in sample.edge.writes
        ):
            raise ValueError("A mark comparison requires an uninterrupted tag write history")

        try:
            self._checker.compare_error_pair(before_uid, before.payload, after_uid, after.payload)
        except AssertionError as error:
            self._fault = error
            raise

    def compare_release_data_errors(self, clean: ReleaseDataHistory, marked: ReleaseDataHistory):
        """Use actual E1 error on each clean/marked peer and return updated receipts."""
        self._require_available()
        self.verify_closed()
        histories = (clean, marked)
        sample_slices = []
        for history in histories:
            window = history.write.readback
            samples = self._samples[window.edges[0].cycle - 1:window.edges[-1].cycle]
            if window != self._checker.window(samples):
                raise ValueError("ReleaseData comparison needs original monitor and checker receipts")
            sample_slices.append(samples)
        try:
            for (lhs, lhs_data, _), (rhs, rhs_data, _) in self.coverage.release_data_peers(clean, marked):
                self._checker.compare_error_pair((lhs.epoch, lhs.cycle), lhs_data, (rhs.epoch, rhs.cycle), rhs_data)
        except AssertionError as error:
            self._fault = error
            raise

        return tuple(
            replace(history, write=replace(history.write, readback=self._checker.window(samples)))
            for history, samples in zip(histories, sample_slices, strict=True)
        )

    async def finish(self, *, start=None):
        """Advance three idle edges and verify ordinary obligations through E3."""
        if start is not None:
            self._validate_position(start)
        await self.idle(3)
        self.verify_closed()
        if start is not None:
            window = self.window(start)
            self.coverage.sample_reads(window)
            return window
        return None

    def verify_closed(self):
        """Fixture teardown verifies debts when there is no earlier comparison failure."""
        if self._fault is None:
            self._checker.require_drained()
            if self._last_read is not None and self._cycle < self._last_read + 3:
                raise AssertionError(f"Directory observation ended before E3 of E0={self._last_read}")
