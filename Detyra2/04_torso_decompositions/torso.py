"""Torso Decompositions (SpOC 3): graph, evaluation of a permutation and hypervolume."""

import json

MAX_WIDTH = 500
MAX_POINTS = 20


def read_graph(path):
    """Edge list file -> adjacency as bitmasks: bit v of adj[u] is set when u-v is an edge."""
    with open(path) as f:
        edges = [tuple(map(int, line.split())) for line in f if line.strip()]
    n = max(max(edge) for edge in edges) + 1
    adj = [0] * n
    for u, v in edges:
        adj[u] |= 1 << v
        adj[v] |= 1 << u
    return n, adj


def bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def degrees(perm, adj):
    """Out-degree of every vertex after the fill-in, in the order of the permutation.

    Going left to right, the later neighbours of a vertex are connected to each
    other. Returns None when some out-degree is larger than MAX_WIDTH.
    """
    adj = adj[:]
    later = (1 << len(perm)) - 1
    deg = []
    for u in perm:
        later ^= 1 << u
        out = adj[u] & later
        d = out.bit_count()
        if d > MAX_WIDTH:
            return None
        deg.append(d)
        for v in bits(out):
            adj[v] |= out
    return deg


def front(deg):
    """All trade-offs of one permutation as (t, width) with width = max(deg[t:])."""
    points = []
    width = -1
    for t in range(len(deg) - 1, -1, -1):
        if deg[t] > width:
            if width >= 0:
                points.append((t + 1, width))
            width = deg[t]
    points.append((0, width))
    return points[::-1]


def hypervolume(points, n):
    """Area dominated by the points, measured to the reference point (n, n)."""
    area = 0
    last = n
    for t, width in sorted(points):
        if width < last:
            area += (n - t) * (last - width)
            last = width
    return area


def score(deg):
    """Hypervolume of the whole front of a permutation: n*n - sum of max(deg[t:])."""
    n = len(deg)
    total = 0
    width = 0
    for d in reversed(deg):
        width = max(width, d)
        total += width
    return n * n - total


def best_points(points, n, k=MAX_POINTS):
    """The k points with the largest hypervolume (dynamic programming over the front)."""
    pareto = []
    for t, width in sorted(points):
        if not pareto or width < pareto[-1][1]:
            pareto.append((t, width))
    if len(pareto) <= k:
        return pareto
    m = len(pareto)
    # best[j][i]: largest area with j + 1 chosen points when the last one is point i
    best = [[(n - t) * (n - width) for t, width in pareto]]
    link = [[None] * m]
    for j in range(1, k):
        row = [0] * m
        back = [None] * m
        for i in range(j, m):
            t, width = pareto[i]
            for p in range(j - 1, i):
                area = best[j - 1][p] + (n - t) * (pareto[p][1] - width)
                if area > row[i]:
                    row[i] = area
                    back[i] = p
        best.append(row)
        link.append(back)
    j = k - 1
    i = max(range(m), key=lambda i: best[j][i])
    chosen = []
    while i is not None:
        chosen.append(pareto[i])
        i = link[j][i]
        j -= 1
    return chosen[::-1]


def save_solution(path, solutions, problem):
    """Submission file of the challenge; solutions is a list of (permutation, t)."""
    vectors = [list(perm) + [t] for perm, t in solutions]
    with open(path, "w") as f:
        json.dump([{"decisionVector": vectors, "problem": problem,
                    "challenge": "spoc-3-torso-decompositions"}], f)
