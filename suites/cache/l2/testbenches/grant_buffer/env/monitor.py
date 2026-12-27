"""Sample observed pin values without driving or consulting the model."""

from dataclasses import dataclass

from suites.cache.l2.testbenches.grant_buffer.transactions import SLOT_COUNT, DFields, Observation, SlotState

from .bundle import PORTS


@dataclass(frozen=True)
class Sample:
    observation: Observation
    task_values: tuple[tuple[str, int], ...]
    query: tuple[int, int]
    pipes: tuple[tuple[bool, int], ...]
    reset: bool


class GrantBufferMonitor:
    """Capture all channels before the work edge, plus settled status after it."""

    def __init__(self, bundle):
        self._read = bundle.read
        self._task_fields = tuple(field for field in PORTS if field.startswith("task_"))

    def slots(self):
        read = self._read
        return tuple(
            SlotState(bool(read(f"slot_{index}_valid")), read(f"slot_{index}_set"),
                      read(f"slot_{index}_tag"))
            for index in range(SLOT_COUNT)
        )

    def capture(self, cycle):
        read = self._read
        d = None
        if read("d_valid"):
            d = DFields(
                opcode=read("d_opcode"), param=read("d_param"), source=read("d_source"),
                sink=read("d_sink"), denied=bool(read("d_denied")), keyword=bool(read("d_keyword")),
                data=read("d_data"), corrupt=bool(read("d_corrupt")),
            )
        observation = Observation(
            cycle=cycle, d_ready=bool(read("d_ready")), d=d,
            h_ready=bool(read("h_ready")), h_valid=bool(read("h_valid")),
            e_valid=bool(read("e_valid")), e_sink=read("e_sink"), slots=self.slots(),
            feedback=tuple(bool(read(f"block_{kind}")) for kind in ("A", "B", "C", "MSHR")),
        )
        return Sample(
            observation, tuple((name, read(name)) for name in self._task_fields),
            (read("query_set"), read("query_tag")),
            tuple((bool(read(f"pipe_{i}_valid")), read(f"pipe_{i}_channel"))
                  for i in range(1, 5)),
            bool(read("reset")),
        )
