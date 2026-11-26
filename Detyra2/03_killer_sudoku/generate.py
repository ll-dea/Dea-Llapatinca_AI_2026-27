"""Random Killer Sudoku puzzles that have exactly one solution."""

import argparse
import random

from killer_sudoku import count_solutions

# cage sizes to draw from; bigger cages give fewer direct clues
LEVELS = {
    "easy": [1, 2, 2, 3],
    "medium": [2, 2, 3, 3, 4],
    "hard": [2, 3, 3, 4, 4, 5],
}


def random_grid(rng):
    """A solved sudoku: the base pattern with rows, columns and digits shuffled."""
    def shuffled(items):
        items = list(items)
        rng.shuffle(items)
        return items

    rows = [band * 3 + r for band in shuffled(range(3)) for r in shuffled(range(3))]
    cols = [stack * 3 + c for stack in shuffled(range(3)) for c in shuffled(range(3))]
    digits = shuffled(range(1, 10))
    return [[digits[(3 * (r % 3) + r // 3 + c) % 9] for c in cols] for r in rows]


def neighbours(cell):
    r, c = cell
    return [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
            if 0 <= r + dr < 9 and 0 <= c + dc < 9]


def random_cages(grid, sizes, rng):
    """Grow cages from random cells; a cage never holds the same digit twice."""
    cage_of = {}
    cages = []
    cells = [(r, c) for r in range(9) for c in range(9)]
    rng.shuffle(cells)
    for start in cells:
        if start in cage_of:
            continue
        cage = [start]
        cage_of[start] = len(cages)
        want = rng.choice(sizes)
        while len(cage) < want:
            digits = {grid[r][c] for r, c in cage}
            options = [n for cell in cage for n in neighbours(cell)
                       if n not in cage_of and grid[n[0]][n[1]] not in digits]
            if not options:
                break
            cell = rng.choice(options)
            cage.append(cell)
            cage_of[cell] = len(cages)
        cages.append(cage)

    # cells that got boxed in are merged into a neighbouring cage
    for i, cage in enumerate(cages):
        if len(cage) >= min(sizes):
            continue
        for n in [n for cell in cage for n in neighbours(cell)]:
            j = cage_of[n]
            other = cages[j]
            if j == i or not other or len(other) + len(cage) > max(sizes) + 1:
                continue
            if {grid[r][c] for r, c in cage} & {grid[r][c] for r, c in other}:
                continue
            for cell in cage:
                cage_of[cell] = j
            other.extend(cage)
            cage.clear()
            break

    cages = [sorted(cage) for cage in cages if cage]
    cages.sort()
    return [(sum(grid[r][c] for r, c in cage), cage) for cage in cages]


def generate(level, seed=None):
    rng = random.Random(seed)
    tries = 0
    while True:
        tries += 1
        grid = random_grid(rng)
        cages = random_cages(grid, LEVELS[level], rng)
        if count_solutions(cages) == 1:
            return cages, grid, tries


def write_puzzle(path, cages, comment):
    with open(path, "w") as f:
        f.write(f"# {comment}\n")
        for total, cells in cages:
            f.write(f"{total:<2} " + " ".join(f"{r + 1}{c + 1}" for r, c in cells) + "\n")


def main():
    parser = argparse.ArgumentParser(description="Killer Sudoku generator")
    parser.add_argument("level", choices=LEVELS)
    parser.add_argument("output")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    cages, _, tries = generate(args.level, args.seed)
    write_puzzle(args.output, cages, f"generated, level={args.level}, seed={args.seed}")
    sizes = [len(cells) for _, cells in cages]
    print(f"{args.output}: {len(cages)} cages, sizes {min(sizes)}-{max(sizes)}, "
          f"unique after {tries} tries")


if __name__ == "__main__":
    main()
