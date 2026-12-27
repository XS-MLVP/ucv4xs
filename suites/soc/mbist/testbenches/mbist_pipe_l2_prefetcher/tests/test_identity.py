"""Reconcile the registered static and live native DUT identities."""

import csv
import io
import json
import os
import re
from hashlib import sha256
from importlib import import_module
from inspect import getfile
from pathlib import Path

import pytest


from ucv.runtime import historical_path
from suites.soc.mbist import ROOT as SUITE_ROOT

DUT_KEY = "mbist_pipe_l2_prefetcher"
WORKSPACE = historical_path("mbist", DUT_KEY)
PROJECT = WORKSPACE / "ut_project"
BUILD_RECEIPT = "results/build-20261207T032225Z-c00eb3c3/build.json"
BINDING = "operator_inputs/mbist-prefetcher-current-binding.md"
RELEASE_RECORDS = "operator_inputs/parent-binding-20261215"
ASSIGNMENT = "inputs/context/assignment.md"
PORT_TABLE = "evidence/ports.csv"
LANE_FIELDS = (
    "addr", "addr_rd", "wdata", "wmask", "re", "we", "rdata", "ack",
    "selectedOH", "array",
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(data):
    return sha256(data).hexdigest()


def compare_fields(expected, observed, source):
    assert observed.keys() == expected.keys(), (
        f"{source} field set: missing={sorted(expected.keys() - observed.keys())}, "
        f"unexpected={sorted(observed.keys() - expected.keys())}"
    )
    for field, value in expected.items():
        actual = observed[field]
        assert actual == value, f"{field}: expected={value!r}, actual={actual!r} ({source})"


def required_match(pattern, text, source):
    match = re.search(pattern, text, flags=re.MULTILINE)
    assert match is not None, f"{source}: missing {pattern!r}"
    return match


def check_ports(rtl, top, table_data):
    header = required_match(
        rf"^\s*module\s+{re.escape(top)}\s*\(([^;]+)\);", rtl, "build RTL top"
    )[1]
    ports = {}
    for declaration in header.split(","):
        port = re.fullmatch(
            r"\s*(input|output)\s+(?:\[(\d+):(\d+)\]\s+)?(\w+)\s*", declaration
        )
        assert port is not None, f"Unsupported port declaration {declaration!r}"
        direction, msb, lsb, name = port.groups()
        assert name not in ports, f"Duplicate RTL port {name}"
        ports[name] = (direction, 1 if msb is None else abs(int(msb) - int(lsb)) + 1)

    rows = list(csv.DictReader(io.StringIO(table_data.decode("utf-8"))))
    expected = {row["name"]: (row["direction"], int(row["width"])) for row in rows}
    assert len(rows) == len(expected) == len(ports) == 183
    compare_fields(expected, ports, PORT_TABLE)
    return expected


def check_parent_binding(record, top, closure_hash, ports):
    source_hashes = dict(re.findall(
        r"^\| (\w+\.sv) \| [^|]+ \| ([0-9a-f]{64}) \|$", record, re.MULTILINE
    ))
    assert closure_hash == source_hashes[f"{top}.sv"], f"{BINDING}: leaf hash"
    instances = (
        ("L2Top.sv", "CoupledL2", "inner_l2cache"),
        ("CoupledL2.sv", "Prefetcher", "prefetcher"),
        ("Prefetcher.sv", top, "mbistPl"),
    )
    for filename, child, instance in instances:
        path = WORKSPACE / "operator_inputs" / filename
        data = path.read_bytes()
        assert digest(data) == source_hashes[filename], f"{path.name}: pinned SHA-256"
        pattern = rf"^[ \t]+{re.escape(child)}[ \t]+{instance}[ \t]*\("
        rtl = data.decode("utf-8")
        declaration = required_match(pattern, rtl, path.name)

    hierarchy = ".".join(instance for _, _, instance in instances)
    recorded_hierarchy = required_match(r"^\x60(inner_l2cache\.[\w.]+)\x60", record, BINDING)[1]
    assert hierarchy == recorded_hierarchy, BINDING
    connections = named_connections(rtl[declaration.end():], hierarchy)
    compare_fields(expected_parent_peers(ports), connections, f"{BINDING} / {hierarchy}")
    return hierarchy, connections


def named_connections(rtl, source):
    body, ending, _ = rtl.partition(");")
    assert ending, f"{source}: incomplete leaf instance"
    connections = {}
    for line in body.split(","):
        pair = re.fullmatch(r"\s*\.(\w+)\s*\(\s*(\w+)\s*\)\s*", line)
        assert pair is not None, f"{source}: unsupported connection {line!r}"
        port, peer = pair.groups()
        assert port not in connections, f"{source}: duplicate connection {port}"
        connections[port] = peer
    return connections


def expected_parent_peers(ports):
    expected = {"clock": "clock", "reset": "reset"}
    expected.update({port: "bd_" + port.removeprefix("mbist_")
                     for port in ports if port.startswith("mbist_")})
    for lane in range(17):
        bundle = "childBd" if lane == 0 else f"childBd_{lane}"
        for field in LANE_FIELDS:
            expected[f"toSRAM_{lane}_{field}"] = f"{bundle}_{field}"
    return expected


def check_registered_binding(mbist_pipe_l2_prefetcher_registered_native_dut):
    assignment = (WORKSPACE / ASSIGNMENT).read_text(encoding="utf-8")

    def assigned(label):
        return required_match(rf"^- {label}：(.+)$", assignment, ASSIGNMENT)[1]

    key = assigned("工作项键")
    suite, dut = key.removeprefix("dut:").split("/")
    top = assigned("当前 RTL top")
    baseline, config = assigned("当前基线").split(" / ")
    commit = assigned("XiangShan commit")
    module_id = assigned("模块 ID")
    provenance = read_json(WORKSPACE / "INPUT-PROVENANCE.json")
    source = f"inputs/rtl/{top}.sv"
    accepted_hash = provenance["rtl_sha256"][f"{top}.sv"]
    expected = dict(work_item=key, module_id=module_id, top=top, baseline=baseline,
                    config=config, commit=commit, closure_sha256=accepted_hash)

    context = read_json(WORKSPACE / "inputs/context/baseline.json")
    context_expected = dict(suite=suite, dut=dut, module_id=module_id, top=top,
                            baseline=baseline, commit=commit, closure_file_count=1)
    compare_fields(context_expected, {field: context[field] for field in context_expected},
                   "inputs/context/baseline.json")
    assert (provenance["baseline"], provenance["commit"]) == (baseline, commit)

    project_registration = read_json(PROJECT / "workspace.json")["duts"]
    assert tuple(project_registration) == (dut,)
    assert project_registration[dut]["testbench"] == dut
    assert project_registration[dut]["tests"] == ["tests"]
    inventory = read_json(PROJECT / "results/input_inventory.json")
    assert (inventory["dut"], inventory["tests"]) == (dut, ["tests"])
    assert inventory["rtl"] == {source: accepted_hash}
    assert inventory["rtl_paths"] == [source]

    # The root catalog also contains a historical binding. The current release
    # is represented by runtime configuration and the pinned parent observation.
    registry = read_json(WORKSPACE / "workspace.json")["duts"]
    assert read_json(WORKSPACE / "ucv.json")["duts"][dut]["top"] == top
    runtime = read_json(WORKSPACE / ".ucagent/runtime_config.json")
    recipe = runtime["runtime_options"]["ut_native_build_recipe"]
    assert runtime["OUT"] == PROJECT.name
    assert runtime["runtime_options"]["ut_rtl_dirs"] == [source]
    assert (recipe["source_file"], recipe["filelist"], recipe["rtl_defines"],
            recipe["include_dirs"], recipe["timing"]) == (source, [], [], [], False)

    build = read_json(PROJECT / BUILD_RECEIPT)
    assert build["ok"] and build["returncode"] == 0 and not build["source_changed"]
    build_options = {field: value for field, value in recipe.items() if field != "build_timeout"}
    compare_fields({**build_options, "export_name": dut}, build["options"], BUILD_RECEIPT)
    assert build["top"] == top
    assert build["input_targets"] == {source: source}
    assert build["inputs"] == {source: accepted_hash}
    assert not build["generated_inputs"] and not build["include_directories"]
    assert build["package"] == f"dut/{dut}"
    package = PROJECT / build["package"]
    rtl = (WORKSPACE / recipe["source_file"]).read_bytes()
    assert (package / f"{top}.sv").read_bytes() == rtl
    compare_fields(build["package_files"],
                   {name: digest((package / name).read_bytes())
                    for name in build["package_files"]}, BUILD_RECEIPT)

    record = (WORKSPACE / BINDING).read_text(encoding="utf-8")
    binding_scope = required_match(
        r"^Scope: (\S+) / (\S+); XiangShan\n\x60([0-9a-f]{40})\x60\.", record, BINDING
    )
    observed = dict(work_item=f"dut:{context['suite']}/{runtime['DUT']}",
                    module_id=registry[runtime["DUT"]]["module_id"], top=recipe["top"],
                    baseline=binding_scope[1], config=binding_scope[2],
                    commit=binding_scope[3], closure_sha256=digest(rtl))
    compare_fields(expected, observed, f"{ASSIGNMENT} / {BINDING} / {BUILD_RECEIPT}")

    accepted = WORKSPACE / "inputs/rtl2spec"
    validation = read_json(accepted / "validation.json")
    assert validation["signature"] == provenance["validation_signature"]
    table = (accepted / PORT_TABLE).read_bytes()
    assert digest(table) == validation["artifact_sha256"][PORT_TABLE]
    ports = check_ports(rtl.decode("utf-8"), top, table)
    hierarchy, connections = check_parent_binding(record, top, accepted_hash, ports)

    # Validate the actual loaded class and source before recording static completion.
    native_class = type(mbist_pipe_l2_prefetcher_registered_native_dut)
    assert dut == DUT_KEY
    package = (SUITE_ROOT / "dut" / dut).resolve()
    current = read_json(package.parent / "build.json")
    closure = read_json(SUITE_ROOT / "rtl" / dut / "source.json")
    assert current["smoke"] == "PASS"
    assert current["top"] == closure["top"] == top
    assert current["baseline"]["commit"] == closure["baseline"]["commit"]
    assert current["baseline"]["name"] == "public-9b0eeb0a5"
    assert current["baseline"]["design"]["config"] == config
    assert current["cache_key"] == closure["cache_key"] == package.parent.name
    actual_rtl = (package / f"{top}.sv").read_bytes()
    assert current["rtl"] == closure["files"] == {f"{top}.sv": digest(actual_rtl)}
    # Only the generated CIRCT version banner may change between these releases.
    assert all(data.startswith(b"// Generated by CIRCT firtool-") for data in (actual_rtl, rtl))
    assert actual_rtl.split(b"\n", 1)[1] == rtl.split(b"\n", 1)[1]
    check_ports(actual_rtl.decode(), top, table)
    assert native_class.__name__ == "DUT" + current["export_name"]
    assert Path(getfile(native_class)).resolve() == (package / "__init__.py").resolve()
    assert mbist_pipe_l2_prefetcher_registered_native_dut.GetSimulator() == "verilator"
    return expected, ports, hierarchy, connections, build


@pytest.mark.scenario("IDENTITY-BINDING")
def test_registered_dut_identity_binding(mbist_pipe_l2_prefetcher_registered_native_dut):
    """Settle the static binding before any DUT stimulus."""
    expected, ports, hierarchy, _, build = check_registered_binding(mbist_pipe_l2_prefetcher_registered_native_dut)
    rtl = (WORKSPACE / build["options"]["source_file"]).read_bytes()
    wrong_hash = digest(rtl + b"\n")
    for field, changed_value in (("baseline", "public-e716c7658"),
                                 ("closure_sha256", wrong_hash)):
        control = {**expected, field: changed_value}
        with pytest.raises(AssertionError, match=rf"^{field}: expected=") as rejected:
            compare_fields(expected, control, f"{ASSIGNMENT} / {BINDING} / {BUILD_RECEIPT}")
        print(f"same-top control rejected: {rejected.value}")

    print(f"CP-IDENTITY static completion: {expected}, "
          f"{len(ports)} declared ports under {hierarchy}, "
          "zero clock edges and zero commands")


def check_release_chain(identity, build):
    records = WORKSPACE / RELEASE_RECORDS
    binding = read_json(records / "binding.json")
    context = read_json(WORKSPACE / "inputs/context/baseline.json")
    compare_fields(context, binding["baseline"], RELEASE_RECORDS)
    files = ("source.json", "BUILD-PARAMETERS.json")
    promised = {entry["name"]: entry["sha256"] for entry in binding["files"]}
    compare_fields(promised, {name: digest((records / name).read_bytes()) for name in files},
                   RELEASE_RECORDS)
    closure, release = (read_json(records / name) for name in files)
    leaf = identity["top"] + ".sv"
    expected_files = {leaf: identity["closure_sha256"]}
    compare_fields(expected_files, binding["verified_closure"], "binding.json / verified_closure")
    compare_fields(expected_files, closure["files"], "source.json / files")
    compare_fields({f"inputs/rtl/{leaf}": expected_files[leaf]}, build["inputs"], BUILD_RECEIPT)
    assert closure["key"] == context["dut"] and closure["top"] == context["top"]
    assert closure["cache_key"] == context["closure_cache_key"]
    assert closure["export_name"] == read_json(WORKSPACE / "ucv.json")["duts"][context["dut"]]["export_name"]

    baseline = closure["baseline"]
    assert baseline["name"] == identity["baseline"]
    assert baseline["commit"] == release["source"]["commit"] == identity["commit"]
    assert baseline["repository"] == release["source"]["repository"]
    assert baseline["patches"] == release["source"]["patches"]
    assert len(baseline["recursive_submodules"]) == release["source"]["recursive_submodules"]
    assert closure["origin"]["kind"] == "release"
    assert closure["origin"]["release"]["package"] == release["package"]
    assert Path(closure["source"]).parent.name == release["package"]
    assert baseline["design"]["config"] == identity["config"]
    compare_fields(baseline["design"], release["design"], "release design")
    compare_fields(baseline["design"],
                   {key: release["generation"][key] for key in baseline["design"]},
                   "release generation")
    compare_fields(baseline["tools"], {key: release["tools"][key] for key in baseline["tools"]},
                   "release tooling")
    assert baseline["firtool_options"] == release["generation"]["firtool_options"]
    assert release["generation"]["target"] == "systemverilog"
    assert release["generation"]["split_verilog"] is True


def check_mapped_library(path, maps):
    stat = path.stat()
    # Linux maps identifies the file actually mapped in this pytest process.
    device = (os.major(stat.st_dev), os.minor(stat.st_dev))
    mappings = []
    for line in maps.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) == 6 and fields[-1] == str(path):
            mappings.append(fields)
    assert mappings, f"{path.name}: library missing from the runtime mappings"
    for _, _, _, mapped_device, inode, _ in mappings:
        assert tuple(int(part, 16) for part in mapped_device.split(":")) == device
        assert int(inode) == stat.st_ino, f"{path.name}: runtime mapping inode differs"


def check_loaded_export(dut, build, top):
    package = (SUITE_ROOT / "dut" / DUT_KEY).resolve()
    current = read_json(package.parent / "build.json")
    assert current["top"] == build["top"] == top
    export_name = current["export_name"]
    extension = import_module(f"{type(dut).__module__}._UT_{export_name}")
    expected_extension = package / f"_UT_{export_name}.so"
    assert Path(extension.__file__).resolve() == expected_extension
    signal_config = package / f"{export_name}.xscfg"
    from ..env.monitor import loaded_signal_config
    assert loaded_signal_config(dut) == signal_config

    simulator = package / f"libUT{export_name}.so"
    maps = Path("/proc/self/maps").read_text(encoding="utf-8")
    for path in (expected_extension, simulator, signal_config):
        assert digest(path.read_bytes()) == current["outputs"][path.name], path.name
    for library in (expected_extension, simulator):
        check_mapped_library(library, maps)

    wrapper = package / f"{export_name}_top.sv"
    rtl = wrapper.read_text(encoding="utf-8")
    instance = required_match(rf"^\s*{re.escape(top)}\s+{re.escape(top)}\s*\(", rtl, wrapper.name)
    return named_connections(rtl[instance.end():], wrapper.name)


@pytest.mark.scenario("IDENTITY-NATIVE")
def test_loaded_native_identity(mbist_pipe_l2_prefetcher_registered_native_dut, mbist_pipe_l2_prefetcher_identity_observer):
    """Check the release-to-runtime chain and qualify one zero-edge sample."""
    identity, ports, hierarchy, parent_peers, build = check_registered_binding(mbist_pipe_l2_prefetcher_registered_native_dut)
    check_release_chain(identity, build)
    export = check_loaded_export(mbist_pipe_l2_prefetcher_registered_native_dut, build, identity["top"])
    compare_fields({name: name for name in ports}, export, "exported leaf connections")

    layout, values = mbist_pipe_l2_prefetcher_identity_observer.capture_native_identity()
    compare_fields(ports, layout, "loaded XPort name, direction and width")
    observed_peers = {name: parent_peers[leaf] for leaf, name in export.items() if name in layout}
    expected_peers = expected_parent_peers(ports)
    compare_fields(expected_peers, observed_peers, hierarchy)
    # Each fully compared lane has exactly one return-data link to its peer.
    lane_peers = {peer.removesuffix("_rdata") for name, peer in observed_peers.items()
                  if name.startswith("toSRAM_") and name.endswith("_rdata")}

    # Keep shape and cardinality intact while injecting a different physical peer.
    name = "toSRAM_16_rdata"
    wrong_peer = {**observed_peers, name: observed_peers["toSRAM_15_rdata"]}
    with pytest.raises(AssertionError, match=rf"^{name}: expected=") as rejected:
        compare_fields(expected_peers, wrong_peer, hierarchy)
    print(f"wrong native peer control rejected: {rejected.value}")

    # The count alone cannot detect an incorrect exported width.
    wrong_width = {**layout, name: ("input", layout[name][1] - 1)}
    with pytest.raises(AssertionError, match=rf"^{name}: expected=") as rejected:
        compare_fields(ports, wrong_width, "loaded XPort name, direction and width")
    print(f"wrong native width control rejected: {rejected.value}")

    for name, value in values.items():
        assert 0 <= value < (1 << ports[name][1]), f"{name}: native read outside declared width"
    stable_layout, stable_values = mbist_pipe_l2_prefetcher_identity_observer.capture_native_identity()
    compare_fields(layout, stable_layout, "second zero-edge native inventory")
    compare_fields(values, stable_values, "second zero-edge native read")
    completion = mbist_pipe_l2_prefetcher_identity_observer.finish()
    assert (completion.observations, completion.rising_edges) == (0, 0)
    mbist_pipe_l2_prefetcher_identity_observer.record_checked_identity(layout, lane_peers)
    print(f"CP-IDENTITY native completion: {identity}, "
          f"{len(layout)} live ports and {len(lane_peers)} mapped peers, "
          "two stable reads, one qualified sample, zero clock edges and zero pin writes")
