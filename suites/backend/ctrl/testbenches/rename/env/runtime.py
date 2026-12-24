"""Native-runtime bootstrap for the Rename Toffee UT environment.

Why this exists
---------------
The already verified native package `dut/Rename` was built by the Nix
toolchain recorded in its own ELF `RUNPATH` (glibc 2.44 + gcc 16 libstdc++).
The Python interpreter that UCAgent uses for pytest is a manylinux build whose
process already loaded the FHS compatibility glibc 2.38 from `/lib`.  A single
process cannot satisfy `GLIBC_ABI_GNU2_TLS` from the older libc, so importing
`dut.Rename` in that process fails with::

    ImportError: /lib/libstdc++.so.6: version 'GLIBCXX_3.4.32' not found

The native artifacts themselves are correct; only the process start-up library
path is wrong.  `ensure_native_loader()` re-executes the *same* interpreter
(`sys.executable`) through the loader and `RUNPATH` that the DUT already
declares, before any test imports the native package.  No framework file,
runtime configuration, or build artifact is modified.

The function is idempotent and deliberately conservative:

* it does nothing when the native library already loads;
* it re-executes at most once per process tree (marker environment variable);
* it only reacts to GLIBC/loader errors, never to genuine link/symbol errors
  inside the DUT, so real build problems stay visible;
* if no compatible loader is present it returns and lets the natural
  ImportError surface with its original message.
"""

from __future__ import annotations

import ctypes
import os
import struct
import sys

MARKER = "TOFFEE_UT_NATIVE_LOADER_ACTIVE"
_DUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dut", "Rename")
_NATIVE_LIBS = ("_UT_Rename.so", "libUTRename.so")
_LOADER_ERROR_TOKENS = ("GLIBC", "GLIBCXX", "libc.so", "libstdc++", "cannot open shared object")


def _elf_runpath(path):
    """Return the ELF RUNPATH/RPATH entries of *path* (best effort, no tools)."""
    try:
        with open(path, "rb") as handle:
            data = handle.read()
        if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
            return []
        shoff = struct.unpack_from("<Q", data, 0x28)[0]
        shentsize = struct.unpack_from("<H", data, 0x3A)[0]
        shnum = struct.unpack_from("<H", data, 0x3C)[0]
        sections = []
        for index in range(shnum):
            base = shoff + index * shentsize
            sh_type = struct.unpack_from("<I", data, base + 0x04)[0]
            sh_offset = struct.unpack_from("<Q", data, base + 0x18)[0]
            sh_size = struct.unpack_from("<Q", data, base + 0x20)[0]
            sh_link = struct.unpack_from("<I", data, base + 0x28)[0]
            sections.append((sh_type, sh_offset, sh_size, sh_link))
        for sh_type, sh_offset, sh_size, sh_link in sections:
            if sh_type != 6:  # SHT_DYNAMIC
                continue
            _, str_off, _, _ = sections[sh_link]
            entries = []
            for off in range(sh_offset, sh_offset + sh_size, 16):
                tag, val = struct.unpack_from("<qQ", data, off)
                if tag == 0:  # DT_NULL
                    break
                if tag in (15, 29):  # DT_RPATH / DT_RUNPATH
                    end = data.index(b"\x00", str_off + val)
                    value = data[str_off + val:end].decode("utf-8", "replace")
                    entries.extend(part for part in value.split(":") if part)
            if entries:
                return entries
    except (OSError, struct.error, ValueError):
        return []
    return []


def _expand(entry, directory):
    entry = entry.replace("$ORIGIN", directory)
    entry = entry.replace("$" + "{ORIGIN}", directory)
    return entry


def _native_search_dirs():
    dirs = []
    for name in _NATIVE_LIBS:
        path = os.path.join(_DUT_DIR, name)
        if not os.path.exists(path):
            continue
        for entry in _elf_runpath(path):
            candidate = _expand(entry, os.path.dirname(path))
            if os.path.isdir(candidate) and candidate not in dirs:
                dirs.append(candidate)
    return dirs


def _find_loader(search_dirs):
    for directory in search_dirs:
        parent = os.path.dirname(directory)
        for candidate in (
            os.path.join(directory, "ld-linux-x86-64.so.2"),
            os.path.join(parent, "lib", "ld-linux-x86-64.so.2"),
            os.path.join(parent, "lib64", "ld-linux-x86-64.so.2"),
        ):
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
    return None


def _library_path(search_dirs):
    parts = list(search_dirs)
    existing = os.environ.get("LD_LIBRARY_PATH")
    if existing:
        parts.extend(p for p in existing.split(":") if p)
    return ":".join(dict.fromkeys(p for p in parts if p))


def ensure_native_loader():
    """Re-execute pytest through the DUT's declared loader when needed."""
    if os.environ.get(MARKER) == "1":
        return False
    native = os.path.join(_DUT_DIR, "_UT_Rename.so")
    if not os.path.exists(native):
        return False
    try:
        ctypes.CDLL(native, mode=os.RTLD_NOW | os.RTLD_LOCAL)
        return False
    except OSError as exc:
        message = str(exc)
        if not any(token in message for token in _LOADER_ERROR_TOKENS):
            return False
    search_dirs = _native_search_dirs()
    loader = _find_loader(search_dirs)
    if loader is None:
        return False
    library_path = _library_path(search_dirs)
    original = getattr(sys, "orig_argv", None)
    if original and original[0] == sys.executable:
        arguments = list(original[1:])
    else:
        arguments = ["-m", "pytest", *sys.argv[1:]]
    environment = dict(os.environ)
    environment[MARKER] = "1"
    environment["LD_LIBRARY_PATH"] = library_path
    os.execve(loader, [loader, "--library-path", library_path, sys.executable, *arguments], environment)
    return True
