"""Decode pinned parent input-only projections into ordinary transactions."""

import ast
import hashlib
import json
from dataclasses import fields
from pathlib import Path

from ucv.runtime import historical_path

from suites.cache.l2.testbenches.request_buffer.coverage import Feedback, PipelineTask
from suites.cache.l2.testbenches.request_buffer.transactions import Request, Window
from .bundle import PORTS
from .driver import FEEDBACK_FIELDS, encode_window


_HISTORIES = {
    "269-dut-95": (
        "9c2b033f093b02afcda2508687a37304c1ae495d033bd12eb161e752d705cf47",
        "1c43c311d49bda5e0f89f412ad4ecf559fd57ce0c41a7503a565520985440c4d",
    ),
    "271-dut-0": (
        "ed3fb7cb31829a9c25ebbd5d37f056c1894f4e40ba37dac071c27b9cef538a73",
        "7c48df8d54a4870827ffcbf2def0758a45044c8a1f404fb9298772e0a15bac6f",
    ),
    "269-dut-96": (
        "fde076dd3590cb6505b50e97d0b6095fefa36a69e0571c2925a09681b56d6549",
        "e9a376243e120f9a6cff380b49627154cd4c328ac1cb15924e10206f56f7fd40",
    ),
}
_HISTORY_DIR = (historical_path("l2", "request_buffer") / "operator_inputs"
                / "request-buffer-slot-history-20261224")
_PARENT_CASES = {
    "269": "f9f56b4ae7edcabb4989f20e0bcda73961f3bc01bf2c8291fe8dd63ae71f6011",
    "271": "29874b73e15de170a6d84eba56050bc82ab1fbf759138453708025a53e0923a6",
}
_PARENT_NODES = {
    "269-dut-95": ("269", "test_request_buffer_fourth_slot[short]"),
    "271-dut-0": ("271", "test_request_buffer_fourth_slot_short_allocation"),
    "269-dut-96": ("269", "test_request_buffer_fourth_slot[long]"),
}
_INPUTS = {name: width for name, (width, writable) in PORTS.items()
           if writable and name not in {"clock", "io_in_bits_isKeyword"}}


def _feedback(image, index):
    prefix = f"io_mshrInfo_{index}_"
    values = {attr: image[prefix + "bits_" + word] for word, attr in FEEDBACK_FIELDS.items()}
    for field in fields(Feedback):
        if field.name in values and field.type is bool:
            values[field.name] = bool(values[field.name])
    return Feedback(valid=bool(image[prefix + "valid"]), **values)


def _window(image):
    payload = Request(**{field.name: image["io_in_bits_" + field.name]
                         for field in fields(Request)})
    in_valid = image["io_in_valid"]
    s1_valid = image["io_s1Entrance_valid"]
    s1 = image["io_s1Entrance_bits_set"]
    prefix = "io_taskFromArb_s2_"
    s2_valid = image[prefix + "valid"]
    s2 = PipelineTask(image[prefix + "bits_set"], image[prefix + "bits_channel"],
                      bool(image[prefix + "bits_mshrTask"]))
    return Window(
        request=payload if in_valid else None,
        ready=bool(image["io_out_ready"]),
        feedback=tuple(_feedback(image, i) for i in range(16)),
        blocks=tuple(bool(image[f"io_mainPipeBlock_{i}"]) for i in range(2)),
        pipes=tuple(bool(image[f"io_pipeStatusVec_{i}_valid"]) for i in range(2)),
        s1=s1 if s1_valid else None,
        s2=s2 if s2_valid else None,
        reset=bool(image["reset"]),
        idle_payload=None if in_valid else payload,
        idle_s1_set=0 if s1_valid else s1,
        idle_s2=PipelineTask(0, 0, False) if s2_valid else s2,
    )


def parent_windows(name):
    """Restore 1,400 windows, retaining payloads even while valid is low."""
    expected_sha, source_sha = _HISTORIES[name]
    data = (_HISTORY_DIR / f"{name}.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError(f"input projection changed: {name}")
    projection = json.loads(data)
    if (projection["source_sha"] != source_sha or projection["length"] != 1400
            or len(_INPUTS) != 251):
        raise ValueError(f"unexpected projection binding: {name}")
    changes = {}
    for when, delta in projection["changes"].items():
        index = int(when)
        if str(index) != when or not 0 <= index < projection["length"]:
            raise ValueError(f"invalid projection edge: {name} {when}")
        for pin, value in delta.items():
            if pin not in _INPUTS or type(value) is not int or not 0 <= value < 1 << _INPUTS[pin]:
                raise ValueError(f"invalid projection input: {name} {when} {pin}")
        changes[index] = delta
    if set(changes.get(0, ())) != _INPUTS.keys():
        raise ValueError(f"incomplete initial 251-input image: {name}")

    # The older 251-input captures predate the keyword hint. Replay them
    # with the hint deasserted and verify the entire expanded pin image.
    image = {"io_in_bits_isKeyword": 0}
    for index in range(projection["length"]):
        if index in changes:
            image.update(changes[index])
        window = _window(image)
        if encode_window(window) != image:
            raise AssertionError(f"projection round-trip differs: {name} edge {index}")
        yield index, window


def parent_transaction_history(name):
    """Return only the A, ordinary TXREQ and supplied DAT history for replay."""
    order, node = _PARENT_NODES[name]
    data = (_HISTORY_DIR / f"{order}-cases.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != _PARENT_CASES[order]:
        raise ValueError(f"parent case record changed: {name}")
    case = json.loads(data)["cases"][f"tests/test_same_set_replay.py::{node}"]
    sections = case["phases"]["call"]["captured_diagnostics"]["sections"]
    prefix = "RequestBuffer events: "
    lines = [line[len(prefix):] for section in sections for line in section["text"].splitlines()
             if line.startswith(prefix)]
    if len(lines) != 1:
        raise ValueError(f"missing unique parent transaction trace: {name}")
    events = ast.literal_eval(lines[0])
    return tuple(event for event in events if event[1] in ("A", "REQ", "DAT"))
