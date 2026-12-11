"""Map fitted Verilog nets to the same project's Power Analyzer node names."""
from collections import Counter
import re

def flat_name(name):
    return "|".join(part.split(":", 1)[-1] for part in name.split("|"))


def names_from_report(report):
    lookup = {}
    for line in report.open(encoding="utf-8", errors="replace"):
        if not line.startswith(";"):
            continue
        fields = line.split(";")
        if len(fields) != 8 or fields[2].strip() not in {"Registered", "Combinational"}:
            continue
        full = fields[1].strip()
        short = flat_name(full)
        if short in lookup and lookup[short][0] != full:
            raise ValueError((short, lookup[short], full))
        lookup[short] = (full, fields[2].strip())
    assert len(lookup) > 16000, len(lookup)
    return lookup


def map_header(case):
    lookup = names_from_report(case / "output_files/power_ab.pow.rpt")
    vcd = case / "postfit/activity.vcd"
    counts = Counter()
    mapped = {}
    buses = {}
    with vcd.open(encoding="ascii") as source, (case / "postfit/mapped.vcd").open(
        "w", encoding="ascii", newline="\n"
    ) as dest:
        depth = 0
        for line in source:
            if line.startswith("$scope"):
                depth += 1
            elif line.startswith("$upscope"):
                depth -= 1
            elif depth == 1 and line.startswith("$var"):
                parts = line.split()
                net = parts[4]
                if net.startswith("\\"):
                    bare = net[1:]
                    if int(parts[2]) > 1:
                        match = re.fullmatch(r"\[(-?\d+):(-?\d+)\]", parts[5])
                        if not match:
                            dest.write(line)
                            continue
                        first, last = map(int, match.groups())
                        step = 1 if last > first else -1
                        width = int(parts[2])
                        assert abs(first-last) + 1 == width
                        extra = []
                        for offset, bit in enumerate(range(first, last + step, step)):
                            node = lookup.get(f"{bare}[{bit}]")
                            if not node or node[0] in mapped:
                                continue
                            full, node_type = node
                            tag = f"b_{len(mapped)}_fitted"
                            mapped[full] = tag
                            extra.append((offset, tag))
                            counts[node_type] += 1
                            dest.write(f"$var wire 1 {tag} {full} $end\n")
                        if extra:
                            buses.setdefault(parts[3], (width, []))[1].extend(extra)
                        dest.write(line)
                        continue
                    for key, kind in (
                        (bare, None),
                        (bare.removesuffix("_combout"), "Combinational"),
                        (bare.removesuffix("~q"), "Registered"),
                        (bare.removesuffix("_regout"), "Registered"),
                        (bare.removesuffix("~regout"), "Registered"),
                        (bare.removesuffix("_cout"), "Combinational"),
                    ):
                        node = lookup.get(key)
                        if node and (kind is None or node[1] == kind):
                            full, node_type = node
                            if full in mapped and mapped[full] != parts[3]:
                                break
                            mapped[full] = parts[3]
                            counts[node_type] += 1
                            parts[4] = full
                            line = " ".join(parts) + "\n"
                            break
            elif line.startswith("$enddefinitions"):
                dest.write(line)
                previous = {}
                for event in source:
                    dest.write(event)
                    if not event or event[0] not in "bB":
                        continue
                    value, code = event.split()
                    if code not in buses:
                        continue
                    width, bits = buses[code]
                    value = value[1:].lower()
                    value = value.rjust(width, value[0] if value[0] in "xz" else "0")
                    old_value = previous.get(code, "?" * width)
                    for offset, tag in bits:
                        if value[offset] != old_value[offset]:
                            dest.write(f"{value[offset]}{tag}\n")
                    previous[code] = value
                break
            dest.write(line)
    print(case.name, len(lookup), dict(counts), len(mapped), flush=True)
    assert counts["Registered"] > 5000 and counts["Combinational"] > 7000
