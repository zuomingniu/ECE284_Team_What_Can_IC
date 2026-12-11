from pathlib import Path
from random import Random
import argparse


def vectors(height, width, kernel, frozen_path):
    rng = Random(284)
    size = height * width
    if (height, width, kernel) == (6, 6, 3):
        frozen = [int(line, 2) != 0 for line in frozen_path.read_text().splitlines()]
        assert len(frozen) == size
    else:
        frozen = [0 < y < height - 1 and 0 < x < width - 1
                  for y in range(height) for x in range(width)]
    return frozen, [False] * size, [rng.random() < 0.32 for _ in range(size)], [True] * size


def scheduled_pairs(bitmap, height, width, kernel, tap):
    out_h, out_w = height - kernel + 1, width - kernel + 1
    ky, kx = divmod(tap, kernel)
    ranks = {position: rank for rank, position in
             enumerate(i for i, present in enumerate(bitmap) if present)}
    pairs = []
    for y in range(out_h):
        for x in range(out_w):
            position = (y + ky) * width + x + kx
            if position in ranks:
                pairs.append((ranks[position], tap * out_h * out_w + y * out_w + x))
    return pairs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--height", type=int, default=6)
    parser.add_argument("--width", type=int, default=6)
    parser.add_argument("--kernel", type=int, default=3)
    parser.add_argument("--activation", type=Path,
                        default=Path(__file__).resolve().parent.parent / "sim/activation.txt")
    parser.add_argument("--output", type=Path, default=Path("skip_vectors.txt"))
    args = parser.parse_args()
    h, w, k = args.height, args.width, args.kernel
    cases = vectors(h, w, k, args.activation)
    with args.output.open("w", encoding="ascii") as output:
        print(len(cases), file=output)
        for case, bitmap in enumerate(cases):
            print(sum(int(bit) << i for i, bit in enumerate(bitmap)).to_bytes(
                ((len(bitmap) + 31) // 32) * 4, "big").hex(), file=output)
            pairs_by_tap = [scheduled_pairs(bitmap, h, w, k, tap) for tap in range(k*k)]
            counts = [len(pairs) for pairs in pairs_by_tap]
            if case == 0 and (h, w, k) == (6, 6, 3):
                assert counts == [9, 12, 9, 12, 16, 12, 9, 12, 9], counts
            for pairs in pairs_by_tap:
                print(len(pairs), file=output)
                for address, destination in pairs:
                    print(address, destination, file=output)


if __name__ == "__main__":
    main()
