"""Torso Decompositions with a multi-objective evolutionary algorithm (SMS-EMOA).

Every individual is a permutation, and one permutation already gives a whole
front of (t, width) points. The population is judged together: an individual
is worth the hypervolume that would be lost without it (its contribution).
Steady state: one child per step, the individual with the smallest
contribution leaves the population.
"""

import argparse
import random
import time

import numpy as np

from search import (apply, best_min_fill, best_reverse_bfs, evaluate, min_degree, min_fill, move,
                    report, reverse_bfs)
from torso import front, read_graph


def widths(deg):
    """width(t) = max(deg[t:]) for every t."""
    return np.maximum.accumulate(np.array(deg[::-1]))[::-1]


def contributions(w):
    """Hypervolume each row adds to the union of all rows (rows = width per t)."""
    if len(w) == 1:
        return np.array([w.shape[1] ** 2 - w[0].sum()])
    ordered = np.sort(w, axis=0)
    gain = ordered[1] - ordered[0]
    owner = np.argmin(w, axis=0)
    return np.bincount(owner, weights=gain, minlength=len(w))


def union_hypervolume(w):
    n = w.shape[1]
    return int(n * n - w.min(axis=0).sum())


def order_crossover(p1, p2, rng):
    """OX: a slice of p1 stays in place, the rest is filled in the order of p2."""
    n = len(p1)
    a, b = sorted(rng.sample(range(n + 1), 2))
    middle = p1[a:b]
    taken = set(middle)
    rest = [v for v in p2 if v not in taken]
    return rest[:a] + middle + rest[a:]


def initial_population(n, adj, size, rng):
    population = [evaluate(min_degree(n, adj), adj), best_min_fill(n, adj, rng, 1)]
    tries = 0
    while len(population) < size and tries < 10 * size:
        tries += 1
        kind = len(population) % 3
        if kind == 0:
            perm = reverse_bfs(n, adj, rng.randrange(n))
        elif kind == 1:
            perm = min_fill(n, adj, rng)
        else:
            perm = reverse_bfs(n, adj, rng.randrange(n))
        population.append(evaluate(perm, adj))
    return [p for p in population if p is not None]


def tournament(contrib, rng):
    i, j = rng.randrange(len(contrib)), rng.randrange(len(contrib))
    return i if contrib[i] >= contrib[j] else j


def sms_emoa(n, adj, population, evaluations, crossover, rng, log):
    w = np.array([widths(deg) for _, deg in population])
    archive = {}
    for perm, deg in population:
        for point in front(deg):
            archive.setdefault(point, perm)
    start = union_hypervolume(w)
    print(f"{'evaluation':>10}{'population HV':>15}{'accepted':>10}")
    print(f"{0:>10}{start:>15}{0:>10}")
    accepted = 0
    for step in range(1, evaluations + 1):
        contrib = contributions(w)
        mother = population[tournament(contrib, rng)]
        if rng.random() < crossover:
            father = population[tournament(contrib, rng)]
            child = evaluate(order_crossover(mother[0], father[0], rng), adj)
        else:
            child = evaluate(apply(mother[0], *move(*mother, rng)), adj)
        if child is not None:
            population.append(child)
            w = np.vstack([w, widths(child[1])])
            contrib = contributions(w)
            lowest = np.flatnonzero(contrib == contrib.min())
            # on a tie the child leaves, so it has to add something to stay
            worst = len(population) - 1 if lowest[-1] == len(population) - 1 else int(rng.choice(list(lowest)))
            if worst != len(population) - 1:
                accepted += 1
                for point in front(child[1]):
                    archive.setdefault(point, child[0])
            population.pop(worst)
            w = np.delete(w, worst, axis=0)
        if step % log == 0:
            print(f"{step:>10}{union_hypervolume(w):>15}{accepted:>10}")
    return population, archive, start


def main():
    parser = argparse.ArgumentParser(description="SMS-EMOA for Torso Decompositions")
    parser.add_argument("graph", nargs="?", default="data/easy.gr")
    parser.add_argument("--population", type=int, default=20)
    parser.add_argument("--evaluations", type=int, default=2000, help="children created")
    parser.add_argument("--crossover", type=float, default=0.5, help="share of children made by crossover")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--output", default=None, help="write the submission file (json)")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    n, adj = read_graph(args.graph)
    print(f"{args.graph}: {n} vertices, {sum(a.bit_count() for a in adj) // 2} edges, n*n = {n * n}")

    began = time.time()
    population = initial_population(n, adj, args.population, rng)
    print(f"initial population: {len(population)} orderings (min-degree, min-fill, reverse BFS)  "
          f"[{time.time() - began:.1f} s]")
    print(f"SMS-EMOA: {args.evaluations} children, crossover {args.crossover}, otherwise one move\n")

    population, archive, start = sms_emoa(n, adj, population, args.evaluations, args.crossover, rng,
                                          max(1, args.evaluations // 10))
    print(f"\npopulation hypervolume {start} -> {union_hypervolume(np.array([widths(d) for _, d in population]))}, "
          f"time {time.time() - began:.1f} s")
    report(archive, n, adj, args.graph, args.output)


if __name__ == "__main__":
    main()
