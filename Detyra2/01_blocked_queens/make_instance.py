"""Random Blocked N-Queens instance in the ASP competition format."""

import argparse
import random


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("n", type=int)
    parser.add_argument("density", type=float, help="share of blocked squares, e.g. 0.15")
    parser.add_argument("output")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    n = args.n
    blocked = [(r, c) for r in range(1, n + 1) for c in range(1, n + 1) if rng.random() < args.density]
    with open(args.output, "w") as f:
        f.write(f"% N={n}, density={args.density}, seed={args.seed}\n")
        f.write(" ".join(f"num({i})." for i in range(1, n + 1)) + "\n")
        for i in range(0, len(blocked), 8):
            f.write(" ".join(f"block({r},{c})." for r, c in blocked[i:i + 8]) + "\n")
    print(f"{args.output}: N={n}, {len(blocked)} blocked squares")


if __name__ == "__main__":
    main()
