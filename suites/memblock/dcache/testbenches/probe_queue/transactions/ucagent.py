"""Validated transaction values for the ProbeQueue public environment API."""

from dataclasses import dataclass


def _require_int(name, value, bits):
    if type(value) is not int:
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    if not 0 <= value < (1 << bits):
        raise ValueError(f"{name} out of {bits}-bit range: {value!r}")


@dataclass(frozen=True)
class ProbeRequest:
    """One legal probe request accepted on the B channel."""

    param: int
    address: int
    data: int

    def __post_init__(self):
        _require_int("param", self.param, 2)
        _require_int("address", self.address, 48)
        _require_int("data", self.data, 256)

    @property
    def alias(self):
        return (self.data >> 1) & 0x3

    @property
    def need_data(self):
        return self.data & 0x1


@dataclass(frozen=True)
class EvictRequest:
    """One legal local tag or data eviction request."""

    kind: str
    addr: int
    vaddr: int
    way_en: int
    clean_only: int = 0
    probe: int = 0
    probe_id: int = 0

    def __post_init__(self):
        if self.kind not in ("tag", "data"):
            raise ValueError(f"evict kind must be 'tag' or 'data': {self.kind!r}")
        _require_int("addr", self.addr, 48)
        _require_int("vaddr", self.vaddr, 50)
        _require_int("way_en", self.way_en, 4)
        _require_int("clean_only", self.clean_only, 1)
        _require_int("probe", self.probe, 1)
        _require_int("probe_id", self.probe_id, 3)


@dataclass(frozen=True)
class PipeResponse:
    """One MainPipe response identified by its low three bits."""

    response_id: int
    replay: int = 0

    def __post_init__(self):
        _require_int("response_id", self.response_id, 3)
        _require_int("replay", self.replay, 1)


@dataclass(frozen=True)
class MainPipeRequest:
    """Decoded observed MainPipe request snapshot."""

    local_evict: int
    local_evict_tag: int
    local_evict_clean_only: int
    local_evict_way_en: int
    probe_param: int
    probe_need_data: int
    cmd: int
    vaddr: int
    addr: int
    request_id: int

    @classmethod
    def from_output(cls, snapshot):
        return cls(
            local_evict=snapshot.output("pipe_req_local_evict"),
            local_evict_tag=snapshot.output("pipe_req_local_evict_tag"),
            local_evict_clean_only=snapshot.output("pipe_req_local_evict_clean_only"),
            local_evict_way_en=snapshot.output("pipe_req_local_evict_way_en"),
            probe_param=snapshot.output("pipe_req_probe_param"),
            probe_need_data=snapshot.output("pipe_req_probe_need_data"),
            cmd=snapshot.output("pipe_req_cmd"),
            vaddr=snapshot.output("pipe_req_vaddr"),
            addr=snapshot.output("pipe_req_addr"),
            request_id=snapshot.output("pipe_req_id"),
        )
