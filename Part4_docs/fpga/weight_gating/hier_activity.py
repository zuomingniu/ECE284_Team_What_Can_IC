"""Emit Quartus hierarchy using VCD scope records."""
from dataclasses import dataclass, field

@dataclass
class Scope:
    children: dict = field(default_factory=dict)
    variables: list = field(default_factory=list)

    def add(self, path, line):
        scope = self
        for segment in path:
            scope = scope.children.setdefault(segment, Scope())
        scope.variables.append(line)

    def write(self, dest):
        for line in self.variables:
            dest.write(line)
        for name, scope in self.children.items():
            dest.write(f"$scope module {name} $end\n")
            scope.write(dest)
            dest.write("$upscope $end\n")


def make_hierarchy(case):
    scope = Scope()
    depth = 0
    count = 0
    with (case / "mapped.vcd").open(encoding="ascii") as source, (
        case / "hier.vcd"
    ).open("w", encoding="ascii", newline="\n") as dest:
        for line in source:
            if line.startswith("$scope"):
                depth += 1
            elif line.startswith("$upscope"):
                depth -= 1
                if depth == 0:
                    scope.write(dest)
            elif depth == 1 and line.startswith("$var"):
                parts = line.split()
                name = parts[4]
                if "|" in name and not name.startswith("\\"):
                    *segments, signal = name.split("|")
                    parts[4] = signal
                    variable = " ".join(parts) + "\n"
                    scope.add(segments, variable)
                    scope.add([segment.split(":", 1)[-1] for segment in segments], variable)
                    count += 1
                    continue
            elif line.startswith("$enddefinitions"):
                dest.write(line)
                while chunk := source.read(1 << 20):
                    dest.write(chunk)
                break
            dest.write(line)
    print(case.parent.name, count)
    assert count > 16000
