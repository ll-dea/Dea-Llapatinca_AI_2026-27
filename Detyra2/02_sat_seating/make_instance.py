"""Random instance for the seating problem, built around a hidden valid seating."""

import argparse
import random

TABLES = 10
SEATS = 10


def make_instance(n_apart, n_together, seed):
    rng = random.Random(seed)
    names = [f"M{i}" for i in range(1, TABLES * SEATS + 1)]
    order = names[:]
    rng.shuffle(order)

    gender = {}
    seating = []
    for t in range(TABLES):
        table = order[t * SEATS:(t + 1) * SEATS]
        men = rng.choice([4, 5, 6])
        for i, g in enumerate(table):
            gender[g] = "M" if i < men else "F"
        seating.append(table)
    table_of = {g: t for t, table in enumerate(seating) for g in table}

    apart = set()
    while len(apart) < n_apart:
        a, b = rng.sample(names, 2)
        if table_of[a] != table_of[b]:
            apart.add((a, b) if names.index(a) < names.index(b) else (b, a))

    together = []
    used = set()
    while len(together) < n_together:
        table = rng.choice(seating)
        group = [g for g in rng.sample(table, rng.choice([2, 2, 3])) if g not in used]
        if len(group) >= 2:
            together.append(group)
            used.update(group)
    return names, gender, sorted(apart, key=lambda p: names.index(p[0])), together


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--apart", type=int, default=200)
    parser.add_argument("--together", type=int, default=15)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    names, gender, apart, together = make_instance(args.apart, args.together, args.seed)
    with open(args.output, "w") as f:
        f.write(f"# seed={args.seed}: guest <name> <M|F>, apart <a> <b>, together <a> <b> ...\n")
        for g in names:
            f.write(f"guest {g} {gender[g]}\n")
        for a, b in apart:
            f.write(f"apart {a} {b}\n")
        for group in together:
            f.write("together " + " ".join(group) + "\n")
    print(f"{args.output}: {len(names)} guests, {len(apart)} apart pairs, {len(together)} together groups")


if __name__ == "__main__":
    main()
