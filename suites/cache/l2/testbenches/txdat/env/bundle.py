"""Binding of the current public-9b0eeb0a5 TXDAT export.

The logical CHI opcode is seven bits and off is six bits. Only four and two
bits respectively are observable on DAT. dataSource is a 3-to-4 extension.
Consumer precision and absent denied/srcID/fwdNID/fwdTxnID/pCrdType paths
remain OPEN-DOMAIN-01 and OPEN-BIND-01. Missing pins are never synthesized.
"""

from dataclasses import dataclass
from types import MappingProxyType

from toffee import Bundle


def _widths(spec):
    return MappingProxyType({name: int(width) for name, width in
                             (field.split(':') for field in spec.split())})


TASK_WIDTHS = _widths('''
channel:3 txChannel:3 set:10 tag:30 off:6 alias:2 vaddr:44 isKeyword:1
opcode:4 param:3 size:3 sourceId:8 bufIdx:2 needProbeAckData:1 denied:1
corrupt:1 mshrTask:1 mshrId:8 aliasTask:1 useProbeData:1 mshrRetry:1
readProbeDataDown:1 fromL2pft:1 needHint:1 cdpPfDepth:2 dirty:1 way:3
meta_dirty:1 meta_state:2 meta_clients:1 meta_alias:2 meta_prefetch:1
meta_prefetchSrc:4 meta_accessed:1 meta_tagErr:1 meta_dataErr:1 meta_cdpPfDepth:2
metaWen:1 tagWen:1 dsWen:1 wayMask:8 replTask:1 cmoTask:1 cmoAll:1 reqSource:5
mergeA:1 aMergeTask_off:6 aMergeTask_alias:2 aMergeTask_vaddr:44
aMergeTask_isKeyword:1 aMergeTask_opcode:3 aMergeTask_param:3 aMergeTask_sourceId:8
aMergeTask_meta_dirty:1 aMergeTask_meta_state:2 aMergeTask_meta_clients:1
aMergeTask_meta_alias:2 aMergeTask_meta_prefetch:1 aMergeTask_meta_prefetchSrc:4
aMergeTask_meta_accessed:1 aMergeTask_meta_tagErr:1 aMergeTask_meta_dataErr:1
aMergeTask_meta_cdpPfDepth:2 snpHitRelease:1 snpHitReleaseToInval:1
snpHitReleaseToClean:1 snpHitReleaseWithData:1 snpHitReleaseIdx:8
snpHitReleaseMeta_dirty:1 snpHitReleaseMeta_state:2 snpHitReleaseMeta_clients:1
snpHitReleaseMeta_alias:2 snpHitReleaseMeta_prefetch:1 snpHitReleaseMeta_prefetchSrc:4
snpHitReleaseMeta_accessed:1 snpHitReleaseMeta_tagErr:1 snpHitReleaseMeta_dataErr:1
snpHitReleaseMeta_cdpPfDepth:2 tgtID:11 srcID:11 txnID:12 homeNID:11 dbID:12
fwdNID:11 fwdTxnID:12 chiOpcode:7 resp:3 fwdState:3 pCrdType:4 retToSrc:1
likelyshared:1 expCompAck:1 allowRetry:1 memAttr_allocate:1 memAttr_cacheable:1
memAttr_device:1 memAttr_ewa:1 traceTag:1
''')
DAT_WIDTHS = _widths('''
tgtID:11 txnID:12 homeNID:11 opcode:4 respErr:2 resp:3 dataSource:4 dbID:12
ccID:2 dataID:2 traceTag:1 be:32 data:256 dataCheck:32 poison:4
''')
STATUS_WIDTHS = _widths('valid:1 channel:3 txChannel:3 mshrTask:1')
CONTROL = MappingProxyType(dict(clock='clock', reset='reset', in_ready='io_in_ready',
                                in_valid='io_in_valid', block='io_in_bits_data_data',
                                out_ready='io_out_ready', out_valid='io_out_valid',
                                mshr_hint='io_toReqArb_blockMSHRReqEntrance',
                                sinkb_hint='io_toReqArb_blockSinkBReqEntrance'))
TASK = MappingProxyType({key: 'io_in_bits_task_' + key for key in TASK_WIDTHS})
DAT = MappingProxyType({key: 'io_out_bits_' + key for key in DAT_WIDTHS})
STATUS = tuple(MappingProxyType({key: f'io_pipeStatusVec_{lane}_' +
                                (key if key == 'valid' else 'bits_' + key)
                                for key in STATUS_WIDTHS}) for lane in range(1, 5))


@dataclass(frozen=True)
class Port:
    name: str
    direction: str
    width: int
    role: str


def _ports():
    for key, name in CONTROL.items():
        role = ('clock' if key == 'clock' else 'driver' if key in
                ('reset', 'in_valid', 'block', 'out_ready') else 'monitor')
        yield Port(name, 'output' if role == 'monitor' else 'input',
                   512 if key == 'block' else 1, role)
    for key, name in TASK.items():
        yield Port(name, 'input', TASK_WIDTHS[key], 'driver')
    for lane in STATUS:
        for key, name in lane.items():
            yield Port(name, 'input', STATUS_WIDTHS[key], 'driver')
    for key, name in DAT.items():
        yield Port(name, 'output', DAT_WIDTHS[key], 'monitor')


PORTS = tuple(_ports())
BY_NAME = MappingProxyType({port.name: port for port in PORTS})
if len(PORTS) != 138 or len(BY_NAME) != 138 or len(TASK) != 98:
    raise RuntimeError('invalid TXDAT binding table')
DRIVEN = tuple(port.name for port in PORTS if port.role == 'driver')


class BindingError(ValueError):
    """Missing or incompatible export or pin ownership."""


class TxdatBundle:
    """Case-local binding with a single claim registry per native DUT.

    XPort provides the exact flat inventory and XData provides type/width.
    Ownership distinguishes the backend clock from the single stimulus writer.
    Every mismatch is rejected before a Bundle is exposed.
    """

    @classmethod
    def connect(cls, dut):
        if getattr(dut, '_txdat_binding', None) is not None:
            raise BindingError('TXDAT DUT already has a binding/claim registry')
        binding = cls()
        binding._connect(dut)
        dut._txdat_binding = binding
        return binding

    def _connect(self, dut):
        actual = set(dut.xport.GetKeys())
        missing = BY_NAME.keys() - actual
        extra = actual - BY_NAME.keys()
        if missing or extra:
            raise BindingError(f'export mismatch: missing={sorted(missing)} extra={sorted(extra)}')
        pins = {}
        physical = {}
        for spec in PORTS:
            pin = getattr(dut, spec.name, None)
            if pin is None:
                raise BindingError(f'missing DUT field {spec.name}')
            try:
                registered = dut.xport.Get(spec.name)
            except Exception as error:
                raise BindingError(f'cannot resolve registered pin {spec.name}') from error
            for handle in (pin, registered):
                expected_dir = handle.In if spec.direction == 'input' else handle.Out
                width = handle.mWidth or 1
                if handle.mIOType != expected_dir or width != spec.width:
                    raise BindingError(
                        f'{spec.name}: expected {spec.direction}/{spec.width}, '
                        f'got direction={handle.mIOType}, width={width}'
                    )
            address = int(pin.this)
            prior = physical.get(address)
            if prior is not None:
                raise BindingError(f'duplicate physical pin {spec.name} aliases {prior}')
            physical[address] = spec.name
            pins[spec.name] = pin
        self._pins = Bundle(pins, path='txdat')
        self._claims = {}
        self._bound_dut = dut

    def claim(self, owner, names, *, role='driver'):
        names = tuple(names)
        if owner is None or role not in ('driver', 'clock') or len(names) != len(set(names)):
            raise BindingError('invalid owner, role or duplicate claim')
        for name in names:
            if name not in BY_NAME or BY_NAME[name].role != role:
                raise BindingError(f'{name}: cannot claim as {role}')
            if name in self._claims:
                raise BindingError(f'{name}: already claimed')
        self._claims.update(dict.fromkeys(names, owner))

    def write(self, owner, name, value):
        if owner is None or self._claims.get(name) is not owner or BY_NAME[name].role != 'driver':
            raise BindingError(f'{name}: write without stimulus ownership')
        if not isinstance(value, int) or not 0 <= value < 1 << BY_NAME[name].width:
            raise ValueError(f'{name}: out-of-range value {value!r}')
        self._pins[name].ImmSet(value)

    def driver_signals(self, owner, names):
        names = tuple(names)
        if owner is None or any(self._claims.get(name) is not owner or
                                BY_NAME[name].role != 'driver' for name in names):
            raise BindingError('driver signal lookup requires stimulus ownership')
        return tuple(self._pins[name] for name in names)

    def read(self, name):
        if name not in BY_NAME:
            raise BindingError(f'{name}: read requires a bound TXDAT pin')
        return int(self._pins[name].value)

    def close(self):
        self._claims.clear()
        if self._bound_dut._txdat_binding is self:
            del self._bound_dut._txdat_binding
