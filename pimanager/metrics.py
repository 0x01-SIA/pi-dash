"""Decode the v0.3 Linux batches. Absent readings stay unknown."""

import math
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field


def sections(raw):
    result = defaultdict(list)
    key = ""
    for line in raw.splitlines():
        if line.startswith("@"):
            key = line[1:]
        else:
            result[key].append(line)
    return {k: "\n".join(v).strip() for k, v in result.items()}


def number(value):
    try:
        n = float(value)
        if math.isfinite(n):
            return n
    except (ValueError, TypeError):
        pass


def first(s, key):
    return number((s.get(key, "").split() or [""])[0])


def counters(s):
    values = s.get("cpu", "").split()
    if (
        values[:1] == ["cpu"]
        and len(values) >= 5
        and all(x.isdecimal() for x in values[1:9])
    ):
        v = list(map(int, values[1:9]))
        return sum(v), sum(v[3:5])
    return None, None


def memory(s):
    return {
        k: int(v) for k, v in re.findall(r"^(\w+):\s*(\d+)", s.get("memory", ""), re.M)
    }


@dataclass
class Sample:
    when: float = field(default_factory=time.time)
    values: dict = field(default_factory=dict)
    links: dict = field(default_factory=dict)
    traffic: dict = field(default_factory=dict)
    total: int | None = None
    idle: int | None = None


def sample(raw, old=None):
    s = sections(raw)
    if not s.get("host"):
        raise ValueError("No monitoring response")
    a = Sample()
    v = a.values
    for k in ("host", "model", "arch", "kernel"):
        v[k] = s.get(k)
    v["os"] = s.get("os", "").removeprefix("PRETTY_NAME=").strip("\"'")
    v["load"] = "   ".join(s.get("load", "").split()[:3])
    v["uptime"] = first(s, "uptime")
    temp = first(s, "temp")
    if temp is not None:
        v["temperature"] = temp / 1000
    freq = first(s, "frequency")
    if freq and freq > 0:
        v["frequency"] = f"{int(freq // 1000)} MHz"
    match = re.fullmatch(r"throttled=0x([\da-fA-F]+)", s.get("throttle", ""))
    if match:
        flags = int(match[1], 16)
        v["throttle"] = (
            "Active"
            if flags & 4
            else "Earlier this boot"
            if flags & 0x40000
            else "None"
        )
    disk = re.search(r"(\d+)%\s+/$", s.get("disk", ""))
    if disk:
        v["disk"] = int(disk[1])
    mem = memory(s)
    for k, total, free in [
        ("ram", "MemTotal", "MemAvailable"),
        ("swap", "SwapTotal", "SwapFree"),
    ]:
        t = mem.get(total, 0)
        f = mem.get(free, -1)
        if t and 0 <= f <= t:
            v[k] = 100 * (t - f) / t
    physical = set()
    for key in ("links", "addresses", "wireless", "net"):
        for line in s.get(key, "").splitlines():
            p = line.split()
            if len(p) < 4:
                continue
            name = p[0].rstrip(":")
            if key == "links" and len(p) == 5:
                a.links[name] = [
                    p[1],
                    [],
                    p[2],
                    p[3] + " Mb/s" if (number(p[3]) or 0) > 0 else None,
                    None,
                ]
                if p[4] == "1" and name != "lo":
                    physical.add(name)
            elif key == "addresses" and p[0].endswith(":"):
                a.links.setdefault(p[1].split("@")[0], [None, [], None, None, None])[
                    1
                ].append(p[3])
            elif key == "wireless" and name in a.links:
                level = number(p[3])
                if level and -150 <= level < 0:
                    a.links[name][4] = f"{int(level)} dBm"
            elif (
                key == "net"
                and name in physical
                and len(p) >= 10
                and p[1].isdigit()
                and p[9].isdigit()
            ):
                a.traffic[name] = (int(p[1]), int(p[9]))
    a.total, a.idle = counters(s)
    start = old.values.get("uptime") if old else None
    if start is None or v["uptime"] is None or v["uptime"] <= start:
        return a
    if old.total is not None and a.total is not None and a.total > old.total:
        busy = 100 * (1 - (a.idle - old.idle) / (a.total - old.total))
        if 0 <= busy <= 100:
            v["cpu"] = busy
    for name in a.traffic.keys() & old.traffic.keys():
        delta = [b - c for b, c in zip(a.traffic[name], old.traffic[name])]
        if min(delta) >= 0:
            for k, d in zip(("download", "upload"), delta):
                v[k] = v.get(k, 0) + d / (v["uptime"] - start)
    return a


def usage(previous, identity, count, total):
    if previous and previous[0] == identity:
        _, before, start = previous
        if (
            None not in (before, start, count, total)
            and count >= before
            and total > start
        ):
            return min(100.0, 100 * (count - before) / (total - start))


def processes(raw, old, kernel_pids=None):
    s = sections(raw)
    total = counters(s)[0] if len(s.get("cpu", "").split()) >= 9 else None
    mem = memory(s).get("MemTotal")
    stats, base, rows = {}, {}, []
    for line in s.get("stat", "").splitlines():
        pid, _, rest = line.partition("(")
        name, _, tail = rest.rpartition(")")
        fields = tail.split()
        try:
            if kernel_pids is not None and int(fields[6]) & 0x00200000:  # PF_KTHREAD
                kernel_pids.add(int(pid))
            stats[int(pid)] = (name, int(fields[19]), int(fields[11]) + int(fields[12]))
        except (ValueError, IndexError):
            continue
    for line in s.get("processes", "").splitlines():
        try:
            p = line.split(None, 3)
            pid, rss = int(p[0]), int(p[2])
            name, start, ticks = stats[pid]
        except (ValueError, IndexError, KeyError):
            continue
        if rss < 0:
            continue
        base[pid] = (start, ticks, total)
        rows.append(
            (
                pid,
                p[1],
                name,
                usage(old.get(pid), *base[pid]),
                rss * 1024 / 1e6,
                100 * rss / mem if mem else None,
                p[3] if len(p) > 3 else None,
            )
        )
    return rows, base


def counter(v):
    if v and v.isdecimal() and int(v) < 2**64 - 1:
        return int(v)


class EstimatedMB(float):
    """Sum of resident process sizes, potentially counting shared pages twice."""


def services(raw, old):
    s = sections(raw)
    uptime, cores = first(s, "uptime"), first(s, "cores")
    records = []
    if "@fallback" in raw.splitlines() or "units" in s:
        startup = {
            p[0]: p[1]
            for line in s.get("fallback", s.get("", "")).splitlines()
            if len(p := line.split()) >= 2
        }
        for line in s.get("units", "").splitlines():
            p = line.split()
            if len(p) >= 4:
                records.append(
                    dict(
                        Id=p[0],
                        ActiveState=p[2],
                        SubState=p[3],
                        UnitFileState=startup.get(p[0]),
                    )
                )
    else:
        for block in re.split(r"\n\s*\n", s.get("services", "")):
            records.append(
                dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
            )
    rss = defaultdict(int)
    for line in s.get("rss", "").splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0].isdecimal() and parts[1].endswith(".service"):
            rss[parts[1]] += int(parts[0]) * 1024
    groups = {}
    for line in s.get("cgroups", "").splitlines():
        fields = line.rsplit(None, 2)
        if len(fields) == 3:
            groups[fields[0]] = (counter(fields[1]), counter(fields[2]))
    rows, base = [], {}
    for r in records:
        name, state = r.get("Id", ""), r.get("ActiveState")
        if not name.endswith(".service") or not state:
            continue
        pid = counter(r.get("MainPID")) or None
        ram = counter(r.get("MemoryCurrent"))
        nanos = counter(r.get("CPUUsageNSec"))
        usec, memory_current = groups.get(r.get("ControlGroup"), (None, None))
        if ram is None:
            ram = memory_current
        from_group = nanos is None and usec is not None
        if from_group:
            nanos = usec * 1000
        base[name] = (
            (pid, r.get("InvocationID"), cores, from_group),
            nanos,
            uptime,
        )
        cpu = None
        if cores and cores > 0:
            prior = old.get(name)
            identity, count, end = base[name]
            if (
                prior
                and prior[0] == identity
                and None not in (count, end, prior[1], prior[2])
                and end > prior[2]
                and count >= prior[1]
            ):
                cpu = min(
                    100.0, (count - prior[1]) / 1e9 / (end - prior[2]) / cores * 100
                )
        rows.append(
            (
                name,
                r.get("SubState", state),
                r.get("UnitFileState"),
                pid,
                cpu,
                ram / 1e6
                if ram is not None
                else EstimatedMB(rss[name] / 1e6)
                if name in rss
                else None,
                state,
            )
        )
    return rows, base
