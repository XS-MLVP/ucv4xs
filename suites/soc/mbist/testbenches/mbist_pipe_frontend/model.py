from dataclasses import replace

from .transactions import Child, Command, Observation, Returns, TARGETS


def route(command, target):
    enabled = command.broadcast or command.array in target.arrays
    select = (enabled or not command.request) if target.direct else command.broadcast
    return Child(
        command.array % (1 << target.array_bits) if enabled or target.direct else 0,
        int(command.request), int(select), int(enabled and command.read), int(enabled and command.write),
        command.address % (1 << target.address_bits) if enabled else 0,
        command.read_address % (1 << target.address_bits) if enabled else 0,
        command.mask % (1 << target.mask_bits), command.data % (1 << target.data_bits),
    )


class Distribution:
    def __init__(self):
        self.command = Command()
        self.pipeline_data = None

    def reset_controls(self):
        self.command = Command()

    def advance(self, incoming: Command, returns: Returns):
        old = self.command
        self.command = replace(old, request=incoming.request)
        if not (incoming.broadcast or (incoming.request and incoming.array < 246)):
            return
        self.pipeline_data = next((value for target, value in zip(TARGETS, returns.data, strict=True)
                                   if not target.direct and old.array in target.arrays), 0)
        if incoming.read or incoming.write:
            self.command = incoming
        else:
            self.command = replace(incoming, address=old.address, read_address=old.read_address,
                                   data=old.data, mask=old.mask)

    def observe(self, returns: Returns) -> Observation:
        command = self.command
        direct = next((value for target, value in zip(TARGETS, returns.data, strict=True)
                       if target.direct and command.array in target.arrays), 0)
        data = None if self.pipeline_data is None else self.pipeline_data | direct
        ack = int(command.request and bool(returns.acknowledgements))
        return Observation(ack, data, tuple(route(command, target) for target in TARGETS))
