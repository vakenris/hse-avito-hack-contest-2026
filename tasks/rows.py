"""Input contract: a row count followed by fixed-width integer rows."""
import itertools
import random
import re


def normalize(data, bounds, max_rows):
    if len(data.encode()) > 1_000_000:
        return None
    lines = data.strip().splitlines()
    if not lines or not re.fullmatch(r"[0-9]{1,7}", lines[0].strip()):
        return None
    count = int(lines[0])
    if not 1 <= count <= max_rows or count != len(lines) - 1:
        return None
    normalized = [str(count)]
    for line in lines[1:]:
        fields = line.split()
        if len(fields) != len(bounds):
            return None
        if not all(re.fullmatch(r"[+-]?[0-9]{1,18}", value) and low <= int(value) <= high
                   for value, (low, high) in zip(fields, bounds)):
            return None
        normalized.append(" ".join(str(int(value)) for value in fields))
    return "\n".join(normalized) + "\n"


def generate(bounds, max_rows, seed):
    edges = [sorted({low, min(low + 1, high), max(low, high - 1), high}) for low, high in bounds]
    for column in itertools.zip_longest(*edges, fillvalue=None):
        row = [value if value is not None else bounds[i][0] for i, value in enumerate(column)]
        yield "1\n" + " ".join(map(str, row)) + "\n"
    rng = random.Random(seed)
    for count in itertools.cycle(sorted({1, min(2, max_rows), min(3, max_rows), min(10, max_rows)})):
        rows = [" ".join(str(rng.choice(edge)) for edge in edges) for _ in range(count)]
        yield f"{count}\n" + "\n".join(rows) + "\n"
        rows = [" ".join(str(rng.randint(low, high)) for low, high in bounds) for _ in range(count)]
        yield f"{count}\n" + "\n".join(rows) + "\n"
