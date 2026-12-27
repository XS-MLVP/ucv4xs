"""Compare real edge observations and settle transaction obligations."""

from dataclasses import dataclass

from toffee import Scoreboard

from .model import (BURST_BASE, BURST_VA_DELTA, MSHR_CAPACITY_BASE, MSHR_CAPACITY_SNOOP,
                    VBOP_BURST_CAPACITY, GetExpectation, IdleExpectation, RecentRequestModel,
                    SnoopExpectation, mmio_memory_word, mshr_capacity_requests,
                    replacement_released_lines)
from .transactions import IdleObservation


class IdleChecker:
    """Retire each scheduled cycle after its samples pass the scoreboard.

    The environment binds samples to physical ticks and waits for the falling
    edge before calling observe. Pending cycles track the schedule only.
    """

    def __init__(self, plan, *, model):
        self._count = len(plan)
        self._pending = iter(enumerate(plan))
        self._next = next(self._pending, None)
        self._model = model
        self._scoreboard = Scoreboard("coupled_l2.idle")

    @property
    def pending_cycles(self):
        if self._next is None:
            return ()
        return tuple(range(self._next[0], self._count))

    def observe(self, observation: IdleObservation) -> None:
        if self._next is None:
            raise AssertionError("unexpected idle observation after final scheduled edge")
        cycle, stimulus = self._next
        expected = self._model.expect(cycle, stimulus)
        edge = observation.rise
        # Keep multiplicity to detect a duplicate as well as a missing channel.
        # Ready levels on A/C may vary. Presence of ready distinguishes them from E.
        input_channels = tuple(sorted(
            (sample.name, sample.ready is not None)
            for sample in edge.tl
            if sample.name.rpartition(".")[2] in ("a", "c", "e")
        ))
        actual = IdleExpectation(
            cycle=edge.cycle,
            reset=edge.reset,
            ready=edge.ready,
            input_events=edge.input_events,
            after_rise=observation.after_rise,
            input_offers=tuple(channel.name for channel in edge.tl_input_offers),
            input_channels=input_channels,
        )
        self._scoreboard.check(expected=expected, actual=actual)
        self._next = next(self._pending, None)

    def finish(self) -> None:
        if self._next is not None:
            raise AssertionError(f"missing idle observation for cycle {self._next[0]}")


def _match(label, actual, expected):
    assert actual == expected, f"{label} mismatch: observed={actual!r}, expected={expected!r}"


def _fields(label, event, **expected):
    for name, value in expected.items():
        _match(f"{label} {name}", event.fields[name], value)


def _bits(word, start, width):
    return (word >> start) & ((1 << width) - 1)


def _flit_fields(word, layout):
    return tuple(_bits(word, start, size) for start, size in layout)


def _odd_byte_checks(data):
    return sum((1 ^ (byte.bit_count() & 1)) << index
               for index, byte in enumerate(data.to_bytes(32, "little")))


def check_cache_route(rows, lanes, line, number):
    _match(f"line {number} lane route", tuple(event.lane for event in rows), (line.lane,) * lanes)


def check_grant(event, line, cap, sink, data):
    _fields("GrantData", event, opcode=5, param=cap, source=line.source,
            sink=sink, denied=0, corrupt=0, data=data)


def check_read_tl(rows, line, number):
    _match(f"line {number} TL sequence", "".join(event.channel for event in rows), "addecd")
    check_cache_route(rows, 6, line, number)
    a, d0, d1, e, c, done = rows
    _match(f"line {number} TL order", [event.edge for event in rows],
           sorted({event.edge for event in rows}))
    _fields(f"line {number} NtoB", a, opcode=6, param=0, size=6, source=line.source,
            address=line.pa, corrupt=0, user_alias=(line.va >> 12) & 3,
            user_needHint=1, user_reqSource=2, user_vaddr=line.va >> 6)
    cap = d0.fields["param"]
    assert cap in (0, 1), (number, "NtoB permission", cap)
    sink = d0.fields["sink"]
    check_grant(d0, line, cap, sink, line.data[0])
    check_grant(d1, line, cap, sink, line.data[1])
    _fields("GrantAck", e, sink=sink)
    _fields("clean Release", c, opcode=6, param=1 if cap == 0 else 2, size=6,
            source=line.release_source, address=line.pa, corrupt=0)
    _fields("ReleaseAck", done, opcode=6, source=line.release_source, denied=0, corrupt=0)


def check_public_grant_acks(rows, observed):
    """Reconcile public E with the specific consumed GrantData and port."""
    transaction_count, partial = divmod(len(rows), 6)
    _match("complete Grant histories", partial, 0)
    _match("public GrantAck count", len(observed), transaction_count)
    for index, event in enumerate(observed):
        _, first, last, accepted, release, _ = rows[6 * index:6 * index + 6]
        _match("public GrantAck port", event.lane, last.lane)
        _match("public GrantAck full sink", event.fields["sink"], last.fields["sink"])
        assert first.edge < last.edge < event.edge < release.edge, "public GrantAck order"
        _match("public GrantAck event", event, accepted)


def _check_read_request(req, address, opcode):
    _match("CHI read opcode/address/size",
           _flit_fields(req, ((62, 7), (72, 48), (69, 3))), (opcode, address, 6))
    tid = _bits(req, 26, 12)
    src = _bits(req, 15, 11)
    _match("CHI requester", src, 0)
    return tid, src


def _check_compdata(flit, address, index, payload, tid, src, dbid):
    label = f"CompData line {address:#x}, beat {index}"
    _match(label + " identity",
           _flit_fields(flit, ((4, 11), (15, 11), (26, 12), (38, 11), (65, 12), (79, 2))),
           (src, 2, tid, 2, dbid, 2 * index))
    _match(label + " response/payload",
           _flit_fields(flit, ((49, 4), (53, 2), (55, 3), (98, 32),
                               (130, 256), (386, 32), (418, 4))),
           (4, 0, 2, 0xFFFFFFFF, payload, _odd_byte_checks(payload), 0))


def _check_compack(ack, src, dbid):
    _match("CompAck DBID/endpoint",
           _flit_fields(ack, ((4, 11), (15, 11), (26, 12), (38, 5))), (2, src, dbid, 2))


def check_read_chi(rows, line, dbid, data, *, unique=False):
    _match("cold CHI sequence", [channel for _, channel, _ in rows],
           ["tx_req", "rx_dat", "rx_dat", "tx_rsp"])
    _match("cold CHI order", [edge for edge, _, _ in rows], sorted({edge for edge, _, _ in rows}))
    req, low, high, ack = (word for _, _, word in rows)
    tid, src = _check_read_request(req, line.pa, 7 if unique else 0x26)
    for index, (flit, payload) in enumerate(zip((low, high), data, strict=True)):
        _check_compdata(flit, line.pa, index, payload, tid, src, dbid)
    _check_compack(ack, src, dbid)
    return tid


def check_get_tl(rows, line):
    """Check the accepted cold or hot Get and its two AccessAckData beats."""
    _match("Get TL sequence", [event.channel for event in rows], ["a", "d", "d"])
    check_cache_route(rows, 3, line, f"{line.pa:#x}")
    a, *data = rows
    assert a.edge < data[0].edge < data[1].edge, "Get delivery order"
    _fields("Get request", a, opcode=4, param=0, size=6, source=line.source,
            address=line.pa, corrupt=0, user_alias=0, user_reqSource=1, user_needHint=0,
            user_vaddr=0)
    for index, (event, expected) in enumerate(zip(data, line.data, strict=True)):
        _fields(f"AccessAckData beat {index}", event, opcode=1, param=0, sink=0,
                source=line.source, denied=0, corrupt=0, data=expected)


def check_read_retry(tl, chi, consumed, line, credit_type, grant_first):
    """One E.b ReadNotSharedDirty with a single matched credit and reissue."""
    check_get_tl(tl, line)
    _match("Retry CHI event sequence", [channel for _, channel, _ in chi],
           ["tx_req", "rx_rsp", "rx_rsp", "tx_req", "rx_dat", "rx_dat", "tx_rsp"])
    first, early, late, retry, low, high, ack = chi
    tid, rn = _check_read_request(first[2], line.pa, 0x26)
    _match("initial REQ bank and entry", tid, line.lane << 9)
    _match("initial REQ TgtID/AllowRetry/PCrdType",
           _flit_fields(first[2], ((4, 11), (122, 1), (125, 4))), (0, 1, 0))

    # The two public requests both route through the outgoing SAM. In this
    # controlled address range, a public target of zero is routed to HN 2.
    hn = 2
    dbid = 5
    rsp_layout = ((38, 5), (4, 11), (15, 11), (26, 12), (66, 4), (0, 4), (43, 23), (70, 3))
    retry_ack, credit = (late, early) if grant_first else (early, late)
    for label, reply, opcode, reply_tid in (
        ("RetryAck", retry_ack, 3, tid), ("PCrdGrant", credit, 7, 0)
    ):
        _match(f"{label} opcode/TgtID/SrcID/TxnID/PCrdType/QoS/control",
               _flit_fields(reply[2], rsp_layout),
               (opcode, rn, hn, reply_tid, credit_type, _bits(first[2], 0, 4), 0, 0))
    assert tl[0].edge < first[0] < early[0] < late[0] < retry[0], (
        f"retry prerequisites: A={tl[0].edge}, first={first[0]}, "
        f"responses={(early[0], late[0])}, reissue={retry[0]}"
    )
    _match("PCrdGrant dequeue count", len(consumed), 1)
    consume_edge, queue_valid, queue_src, queue_type = consumed[0]
    assert late[0] < consume_edge < retry[0], (
        f"PCrdGrant dequeue order: last response={late[0]}, "
        f"dequeue={consume_edge}, reissue={retry[0]}"
    )
    _match("PCrdGrant dequeued valid/SrcID/PCrdType",
           (queue_valid, queue_src, queue_type), (1, hn, credit_type))

    _match("reissue REQ TgtID/AllowRetry/PCrdType",
           _flit_fields(retry[2], ((4, 11), (122, 1), (125, 4))), (0, 0, credit_type))
    retry_fields = (1 << 122) | (0xF << 125)
    _match("reissue preserved REQ identity and attributes",
           retry[2] & ~retry_fields, first[2] & ~retry_fields)
    assert retry[0] < low[0] < high[0] < tl[1].edge and low[0] < ack[0], (
        "retry fill, CompAck and Get delivery order"
    )
    for index, (row, payload) in enumerate(zip((low, high), line.data, strict=True)):
        _check_compdata(row[2], line.pa, index, payload, tid, rn, dbid)
    _check_compack(ack[2], rn, dbid)


def _check_nonforward_snoop(rows, line, expected):
    channels = ["rx_snp", "tx_dat", "tx_dat"] if expected.returns_data else ["rx_snp", "tx_rsp"]
    _match("snoop CHI sequence", [channel for _, channel, _ in rows], channels)
    snoop, *replies = rows
    _match("SNP SrcID/TxnID/Fwd/opcode/address/SD/RetToSrc",
           _flit_fields(snoop[2], ((4, 11), (15, 12), (27, 23), (50, 5),
                                   (55, 45), (101, 1), (102, 1))),
           (2, expected.txn_id, 0, expected.opcode, line.pa >> 3, 1, expected.ret_to_src))
    if not expected.returns_data:
        _match("SnpResp TgtID/SrcID/TxnID/opcode/error/state",
               _flit_fields(replies[0][2], ((4, 11), (15, 11), (26, 12), (38, 5),
                                            (43, 2), (45, 3))),
               (2, 0, expected.txn_id, 1, 0, expected.state))
        return None

    for index, ((_, _, dat), payload) in enumerate(zip(replies, line.data, strict=True)):
        _match("SnpRespData TgtID/SrcID/TxnID/opcode/error/state/DataID",
               _flit_fields(dat, ((4, 11), (15, 11), (26, 12), (49, 4), (53, 2), (55, 3), (79, 2))),
               (2, 0, expected.txn_id, 1, 0, expected.state, 2 * index))
        _match("SnpRespData byte enables/payload/parity/poison",
               _flit_fields(dat, ((98, 32), (130, 256), (386, 32), (418, 4))),
               (0xFFFFFFFF, payload, _odd_byte_checks(payload), 0))
    return snoop[0], tuple(replies)


def check_clean_snoop_readback(tl, chi, histories):
    """Compare serialized fills, snoop replies and same-address hot/cold readback."""
    _match("TL history length", len(tl), 6 * len(histories))
    edges = [edge for edge, _, _ in chi]
    _match("serialized CHI order", edges, sorted(set(edges)))
    assert chi and tl[0].edge < chi[0][0], "CHI traffic before the first accepted Get"
    dbid = 0
    data_replies = []
    previous_terminal = -1

    for index, (line, snoops) in enumerate(histories):
        first = tl[6 * index:6 * index + 3]
        second = tl[6 * index + 3:6 * index + 6]
        check_get_tl(first, line)
        check_get_tl(second, line)
        assert previous_terminal < first[0].edge < first[-1].edge < second[0].edge
        previous_terminal = second[-1].edge
        fill = [row for row in chi if first[0].edge < row[0] < first[1].edge]
        assert all(row[0] != event.edge for row in chi for event in (*first, *second))
        dbid += 1
        check_read_chi(fill, line, dbid, line.data)
        _match("fill request TgtID/AllowRetry/PCrdType",
               _flit_fields(fill[0][2], ((4, 11), (122, 1), (125, 4))), (0, 1, 0))
        middle = [row for row in chi if first[1].edge < row[0] < second[0].edge]
        assert all(first[-1].edge < row[0] for row in middle), "snoop before initial delivery"
        used = 0
        for expected in snoops:
            count = 3 if expected.returns_data else 2
            result = _check_nonforward_snoop(middle[used:used + count], line, expected)
            if result is not None:
                data_replies.append((line, expected, *result))
            used += count
        _match("snoop history drained", len(middle), used)
        upper = tl[6 * (index + 1)].edge if index + 1 < len(histories) else float("inf")
        readback = [row for row in chi if second[0].edge < row[0] < upper]
        if snoops[-1].state == 0:
            dbid += 1
            check_read_chi(readback, line, dbid, line.data)
            _match("readback request TgtID/AllowRetry/PCrdType",
                   _flit_fields(readback[0][2], ((4, 11), (122, 1), (125, 4))), (0, 1, 0))
            assert readback[-1][0] < second[1].edge, "readback delivered before CHI completion"
        else:
            _match("retained same-address readback CHI activity", readback, [])
    _match("unique fill DBIDs", dbid, 14)
    return data_replies


def check_snoop_txdat_enqueue(enqueues, replies):
    """Associate the accepted internal task with both transmitted data beats."""
    _match("SnpRespData TXDAT enqueue count", len(enqueues), len(replies))
    for entry, (line, expected, snp_edge, beats) in zip(enqueues, replies, strict=True):
        edge, lane, opcode, target, txn_id, dbid, data = entry
        _match("SnpRespData TXDAT enqueue lane/opcode/target/TxnID",
               (lane, opcode, target, txn_id), (line.lane, 1, 2, expected.txn_id))
        assert snp_edge < edge < beats[0][0] < beats[1][0], "SnpRespData TXDAT enqueue order"
        _match("SnpRespData TXDAT enqueue line", data, line.data[0] | (line.data[1] << 256))
        _match("SnpRespData TXDAT task DBID delivery",
               tuple(_bits(word, 65, 12) for _, _, word in beats), (dbid, dbid))


class CacheStorageChecker:
    """Bind pre-rise MainPipe DataStorage requests and their two-edge read returns."""

    _REQUEST = (
        "io_toDS_req_s3_bits_wen", "io_toDS_en_s3", "task_s3_valid",
        "task_s3_bits_channel", "task_s3_bits_mshrTask", "task_s3_bits_opcode",
        "io_toDS_req_s3_bits_set", "task_s3_bits_set", "io_toDS_req_s3_bits_way",
        "task_s3_bits_tag",
    )
    _DIRECTORY = ("io_dirResp_s3_hit", "io_dirResp_s3_way")
    _RETURN = ("io_toDS_rdata_s5_data", "io_toDS_error_s5")

    def __init__(self, replay):
        self.sample = replay.sample
        self.pins = []
        for lane in range(4):
            prefix = f"slices_{lane}.mainPipe."
            self.pins.append(tuple(replay.internal(tuple(prefix + name for name in names))
                                   for names in (("io_toDS_req_s3_valid",), self._REQUEST,
                                                 ("io_toDS_wdata_s3_data",), self._DIRECTORY,
                                                 self._RETURN)))
        self.requests = []
        self.pending = {}

    def observe(self, edge):
        for lane, (valid, request, write_data, directory, read_data) in enumerate(self.pins):
            prior = self.pending.pop((edge, lane), None)
            if prior is not None:
                data, error = self.sample(read_data)
                _match(f"edge {edge}, lane {lane} DS read error", error, 0)
                self.requests[prior]["data"] = data
                self.requests[prior]["return_edge"] = edge
            if not self.sample(valid)[0]:
                continue
            write, enable, task_valid, channel, refill, opcode, set_id, task_set, way, tag = self.sample(request)
            _match(f"edge {edge}, lane {lane} DS request",
                   (enable, task_valid, channel, refill, opcode, task_set),
                   (1, 1, 1, write, 6 - write, set_id))
            item = {"edge": edge, "lane": lane, "write": write, "set": set_id,
                    "way": way, "pa": (tag << 18) | (set_id << 8) | (lane << 6)}
            if write:
                item["data"], = self.sample(write_data)
            else:
                _match(f"edge {edge}, lane {lane} directory hit/way", self.sample(directory), (1, way))
                self.pending[(edge + 2, lane)] = len(self.requests)
            self.requests.append(item)

    def check(self, lines, tl):
        assert not self.pending
        _match("DS fulfilled requests", len(self.requests), len(lines))
        ways = {}
        slots = set()
        for index, (request, line) in enumerate(zip(self.requests, lines, strict=True)):
            _match(f"DS route/address/write line {index}",
                   (request["lane"], request["set"], request["pa"], request["write"]),
                   (line.lane, (line.pa >> 8) & 1023, line.pa, int(line.cold)))
            low, high = line.data
            _match(f"DS 512-bit line {index}", request["data"], low | (high << 256))
            a, first_d = tl[6 * index:6 * index + 2]
            assert a.edge < request["edge"] < first_d.edge, (index, "DS request timing")
            slot = request["lane"], request["set"], request["way"]
            if line.cold:
                assert slot not in slots, (index, "fill overwrote a live expected line", slot)
                ways[line.pa] = slot
                slots.add(slot)
            else:
                _match(f"line {index} hot read of filled slot", slot, ways[line.pa])
                assert request["return_edge"] <= first_d.edge, (index, "DS return after GrantData")
        return len(slots)


class OffsetTrainingChecker:
    """Compare accepted BOP training requests, two-edge RR replies, and scores."""

    def __init__(self, replay, name, offsets, offset_width, addresses):
        prefix = f"prefetcher.{name}."
        stem = prefix + "rrTable.io_"
        self.read_valid, self.write_valid, self.write_ready, self.reply_valid = replay.internal(
            tuple(stem + name for name in ("r_req_valid", "w_valid", "w_ready", "r_resp_valid"))
        )
        self.request = replay.internal(tuple(stem + "r_req_bits_" + name
                                            for name in ("ptr", "addr", "testOffset")))
        self.reply = replay.internal(tuple(stem + "r_resp_bits_" + name for name in ("ptr", "hit")))
        self.write_address, = replay.internal((stem + "w_bits",))
        self.score_pins = replay.internal(tuple(prefix + f"scoreTable.st_{ptr}_score"
                                                for ptr in range(len(offsets))))
        self.name = name
        self.offsets = offsets
        self.offset_width = offset_width
        self.addresses = addresses
        self.rr = RecentRequestModel()
        self.sample = replay.sample
        self.read_edges = []
        self.write_edges = []
        self.pending_replies = {}
        self.pending_scores = {}
        self.scores = [0] * len(offsets)
        self.sign_control = None
        self.match_control = None

    def check_request(self, observed, expected):
        _match(f"{self.name} training request ptr/address/signed offset", observed, expected)

    def check_reply(self, observed, expected):
        _match(f"{self.name} RR reply ptr/match", observed, expected)

    def observe(self, edge):
        prior_score = self.pending_scores.pop(edge, None)
        if prior_score is not None:
            ptr, score = prior_score
            _match(f"{self.name} score for offset {self.offsets[ptr]} at edge {edge}",
                   self.sample((self.score_pins[ptr],))[0], score)

        expected_reply = self.pending_replies.pop(edge, None)
        reply_valid, = self.sample((self.reply_valid,))
        _match(f"{self.name} RR reply valid at edge {edge}", reply_valid, int(expected_reply is not None))
        if expected_reply is not None:
            observed = self.sample(self.reply)
            self.check_reply(observed, expected_reply)
            ptr, hit = expected_reply
            self.scores[ptr] += hit
            self.pending_scores[edge + 1] = ptr, self.scores[ptr]
            if hit and self.match_control is None:
                self.match_control = observed, expected_reply

        read, write, ready = self.sample((self.read_valid, self.write_valid, self.write_ready))
        if read:
            index = len(self.read_edges)
            assert index < len(self.addresses), (self.name, edge, "unexpected training request")
            ptr = index % len(self.offsets)
            address = self.addresses[index]
            offset = self.offsets[ptr]
            encoded = offset % (1 << self.offset_width)
            expected = ptr, address, encoded
            observed = self.sample(self.request)
            self.check_request(observed, expected)
            self.read_edges.append(edge)
            self.pending_replies[edge + 2] = ptr, int(self.rr.contains(address - 64 * offset))
            if offset < 0 and self.sign_control is None:
                self.sign_control = observed, expected, -offset
        if write and ready:
            assert not read, (self.name, edge, "concurrent accepted single-port RR read/write")
            index = len(self.write_edges)
            assert index < len(self.addresses), (self.name, edge, "unexpected RR write")
            address = self.addresses[index]
            _match(f"{self.name} RR write address", self.sample((self.write_address,))[0], address)
            self.rr.insert(address)
            self.write_edges.append(edge)

    def finish(self, request_edges):
        _match(f"{self.name} checks retired", (len(self.read_edges), len(self.write_edges)),
               (len(self.addresses), len(self.addresses)))
        assert not self.pending_replies and not self.pending_scores, (self.name, "unretired RR events")
        for index, (request, read, write) in enumerate(zip(request_edges, self.read_edges,
                                                           self.write_edges, strict=True)):
            assert request < read < write, (self.name, index, request, read, write)
        _match(f"{self.name} nonzero score offsets",
               {offset for offset, score in zip(self.offsets, self.scores, strict=True) if score},
               {offset for offset in self.offsets if offset < 0})
        return sum(self.scores)


def check_copyback_beat(flit, dbid, index, payload):
    assert _bits(flit, 26, 12) == dbid, "CopyBack TxnID must carry the peer DBID"
    assert (_bits(flit, 4, 11), _bits(flit, 15, 11)) == (2, 0), "CopyBack endpoint"
    assert (_bits(flit, 49, 4), _bits(flit, 53, 2), _bits(flit, 55, 3)) == (2, 0, 6), (
        "CopyBackWrData, OK, UD_PD"
    )
    assert _bits(flit, 79, 2) == 2 * index, "CopyBack DataID"
    assert _bits(flit, 98, 32) == 0xFFFFFFFF, "CopyBack byte enable"
    assert _bits(flit, 130, 256) == payload, "CopyBack payload"
    assert _bits(flit, 386, 32) == _odd_byte_checks(payload), "CopyBack byte parity"
    assert _bits(flit, 418, 4) == 0, "CopyBack poison"


def check_copyback_tl(rows, line, number, *, cbo_opcode=13, release_corrupt=0):
    _match(f"writeback line {number} TL sequence", "".join(event.channel for event in rows), "addeccdad")
    check_cache_route(rows, 9, line, number)
    _match(f"writeback line {number} TL order", [event.edge for event in rows],
           sorted({event.edge for event in rows}))
    a, d0, d1, e, c0, c1, release_ack, cbo, cbo_ack = rows
    _fields("NtoT", a, opcode=6, param=1, size=6, source=line.source, address=line.pa,
            corrupt=0, user_alias=(line.va >> 12) & 3, user_needHint=1,
            user_reqSource=3, user_vaddr=line.va >> 6)
    sink = d0.fields["sink"]
    check_grant(d0, line, 0, sink, 0)
    check_grant(d1, line, 0, sink, 0)
    _fields("GrantAck", e, sink=sink)
    for c, payload in zip((c0, c1), line.data, strict=True):
        _fields("dirty ReleaseData TtoN", c, opcode=7, param=1, size=6, source=line.release_source,
                address=line.pa, corrupt=release_corrupt, data=payload)
    _fields("ReleaseAck", release_ack, opcode=6, source=line.release_source, denied=0)
    if not release_corrupt:
        _fields("clean ReleaseAck integrity", release_ack, corrupt=0)
    _fields("CBOClean" if cbo_opcode == 12 else "CBOFlush", cbo, opcode=cbo_opcode,
            param=0, size=6, source=line.release_source,
            address=line.pa, corrupt=0, user_alias=0, user_needHint=0, user_reqSource=0, user_vaddr=0)
    _fields("CBOAck", cbo_ack, opcode=8, source=line.release_source)
    if not release_corrupt:
        _fields("normal CBOAck integrity", cbo_ack, denied=0, corrupt=0)


def check_copyback_chi(rows, line, number):
    _match("writeback CHI sequence", [channel for _, channel, _ in rows],
           ["tx_req", "rx_dat", "rx_dat", "tx_rsp", "tx_req", "rx_rsp", "tx_req",
            "tx_dat", "tx_dat", "rx_rsp"])
    _match("writeback CHI order", [edge for edge, _, _ in rows], sorted({edge for edge, _, _ in rows}))
    check_read_chi(rows[:4], line, 0, (0, 0), unique=True)
    wb, response, clean, low, high, complete = (word for _, _, word in rows[4:])
    for request, opcode in ((wb, 0x1B), (clean, 9)):
        _match("writeback CHI requester/opcode/address/size",
               _flit_fields(request, ((15, 11), (62, 7), (72, 48), (69, 3))),
               (0, opcode, line.pa, 6))
    dbid = _bits(response, 54, 12)
    _match("CompDBIDResp identity/status",
           _flit_fields(response, ((4, 11), (15, 11), (26, 12), (38, 5), (43, 2), (45, 3))),
           (0, 2, _bits(wb, 26, 12), 5, 0, 0))
    _match("CompDBIDResp peer-allocated DBID", dbid, number + 5)
    for index, (flit, payload) in enumerate(zip((low, high), line.data, strict=True)):
        check_copyback_beat(flit, dbid, index, payload)
    _match("CleanInvalid Comp_I",
           _flit_fields(complete, ((4, 11), (15, 11), (26, 12), (38, 5), (43, 2), (45, 3), (54, 12))),
           (0, 2, _bits(clean, 26, 12), 4, 0, 0, 0))
    return dbid


@dataclass
class _PendingBurstRead:
    address: int
    txn: int
    src: int
    dbid: int
    request: int
    first: int | None = None
    last: int | None = None
    ack: int | None = None


def check_burst_chi(rows, demand_windows, prefetch_windows):
    """Settle first data, CompAck and last data independently, including DBID reuse."""
    windows = {**demand_windows, **prefetch_windows}
    pending_data = {}
    pending_ack = {}
    issued = {}
    settled = {}
    for edge, channel, word in rows:
        wire_id = _bits(word, 26, 12)
        if channel == "tx_req":
            address = _bits(word, 72, 48)
            assert address in windows, ("unexpected CHI REQ address", edge, address)
            assert address not in issued, ("duplicate CHI REQ address", edge, address)
            assert wire_id not in pending_data, ("live CHI TxnID reuse", edge, wire_id)
            _match("CHI TxnID slice", (wire_id >> 9) & 3, (address >> 6) & 3)
            txn, src = _check_read_request(word, address, 0x26)
            earliest, data_deadline, _ = windows[address]
            assert earliest < edge < data_deadline, ("CHI REQ window", edge, address)
            dbid = (len(issued) + 1) % 256
            read = _PendingBurstRead(address, txn, src, dbid, edge)
            issued[address] = pending_data[txn] = read
            continue

        if channel == "rx_dat":
            assert wire_id in pending_data, ("unmatched CompData TxnID", edge, wire_id)
            read = pending_data[wire_id]
            data_deadline = windows[read.address][1]
            assert read.request < edge < data_deadline, ("CompData window", edge, read.address)
            beat = int(read.first is not None)
            _check_compdata(word, read.address, beat, 0, read.txn, read.src, read.dbid)
            if beat == 0:
                assert read.dbid not in pending_ack, ("live CompData DBID reuse", edge, read.dbid)
                pending_ack[read.dbid] = read
                read.first = edge
            else:
                assert read.first < edge, ("CompData beat order", edge, read.address)
                read.last = edge
                del pending_data[read.txn]
        else:
            _match("burst CHI channel", channel, "tx_rsp")
            assert wire_id in pending_ack, ("unmatched CompAck DBID", edge, wire_id)
            read = pending_ack[wire_id]
            _check_compack(word, read.src, read.dbid)
            assert read.ack is None, ("duplicate CompAck", edge, read.address)
            assert read.first < edge < windows[read.address][2], ("CompAck window", edge, read.address)
            read.ack = edge

        if read.last is not None and read.ack is not None:
            del pending_ack[read.dbid]
            if read.address in prefetch_windows:
                assert read.first < read.ack < read.last, ("prefetch early CompAck order", read)
            settled[read.address] = read

    _match("CHI unsettled TxnIDs/DBIDs", (tuple(pending_data), tuple(pending_ack)), ((), ()))
    _match("CHI settled addresses", set(settled), set(windows))
    return settled


def check_burst_training(monitor, events, lines):
    """Compare both training handshakes against the serialized TL history."""
    _match("burst TL event count", len(events), 6 * len(lines))
    _match("VBOP train enqueue count", len(monitor.train_enqueues), len(lines))
    _match("VBOP train accept count", len(monitor.train), len(lines))
    previous_terminal = -1
    windows = {}
    for index, line in enumerate(lines):
        tl = events[index * 6:(index + 1) * 6]
        check_read_tl(tl, line, index)
        assert previous_terminal < tl[0].edge, (index, "new A before prior ReleaseAck")
        previous_terminal = tl[-1].edge
        windows[line.pa] = (tl[0].edge, tl[1].edge, previous_terminal)
        expected = (line.pa >> 16, (line.pa >> 6) & 1023, line.va >> 6, 0, line.source)
        enqueued, train_in = monitor.train_enqueues[index]
        accepted, train_out = monitor.train[index]
        _match(f"training {index} enqueue", train_in, expected)
        _match(f"training {index} accept", train_out, expected)
        assert tl[0].edge < enqueued <= accepted, (index, "training before A", enqueued, accepted)
    return windows


def check_delayed_prefetch_ingress(monitor, targets, finish):
    """Tie the independent stride targets to actual per-lane acceptance."""
    _match("unexpected injected stream competition", monitor.stream_inputs, [])
    _match("delayed prefetch slice acceptance count", len(monitor.slice_receipts), len(targets))
    targets = set(targets)
    by_address = {}
    for edge, lane, address, va in monitor.slice_receipts:
        assert address in targets and address not in by_address, (
            "missing or duplicate delayed prefetch address", edge, address
        )
        _match("delayed prefetch lane/VA", (lane, va), ((address >> 6) & 3, address + BURST_VA_DELTA))
        by_address[address] = edge
    _match("delayed prefetch acceptance addresses", set(by_address), targets)

    old_lines = {pa + BURST_VA_DELTA: (pa, pa >> 12 == (pa - 32 * 64) >> 12, 0)
                 for pa in targets}
    _check_burst_translations(
        monitor, old_lines, {frame.edge: frame.slots for frame in monitor.frames},
        {pa + BURST_VA_DELTA: edge for pa, edge in by_address.items()},
    )
    assert monitor.frames and not monitor.frames[-1].slots and not monitor.frames[-1].s1_valid, (
        "delayed prefetch queue still occupied"
    )
    return {pa: (edge, finish, finish) for pa, edge in by_address.items()}


def check_hot_gets(rows, lines):
    """Resolve concurrent hot Get delivery by full ICache source."""
    _match("hot Get event count", len(rows), 3 * len(lines))
    request_order = tuple(event.fields["source"] for event in rows if event.channel == "a")
    _match("hot Get request order", request_order, tuple(line.source for line in lines))
    data_sources = tuple(event.fields["source"] for event in rows if event.channel == "d")
    _match("hot Get two-beat non-interleaving", data_sources[::2], data_sources[1::2])
    for expected in lines:
        transaction = [row for row in rows if row.fields.get("source") == expected.source]
        check_get_tl(transaction, expected)


def check_vbop_burst(monitor, offers):
    """Reconcile each observed buffer slot from admission through actual acceptance."""
    capacity = VBOP_BURST_CAPACITY
    offered = {va: (pa, same_page, source) for va, pa, same_page, source in offers}
    admitted = dict(list(offered.items())[:capacity])
    live = {}
    staged = None
    allocating = None
    counts = {"offers": 0, "full": 0, "stream_contests": 0, "peak": 0}
    accepted = {}
    frames_at = {}

    for index, (edge, addr, source) in enumerate(monitor.stream_inputs):
        _match(f"Stream input {edge}", (addr, source), (BURST_BASE + 256 * (index % 512), 11))
    _match("controlled Stream inputs", len(monitor.stream_inputs), 620)
    stream_by_receiver_edge = {edge + 2: addr for edge, addr, _ in monitor.stream_inputs}
    receiver_seen = set()

    for frame in monitor.frames:
        edge = frame.edge
        if allocating is not None:
            added = set(frame.slots) - set(live)
            _match(f"cycle {edge} slot allocations", len(added), 1)
            slot = added.pop()
            live[slot] = allocating
        _match(f"cycle {edge} slot identities", frame.slots, live)
        counts["peak"] = max(counts["peak"], len(live))
        _match(f"cycle {edge} s1 admission", frame.s1_valid, int(staged is not None))
        allocating, staged = staged, None
        frames_at[edge] = frame.slots

        if frame.offer is not None:
            index = counts["offers"]
            assert index < len(offers), ("unexpected additional VBOP offer", edge)
            va, pa, same_page, source = offers[index]
            observed_va, observed_same_page, observed_pa, need_t, observed_source = frame.offer
            _match(f"cycle {edge} VBOP candidate", (observed_va, observed_same_page, need_t, observed_source),
                   (va, int(same_page), 0, source))
            if same_page:
                _match(f"cycle {edge} same-page PA", observed_pa, pa)
            assert va not in live.values() and va != allocating, ("duplicate VBOP candidate", edge, va)
            counts["offers"] += 1
            if len(live) == capacity:
                counts["full"] += 1
                assert va not in admitted, ("required prefetch reached a full buffer", edge, va)
            else:
                assert va in admitted, ("full-buffer candidate was accepted", edge, va)
                staged = va

        if frame.receiver is not None:
            assert edge in stream_by_receiver_edge, ("unsourced Stream receiver", edge)
            addr = stream_by_receiver_edge[edge]
            expected = (addr >> 16, (addr >> 6) & 1023, 11)
            _match(f"cycle {edge} Stream receiver", frame.receiver, expected)
            _match(f"cycle {edge} bank 0 Stream winner", frame.bank0_enqueue, expected)
            assert frame.vbop is not None and frame.vbop_ready == 0, ("missing actual VBOP contention", edge)
            _match(f"cycle {edge} competing VBOP bank", frame.vbop[1] & 3, 0)
            receiver_seen.add(edge)
            counts["stream_contests"] += 1

        if frame.vbop is not None and frame.vbop_ready:
            tag, set_id, block_va, need_t, source = frame.vbop
            va = block_va << 6
            matches = [slot for slot, entry in live.items() if entry == va]
            _match(f"cycle {edge} uniquely retired VBOP slot", len(matches), 1)
            assert va not in accepted, ("duplicate VBOP acceptance", edge, va)
            pa, _, expected_source = admitted[va]
            _match(f"cycle {edge} VBOP output", ((tag << 16) | (set_id << 6), need_t, source),
                   (pa, 0, expected_source))
            del live[matches[0]]
            accepted[va] = edge

    _match("Stream receiver correspondence", receiver_seen, set(stream_by_receiver_edge))
    _match("VBOP offers/full/peak/competition", counts,
           {"offers": len(offers), "full": 4, "stream_contests": 620, "peak": capacity})
    _match("terminal VBOP slots and pipeline", (live, staged, allocating), ({}, None, None))
    _match("retired VBOP addresses", set(accepted), set(admitted))
    _check_burst_translations(monitor, admitted, frames_at, accepted)

    received = {}
    for edge, lane, pa, va in monitor.slice_receipts:
        assert va in accepted and va not in received, ("unexpected or duplicate VBOP slice receipt", edge, va)
        _match(f"cycle {edge} VBOP slice address", (lane, pa), ((admitted[va][0] >> 6) & 3, admitted[va][0]))
        assert accepted[va] <= edge, ("VBOP slice accepted before filter retirement", edge, va)
        received[va] = edge
    _match("VBOP receipt addresses", set(received), set(admitted))
    return {admitted[va][0]: edge for va, edge in received.items()}


def _check_burst_translations(monitor, admitted, frames_at, accepted):
    cross_page = {va: pa for va, (pa, same_page, _) in admitted.items() if not same_page}
    _match("VBOP translation request count", len(monitor.tlb_requests), len(cross_page))
    _match("VBOP translation response count", len(monitor.tlb_responses), len(cross_page))
    seen = set()
    previous_response = -1
    for req, resp in zip(monitor.tlb_requests, monitor.tlb_responses, strict=True):
        edge, valid, va, is_prefetch, owner, owner_va, cdp = req
        assert va in cross_page and va not in seen, ("unexpected or duplicate translation", edge, va)
        _match(f"cycle {edge} translation owner", (valid, is_prefetch, owner, owner_va, cdp),
               (1, 1, 1, va, 0))
        assert va in frames_at.get(edge, {}).values(), ("translated VA has no live VBOP slot", edge, va)
        response, paddr, flags = resp
        assert previous_response < edge < response < accepted[va], ("VBOP translation lifetime", edge, va)
        _match(f"cycle {response} single-flight translation return", (response, paddr, flags),
               (edge + 1, cross_page[va], (0,) * 7))
        seen.add(va)
        previous_response = response
    _match("cross-page translation correspondence", seen, set(cross_page))



@dataclass
class _CdpRead:
    address: int
    requested: int
    dbid: int
    beats: list[int]
    ack: int | None = None


def check_cdp_chi(rows, groups, memory, *, evict):
    """Check peer memory and retire both data and confirmation for each request."""
    cold = 0x80000000
    expected = [cold]
    for group in groups:
        expected.extend((group.pointer_pa, *group.prefetch, *group.conflicts))
    targets = [group.target for group in groups] if evict else []
    reads = {}
    active = {}
    reserved = {}
    response_pending = {}
    completed_evictions = {}
    evictions = {}
    received = 0
    for edge, channel, word in rows:
        tid = _bits(word, 26, 12)
        if channel == "tx_req":
            opcode = _bits(word, 62, 7)
            address = _bits(word, 72, 48)
            _match("CDP request target/ExpCompAck", _flit_fields(word, ((4, 11), (143, 1))), (0, 1))
            assert tid not in active, (edge, "request TxnID still active", tid)
            if opcode == 0x42:
                assert len(evictions) < len(targets), (edge, "unexpected extra CDP eviction", address)
                _check_read_request(word, targets[len(evictions)], opcode)
                assert not reserved and not active, (edge, "eviction overlaps unsettled read")
                dbid = 0x92
                evictions[address] = (edge, tid)
            else:
                ordinal = len(reads) + 1
                assert ordinal <= len(expected), (edge, "unexpected extra CHI read", address)
                _check_read_request(word, expected[ordinal - 1], 0x26)
                # The peer starts the next group with DBID 1 after the first
                # group used 1 through 13. The short history never wraps.
                dbid = ordinal if ordinal <= 13 else (ordinal - 14) % 12 + 1
            assert dbid not in reserved, (edge, "DBID reused before data and acknowledgment", dbid)
            request = _CdpRead(address, edge, dbid, [])
            active[tid] = reserved[dbid] = request
            if opcode != 0x42:
                reads[address] = request
        elif channel == "rx_dat":
            assert tid in active, (edge, "orphan CompData", tid)
            request = active[tid]
            beat = len(request.beats)
            assert request.dbid != 0x92 and beat < 2, (edge, "extra or eviction data beat", tid)
            assert edge > (request.beats[-1] if beat else request.requested)
            _check_compdata(word, request.address, beat, memory[request.address][beat], tid, 0, request.dbid)
            request.beats.append(edge)
            if beat == 0:
                response_pending[request.dbid] = request
            else:
                del active[tid]
                if request.ack is not None:
                    del reserved[request.dbid]
            received += 1
        elif channel == "rx_rsp":
            assert tid in active, (edge, "orphan eviction Comp", tid)
            request = active[tid]
            _match("eviction Comp DBID and endpoint",
                   _flit_fields(word, ((4, 11), (15, 11), (38, 5), (43, 5), (54, 12))),
                   (0, 2, 4, 0, 0x92))
            assert request.dbid == 0x92 and not request.beats and request.requested < edge
            request.beats.append(edge)
            response_pending[request.dbid] = request
            del active[tid]
        elif channel == "tx_rsp":
            assert tid in response_pending, (edge, "unexpected CompAck DBID", tid)
            request = response_pending.pop(tid)
            _check_compack(word, 0, request.dbid)
            assert request.beats[0] < edge, (edge, "CompAck before responder data or Comp")
            request.ack = edge
            if request.dbid == 0x92:
                completed_evictions[request.address] = (request.requested, request.beats[0], edge)
            if request.dbid == 0x92 or len(request.beats) == 2:
                del reserved[request.dbid]
        else:
            raise AssertionError((edge, "unexpected CHI channel during clean eviction history", channel))

    _match("CDP CHI read addresses", list(reads), expected)
    _match("CDP CHI data beat count", received, 2 * len(expected))
    _match("CDP CHI completed eviction addresses", list(completed_evictions), targets)
    assert not (active or reserved or response_pending), (
        "unsettled CDP CHI request, data or CompAck", active, reserved, response_pending,
    )
    return reads, completed_evictions


def check_cdp_tl(events, groups, memory, reads, *, long_history, overlap=False):
    """Compare each I-cache Get and D-cache permission lifetime on the address-selected lane."""
    timeline = iter(events)
    cold = 0x80000000

    def pull(channel, lane):
        event = next(timeline, None)
        assert event is not None, ("missing CDP TileLink event", channel)
        _match("CDP TileLink lane/channel", (event.lane, event.channel), (lane, channel))
        return event

    def get(address, *, data_va=None, release_src=None, hot_neighbor=False):
        lane = (address >> 6) & 3
        request = pull("a", lane)
        instruction = data_va is None
        source = 144 if instruction else 0 if hot_neighbor and lane == 1 else 64
        _fields("CDP TileLink A", request, opcode=4 if instruction else 6, param=0,
                size=6, source=source, address=address, corrupt=0,
                user_alias=0 if instruction else (data_va >> 12) & 3,
                user_vaddr=0 if instruction else data_va >> 6,
                user_reqSource=1 if instruction else 2, user_needHint=int(not instruction))
        first, last = pull("d", lane), pull("d", lane)
        cap = first.fields["param"]
        assert request.edge < first.edge < last.edge, ("CDP D beat order", address)
        for event, data in zip((first, last), memory[address], strict=True):
            _fields("CDP TileLink D", event, opcode=1 if instruction else 5,
                    source=source, denied=0, corrupt=0, data=data,
                    param=0 if instruction else cap)
        if hot_neighbor:
            assert reads[address].beats[-1] < request.edge, (address, "neighbor read before prefetch data")
        elif instruction or address != cold:
            read = reads[address]
            assert request.edge < read.requested < first.edge and read.beats[-1] < last.edge, (
                address, "CHI to TileLink data dependency",
            )
        if instruction:
            return request.edge, last.edge

        assert cap in (0, 1), ("GrantData permission", cap)
        sink = first.fields["sink"]
        _fields("second GrantData sink", last, sink=sink)
        ack = pull("e", lane)
        _fields("GrantAck", ack, sink=sink)
        assert last.edge < ack.edge
        if release_src is None:
            return request.edge, ack.edge
        release, finish = pull("c", lane), pull("d", lane)
        _fields("clean Release", release, opcode=6, param={0: 1, 1: 2}[cap],
                size=6, source=release_src, address=address, corrupt=0)
        _fields("ReleaseAck", finish, opcode=6, source=release_src, denied=0, corrupt=0)
        assert ack.edge < release.edge < finish.edge
        return request.edge, finish.edge

    _, prior = get(cold)
    release_src = 81 if long_history else 64
    for _ in range(130):
        start, finish = get(cold, data_va=0x8000004000, release_src=release_src)
        assert prior < start, "training AcquireBlock before prior release or demand completed"
        prior = finish
    group_windows = []
    for group in groups:
        start, finish = get(group.pointer_pa, data_va=group.pointer_va,
                            release_src=release_src if long_history else None)
        assert prior < start, "new CDP pointer before prior demand completed"
        prior = finish
        conflict_starts = []
        for address in group.conflicts:
            conflict, finished = get(address)
            assert prior < conflict, "I-cache conflicts must settle serially"
            conflict_starts.append(conflict)
            prior = finished
        hot_starts = []
        for _ in range(group.used_hits):
            hit, finished = get(group.target + 64, data_va=group.pointer + 64,
                                release_src=17, hot_neighbor=True)
            assert prior < hit, "neighbor AcquireBlock before prior obligation settled"
            hot_starts.append(hit)
            prior = finished
        group_windows.append((start, tuple(conflict_starts), tuple(hot_starts), prior))
    overlapping = []
    if overlap:
        tail = tuple(timeline)
        _match("overlapping hot-read TileLink count", len(tail), 12)
        for lane, group in enumerate(groups, 1):
            timeline = iter(row for row in tail if row.lane == lane)
            offset = lane * 64
            overlapping.append(get(group.target + offset, data_va=group.pointer + offset,
                                   release_src=17 if lane == 1 else 81, hot_neighbor=True))
            assert next(timeline, None) is None, ("extra overlapping TL events", lane)
    assert next(timeline, None) is None, "extra TileLink traffic in CDP history"
    return group_windows, overlapping


def check_filter_payload(write, group):
    _match("FilterTable group/tag/slot",
           (write.group, write.tag, write.slot), (group.index, group.target >> 24, group.slot))
    _match("FilterTable initial unused eviction", (write.hit, write.evict, write.before), (0, 1, 0))
    _match("FilterTable counters", write.counters, tuple(3 if slot == group.slot else 2 for slot in range(64)))
    _match("FilterTable observed way domain", 0 <= write.way < 4, True)
    _match("FilterTable state after accepted cold allocation", write.after, 5)


def check_cdp_eviction_observations(monitor, groups, windows, reads, completed_evictions, *, overlap=False):
    translations = [mapping for group in groups for mapping in group.translations]
    _match("public and accepted SentUnit TLB addresses", [va for _, va in monitor.requests],
           [va for va, _ in translations])
    _match("TLB response count", len(monitor.responses), len(translations))
    _match("SentUnit response count", len(monitor.consumed), len(translations))
    service = {}
    for (va, pa), (offer, _), (response_edge, response), local in zip(
        translations, monitor.requests, monitor.responses, monitor.consumed, strict=True,
    ):
        _match("TLB response after one edge", response_edge, offer + 1)
        _match("TLB PA, type and fault", response, (pa, 0, 0, 0, 0, 0))
        consumed_edge, *fields = local
        assert response_edge < consumed_edge, (va, pa, "SentUnit consumed before response")
        _match("SentUnit response ownership, PA, miss and PMP", tuple(fields), (va, pa, 0, 0))
        service[va >> 12] = consumed_edge

    def requests(rows, routed):
        accepted = {}
        for row in rows:
            edge, values = row[0], row[-1]
            tag, index, va, source, pf_source, need_t = values
            pa = ((tag << 10) | index) << 6
            _match("CDP downstream vaddr/source/code/needT", (va, source, pf_source, need_t), (0, 0, 0x10, 0))
            if routed:
                _match("CDP physical slice selection", row[1], (pa >> 6) & 3)
            assert pa not in accepted, (edge, pa, "duplicate CDP prefetch acceptance")
            accepted[pa] = edge
        return accepted

    sent = requests(monitor.sent, False)
    routed = requests(monitor.routed, True)
    expected_lines = {line for group in groups for line in group.prefetch}
    _match("SentUnit prefetch addresses", sent.keys(), expected_lines)
    _match("slice prefetch addresses", routed.keys(), expected_lines)
    fills = {}
    for edge, address, meta_valid, accessed, prefetch, source, retry in monitor.refills:
        if address in expected_lines:
            assert address not in fills, (edge, address, "duplicate prefetched fill")
            _match("accepted prefetch refill metadata", (meta_valid, accessed, prefetch, source, retry),
                   (1, 0, 1, 9, 0))
            fills[address] = edge
    _match("prefetched refill addresses", fills.keys(), expected_lines)

    expected_evictions = [group.target for group in groups if len(group.conflicts) == 8]
    _match("MainPipe unused eviction addresses", [row[1] for row in monitor.evictions], expected_evictions)
    _match("FtTrainPipeline unused eviction addresses", [row[1] for row in monitor.triggers], expected_evictions)
    expected_writes = len(expected_evictions) + sum(group.used_hits for group in groups) + (2 if overlap else 0)
    _match("accepted FilterTable writes", len(monitor.writes), expected_writes)

    reuse = bool(groups[0].used_hits)
    if reuse:
        used = [(0x80000000, 0)] * 130
        used.extend((group.target + 64, 0) for group in groups for _ in range(group.used_hits))
        _match("accepted used-training addresses", [row[1:] for row in monitor.used], used)
        queries = sorted((edge, (address >> 18) & 63)
                         for edge, address, _ in monitor.used + monitor.triggers)
        _match("FilterTable lookup count", len(monitor.queries), len(queries))
        for (trigger, index), (query, actual_index) in zip(queries, monitor.queries, strict=True):
            _match("FilterTable lookup group", actual_index, index)
            assert trigger < query, (index, "lookup did not follow accepted training event")

    state = [0] * 64
    write_index = 0
    used_index = 130
    allocated_way = None
    for index, (group, (start, conflicts, hot_starts, finish)) in enumerate(zip(groups, windows, strict=True)):
        for offset, address in enumerate(group.prefetch):
            va = group.pointer + 64 * offset
            request, refill = reads[address], fills[address]
            assert start < service[va >> 12] < sent[address] < routed[address] < request.requested, (
                address, "prefetch issued before translation or downstream acceptance",
            )
            assert request.beats[-1] < refill < conflicts[0] and request.ack < conflicts[0], (
                address, "prefetch not settled before conflicting demand",
            )
        if group.target not in completed_evictions:
            continue

        (replaced, _, *metadata), (triggered, _, used) = monitor.evictions[index], monitor.triggers[index]
        _match("MainPipe replacement valid/refill/replTask/accessed/prefetch/source/retry",
               tuple(metadata), (1, 1, 1, 0, 1, 9, 0))
        _match("FtTrainPipeline old used state", used, 0)
        write = monitor.writes[write_index]
        write_index += 1
        if reuse:
            check_filter_reuse(write, group, 0, allocated_way, state[group.index])
            if allocated_way is None:
                allocated_way = write.way
        else:
            check_filter_payload(write, group)
        state[group.index] = write.after
        assert any(triggered < query_edge < write.edge and query_group == group.index
                   for query_edge, query_group in monitor.queries), (index, "missing accepted FilterTable lookup")
        request, response, ack = completed_evictions[group.target]
        assert conflicts[-1] < replaced < triggered < write.edge and replaced < request < response < ack, (
            index, "CDP eviction, training and completion ordering",
        )

        prior = max(ack, write.edge)
        for hit_number, hot_start in enumerate(hot_starts, 1):
            used_edge = monitor.used[used_index][0]
            update = monitor.writes[write_index]
            assert prior < hot_start < used_edge < update.edge, (index, hit_number, "used training order")
            check_filter_reuse(update, group, hit_number, allocated_way, state[group.index])
            prior = update.edge
            write_index += 1
            used_index += 1
        if index + 1 < len(groups):
            assert max(prior, finish) < windows[index + 1][0], (index, "next group began before retirement")
    _match("FilterTable final per-group state", monitor.terminal_state(), tuple(state))


def check_filter_reuse(write, group, used_hits, first_way, previous_state):
    """Compare the same cache entry's slot update and zero saturation."""
    _match("FilterTable group/tag/slot",
           (write.group, write.tag, write.slot), (0, 129, group.slot))
    evict = used_hits == 0
    _match("FilterTable hit and eviction cause",
           (write.hit, write.evict), (int(first_way is not None), int(evict)))
    score = max(3 - used_hits, 0)
    _match("FilterTable saturating counter vector", write.counters,
           tuple(0 if slot < group.slot else score if slot == group.slot else 2 for slot in range(64)))
    _match("FilterTable state before reused write", write.before, previous_state)
    if first_way is None:
        assert 0 <= write.way < 4 and write.after != previous_state, "FilterTable initial allocation state"
    else:
        _match("FilterTable reused way", write.way, first_way)
        _match("FilterTable reused state", write.after, previous_state)



def check_filter_query_hold(rows, held, group, previous_write, want_hold):
    """Check only the busy write cycle and the pending query's next acceptance."""
    payload = (group.index, group.index, group.target >> 24, group.slot, 1, 0)
    if not want_hold:
        _match("unexpected FilterTable s1 hold", held, [])
        assert all(ready == s1_ready == 1 for _, ready, s1_ready, *_ in rows)
        return
    _match("FilterTable blocked write edge", held, [previous_write])
    busy = next(row for row in rows if row[0] == previous_write)
    resume = next(row for row in rows if row[0] == previous_write + 1)
    _match("FilterTable blocked pending payload", busy[1:], (0, 0, *payload))
    _match("FilterTable recovered pending payload", resume[1:], (1, 1, *payload))


def check_filter_overlap(monitor, groups, hot_windows, evictions, gap):
    first, second = groups
    demanded = (first.target + 64, second.target + 128)
    used, queried = monitor.used, monitor.queries
    _match("overlap used trigger addresses", [row[1:] for row in used],
           [(0x80000000, 0)] * 130 + [(pa, 0) for pa in demanded])
    (first_offer, _), (second_offer, _) = hot_windows
    _match("overlap accepted demand spacing", second_offer - first_offer, gap)
    assert evictions[second.target][-1] < first_offer, "previous eviction still awaiting CompAck"
    assert first_offer < used[-2][0] and second_offer < used[-1][0], "used trigger before A acceptance"
    _match("overlap accepted training spacing", used[-1][0] - used[-2][0], gap)
    _match("overlap lookup queue", [idx for _, idx in queried], [0] * 131 + [1, 0, 1])
    for group, cold_write, hot_write, (trigger, _, _), (query, _) in zip(
        groups, monitor.writes[:2], monitor.writes[2:], used[-2:], queried[-2:], strict=True,
    ):
        assert trigger < query < hot_write.edge, ("query did not retire its own used trigger", group.index)
        _match("FilterTable used write group/tag/slot/hit/evict",
               (hot_write.group, hot_write.tag, hot_write.slot, hot_write.hit, hot_write.evict),
               (group.index, group.target >> 24, group.slot, 1, 0))
        _match("FilterTable used write way", hot_write.way, cold_write.way)
        _match("FilterTable used write counters", hot_write.counters, (2,) * 64)
        _match("FilterTable used write state", (hot_write.before, hot_write.after),
               (cold_write.after, cold_write.after))

    check_filter_query_hold(monitor.query_activity, monitor.held, second,
                            monitor.writes[2].edge, want_hold=gap == 2)



def check_trunk_probe_burst(tl, chi, offers, lines, *, wait):
    """Check authority, accepted B/C, and snoop plus subsequent refills by identity."""
    count = len(lines)
    initial_tl, probe_tl, final_tl = tl[:4 * count], tl[4 * count:-3 * count], tl[-3 * count:]
    initial_chi, probe_chi, final_chi = chi[:4 * count], chi[4 * count:-4 * count], chi[-4 * count:]
    fill_edges = []
    for index, line in enumerate(lines):
        first = 4 * index
        acquire, low, high, ack = initial_tl[first:first + 4]
        _match("trunk Acquire T/L sequence",
               [(e.lane, e.channel) for e in (acquire, low, high, ack)],
               [(0, ch) for ch in "adde"])
        _fields("trunk AcquireBlock NtoT", acquire, opcode=6, param=1, size=6,
                source=line.source, address=line.pa, corrupt=0, user_alias=0,
                user_reqSource=3, user_needHint=1, user_vaddr=line.pa >> 6)
        sink = low.fields["sink"]
        check_grant(low, line, 0, sink, 0)
        check_grant(high, line, 0, sink, 0)
        _fields("trunk GrantAck", ack, sink=sink)
        rows = initial_chi[first:first + 4]
        check_read_chi(rows, line, 0xA0 + index, (0, 0), unique=True)
        assert acquire.edge < rows[0][0] < rows[-1][0] < low.edge < high.edge < ack.edge
        fill_edges.append(ack.edge)

    available = {line.pa: line for line in lines}
    observed = {line.pa: [] for line in lines}
    for event, ready in offers:
        address = event.fields["address"]
        _match("probe B lane", event.lane, 0)
        assert address in available, (event.edge, "unknown probe B address", address)
        _fields("probe B opcode/permissions/data", event, opcode=6, param=2, data=0)
        observed[address].append((event, ready))
    consumed = []
    waits = []
    for line in lines:
        events = observed[line.pa]
        assert events, ("no observed probe B", line.pa)
        edges = [event.edge for event, _ in events]
        _match("probe B held continuously", edges, list(range(edges[0], edges[-1] + 1)))
        _match("probe B valid-only waits and one acceptance",
               [ready for _, ready in events], [False] * (len(events) - 1) + [True])
        waits.append(len(events) - 1)
        consumed.append(events[-1][0])
    _match("probe B accepted ledger", [event for event in probe_tl if event.channel == "b"], consumed)
    _match("probe B backpressure footprint", [n > 0 for n in waits], [False, False, wait, wait])

    returns = {line.pa: [] for line in lines}
    for event in probe_tl:
        if event.channel == "b":
            continue
        assert event.channel == "c" and event.lane == 0, (event.edge, "unexpected probe TileLink traffic")
        assert event.fields["address"] in returns, (event.edge, "orphan ProbeAck")
        returns[event.fields["address"]].append(event)
    probes = {line.txn_id: [] for line in lines}
    inbound = []
    for row in probe_chi:
        edge, channel, raw = row
        tid = _bits(raw, 15 if channel == "rx_snp" else 26, 12)
        assert tid in probes, (edge, channel, "unexpected probe CHI identity", tid)
        probes[tid].append(row)
        if channel == "rx_snp":
            inbound.append(tid)
    _match("four nonforwarding snoops", inbound, [line.txn_id for line in lines])

    final_replies = []
    for index, (line, accept) in enumerate(zip(lines, consumed, strict=True)):
        response = returns[line.pa]
        _match("ProbeAck beat count", len(response), 2 if line.write_byte else 1)
        prior = accept.edge
        for number, event in enumerate(response):
            _fields("ProbeAck address/permission/opcode", event, opcode=5 if line.write_byte else 4,
                    param=1, address=line.pa, source=81, size=6, corrupt=0)
            if line.write_byte:
                _fields("ProbeAckData payload", event, data=line.reread.data[number])
            assert prior < event.edge, (line.pa, "ProbeAck before matching accepted B or previous beat")
            prior = event.edge
        rows = probes[line.txn_id]
        _check_nonforward_snoop(rows, line.reread, line.snp)
        assert max(fill_edges) < rows[0][0] < observed[line.pa][0][0].edge
        assert prior < rows[1][0] and (len(rows) < 3 or rows[1][0] < rows[2][0])
        final_replies.append(rows[-1][0])

        get = final_tl[3 * index:3 * index + 3]
        readback = final_chi[4 * index:4 * index + 4]
        check_get_tl(get, line.reread)
        check_read_chi(readback, line.reread, 0xA4 + index, line.reread.data)
        assert get[0].edge < readback[0][0] < readback[-1][0] < get[1].edge
    assert max(final_replies) < final_tl[0].edge, "Get before all snoop completions"
    return waits


def check_grant_flight(tl, chi, acknowledgements, lines, *, delayed):
    """Compare every accepted A/D/E, with independent cold-read and warm-line data."""
    _match("Grant flight TL lanes", {event.lane for event in tl}, {0})
    _match("Grant flight CHI length", len(chi), 64)
    _match("Grant flight TL length", len(tl), 70)
    non_e = [event for event in tl if event.channel != "e"]
    public_e = [event for event in tl if event.channel == "e"]
    _match("Grant flight E count", len(acknowledgements), 17)
    _match("Grant flight E observations", acknowledgements, public_e)
    _match("Grant flight TL sequence", "".join(event.channel for event in non_e),
           "addcd" + "add" * 16)
    grants = []
    previous_terminal = -1
    for number, line in enumerate(lines):
        start = 0 if number == 0 else 5 + (number - 1) * 3
        a, d0, d1 = non_e[start:start + 3]
        assert previous_terminal < a.edge < d0.edge < d1.edge, "Grant flight D delivery order"
        _fields("Grant flight NtoT", a, opcode=6, param=1, size=6,
                source=line.source, address=line.pa, corrupt=0, user_alias=0,
                user_needHint=1, user_reqSource=3, user_vaddr=line.pa >> 6)
        sink = number - 1 if delayed and number else 0
        for event, data in zip((d0, d1), line.data, strict=True):
            check_grant(event, line, 0, sink, data)
        if number < 16:
            rows = chi[4 * number:4 * (number + 1)]
            check_read_chi(rows, line, 0xA0 + number, line.data, unique=True)
            _match("Grant flight REQ routing and credit controls",
                   _flit_fields(rows[0][2], ((4, 11), (122, 1), (143, 1))),
                   (0, 1, 1))
            assert a.edge < rows[0][0] < rows[2][0] < d0.edge, "Grant flight fill before D"
            assert rows[-1][0] < d1.edge, "Grant flight CompAck before next request"
        grants.append((a.edge, d0.edge, d1.edge, sink, line))
        previous_terminal = d1.edge
        if number == 0:
            c, done = non_e[3:5]
            _fields("Grant flight warm Release", c, opcode=6, param=1, size=6,
                    source=81, address=line.pa, corrupt=0)
            _fields("Grant flight ReleaseAck", done, opcode=6, source=81, denied=0, corrupt=0)
            assert d1.edge < public_e[0].edge < c.edge < done.edge, "Grant flight warm retirement"
            previous_terminal = done.edge

    expected_order = [0, *range(16, 0, -1)] if delayed else list(range(17))
    available = {}
    # D allocation starts at the first beat, and E may retire only after both beats.
    events = [(first, "grant", number) for number, (_, first, _, _, _) in enumerate(grants)]
    events.extend((event.edge, "ack", index) for index, event in enumerate(acknowledgements))
    for edge, kind, index in sorted(events):
        if kind == "grant":
            sink = grants[index][3]
            assert sink not in available, "Grant flight live sink reused"
            available[sink] = index
            continue
        ack = acknowledgements[index]
        _match("Grant flight E port", ack.lane, 0)
        sink = ack.fields["sink"]
        assert sink in available, "Grant flight E acknowledged empty sink"
        number = available.pop(sink)
        _match("Grant flight E identity/order", number, expected_order[index])
        _, _, last, _, _ = grants[number]
        assert last < edge, "Grant flight E before completed D"
        if number == 0 or not delayed:
            # The frozen parent fabric forwards D outward and E inward on
            # separate cycles. Its immediate L1 E therefore arrives three
            # edges after the inner last D, not one edge after inner D.
            _match("Grant flight immediate E", edge, last + 3)
        else:
            _match("Grant flight delayed E schedule", edge, 1792 + index)
    _match("Grant flight unretired public grants", available, {})
    return grants


def check_grant_slots(states, allocations, internal_acks, grants, public_acks, *, delayed):
    """Check every pre-edge slot snapshot and the independently predicted allocation."""
    _match("Grant slot allocation count", len(allocations), len(grants))
    _match("Grant slot E mapping", internal_acks,
           [(event.edge, event.fields["sink"]) for event in public_acks])
    active = {}
    allocation_at = {row[0]: (row, grant) for row, grant in zip(allocations, grants, strict=True)}
    ack_at = dict(internal_acks)
    _match("Grant slot unique allocation edges", len(allocation_at), len(grants))
    peak = 0
    for edge, actual in states:
        _match(f"Grant slot state at edge {edge}", actual, active)
        peak = max(peak, len(actual))
        if edge in allocation_at:
            row, grant = allocation_at.pop(edge)
            a, d_first, _, sink, line = grant
            assert a < edge < d_first, "Grant slot allocation before D"
            _, actual_slot, source, set_index, tag = row
            expected_slot = next(index for index in range(16) if index not in active)
            _match("Grant slot lowest available identity", (actual_slot, sink),
                   (expected_slot, expected_slot))
            expected = ((line.pa >> 8) & 1023, line.pa >> 18)
            _match("Grant slot independently addressed payload", (source, set_index, tag),
                   (line.source, *expected))
            active[expected_slot] = expected
        if edge in ack_at:
            sink = ack_at.pop(edge)
            assert sink in active, "Grant slot empty acknowledgement"
            del active[sink]
    _match("Grant slot pending allocations", allocation_at, {})
    _match("Grant slot pending acknowledgements", ack_at, {})
    _match("Grant slot terminal state", active, {})
    _match("Grant slot peak", peak, 16 if delayed else 1)
    return peak


def check_receive_credit(samples, accepted_edges, *, require_overlap, capacity, channel):
    """Reconcile credit issue and consumption against the independent channel credit budget."""
    pool, in_flight = capacity, 0
    previous_issue = 0
    accepted = []
    overlap = []
    for edge, actual_pool, actual_flight, issue, valid, returned in samples:
        _match(f"{channel} credit state edge {edge}", (actual_pool, actual_flight), (pool, in_flight))
        _match(f"{channel} registered credit return", returned, previous_issue)
        assert not valid or in_flight > 0, f"{channel} received without credit"
        assert not issue or pool > 0, f"{channel} issued unavailable credit"
        if valid:
            accepted.append(edge)
        if valid and issue:
            overlap.append(edge)
        in_flight += issue - valid
        pool += valid - issue
        assert 0 <= pool <= capacity and 0 <= in_flight <= capacity, f"{channel} credit budget"
        previous_issue = issue
    _match(f"{channel} accepted history", accepted, list(accepted_edges))
    _match(f"{channel} replenished credit terminal", (pool, in_flight, previous_issue), (0, capacity, 0))
    _match(f"{channel} credit simultaneous issue and acceptance", bool(overlap), require_overlap)
    return overlap


def check_clean_shared_invalidate(tl, chi, line, *, chain, dirty):
    """Check toT clean-down followed by toN and a cold read of the updated line."""
    snoop_ops = (8, 9) if chain else (9,)
    expected_channels = "adde" + "".join("b" + "c" * (2 if dirty and i == 0 else 1)
                                          for i in range(len(snoop_ops))) + "add"
    _match("clean-down TL sequence", "".join(event.channel for event in tl), expected_channels)
    check_cache_route(tl, len(tl), line, 0)
    a, d0, d1, e = tl[:4]
    _fields("clean-down NtoT", a, opcode=6, param=1, size=6, source=line.source,
            address=line.pa, corrupt=0, user_alias=0, user_needHint=1,
            user_reqSource=3, user_vaddr=line.pa >> 6)
    check_grant(d0, line, 0, 0, 0)
    check_grant(d1, line, 0, 0, 0)
    _fields("clean-down GrantAck", e, sink=0)
    check_read_chi(chi[:4], line, 0, (0, 0), unique=True)
    assert a.edge < chi[0][0] < chi[2][0] < d0.edge < d1.edge < e.edge, "clean-down fill order"
    tl_offset, chi_offset = 4, 4
    terminal = e.edge
    for index, opcode in enumerate(snoop_ops):
        data = dirty and index == 0
        response = (2 if opcode == 8 else 0) + (4 if data else 0)
        spec = SnoopExpectation(opcode, 0, 0x633 + index, response, data)
        b = tl[tl_offset]
        _fields("clean-down B permission", b, opcode=6, param=0 if opcode == 8 else 2,
                address=line.pa, data=0)
        count = 2 if data else 1
        for beat, c in enumerate(tl[tl_offset + 1:tl_offset + 1 + count]):
            _fields("clean-down C permission and payload", c, opcode=5 if data else 4,
                    param=3 if opcode == 8 else 1, address=line.pa, source=81, size=6,
                    corrupt=0)
            if data:
                _fields("clean-down C payload", c, data=line.data[beat])
            assert b.edge < c.edge, "clean-down C before B"
        rows = chi[chi_offset:chi_offset + 1 + count]
        _check_nonforward_snoop(rows, line, spec)
        assert terminal < rows[0][0] < b.edge < tl[tl_offset + count].edge < rows[1][0], (
            "clean-down response before corresponding permission retirement"
        )
        terminal = rows[-1][0]
        tl_offset += 1 + count
        chi_offset += 1 + count
    readback = tl[tl_offset:]
    # The ICache requester uses the frozen, disjoint fabric source range.
    read_line = GetExpectation(line.pa, line.data)
    check_get_tl(readback, read_line)
    check_read_chi(chi[chi_offset:], read_line, 0, line.data)
    assert terminal < readback[0].edge < chi[chi_offset][0] < chi[-1][0] < readback[1].edge, (
        "clean-down cold readback order"
    )


def check_cmo_snoop_overlap(tl, chi, line, *, same, clean_only=False, release_corrupt=0):
    """A dirty release followed by CBO with an independently addressed snoop."""
    check_copyback_tl(tl, line, 0, cbo_opcode=12 if clean_only else 13,
                      release_corrupt=release_corrupt)
    check_read_chi(chi[:4], line, 0, (0, 0), unique=True)
    count = 2 if same else 1
    channels = ["tx_req", "rx_dat", "rx_dat", "tx_rsp", "rx_snp", "tx_req"]
    channels += ["tx_dat"] * 2 if same else ["tx_rsp"]
    channels += ["rx_rsp", "tx_req", "tx_dat", "tx_dat", "rx_rsp"]
    _match("nested CMO CHI sequence", [channel for _, channel, _ in chi], channels)
    snp, wb = chi[4:6]
    snp_line = GetExpectation(line.pa if same else line.pa + 0x100, line.data)
    snoop = SnoopExpectation(7, 0, 0x633, 4 if same else 0, same)
    _check_nonforward_snoop([snp, *chi[6:6 + count]], snp_line, snoop)
    response, clean, low, high, complete = chi[6 + count:]
    writeback_opcode, cmo_opcode = (0x17, 8) if clean_only else (0x1B, 9)
    for request, opcode in ((wb, writeback_opcode), (clean, cmo_opcode)):
        _match("nested CMO writeback request",
               _flit_fields(request[2], ((4, 11), (15, 11), (62, 7), (72, 48), (69, 3))),
               (0, 0, opcode, line.pa, 6))
    _match("nested CMO CompDBIDResp",
           _flit_fields(response[2], ((4, 11), (15, 11), (26, 12), (38, 5), (43, 2),
                                      (45, 3), (54, 12))),
           (0, 2, _bits(wb[2], 26, 12), 5, 0, 0, 5))
    for index, row in enumerate((low, high)):
        if same:
            # The accepted invalidating snoop already transferred the dirty
            # ownership and bytes. E.b §4.11.1 therefore returns I, no bytes.
            _match("nested invalid CopyBack identity/state/data",
                   _flit_fields(row[2], ((4, 11), (15, 11), (26, 12), (49, 4), (53, 2),
                                          (55, 3), (79, 2), (98, 32), (130, 256),
                                          (386, 32), (418, 4))),
                   (2, 0, 5, 2, 0, 0, 2 * index, 0, 0, _odd_byte_checks(0), 0))
        elif release_corrupt:
            # The separate clean snoop still has its ordinary response above.
            # For the corrupt CMO line, check transport and leave error/data
            # semantics to the HN contract.
            _match("corrupt CMO CopyBack transport",
                   _flit_fields(row[2], ((4, 11), (15, 11), (26, 12), (49, 4), (79, 2))),
                   (2, 0, 5, 2, 2 * index))
        else:
            check_copyback_beat(row[2], 5, index, line.data[index])
    cmo_name = "CleanShared" if clean_only else "CleanInvalid"
    _match(f"nested CMO {cmo_name} Comp_I",
           _flit_fields(complete[2], ((4, 11), (15, 11), (26, 12), (38, 5), (43, 2), (45, 3))),
           (0, 2, _bits(clean[2], 26, 12), 4, 0, 0))
    assert (tl[0].edge < chi[0][0] < chi[2][0] < tl[1].edge and
            tl[6].edge < tl[7].edge < snp[0] < wb[0] < chi[6][0] and
            chi[5 + count][0] < response[0] < clean[0] < low[0] < high[0] <
            complete[0] < tl[-1].edge), "nested CMO independent completion order"


def check_cmo_rxsnp_metadata(directory, slot_meta, accepted, line, data_err, *, same=True):
    """Check the live CBO generation and the snoop's permission to use its metadata."""
    _match("RXSNP data-error accepted task count", len(accepted), 1)
    edge, mask, set_index, tag, txn, opcode, hit, idx, *meta = accepted[0]
    snoop_pa = line.pa if same else line.pa + 0x100
    _match("RXSNP data-error snoop identity and live-slot qualification",
           (mask, set_index, tag, txn, opcode, hit),
           (int(same), (snoop_pa >> 8) & 1023, snoop_pa >> 18, 0x633, 7, int(same)))
    # Directory's replacerInfo opcode is three bits. The public TL check
    # separately checks the full CBOClean opcode before this handoff.
    cbo_tag, cbo_set = line.pa >> 18, (line.pa >> 8) & 1023
    prior = [(tick, fields) for tick, fields in directory
             if tick < edge and fields[:5] == (1, cbo_tag, cbo_set, 1, 12 & 7)]
    _match("CBOClean directory hit for this generation", len(prior), 1)
    directory_edge, (_, _, _, _, _, *stored_meta) = prior[0]
    valid, *stored_slot = dict(slot_meta)[edge]
    assert directory_edge < edge and valid, "RXSNP stale CBO slot"
    _match("CBOClean directory dirty data/error classification",
           (stored_meta[0], stored_meta[1], stored_meta[2], stored_meta[7], stored_meta[8]),
           (1, 3, 0, 0, data_err))
    _match("RXSNP live CBO slot metadata", stored_slot, stored_meta)
    if same:
        _match("RXSNP data-error selected slot", idx, 0)
        _match("RXSNP accepted independent metadata handoff", meta, stored_meta)
    return directory_edge, edge


def check_nested_snoop_task(tasks, states, line, *, same, clean_only=False):
    """Correlate the locally accepted SNP with the live dirty CBO resource."""
    accepted = [entry for entry in tasks if entry[1]]
    _match("nested snoop unique task acceptance", len(accepted), 1)
    edge, _, set_index, tag, tid, opcode, hit, inv, clean, data, index = accepted[0]
    pa = line.pa if same else line.pa + 0x100
    _match("nested snoop address and identity", (set_index, tag, tid, opcode),
           ((pa >> 8) & 1023, pa >> 18, 0x633, 7))
    _match("nested snoop hit classification", hit, int(same))
    if same:
        _match("nested snoop direction and source", (inv, clean, data, index),
               (int(not clean_only), int(clean_only), 1, 0))
    at = dict(states)
    _match("nested snoop precondition", at[edge][:3], (1, 3, 1))
    if clean_only:
        _match("nested Clean snoop handoff", edge, 1101 if same else 1099)
        held = [tick for tick, ready, *_ in tasks if not ready]
        _match("nested Clean snoop held edges", held, [1098, 1099, 1100] if same else [1098])
        _match("nested Clean b_inv_dirty", [tick for tick, row in states if row[3]], [])
        nested = [tick for tick, row in states if row[4] and row[5]]
        _match("nested Clean toN and toClean", nested, [1103] if same else [])
    else:
        nested = [tick for tick, row in states if row[3]]
    _match("nested snoop write event count", len(nested), int(same))
    if same:
        assert edge < nested[0], "nested write before snoop acceptance"
        _match("nested snoop cleared metadata", at[nested[0] + 1][:3], (1, 0, 0))


def check_stash_first_request(offers, chi, allocations, responses, terminal, *, issue):
    """Check a controlled cold StashOnceShared's bounded transport and identity.

    The integration contract for protocol credit/no-retry is unresolved. Return
    the actual AllowRetry separately so callers retain the conditional E.b result.
    """
    address = 0x80200000
    expected_offers = [(1062, address, 1)] if issue else []
    _match("L3 valid offer", offers, expected_offers)
    _match("Stash terminal empty entries", terminal, (1,) * 16)
    channels = ["tx_req", "rx_rsp"] if issue else []
    _match("Stash CHI sequence", [channel for _, channel, _ in chi], channels)
    if not issue:
        _match("idle allocation", allocations, [])
        _match("idle response", responses, [])
        return None

    request, response = chi
    edge, _, flit = request
    _match("Stash first request opcode, address, size, requester and transaction ID",
           _flit_fields(flit, ((62, 7), (72, 48), (69, 3), (15, 11), (26, 12))),
           (0x22, address, 6, 0, 0x100))
    _match("Stash target, PCrdType, ExpCompAck, stashNIDValid and memory attributes",
           _flit_fields(flit, ((4, 11), (125, 4), (143, 1), (49, 1), (129, 4), (133, 1))),
           (0, 0, 0, 0, 13, 1))
    _match("Stash allocation", allocations, [(1062, 0, address)])
    assert offers[0][0] < edge < response[0], "Stash request/Comp order"
    _match("Stash Comp identity and opcode",
           _flit_fields(response[2], ((4, 11), (15, 11), (26, 12), (38, 5), (43, 2))),
           (0, 2, 0x100, 4, 0))
    assert len(responses) == 1, ("Stash local response count", responses)
    consumed, local_id = responses[0]
    assert response[0] <= consumed, "Stash response consumed before link delivery"
    _match("Stash restored response ID", local_id, 0)
    return _bits(flit, 122, 1)


def check_sentunit_lifetimes(states, admissions, issues, translations, *, min_peak):
    """Match producer admissions to a slot, independent virtual key and retirement."""
    _match("SentUnit candidate VA set and uniqueness",
           sorted(va for _, va, _ in admissions), sorted(translations))
    _match("SentUnit candidate depth", {depth for _, _, depth in admissions}, {3})
    _match("SentUnit initial and terminal live slots", (states[0][1], states[-1][1]), ({}, {}))
    arrivals = {edge: (va, depth) for edge, va, depth in admissions}
    sent = {edge: (slot, pa, depth) for edge, slot, pa, depth in issues}
    _match("SentUnit single accept/issue per edge", (len(arrivals), len(sent)),
           (len(admissions), len(issues)))
    active = {}
    delivered = set()
    peak = 0
    allocated = []
    for (edge, observed), (next_edge, following) in zip(states, states[1:]):
        _match("SentUnit sample continuity", next_edge, edge + 1)
        _match("SentUnit slot identity", {slot: row[:2] for slot, row in observed.items()}, active)
        peak = max(peak, len(active))
        for va, depth, valid_pa, pa in observed.values():
            if valid_pa:
                _match("SentUnit translated slot PA", pa, translations[va])
        if edge in sent:
            slot, pa, depth = sent[edge]
            assert slot in active, (edge, "SentUnit issued unallocated slot", slot)
            va, expected_depth = active[slot]
            _match("SentUnit issue PA/depth", (pa, depth), (translations[va], expected_depth))
            _match("SentUnit issue translated slot", observed[slot][2:], (1, pa))
            assert va not in delivered, (edge, "SentUnit duplicate issue", va)
            delivered.add(va)
        if edge in arrivals:
            va, depth = arrivals[edge]
            assert not any(old_va == va for old_va, _ in active.values()), (
                edge, "unexpected merged candidate in distinct history", va)
            slot = next(i for i in range(16) if i not in active)
            active[slot] = (va, depth)
            allocated.append((edge, slot, va, depth))
        if edge in sent:
            del active[sent[edge][0]]
        _match("SentUnit next-edge slot identity/write or retirement",
               {slot: row[:2] for slot, row in following.items()}, active)
    _match("SentUnit issued all independent candidates", delivered, set(translations))
    assert not active, ("SentUnit unretired slots", active)
    assert peak >= min_peak, ("SentUnit insufficient simultaneous residency", peak, min_peak)
    return peak, allocated


def check_sentunit_slot3_retry(allocated, monitor, retry_trace, va, pa):
    """Check the live slot across a first page miss and exactly one eventual issue."""
    slots = [(edge, slot) for edge, slot, address, _ in allocated if address == va]
    _match("SentUnit slot 3 unique VA allocation", [slot for _, slot in slots], [3])
    alloc = slots[0][0]
    requests = [edge for edge, address in monitor.requests if address == va]
    outcomes = [(edge, addr, miss, drop) for edge, address, addr, miss, drop
                in monitor.consumed if address == va]
    _match("SentUnit slot 3 miss then translated response",
           [(addr, miss, drop) for _, addr, miss, drop in outcomes],
           [(0, 1, 0), (pa, 0, 0)])
    _match("SentUnit slot 3 exactly two requests", len(requests), 2)
    first_miss, translated = (outcome[0] for outcome in outcomes)
    _match("SentUnit slot 3 first miss arm",
           (retry_trace[first_miss - 1], retry_trace[first_miss]),
           ((1, 0, 0, 0), (1, 0, 1, 0)))
    for age in range(11):
        _match("SentUnit slot 3 retry timer after miss", retry_trace[first_miss + age],
               (1, 0, 1, age))
    assert alloc < requests[0] < first_miss < requests[1] < translated, (
        "SentUnit slot 3 request/response order", requests, outcomes)
    assert requests[1] >= first_miss + 10, "SentUnit slot 3 premature retranslation"
    issued = [edge for edge, slot, address, _ in monitor.issues if slot == 3 and address == pa]
    _match("SentUnit slot 3 unique physical issue", len(issued), 1)
    assert translated < issued[0], "SentUnit slot 3 issued before translation was applied"
    _match("SentUnit slot 3 retired after issue", retry_trace[issued[0] + 1][0], 0)
    return first_miss, requests[1], translated, issued[0]


def check_sentunit_transport(monitor, translations, reads):
    """Reconcile TLB responses, SentUnit output, actual slice receipt and refill."""
    _match("SentUnit public/local TLB response count",
           (len(monitor.responses), len(monitor.consumed)),
           (len(monitor.requests), len(monitor.requests)))
    seen_pages = set()
    service = {}
    for (req, va), (rsp, fields), local in zip(
            monitor.requests, monitor.responses, monitor.consumed, strict=True):
        assert va in translations, ("SentUnit complete translation VA", va)
        page = va >> 12
        miss = int(page not in seen_pages)
        seen_pages.add(page)
        pa = 0 if miss else translations[va]
        _match("SentUnit TLB response ownership and timing", (rsp, fields),
               (req + 1, (pa, miss, 0, 0, 0, 0)))
        _match("SentUnit local TLB response ownership/PMP", local,
               (rsp + 1, va, pa, miss, 0))
        if not miss:
            service.setdefault(page, rsp + 1)
    _match("SentUnit translated all pages", set(service), {va >> 12 for va in translations})
    expected = set(translations.values())
    sent, routed, refills = {}, {}, {}
    page_of = {pa: va >> 12 for va, pa in translations.items()}
    for rows, receipts, to_slice in (
        (monitor.sent, sent, False), (monitor.routed, routed, True),
    ):
        for row in rows:
            edge, payload = row[0], row[-1]
            tag, index, va, source, encoding, need_t = payload
            pa = ((tag << 10) | index) << 6
            _match("SentUnit outgoing zero VA/source, request encoding and needT",
                   (va, source, encoding, need_t), (0, 0, 16, 0))
            assert pa in expected and pa not in receipts, ("SentUnit unique physical issue", pa)
            if to_slice:
                _match("SentUnit physical slice route", row[1], (pa >> 6) & 3)
            receipts[pa] = edge
    for edge, address, meta_valid, accessed, prefetch, source, retry in monitor.refills:
        if address in expected:
            assert address not in refills, ("SentUnit duplicate prefetch fill", address)
            _match("SentUnit prefetched metadata source and state",
                   (meta_valid, accessed, prefetch, source, retry), (1, 0, 1, 9, 0))
            refills[address] = edge
    for receipts in (sent, routed, refills):
        _match("SentUnit physical completion domain", set(receipts), expected)
    for pa in expected:
        assert service[page_of[pa]] < sent[pa] < routed[pa] < reads[pa].requested, (
            "SentUnit issued before valid translation or slice acceptance", pa)
        assert reads[pa].beats[-1] < refills[pa] and reads[pa].ack is not None, (
            "SentUnit missing fill or final CompAck", pa)


def check_mmio_ordered(a, d, local, allocations, states, chi, *, write, late, wait):
    """Two aligned 8-byte ordered NC accesses, with independently generated bytes.

    HN 2 services the registered routed MMIO address, with one live entry.
    Data-less AccessAck payload is immaterial; all applicable fields are checked.
    """
    wire = []
    required_a = []
    terminals = []
    retirements = []
    d_expected = []
    local_expected = {name: [] for name in local}
    for source, address in enumerate((0x80200000, 0x80200028)):
        edge = 1065 + 60 * source
        request_edge = edge + 2
        request_opcode = 28 if write else 4
        request_data = (0x8877665544332211 ^ source) if write else 0
        a_fields = (1 if write else 4, 3, source, address, 255, request_data, 0, 1, 1)
        required_a.append((edge, 1, (*a_fields, 0)))
        local_expected["req"].append((edge, 1, a_fields))
        local_expected["chi_tx_req"].append((
            edge + 1, 1, (0, request_opcode, 3, address, 1, 2, 0, 0, 1),
        ))
        req = (14 | (0x800 << 26) | (request_opcode << 62) | (3 << 69) |
               (address << 72) | (1 << 122) | (2 << 123) | (1 << 129))
        wire.append((request_edge, "tx_req", req))
        offset = address % 32
        segment = ((address % 64) // 32) * 2
        if write:
            # Bytes 32..63 use the second 256-bit beat, regardless of word-in-beat.
            dbid = 5 + source
            rsp = (2 << 15) | (0x800 << 26) | (5 << 38) | (dbid << 54)
            rsp_edge = request_edge + 8
            wire.append((rsp_edge, "rx_rsp", rsp))
            local_expected["chi_rx_rsp"].append((rsp_edge + 1, 1, (5, 2, 0, dbid)))
            data = request_data << (8 * offset)
            be = 255 << offset
            parity = _odd_byte_checks(data)
            dat = ((2 << 4) | (dbid << 26) | (3 << 49) | (segment << 77) |
                   (segment << 79) | (be << 98) | (data << 130) | (parity << 386))
            wire.append((request_edge + 11, "tx_dat", dat))
            local_expected["chi_tx_dat"].append((
                request_edge + 10, 1, (2, dbid, 0, segment, segment, be, parity, 0),
            ))
            first = request_edge + 11
            expected_read_data = None
            down = request_edge + 10
        else:
            receipt_edge = request_edge + (19 if late else 6)
            receipt = (2 << 15) | (0x800 << 26) | (8 << 38)
            wire.append((receipt_edge, "rx_rsp", receipt))
            local_expected["chi_rx_rsp"].append((receipt_edge + 1, 1, (8, 2, 0)))
            data = int.from_bytes(bytes((19 * b + 37) & 255
                                        for b in range(address - offset, address - offset + 32)), "little")
            parity = _odd_byte_checks(data)
            dat = ((2 << 15) | (0x800 << 26) | (2 << 38) | (4 << 49) | (2 << 55) |
                   (segment << 77) | (segment << 79) | (0xFFFFFFFF << 98) |
                   (data << 130) | (parity << 386))
            wire.append((request_edge + 10, "rx_dat", dat))
            local_expected["chi_rx_dat"].append((request_edge + 11, 1, (0, parity, 0)))
            first = request_edge + 12
            expected_read_data = int.from_bytes(bytes((19 * b + 37) & 255
                                                      for b in range(address, address + 8)), "little")
            down = max(receipt_edge + 1, request_edge + 11)
        last = 1084 if wait and source == 0 else first
        terminal = max(last, down)
        terminals.append((edge, terminal, down, first, last))
        retirements.append(terminal + 1)
        for stamp in range(first, last + 1):
            fields = (int(not write), 3, source, 0, 0, expected_read_data)
            local_expected["resp"].append((stamp, int(stamp == last), fields))
            d_expected.append((stamp, int(stamp == last), (*fields, 0, 0)))

    _match("MMIO public A fields/acceptance", a, required_a)
    _match("MMIO entry allocation", allocations, [(item[0], 0) for item in required_a])
    _match("MMIO CHI flit sequence, identity and data", chi, sorted(wire))

    def applicable(rows, *, response=False, receipt=False):
        result = []
        for edge, ready, fields in rows:
            if response and write:
                fields = (*fields[:5], None, *fields[6:])
            if receipt and not write:
                fields = fields[:3]  # ReadReceipt has no allocated DBID.
            result.append((edge, ready, fields))
        return result

    _match("MMIO public D field/handshake", applicable(d, response=True), d_expected)
    for name, expected in local_expected.items():
        _match(f"MMIO entry {name} payload and lifecycle",
               applicable(local[name], response=name == "resp", receipt=name == "chi_rx_rsp"),
               expected)
    initial_a = {item[0] for item in required_a}
    for edge, ready, receipt, waiting in states:
        if edge < 12:
            continue
        busy = any(start < edge <= terminal for start, terminal, *_ in terminals)
        _match("MMIO entry availability after all obligations", ready, int(not busy))
        # RSP is consumed at request_edge + 7 (+20 for late); entry state is
        # sampled before the updating clock, so waiting stays asserted through it.
        ack_pending = not write and any(start < edge <= (start + 22 if late else start + 9)
                                        for start in initial_a)
        _match("MMIO read receipt state", receipt, int(not ack_pending))
        _match("MMIO read receipt pending indication", waiting,
               int(ack_pending and any(start + 2 <= edge <= (start + 22 if late else start + 9)
                                       for start in initial_a)))
    assert retirements[0] < required_a[1][0], "MMIO entry reused before terminal"
    return terminals


def _check_mmio_read_request(row, slot, address, allow_retry=1, credit_type=0):
    expected = (14 | ((0x800 + slot) << 26) | (4 << 62) | (3 << 69) |
                (address << 72) | (allow_retry << 122) | (2 << 123) |
                (credit_type << 125) | (1 << 129))
    _match("MMIO ReadNoSnp wire identity, attributes and retry permission", row[2], expected)


def _check_mmio_read_return(receipt, data, slot, address, local):
    tid = 0x800 + slot
    _match("MMIO ReadReceipt response identity", receipt[2],
           (2 << 15) | (tid << 26) | (8 << 38))
    segment = 2 * ((address % 64) // 32)
    payload = mmio_memory_word(address - address % 32, 32)
    parity = _odd_byte_checks(payload)
    _match("MMIO CompData identity, data and integrity", data[2],
           (2 << 15) | (tid << 26) | (2 << 38) | (4 << 49) | (2 << 55) |
           (segment << 77) | (segment << 79) | (0xffffffff << 98) |
           (payload << 130) | (parity << 386))
    _match("MMIO local CompData consumption", local["chi_rx_dat"],
           [(data[0] + 1, 1, (0, parity, 0))])
    _match("MMIO local TXDAT absence", local["chi_tx_dat"], [])
    return data[0] + 2


def _check_mmio_entry_ready(states, start, terminal):
    assert states and states[-1][0] >= terminal + 16, "MMIO terminal quiet window"
    for edge, ready, *_ in states:
        if edge >= 12:
            _match(f"MMIO entry availability edge {edge}", ready, int(not start < edge <= terminal))


def check_mmio_retry(a, d, local, allocations, states, chi, consumed, pending, credit_type, *,
                     read=(1065, 0, 0, 0x80200000)):
    """Check one ordered 8B read, including its idempotent rejection and final delivery."""
    start, slot, source, address = read
    a_fields = (4, 3, source, address, 255, 0, 0, 1, 1)
    _match("MMIO retry public A acceptance", a, [(start, 1, (*a_fields, 0))])
    _match("MMIO retry entry allocation", allocations, [(start, slot)])
    _match("MMIO retry local A acceptance", local["req"], [(start, 1, a_fields)])
    _match("MMIO retry event sequence", [row[1] for row in chi],
           ["tx_req", "rx_rsp", "rx_rsp", "tx_req", "rx_rsp", "rx_dat"])
    first, ack, grant, reissue, receipt, data = chi
    _check_mmio_read_request(first, slot, address)
    _check_mmio_read_request(reissue, slot, address, allow_retry=0, credit_type=credit_type)
    endpoint = 14 | (2 << 15) | (credit_type << 66)
    _match("MMIO RetryAck identity/PCrdType", ack[2], endpoint | ((0x800 + slot) << 26) | (3 << 38))
    _match("MMIO PCrdGrant identity/PCrdType", grant[2], endpoint | (7 << 38))
    _match("MMIO PCrdGrant dequeue count", len(consumed), 1)
    consumed_edge, valid, src, kind, entry_grant = consumed[0]
    _match("MMIO PCrdGrant shared dequeue and entry grant",
           (valid, src, kind, entry_grant), (1, 2, credit_type, 1))
    assert start < first[0] < ack[0] < grant[0] < consumed_edge < reissue[0] < receipt[0] < data[0], (
        "MMIO retry prerequisites and normal completion order", chi, consumed)
    assert grant[0] - ack[0] >= 20, "MMIO retry wait window"
    _match("MMIO entry PCrd wait source and type", pending,
           [(edge, 2, credit_type) for edge in range(ack[0] + 2, consumed_edge + 1)])
    _match("MMIO local RetryAck and ReadReceipt processing",
           [(edge, ready, fields[:3]) for edge, ready, fields in local["chi_rx_rsp"]],
           [(ack[0] + 1, 1, (3, 2, 0)), (receipt[0] + 1, 1, (8, 2, 0))])
    _match("MMIO accepted local REQ identity and retry",
           [(edge, fields) for edge, ready, fields in local["chi_tx_req"] if ready],
           [(first[0] - 1, (slot, 4, 3, address, 1, 2, 0, 0, 1)),
            (reissue[0] - 1, (slot, 4, 3, address, 0, 2, credit_type, 0, 1))])
    assert all(not ack[0] < edge <= consumed_edge for edge, *_ in local["chi_tx_req"]), (
        "MMIO early local reissue offer", local["chi_tx_req"])
    delivery = _check_mmio_read_return(receipt, data, slot, address, local)
    d_fields = (1, 3, source, 0, 0, mmio_memory_word(address, 8))
    _match("MMIO unique retry public D", d, [(delivery, 1, (*d_fields, 0, 0))])
    _match("MMIO unique retry entry D", local["resp"], [(delivery, 1, d_fields)])
    _check_mmio_entry_ready(states, start, delivery)
    for edge, _, got_receipt, waiting in states:
        if edge >= 12:
            _match(f"MMIO read receipt state edge {edge}", got_receipt,
                   int(not start < edge <= receipt[0] + 1))
            _match(f"MMIO ordered read pending edge {edge}", waiting,
                   int(first[0] <= edge <= ack[0] + 1 or reissue[0] <= edge <= receipt[0] + 1))
    return delivery


def check_mmio_receipt_overlap(first, second, chi):
    """One late receipt holds entry 0 after D while the second A allocates entry 1."""
    address0, address1 = 0x80200000, 0x80200028
    start0, start1 = 1065, 1125
    a0 = (4, 3, 0, address0, 255, 0, 0, 1, 1)
    a1 = (4, 3, 1, address1, 255, 0, 0, 1, 1)
    _match("MMIO overlap A acceptance", first.a, [(start0, 1, (*a0, 0)), (start1, 1, (*a1, 0))])
    _match("MMIO overlap allocation", first.allocations, [(start0, 0), (start1, 1)])
    _match("MMIO overlap CHI sequence", [row[1] for row in chi],
           ["tx_req", "rx_dat", "rx_rsp", "tx_req", "rx_rsp", "rx_dat"])
    req0, data0, receipt0, req1, receipt1, data1 = chi
    _check_mmio_read_request(req0, 0, address0)
    _check_mmio_read_request(req1, 1, address1)
    delivery0 = _check_mmio_read_return(receipt0, data0, 0, address0, first.local)
    delivery1 = _check_mmio_read_return(receipt1, data1, 1, address1, second.local)
    assert start0 < req0[0] < data0[0] < delivery0 < start1 < receipt0[0] < req1[0], (
        "MMIO overlap sequencing", chi, delivery0)
    assert req1[0] < receipt1[0] < data1[0] < delivery1, "MMIO second read completion order"
    expected_d = []
    for slot, (entry, start, a_fields, request, receipt, delivery, address) in enumerate((
        (first, start0, a0, req0, receipt0, delivery0, address0),
        (second, start1, a1, req1, receipt1, delivery1, address1),
    )):
        local = entry.local
        _match("MMIO overlap local A", local["req"], [(start, 1, a_fields)])
        local_req = (slot, 4, 3, address, 1, 2, 0, 0, 1)
        accepted = request[0] - 1
        assert slot == 0 or accepted > receipt0[0] + 1, "MMIO local accept before old receipt"
        _match("MMIO overlap stable local request through its only acceptance",
               local["chi_tx_req"],
               [(edge, int(edge == accepted), local_req) for edge in range(start + 1, accepted + 1)])
        _match("MMIO overlap local ReadReceipt",
               [(edge, ready, fields[:3]) for edge, ready, fields in local["chi_rx_rsp"]],
               [(receipt[0] + 1, 1, (8, 2, 0))])
        _check_mmio_entry_ready(entry.states, start, max(delivery, receipt[0] + 1))
        d_fields = (1, 3, slot, 0, 0, mmio_memory_word(address, 8))
        _match("MMIO overlap local D", local["resp"], [(delivery, 1, d_fields)])
        expected_d.append((delivery, 1, (*d_fields, 0, 0)))
        for edge, _, got_receipt, waiting in entry.states:
            if edge >= 12:
                _match(f"MMIO overlap entry {slot} receipt edge {edge}", got_receipt,
                       int(not start < edge <= receipt[0] + 1))
                _match(f"MMIO overlap entry {slot} order edge {edge}", waiting,
                       int(request[0] <= edge <= receipt[0] + 1))
    _match("MMIO overlap public D identity and data", first.d, expected_d)
    return delivery0, delivery1


def check_mmio_three_reads(entries, public_a, chi, reads, *, early, retry_credit=None):
    """Reconcile three independent reads and actual bridge arbitration by identity."""
    a_fields = [(4, 3, source, address, 255, 0, 0, 1, 1)
                for _, _, source, address in reads]
    _match("MMIO three-read public A source and acceptance", public_a,
           [(read[0], 1, (*fields, 0)) for read, fields in zip(reads, a_fields)])
    _match("MMIO three-read actual allocation", entries[0].allocations,
           [(start, slot) for start, slot, _, _ in reads])
    _match("MMIO three-read flit count", len(chi), 3 * len(reads) + (3 if retry_credit is not None else 0))
    _match("MMIO three-read channel domain", {channel for _, channel, _ in chi},
           {"tx_req", "rx_rsp", "rx_dat"})

    reqs = [row for row in chi if row[1] == "tx_req"]
    if retry_credit is not None:
        _match("MMIO retry wire identity after two data reads", [row[2] >> 26 & 4095 for row in reqs],
               [0x800, 0x801, 0x802, 0x802])
        reqs = reqs[:3]
    _match("MMIO three-read request addresses", sorted(row[2] >> 72 & ((1 << 48) - 1) for row in reqs),
           sorted(read[3] for read in reads))
    request_by_address = {row[2] >> 72 & ((1 << 48) - 1): row for row in reqs}
    wire_order = sorted(reads, key=lambda read: request_by_address[read[3]][0])
    _match("MMIO three-read first request", wire_order[0], reads[0])

    per_slot = {slot: [] for slot in range(len(entries))}
    terminal_by_slot = {slot: [] for slot in range(len(entries))}
    expected_d, delivered = [], []
    previous_receipt = None
    for start, slot, source, address in wire_order:
        entry = entries[slot]
        request = request_by_address[address]
        accept = request[0] - 1
        assert accept > start, ("MMIO local A precedes CHI request", start, request)
        if previous_receipt is not None:
            assert accept > previous_receipt, ("MMIO local accept before prior receipt", accept, previous_receipt)

        if retry_credit is not None and slot == 2:
            consumed, pending = retry_credit
            # A prior CompData may follow this REQ. PCrdGrant has TxnID zero.
            exchange = [row for row in chi if (row[2] >> 26 & 4095) == 0x802
                        or (row[1] == "rx_rsp" and (row[2] >> 38 & 15) == 7)]
            end = check_mmio_retry(public_a[2:], entries[0].d[2:], entry.local,
                                   entries[0].allocations[2:], entry.states, exchange,
                                   consumed, pending, 10, read=reads[2])
            offers = entry.local["chi_tx_req"]
            _match("ordered blocked offer through initial acceptance",
                   [row for row in offers if row[0] <= accept],
                   [(edge, int(edge == accept), (slot, 4, 3, address, 1, 2, 0, 0, 1))
                    for edge in range(start + 1, accept + 1)])
            _match("one offer after credit", [row[0] for row in offers if row[0] > accept],
                   [exchange[3][0] - 1])
            expected_d.append((end, 1, (1, 3, source, 0, 0, mmio_memory_word(address, 8), 0, 0)))
            delivered.append((slot, source, accept, request[0], exchange[4][0] + 1, end))
            continue
        _check_mmio_read_request(request, slot, address)

        next_start = min((later for later, next_slot, _, _ in reads
                          if later > start and next_slot == slot), default=entry.states[-1][0] + 1)
        same_id = [row for row in chi if request[0] < row[0] < next_start
                   and (row[2] >> 26 & 0xfff) == 0x800 + slot]
        receipts = [row for row in same_id if row[1] == "rx_rsp"]
        data_rows = [row for row in same_id if row[1] == "rx_dat"]
        _match("MMIO unique ReadReceipt and CompData", (len(receipts), len(data_rows)), (1, 1))
        receipt, = receipts
        data, = data_rows
        if previous_receipt is None:
            assert data[0] < reads[1][0] < receipt[0], ("MMIO old ReadReceipt window", chi)
            third_start = reads[2][0]
            assert (third_start < receipt[0]) == early, ("MMIO third A relative to old receipt", third_start)
        previous_receipt = receipt[0] + 1

        local = {channel: [row for row in rows if start <= row[0] < next_start]
                 for channel, rows in entry.local.items()}
        per_slot[slot].append((start, next_start))
        _match("MMIO three-read local A", local["req"], [(start, 1, a_fields[reads.index(
            (start, slot, source, address))])])
        req_fields = (slot, 4, 3, address, 1, 2, 0, 0, 1)
        _match("MMIO three-read stable local request until unique fire", local["chi_tx_req"],
               [(edge, int(edge == accept), req_fields) for edge in range(start + 1, accept + 1)])
        _match("MMIO three-read local ReadReceipt",
               [(edge, ready, fields[:3]) for edge, ready, fields in local["chi_rx_rsp"]],
               [(previous_receipt, 1, (8, 2, 0))])
        d_edge = _check_mmio_read_return(receipt, data, slot, address, local)
        d_fields = (1, 3, source, 0, 0, mmio_memory_word(address, 8))
        _match("MMIO three-read local D", local["resp"], [(d_edge, 1, d_fields)])
        expected_d.append((d_edge, 1, (*d_fields, 0, 0)))
        terminal = max(d_edge, previous_receipt)
        terminal_by_slot[slot].append((start, terminal, request[0], previous_receipt))
        delivered.append((slot, source, accept, request[0], previous_receipt, d_edge))

    assert delivered[0][-1] < reads[1][0], "MMIO first D must precede second A"
    _match("MMIO three-read public D source and data", entries[0].d, sorted(expected_d))
    for slot, entry in enumerate(entries):
        if retry_credit is not None and slot == 2:
            continue
        assert entry.states[-1][0] >= max(row[-1] for row in delivered) + 16, "MMIO final quiet window"
        for rows in entry.local.values():
            assert all(any(start <= row[0] < stop for start, stop in per_slot[slot])
                       for row in rows), ("MMIO unsolicited local event", slot, rows)
        episodes = terminal_by_slot[slot]
        for edge, ready, receipt_done, waiting in entry.states:
            if edge >= 12:
                expected = (
                    int(not any(start < edge <= terminal for start, terminal, _, _ in episodes)),
                    int(not any(start < edge <= rsp for start, _, _, rsp in episodes)),
                    int(any(request <= edge <= rsp for _, _, request, rsp in episodes)),
                )
                _match(f"MMIO slot {slot} ready and receipt state at edge {edge}",
                       (ready, receipt_done, waiting), expected)
    return delivered


def check_mshr_capacity_states(samples, count):
    """Check reservation and retirement against the planned histories and frozen thresholds."""

    requests = mshr_capacity_requests(count)
    tag = MSHR_CAPACITY_BASE >> 18
    allocations = {req.accepted + 2: (req.slot, 1, req.set_index, req.tag)
                   for req in requests}
    allocations[1186] = (count, 2, 0, tag)
    admissions = {req.accepted: (req.set_index, req.tag, req.source) for req in requests}

    # Both the ingress pipe and the returning MSHR task can contribute.
    s2, s3 = {1185, 1205}, {1186}
    for req in requests:
        s2.update((req.accepted + 1, req.first_data + 5))
        s3.update((req.accepted + 2, req.first_data + 6))

    _match("MSHR sample window", [row.edge for row in samples], list(range(12, 1552)))
    peak = 0
    a_blocked, b_blocked = [], []
    for row in samples:
        edge = row.edge
        pipe = (int(edge in s2), int(edge in s3))
        expected_slots = [
            (req.slot, 1, req.set_index, req.tag, int(edge == req.first_data + 7),
             int(edge >= req.first_data + 2), int(edge >= req.first_data + 3))
            for req in requests if req.accepted + 3 <= edge <= req.first_data + 7
        ]
        if 1187 <= edge <= 1204:
            expected_slots.append((count, 2, 0, tag, int(edge == 1204), 1, 1))
        _match(f"MSHR pipeline at edge {edge}", row.pipeline, pipe)
        _match(f"MSHR live slot identity at edge {edge}", row.slots, tuple(expected_slots))
        _match(f"MSHR allocation slot at edge {edge}", row.allocation, allocations.get(edge))
        _match(f"MSHR A acceptance at edge {edge}", row.accepted_a, admissions.get(edge))
        snoop = (0, tag, MSHR_CAPACITY_SNOOP) if edge == 1184 else None
        _match(f"MSHR B acceptance at edge {edge}", row.accepted_b, snoop)
        load = len(expected_slots) + sum(pipe)
        _match(f"MSHR block A/B at edge {edge}", row.blocked, (int(load >= 15), int(load >= 16)))
        peak = max(peak, len(row.slots))
        if row.blocked[0]:
            a_blocked.append(edge)
        if row.blocked[1]:
            b_blocked.append(edge)
    _match("MSHR peak including the reserved snoop slot", peak, count + 1)
    _match("MSHR terminal live slots", samples[-1].slots, ())
    return peak, a_blocked, b_blocked


def check_mshr_capacity_traffic(tl, chi, count, *, setup_only=False):
    """Close each cold read and the single clean snoop on their real wires."""

    requests = mshr_capacity_requests(count)
    _match("MSHR capacity TL lanes", {row.lane for row in tl}, {0})
    tl_by_event = {(row.edge, row.channel): row for row in tl}
    chi_by_event = {(edge, channel): word for edge, channel, word in chi}
    _match("MSHR capacity unique TL events", len(tl_by_event), len(tl))
    _match("MSHR capacity unique CHI events", len(chi_by_event), len(chi))

    def take(mapping, edge, channel):
        key = edge, channel
        assert key in mapping, f"MSHR capacity missing event: {key}"
        return mapping.pop(key)

    for req in requests:
        accepted, refill = req.accepted, req.first_data
        a = take(tl_by_event, accepted, "a")
        _fields("MSHR capacity AcquireBlock NtoT", a, opcode=6, param=1, size=6,
                source=req.source, address=req.pa, corrupt=0, user_alias=0,
                user_reqSource=3, user_needHint=1, user_vaddr=req.pa >> 6)
        for edge in (refill + 7, refill + 8):
            check_grant(take(tl_by_event, edge, "d"), req, 0, 0, 0)
        _fields("MSHR capacity E sink", take(tl_by_event, refill + 11, "e"), sink=0)

        schedule = ((accepted + 5, "tx_req"), (refill, "rx_dat"),
                    (refill + 1, "rx_dat"), (refill + 4, "tx_rsp"))
        rows = [(edge, channel, take(chi_by_event, edge, channel)) for edge, channel in schedule]
        word = rows[0][2]
        _match("MSHR capacity CHI TxnID for live slot", _bits(word, 26, 12), req.slot)
        _match("MSHR capacity CHI route and request flags",
               _flit_fields(word, ((0, 4), (4, 11), (122, 1), (143, 1))), (14, 0, 1, 1))
        check_read_chi(rows, req, req.slot, (0, 0), unique=True)

    if not setup_only:
        _check_capacity_snoop(take, tl_by_event, chi_by_event)
    _match("MSHR capacity TL terminal obligations", tl_by_event, {})
    _match("MSHR capacity CHI terminal obligations", chi_by_event, {})


def _check_capacity_snoop(take, tl_by_event, chi_by_event):
    _fields("MSHR capacity B ProbeBlock toN", take(tl_by_event, 1188, "b"),
            opcode=6, param=2, address=MSHR_CAPACITY_BASE, data=0)
    _fields("MSHR capacity clean C ProbeAck", take(tl_by_event, 1202, "c"),
            opcode=4, param=1, source=81, size=6, address=MSHR_CAPACITY_BASE, corrupt=0)
    snoop = ((2 << 4) | (MSHR_CAPACITY_SNOOP << 15) | (7 << 50)
             | ((MSHR_CAPACITY_BASE >> 3) << 55) | (1 << 101))
    response = ((2 << 4) | (MSHR_CAPACITY_SNOOP << 26)
                | (1 << 38) | (MSHR_CAPACITY_SNOOP << 54))
    _match("MSHR capacity CHI SnpUnique", take(chi_by_event, 1182, "rx_snp"), snoop)
    _match("MSHR capacity CHI SnpResp_I", take(chi_by_event, 1208, "tx_rsp"), response)


def check_replacement_snoop(received, tasks, captures, window, terminal, case):
    """Compare the pre-edge replacement block, nested handoff and metadata update."""

    first, *_, refill = replacement_released_lines()
    same = case != "other"
    base = first.pa
    victim_tag = base >> 18
    arrival = 1330 if case == "later" else 1328
    delivery = 1333 if same else 1329
    set_index = 0 if same else 1
    snoop_address = base + 256 * set_index
    _match("replacement snoop input identity", received,
           [(arrival, 2, 0x633, 7, snoop_address >> 3, 1, 0)])
    _match("replacement snoop sample window", tuple(window), tuple(range(1328, 1337)))
    for edge, row in window.items():
        dirty = int(edge > 1328 and (edge < 1336 or not same))
        expected = {
            "live": (1,) + (0,) * 15, "set": 0, "reqTag": refill.pa >> 18,
            "metaTag": victim_tag, "meta_state": 3 * dirty, "meta_dirty": dirty, "dirHit": 0,
            "s_cmoresp": 1, "w_rprobeacklast": 1, "willFree": 0,
            "w_replResp": int(edge > 1328), "w_releaseack": int(edge == 1328),
            "queued": int(arrival < edge <= delivery), "invalidate_dirty": int(same and edge == 1335),
        }
        _match(f"replacement victim and queue state at edge {edge}",
               {key: row[key] for key in expected}, expected)
        if row["queued"]:
            # At 1329, the registered prior replacement response still reads 0.
            # The same-address request is blocked even with downstream ready high.
            blocked = same and not window[edge - 1]["w_replResp"]
            _match(f"replacement snoop task valid at edge {edge}", row["valid"], int(not blocked))
            _match(f"replacement snoop task ready at edge {edge}", row["ready"],
                   int(edge in (1329, 1333)))

    held = list(range(max(arrival + 1, 1330), delivery))
    _match("replacement snoop held and accepted edges",
           [(task[0], task[1]) for task in tasks], [(edge, 0) for edge in held] + [(delivery, 1)])
    for task in tasks:
        _match("replacement snoop task identity", task[2:7],
               (set_index, victim_tag, 0x633, 7, int(same)))
        if same:
            _match("replacement snoop dirty victim direction", task[7:], (1, 0, 1, 0))
    _match("replacement snoop RequestArb capture", captures, [(delivery + 1, 2, set_index, victim_tag, 7)])
    _match("replacement terminal MSHR slots", terminal, ())
    return delivery


def check_replacement_traffic(tl, chi, case):
    """Independently named bytes for all dirty fills and the single victim transfer."""

    lines = replacement_released_lines()
    first = lines[0]
    same = case != "other"
    _match("replacement TL lane", {event.lane for event in tl}, {0})
    _match("replacement TL sequence", "".join(row.channel for row in tl), "addeccd" * len(lines))
    chi_by_edge = {edge: (channel, word) for edge, channel, word in chi}
    _match("replacement CHI unique observed edges", len(chi_by_edge), len(chi))

    def expected_flit(edge, channel):
        assert edge in chi_by_edge, f"replacement missing {channel} flit at edge {edge}"
        actual, word = chi_by_edge.pop(edge)
        _match(f"replacement CHI channel at edge {edge}", actual, channel)
        return edge, channel, word

    for index, line in enumerate(lines):
        start = 1063 + 31 * index
        a, low, high, e, c0, c1, ack = tl[7 * index:7 * index + 7]
        _match("replacement dirty fill and release edges",
               [event.edge for event in (a, low, high, e, c0, c1, ack)],
               [start + offset for offset in (0, 18, 19, 22, 23, 24, 28)])
        _fields("replacement NtoT", a, opcode=6, param=1, size=6, source=64, address=line.pa,
                corrupt=0, user_alias=0, user_needHint=1, user_reqSource=3, user_vaddr=line.pa >> 6)
        for beat in (low, high):
            check_grant(beat, line, 0, 0, 0)
        _fields("replacement GrantAck", e, sink=0)
        for release, data in zip((c0, c1), line.data, strict=True):
            _fields("replacement ReleaseData TtoN", release, opcode=7, param=1, size=6,
                    source=81, address=line.pa, corrupt=0, data=data)
        _fields("replacement ReleaseAck", ack, opcode=6, source=81, denied=0, corrupt=0)
        rows = [expected_flit(start + offset, channel) for offset, channel in
                ((5, "tx_req"), (11, "rx_dat"), (12, "rx_dat"), (15, "tx_rsp"))]
        _match("replacement read TxnID", check_read_chi(rows, line, 0, (0, 0), unique=True), 0)

    wb = expected_flit(1334, "tx_req")
    req = wb[2]
    addr = _bits(req, 72, 48)
    assert addr in {line.pa for line in lines[:-1]}, "replacement victim must be an old dirty line"
    # This fixed replay also requires identity agreement with the snoop and
    # the actual metadata tag. It does not claim a replacement ordering rule.
    _match("replacement victim address for this history", addr, first.pa)
    _match("replacement WriteBackFull fields",
           _flit_fields(req, ((4, 11), (15, 11), (26, 12), (62, 7), (69, 3))),
           (0, 0, 0, 0x1B, 6))
    request = expected_flit(1329 if case == "later" else 1327, "rx_snp")
    snoop_data = ([expected_flit(1338, "tx_dat"), expected_flit(1339, "tx_dat")] if same
                  else [expected_flit(1333, "tx_rsp")])
    snoop_line = GetExpectation(first.pa if same else first.pa + 256, first.data)
    snoop = SnoopExpectation(7, 0, 0x633, 4 if same else 0, same)
    _check_nonforward_snoop([request, *snoop_data], snoop_line, snoop)
    _, _, dbid_response = expected_flit(1382, "rx_rsp")
    _match("replacement CompDBIDResp", dbid_response, (2 << 15) | (5 << 38) | (5 << 54))
    for index in range(2):
        _, _, word = expected_flit(1389 + index, "tx_dat")
        if same:
            empty = (2 << 4) | (5 << 26) | (2 << 49) | (2 * index << 79) | (_odd_byte_checks(0) << 386)
            _match("replacement CopyBack_I empty byte enables and data", word, empty)
        else:
            check_copyback_beat(word, 5, index, first.data[index])
    _match("replacement no unfinished or extra CHI events", chi_by_edge, {})
    return wb[0]


def check_probe_queue(tl, chi, requests, history, release):
    """Account for each clean line without assuming any B issue order."""
    probes = {}
    returned = {}
    for event in tl:
        pa = event.fields["address"]
        assert pa in requests and event.lane == 0
        if event.channel == "b":
            assert (not probes or event.edge >= release) and event.edge > requests[pa][0] and pa not in probes
            _fields("held Probe", event, opcode=6, param=2, data=0)
            probes[pa] = event.edge
        else:
            assert event.channel == "c" and pa in probes and pa not in returned
            assert event.edge > probes[pa]
            _fields("clean return", event, opcode=4, param=1, source=81, size=6, corrupt=0)
            returned[pa] = event.edge
    _match("all ProbeAcks", returned.keys(), requests.keys())
    _match("accepted unique snoops", [(edge, word) for edge, ch, word in chi if ch == "rx_snp"],
           [(edge, word) for edge, _, word in requests.values()])
    owed = {(2 << 4) | (uid << 26) | (1 << 38) | (uid << 54): returned[pa]
            for pa, (_, uid, _) in requests.items()}
    for edge, channel, word in chi:
        if channel != "rx_snp":
            assert channel == "tx_rsp" and word in owed and edge > owed.pop(word), (edge, channel, hex(word))
    assert not owed
    assert sum(row[-1] for row in history) == len(requests)
    fires = [(edge, valid, chosen, mask, pending) for edge, valid, ready, chosen, mask, pending, *_ in history
             if valid and ready]
    assert len(fires) == len(requests), fires
    contenders = [(edge, valid) for edge, valid, ready, _, _, _, *slots, credit in history
                  if valid.bit_count() >= 2 and not ready and all(slots)]
    if release == 1408:
        assert contenders, fires
        # The first six obligations have already entered SourceB. Of the
        # remaining three, the second selection leaves a single masked peer.
        first, second = fires[-2:]
        assert any(edge < first[0] and valid & first[1] == first[1]
                   for edge, valid in contenders), (contenders, fires)
        assert first[1].bit_count() == 2 and first[2].bit_count() == 1
        assert second[1] == first[1] ^ first[2] and second[1] & second[3] & second[4], fires
        assert second[2] == second[1]
    else:
        assert not contenders
