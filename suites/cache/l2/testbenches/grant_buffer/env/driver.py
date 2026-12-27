"""Drive one explicit upstream intent, with exclusive claims on public inputs."""

from suites.cache.l2.testbenches.grant_buffer.transactions import Opcode

from .bundle import PORTS


def encode_task(task):
    """Translate an authorized MainPipe transaction to the leaf projection."""
    pins = {
        "task_valid": task is not None,
        "task_data": 0,
        "task_channel": 0,
        "task_set": 0,
        "task_tag": 0,
        "task_opcode": 0,
        "task_param": 0,
        "task_size": 0,
        "task_sourceId": 0,
        "task_isKeyword": 0,
        "task_denied": 0,
        "task_corrupt": 0,
        "task_fromL2pft": 0,
        "task_cmoTask": 0,
        "task_reqSource": 0,
        "task_mergeA": 0,
        "task_aMergeTask_opcode": 0,
        "task_aMergeTask_param": 0,
        "task_aMergeTask_sourceId": 0,
        "task_aMergeTask_isKeyword": 0,
    }
    if task is None:
        return pins
    base = task.response
    pins.update(
        task_data=task.line,
        task_channel=4 if base.opcode == Opcode.RELEASE_ACK else 1,
        task_set=task.address.set_index,
        task_tag=task.address.tag,
        task_opcode=base.opcode,
        task_param=base.param,
        task_size=6,
        task_sourceId=base.source,
        task_isKeyword=base.keyword,
        task_denied=task.denied,
        task_corrupt=task.corrupt,
        task_fromL2pft=task.from_local_prefetch,
        task_cmoTask=base.opcode == Opcode.CBO_ACK,
        task_reqSource=task.req_source,
    )
    if task.merge is not None:
        pins.update(
            task_mergeA=1, task_aMergeTask_opcode=task.merge.opcode,
            task_aMergeTask_param=task.merge.param,
            task_aMergeTask_sourceId=task.merge.source,
            task_aMergeTask_isKeyword=task.merge.keyword,
        )
    return pins


class GrantBufferDriver:
    """A single writer owns each role and updates all intents before settling."""

    def __init__(self, bundle):
        self._mainpipe = bundle.claim("mainpipe", *encode_task(None))
        self._tilelink = bundle.claim("tilelink", "d_ready", "e_valid", "e_sink")
        self._prefetch = bundle.claim("prefetch", "h_ready")
        self._reqarb = bundle.claim("reqarb", *(
            field for field, port in PORTS.items() if port.owner == "reqarb"
        ))
        self._reset = bundle.claim("reset", "reset")

    def drive(self, intent):
        self._mainpipe.write(encode_task(intent.task))
        self._tilelink.write({
            "d_ready": intent.d_ready, "e_valid": intent.ack is not None,
            "e_sink": 0 if intent.ack is None else intent.ack.token.sink,
        })
        self._prefetch.write({"h_ready": intent.h_ready})
        query_and_pipe = {"query_set": intent.query.set_index, "query_tag": intent.query.tag}
        for index, pipe in enumerate(intent.pipes, 1):
            query_and_pipe[f"pipe_{index}_valid"] = pipe.valid
            query_and_pipe[f"pipe_{index}_channel"] = pipe.channel
        self._reqarb.write(query_and_pipe)

    def reset(self, active):
        self._reset.write({"reset": active})
