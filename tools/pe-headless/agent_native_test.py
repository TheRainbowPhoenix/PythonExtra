#!/usr/bin/env python3
"""Exercise a downloaded native binary and record agent-readable evidence.

No GUI or external Python dependencies. The full host uses the real shared
memory protocol; the small host uses PEDRAW1. Finite, trusted fixture only.
"""
import argparse
from collections import Counter
import hashlib
import json
import mmap
import os
from pathlib import Path
import struct
import subprocess
import time

SIZE = 1048576
PIXELS = 320 * 528
VRAM = 4096
EVENTS = VRAM + PIXELS * 2
GRAPHICS = {1: "dclear", 2: "drect", 3: "dpixel", 4: "dtext", 9: "dupdate"}
EXPECTED = ["dclear", "drect", "dpixel", "dtext", "dupdate"] * 3
FIXTURE = '''import gc, gint, json, struct, time
assert struct.calcsize("P") == 4
instrument = hasattr(gint, "host_checkpoint")
def metric(phase, **data):
    data["phase"] = phase
    print("PE_METRIC " + json.dumps(data))
metric("capabilities", pointer_bytes=struct.calcsize("P"), instrument=instrument)
if instrument:
    gint.host_publish()
    start = time.ticks_us()
    gint.host_advance(5000)
    assert time.ticks_diff(time.ticks_us(), start) == 5000
else:
    gint.trace_reset()
    gint.trace_touch(1, 160, 400)
event = gint.pollevent()
assert (event.type, event.x, event.y) == (1, 160, 400)
gc.collect()
metric("before", heap_alloc=gc.mem_alloc(), heap_free=gc.mem_free())
with open("fixture.dat", "wb") as file:
    file.write(b"PythonExtra")
with open("fixture.dat", "rb") as file:
    assert file.read() == b"PythonExtra"
checksum = 0
for i in range(1000):
    checksum += i*i
assert checksum == 332833500
for i in range(3):
    gint.dclear(gint.C_WHITE)
    gint.drect(10+i, 20, 40+i, 50, gint.C_BLUE)
    gint.dpixel(4, 4, gint.C_RED)
    gint.dtext(10, 60, gint.C_BLACK, "PythonExtra")
    gint.dupdate()
if instrument:
    assert gint.dgetpixel(12, 20) == gint.C_BLUE
    assert gint.dgetpixel(4, 4) == gint.C_RED
    assert gint.dgetpixel(0, 0) == gint.C_WHITE
    gint.host_checkpoint(42, 3)
else:
    assert gint.trace_stats()[0] == 3
gc.collect()
metric("after", heap_alloc=gc.mem_alloc(), heap_free=gc.mem_free(), checksum=332833500)
'''


def get(memory, word):
    return struct.unpack_from("<I", memory, word*4)[0]


def put(memory, word, value):
    struct.pack_into("<I", memory, word*4, value)


def read_small(path):
    record = struct.Struct("<QIIiiii")
    with path.open("rb") as f:
        assert f.read(8) == b"PEDRAW1\n"
        records = f.read()
    assert len(records) % record.size == 0
    events = [{"method": GRAPHICS.get(kind, str(kind)), "stamp_ns": stamp,
               "duration_ns": duration, "args": list(args)}
              for stamp, kind, duration, *args in record.iter_unpack(records)]
    assert [event["method"] for event in events] == EXPECTED, events
    return events


def ring(memory, control, offset, capacity):
    write, read, drops = struct.unpack_from("<III", memory, control)
    assert write-read <= capacity and not drops, (control, write, read, drops)
    records = []
    for i in range(read, write):
        base = offset + (i % capacity) * 256
        stamp, kind, value, extra = struct.unpack_from("<QIii", memory, base)
        label = bytes(memory[base+20:base+256]).split(b"\0", 1)[0].decode("utf-8", "replace")
        records.append(dict(stamp_us=stamp, kind=kind, value=value, extra=extra, label=label))
    return records


def wait_for(process, predicate, deadline, label):
    while not predicate():
        if process.poll() is not None:
            raise RuntimeError(f"guest exited before {label}: {process.returncode}")
        if time.monotonic() >= deadline:
            raise TimeoutError(label)
        time.sleep(0.005)


def write_preview(out, frame):
    # RGB565 little-endian wire pixels -> lossless expanded RGB8 PPM.
    rgb = bytearray()
    for (p,) in struct.iter_unpack("<H", frame):
        rgb.extend(((p >> 11)*255//31, ((p >> 5) & 63)*255//63, (p & 31)*255//31))
    (out / "screen.ppm").write_bytes(b"P6\n320 528\n255\n" + rgb)


def instrument_run(exe, script, out, env, stdout, stderr, timeout, report):
    path = out / "screen.mmap"
    with path.open("w+b") as f:
        f.truncate(SIZE)
        with mmap.mmap(f.fileno(), SIZE, access=mmap.ACCESS_WRITE) as memory:
            put(memory, 0, 0x50454931)
            put(memory, 1, 1)
            put(memory, 17, 0x100 | 1)  # graphics trace + virtual clock
            put(memory, 32, os.getpid())
            struct.pack_into("<IIIIii", memory, EVENTS, 0, 0, 1, 0, 160, 400)
            put(memory, 12, 1)
            env["PE_MAP"] = str(path)
            process = subprocess.Popen([str(exe), str(script)], cwd=out, env=env,
                                       stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
            deadline = time.monotonic() + timeout
            try:
                wait_for(process, lambda: get(memory, 6) == 2, deadline, "checkpoint")
                assert get(memory, 9) == 1 and get(memory, 8) == 3
                assert get(memory, 29) == 2
                assert struct.unpack_from("<ii", memory, 512) == (42, 3)
                assert get(memory, 13) == 1, "input ring was not consumed"
                assert not get(memory, 7) & 1, "unstable framebuffer sequence"
                put(memory, 19, 1)
                wait_for(process, lambda: get(memory, 20) == 1, deadline, "GC acknowledgement")
                report["checkpoint"] = {"state": [42, 3], "gc_ack": 1, "input_consumed": 1,
                                        "heap_alloc": get(memory, 21), "heap_free": get(memory, 22)}
                put(memory, 15, 1)
                report["exit_code"] = process.wait(timeout=max(0.1, deadline-time.monotonic()))
                assert report["exit_code"] == 0, report
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=5)
            assert get(memory, 6) == 3, "guest did not close mapping"
            assert (get(memory, 2), get(memory, 3), get(memory, 4)) == (320, 528, 565)
            events = ring(memory, 1024, 400000, 1024)
            storage = ring(memory, 1240, 664000, 512)
            graphics = []
            for event in events:
                if 41 <= event["kind"] <= 55:
                    method, *stack = event["label"].split("\n")
                    assert stack and "|" in stack[0], event
                    assert event["stamp_us"] > 0 and 0 <= event["value"] < 10000000
                    graphics.append(dict(method=method, duration_ns=event["value"]*1000,
                                         stamp_ns=event["stamp_us"]*1000, stack=stack))
            assert [e["method"] for e in graphics] == EXPECTED, graphics
            assert {6, 7, 8, 9}.issubset({e["kind"] for e in storage}), "storage tracing missing"
            assert {10, 11}.issubset({e["kind"] for e in events}), "VM frame tracing missing"
            frame = bytes(memory[VRAM:VRAM+PIXELS*2])
            assert struct.unpack_from("<H", frame, 2*(20*320+12))[0] == 31
            assert struct.unpack_from("<H", frame, 2*(4*320+4))[0] == 0xf800
            assert struct.unpack_from("<H", frame, 0)[0] == 0xffff
            (out / "screen.rgb565").write_bytes(frame)
            write_preview(out, frame)
            (out / "storage.json").write_text(json.dumps(storage, indent=2), encoding="utf-8")
            (out / "vm-trace.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
            report.update(framebuffer_sha256=hashlib.sha256(frame).hexdigest(),
                          frames=get(memory, 8), vm_events=len(events), storage_events=len(storage),
                          pixel_writes=get(memory, 24) | (get(memory, 25) << 32))
            return graphics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path)
    parser.add_argument("--variant", choices=("headless", "instrument"), required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=30)
    a = parser.parse_args()
    exe, out = a.exe.resolve(strict=True), a.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    script = out / "fixture.py"
    script.write_text(FIXTURE, encoding="utf-8", newline="\n")
    env = dict(os.environ)
    for k in ("PE_MAP", "PE_DRAW_TRACE", "PE_RUN_EVENT", "PE_READY_EVENT"):
        env.pop(k, None)
    report = {"schema": 1, "os": os.name, "variant": a.variant,
              "binary_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
              "fixture_sha256": hashlib.sha256(script.read_bytes()).hexdigest(),
              "status": "error", "exit_code": None}
    start = time.monotonic_ns()
    try:
        with (out / "stdout.txt").open("wb") as stdout, (out / "stderr.txt").open("wb") as stderr:
            if a.variant == "instrument":
                events = instrument_run(exe, script, out, env, stdout, stderr, a.timeout, report)
            else:
                trace = out / "graphics.draw"
                env["PE_DRAW_TRACE"] = str(trace)
                result = subprocess.run([str(exe), str(script)], cwd=out, env=env,
                                        stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                        timeout=a.timeout)
                report["exit_code"] = result.returncode
                assert result.returncode == 0, "guest failed; inspect stderr.txt"
                events = read_small(trace)
                report["frames"] = sum(e["method"] == "dupdate" for e in events)
        metrics = {}
        for line in (out / "stdout.txt").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("PE_METRIC "):
                entry = json.loads(line[len("PE_METRIC "):])
                metrics[entry["phase"]] = entry
        assert metrics["capabilities"]["pointer_bytes"] == 4
        assert metrics["capabilities"]["instrument"] == (a.variant == "instrument")
        assert metrics["after"]["checksum"] == 332833500
        for phase in ("before", "after"):
            assert metrics[phase]["heap_alloc"] >= 0 and metrics[phase]["heap_free"] >= 0
        report.update(metrics=metrics, draw_calls=len(events),
                      methods=dict(Counter(e["method"] for e in events)),
                      draw_duration_ns=sum(e["duration_ns"] for e in events), status="ok")
        (out / "graphics.json").write_text(json.dumps(events, indent=2), encoding="utf-8")
    except Exception as exc:
        report["error"] = repr(exc)
        raise
    finally:
        report["wall_ns"] = time.monotonic_ns() - start
        (out / "report.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
