"""Input and answer contracts for structured algorithmic problems."""
import itertools
import random
import re


def integers(data):
    return [int(value) for value in data.split()]


def graph(data):
    n, m, *rest = integers(data)
    if not (2 <= n <= 100_000 and 1 <= m <= 100_000 and len(rest) == 2*m+2):
        return False
    parent = list(range(n+1))

    def root(v):
        while parent[v] != v:
            parent[v] = parent[parent[v]]
            v = parent[v]
        return v

    edges = set()
    for a, b in zip(rest[:-2:2], rest[1:-2:2]):
        edge = tuple(sorted((a, b)))
        if not (1 <= a <= n and 1 <= b <= n and a != b) or edge in edges:
            return False
        edges.add(edge)
        parent[root(a)] = root(b)
    s, t = rest[-2:]
    return 1 <= s <= n and 1 <= t <= n and s != t and len({root(v) for v in range(1, n+1)}) == 1


def graphs(rng):
    n = rng.randint(2, 26)
    edges = [(v, rng.randrange(1, v)) for v in range(2, n+1)]
    possible = set(itertools.combinations(range(1, n+1), 2)) - {tuple(sorted(e)) for e in edges}
    maximum = rng.choice([0, min(n, len(possible)), len(possible)])
    edges += rng.sample(sorted(possible), rng.randint(0, maximum))
    rng.shuffle(edges)
    s, t = rng.sample(range(1, n+1), 2)
    return f"{n} {len(edges)}\n" + "".join(f"{a} {b}\n" for a,b in edges) + f"{s} {t}\n"


def tournament(data):
    n, *scores = integers(data)
    return (1 <= n <= 100 and len(scores) == n and scores == sorted(scores, reverse=True)
            and all(0 <= s <= 2*(n-1) for s in scores) and sum(scores) == n*(n-1)
            and all(sum(scores[-k:]) >= k*(k-1) for k in range(1,n+1)))


def tournaments(rng):
    n = rng.randint(1, 24)
    scores = [0]*n
    for a,b in itertools.combinations(range(n),2):
        points = rng.randrange(3)
        scores[a] += points
        scores[b] += 2-points
    return f"{n}\n" + " ".join(map(str,sorted(scores, reverse=True))) + "\n"


def tournament_answer(data, output):
    n, *scores = integers(data)
    values = integers(output)
    if len(values) != n*n:
        return False
    return all(
        values[i*n+i] == 0 and sum(values[i*n:(i+1)*n]) == scores[i]
        and all(0 <= values[i*n+j] <= 2 and values[i*n+j]+values[j*n+i] == 2
                for j in range(n) if j != i)
        for i in range(n)
    )


def hull(points):
    def cross(a, b, c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])

    def half(ordered):
        chain = []
        for point in ordered:
            while len(chain) > 1 and cross(*chain[-2:], point) <= 0:
                chain.pop()
            chain.append(point)
        return chain[:-1]

    ordered = sorted(set(points))
    return half(ordered) + half(reversed(ordered))


def polygon(data):
    n, x, y, *rest = integers(data)
    if not 3 <= n <= 1000 or len(rest) != 2*n or any(abs(v)>10_000 for v in [x,y,*rest]):
        return False
    vertices = list(zip(rest[::2], rest[1::2]))
    boundary = hull(vertices)
    if len(boundary) != n or vertices[0] not in boundary:
        return False
    i = boundary.index(vertices[0])
    boundary = boundary[i:] + boundary[:i]
    return vertices == boundary or vertices == boundary[:1] + boundary[:0:-1]


def polygons(rng):
    x,y = rng.randint(-100,100), rng.randint(-100,100)
    w,h = rng.randint(1,50), rng.randint(1,50)
    if rng.randrange(2):
        vertices = [(x,y),(x+w,y),(x,y+h)]
    else:
        vertices = hull([(x,y),(x+w,y),(x,y+h),(x+w,y+h)]
                        + [(x+rng.randint(-w,w), y+rng.randint(-h,h)) for _ in range(8)])
    rotation = rng.randrange(len(vertices))
    vertices = vertices[rotation:] + vertices[:rotation]
    if rng.randrange(2):
        vertices.reverse()
    px,py = rng.choice(vertices) if rng.randrange(4) == 0 else (
        rng.randint(x-w-1,x+w+1),rng.randint(y-h-1,y+h+1))
    return f"{len(vertices)} {px} {py}\n" + "".join(f"{a} {b}\n" for a,b in vertices)


def files(data):
    values = data.split()
    n = int(values[0])
    names = values[1:n+1]
    k = int(values[n+1])
    targets = integers(" ".join(values[n+2:]))
    return (1 <= n <= 1000 and len(set(names)) == n
            and all(re.fullmatch(r"[a-z]{1,2000}", name) for name in names)
            and 1 <= k <= 10 and len(targets) == k and all(1 <= i <= n for i in targets))


def file_cases(rng):
    n = rng.randint(1,30)
    alphabet = "abcde"[:rng.randint(2,5)]
    pool = set()
    while len(pool) < n:
        pool.add("".join(rng.choices(alphabet,k=rng.randint(1,12))))
    names = sorted(pool)
    rng.shuffle(names)
    targets = [rng.randint(1,n) for _ in range(rng.randint(1,10))]
    return f"{n}\n" + "\n".join(names) + f"\n{len(targets)}\n" + " ".join(map(str,targets)) + "\n"


def file_answer(data, output):
    values = data.split()
    n = int(values[0])
    names = values[1:n+1]
    targets = integers(" ".join(values[n+2:]))
    tokens = iter(output.split())
    position = 0
    costs = []
    for target in targets:
        cost = int(next(tokens))
        if cost < 0 or cost > n:
            return None
        costs.append(cost)
        prefix = ""
        alt = False
        for _ in range(cost):
            key = next(tokens)
            if alt and re.fullmatch("[a-z]", key):
                prefix += key
                continue
            if alt:
                position = jump(names, position, prefix)
                alt, prefix = False, ""
            if key == "Alt":
                alt = True
            elif key in {"up","down"}:
                position = (position + (1 if key=="down" else -1)) % n
            else:
                return None
        if alt:
            position = jump(names, position, prefix)
        if position != target-1:
            return None
    return costs if next(tokens, None) is None else None


def jump(names, position, prefix):
    return next(((position+i)%len(names) for i in range(len(names))
                 if names[(position+i)%len(names)].startswith(prefix)), position)


CONTRACTS = {
    "connected-graph": (graph, graphs),
    "tournament": (tournament, tournaments),
    "triangle": (polygon, polygons),
    "convex-polygon": (polygon, polygons),
    "file-navigation": (files, file_cases),
}


def accepted(contract, data, output, expected):
    try:
        if contract == "tournament":
            return tournament_answer(data, output)
        if contract == "file-navigation":
            costs = file_answer(data, output.decode())
            return costs is not None and costs == file_answer(data, expected.decode())
        return output.split() == expected.split()
    except (ValueError, IndexError, StopIteration):
        return False
