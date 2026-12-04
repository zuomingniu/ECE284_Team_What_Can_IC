"""Export frozen packed vectors to the standalone grading simulation."""

import argparse
from pathlib import Path
import re

SIM = Path(__file__).resolve().parents[1] / "hardware" / "sim"


def words(path, width, count):
    lines = [line.strip() for line in path.read_text(encoding="utf-8-sig").splitlines()
             if line.strip() and not line.lstrip().startswith(("#", "//"))]
    if len(lines) != count or any(not re.fullmatch(f"[01]{{{width}}}", line) for line in lines):
        raise ValueError(f"{path}: expected {count} words of {width} bits")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("vectors", type=Path)
    args = parser.parse_args()
    files = {"activation.txt": words(args.vectors / "input.txt", 32, 36),
             "psum.txt": words(args.vectors / "psum.txt", 128, 16)}
    weights = words(args.vectors / "weight.txt", 32, 72)
    for k in range(9):
        files[f"weight_kij{k}.txt"] = weights[8*k:8*(k+1)]
    for filename, lines in files.items():
        (SIM / filename).write_text("\n".join(lines) + "\n", encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
