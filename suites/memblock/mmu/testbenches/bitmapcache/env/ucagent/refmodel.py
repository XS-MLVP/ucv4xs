"""Independent reference models and cycle helpers for BitmapCache scenarios.

The models are derived from ``BitmapCache/component_spec.md`` only.  They do
not read DUT internals; every expected value is computed from the legal input
history and the documented storage/tree/packing rules.
"""

MASK25 = (1 << 25) - 1
MASK44 = (1 << 44) - 1
MASK64 = (1 << 64) - 1
MASK20 = (1 << 20) - 1


def make_tag(tag25, group=0, byte_sel=0, low3=0):
    """Build a 36-bit tag: [35:11]=tag25, [10:6]=group, [5:3]=byte, [2:0]=low3."""
    return (
        ((tag25 & MASK25) << 11)
        | ((group & 0x1F) << 6)
        | ((byte_sel & 0x7) << 3)
        | (low3 & 0x7)
    )


def tag25_of(tag36):
    return (tag36 >> 11) & MASK25


def group_of(tag36):
    return (tag36 >> 6) & 0x1F


def byte_sel_of(tag36):
    return (tag36 >> 3) & 0x7


def update_tree(tree, way):
    """Three-bit replacement tree update after allocating/replacing ``way``."""
    pair = (way >> 1) & 1
    lane = way & 1
    bit2 = 1 - pair
    bit1 = (1 - lane) if pair else ((tree >> 1) & 1)
    bit0 = (1 - lane) if not pair else (tree & 1)
    return (bit2 << 2) | (bit1 << 1) | bit0


def victim_from_tree(tree):
    """Victim lane selected by a three-bit tree: bit2 pair, bit0 low, bit1 high."""
    bit2 = (tree >> 2) & 1
    bit1 = (tree >> 1) & 1
    bit0 = tree & 1
    return (bit2 << 1) | (bit1 if bit2 else bit0)


COVERAGE = None


class RefCache:
    """Independent 32x4 valid/tag/data table plus three-bit replacement trees."""

    def __init__(self, cov=None):
        self.cov = cov if cov is not None else COVERAGE
        self._fill_serial = 0
        self.valid = [[0] * 4 for _ in range(32)]
        self.tag = [[0] * 4 for _ in range(32)]
        self.data = [[0] * 4 for _ in range(32)]
        self.tree = [0] * 32

    def reset(self):
        """Async reset clears valid bits and trees, retaining array data."""
        self.valid = [[0] * 4 for _ in range(32)]
        self.tree = [0] * 32

    def bclear(self):
        """Clear-table zeroes every valid bit while retaining trees and data."""
        self.valid = [[0] * 4 for _ in range(32)]

    def alloc_lane(self, group):
        for lane in range(4):
            if not self.valid[group][lane]:
                return lane
        return victim_from_tree(self.tree[group])

    def _fill_context(self, g):
        valid_count = sum(self.valid[g])
        group_state = 0 if valid_count == 0 else (2 if valid_count == 4 else 1)
        other_groups = any(
            any(self.valid[other]) for other in range(32) if other != g
        )
        return group_state, other_groups

    def _record_fill(self, group, lane, group_state, other_groups, *,
                     mask_kind, onehot_index, bcv_effect,
                     same_edge_priority=False, record_rights=True):
        if self.cov is None:
            return
        self.cov.record(
            "fill.alloc",
            group_state=group_state,
            alloc_way=lane,
            mask_kind=mask_kind,
            onehot_index=onehot_index,
            bcv_effect=bcv_effect,
            group_relation=1 if other_groups else 0,
        )
        aspect = self._fill_serial % 3
        self._fill_serial += 1
        victim_fields = (
            {
                "victim_way": lane,
                "tree_root_select": 0 if lane < 2 else 1,
                "tree_leaf_select": 0 if lane < 2 else 1,
            }
            if group_state == 2
            else {}
        )
        self.cov.record(
            "fill.tree",
            tree_update=aspect,
            same_edge_priority=0 if same_edge_priority else -1,
            **victim_fields,
        )

    def fill(self, tag36, data64, *, same_edge_priority=False):
        """Apply one legal fill edge and return the written lane."""
        g = group_of(tag36)
        group_state, other_groups = self._fill_context(g)
        lane = self.alloc_lane(g)
        prior_valid = sum(self.valid[g])
        self.valid[g][lane] = 1
        self.tag[g][lane] = tag25_of(tag36)
        self.data[g][lane] = data64 & MASK64
        self.tree[g] = update_tree(self.tree[g], lane)
        self._record_fill(
            g, lane, group_state, other_groups,
            mask_kind=1,
            onehot_index=lane,
            bcv_effect=1 if prior_valid else 0,
            same_edge_priority=same_edge_priority,
        )
        return lane

    def fill_blocked(self, tag36, data64):
        """Metadata-only fill: bcv/tree update but physical write is blocked."""
        g = group_of(tag36)
        group_state, other_groups = self._fill_context(g)
        lane = self.alloc_lane(g)
        prior_valid = sum(self.valid[g])
        self.valid[g][lane] = 1
        self.tree[g] = update_tree(self.tree[g], lane)
        self._record_fill(
            g, lane, group_state, other_groups,
            mask_kind=0,
            onehot_index=-1,
            bcv_effect=1 if prior_valid else 0,
        )
        return lane

    def bclear_fill(self, tag36, data64):
        """BCLEAR and fill on the same edge: clear wins bcv, write/tree still apply."""
        g = group_of(tag36)
        group_state, other_groups = self._fill_context(g)
        lane = self.alloc_lane(g)
        self.tag[g][lane] = tag25_of(tag36)
        self.data[g][lane] = data64 & MASK64
        self.tree[g] = update_tree(self.tree[g], lane)
        self.bclear()
        self._record_fill(
            g, lane, group_state, other_groups,
            mask_kind=1,
            onehot_index=lane,
            bcv_effect=-1,
        )
        return lane

    def hit_update(self, group, way):
        self.tree[group] = update_tree(self.tree[group], way)

    def hit_lane(self, tag36):
        g = group_of(tag36)
        t = tag25_of(tag36)
        for lane in range(4):
            if self.valid[g][lane] and self.tag[g][lane] == t:
                return lane
        return None

    def lookup(self, tag36):
        """Return ``(hit, cfs, matching_lane)`` for a query tag."""
        g = group_of(tag36)
        lane = self.hit_lane(tag36)
        if lane is not None:
            data = self.data[g][lane]
            hit = 1
        else:
            data = self.data[g][3]
            hit = 0
        cfs = (data >> (8 * byte_sel_of(tag36))) & 0xFF
        return hit, cfs, lane

    def expected_reply(self, order, tag36):
        hit, cfs, _ = self.lookup(tag36)
        return (hit, cfs, order)

    def pack_lane(self, group, lane):
        """Return (low_slice_word45, high_slice_word45) for one lane."""
        d = self.data[group][lane]
        t = self.tag[group][lane]
        low45 = ((d & MASK44) << 1) | 1
        high45 = ((t & MASK25) << 20) | ((d >> 44) & MASK20)
        return low45, high45

    def expected_bist_word(self, group, slice_idx):
        """Expected 90-bit raw slice word at ``group`` for slice 0..3."""
        if slice_idx == 0:
            return (self.pack_lane(group, 1)[0] << 45) | self.pack_lane(group, 0)[0]
        if slice_idx == 1:
            return (self.pack_lane(group, 1)[1] << 45) | self.pack_lane(group, 0)[1]
        if slice_idx == 2:
            return (self.pack_lane(group, 3)[0] << 45) | self.pack_lane(group, 2)[0]
        if slice_idx == 3:
            return (self.pack_lane(group, 3)[1] << 45) | self.pack_lane(group, 2)[1]
        raise ValueError(slice_idx)


BIST_PORT_MAP = {
    "array": "boreChildrenBd_bore_array",
    "all_": "boreChildrenBd_bore_all",
    "req": "boreChildrenBd_bore_req",
    "writeen": "boreChildrenBd_bore_writeen",
    "be": "boreChildrenBd_bore_be",
    "addr": "boreChildrenBd_bore_addr",
    "indata": "boreChildrenBd_bore_indata",
    "readen": "boreChildrenBd_bore_readen",
    "addr_rd": "boreChildrenBd_bore_addr_rd",
}
BIST_PORTS = tuple(BIST_PORT_MAP.values())


def bist_inputs(**kwargs):
    """Build a complete bist input mapping with unspecified ports driven low."""
    values = {port: 0 for port in BIST_PORTS}
    for key, value in kwargs.items():
        values[BIST_PORT_MAP[key]] = value
    return values


async def idle_cycles(env, cycles=1):
    snaps = []
    for _ in range(cycles):
        snaps.append(await env.cycle())
    return snaps


async def query_once(env, order, tag, *, timeout=12):
    """Present one query, wait for its handshake and consume its first reply."""
    env.set_inputs(
        io_req_valid=1,
        io_req_bits_order=order,
        io_req_bits_tag=tag,
        io_refill_valid=0,
    )
    accepted = None
    for _ in range(timeout):
        snap = await env.cycle()
        if snap.io_req_ready:
            accepted = snap
            break
    assert accepted is not None, f"query order={order:#x} tag={tag:#x} not accepted"
    env.set_inputs(io_req_valid=0, io_resp_ready=1)
    for _ in range(timeout):
        snap = await env.cycle()
        if snap.io_resp_valid:
            env.set_inputs(io_resp_ready=0)
            return snap
    raise AssertionError(f"no reply for query order={order:#x} tag={tag:#x}")


async def bist_write_raw(env, array_id, addr_rd, indata, *, be=3, all_=0, cg=1):
    """Issue one bist write command and return the ack snapshot of the write edge."""
    env.set_inputs(
        cg_bore_cgen=cg,
        **bist_inputs(
            array=array_id,
            all_=all_,
            req=1,
            writeen=1,
            be=be,
            addr_rd=addr_rd,
            indata=indata,
        ),
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=array_id,
            all_=all_,
            req=0,
            writeen=0,
            be=be,
            addr_rd=addr_rd,
            indata=indata,
        )
    )
    ack_snap = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    await env.cycle()
    return ack_snap


async def bist_read_raw(env, array_id, addr_rd, *, all_=0, cg=1):
    """Issue one bist read and return ``(ack_snapshot, readback_snapshot)``."""
    env.set_inputs(
        cg_bore_cgen=cg,
        **bist_inputs(
            array=array_id,
            all_=all_,
            req=1,
            readen=1,
            addr_rd=addr_rd,
        ),
    )
    await env.cycle()
    env.set_inputs(
        **bist_inputs(
            array=array_id,
            all_=all_,
            req=0,
            readen=0,
            addr_rd=addr_rd,
        )
    )
    ack_snap = await env.cycle()
    await env.cycle()
    snap = await env.cycle()
    env.set_inputs(cg_bore_cgen=0, **bist_inputs())
    return ack_snap, snap


async def read_slices(env, group):
    """Read back the four raw 90-bit slice words at cache group ``group``."""
    words = []
    for array_id in (0x28, 0x29, 0x2A, 0x2B):
        _, snap = await bist_read_raw(env, array_id, group)
        words.append(snap.bore_outdata)
    return words


async def fill_group_full(env, ref, group, base_tag, base_data):
    """Fill all four lanes of a group with distinct known entries."""
    tags = []
    for lane in range(4):
        tag = make_tag(base_tag + lane, group)
        data = (base_data + lane * 0x0101010101010101) & MASK64
        await env.fill(tag, data)
        ref.fill(tag, data)
        tags.append(tag)
    return tags
