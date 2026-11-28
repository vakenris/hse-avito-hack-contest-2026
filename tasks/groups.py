"""Declarative integer layouts: fixed headers and rows sized by the first field."""
import itertools
import random
import re


class Groups:
    def __init__(self, spec):
        self.lines = []
        for line in spec.split(';'):
            repeated = line.startswith('*')
            bounds = tuple(tuple(map(int, field.split(':'))) for field in line.lstrip('*').split(','))
            if any(len(bound) != 2 or bound[0] > bound[1] for bound in bounds):
                raise ValueError("Expected ordered min:max ranges")
            self.lines.append((repeated, bounds))
        if self.lines[0][0]:
            raise ValueError("The first line must be fixed")
        if any(repeat for repeat, _ in self.lines) and not 1 <= self.lines[0][1][0][0] <= self.lines[0][1][0][1] <= 10000:
            raise ValueError("Variable width must be bounded between 1 and 10000")

    def normalize(self, data):
        lines = data.strip().splitlines()
        if len(lines) != len(self.lines):
            return None
        output = []
        count = 0
        for line, (repeat, fields) in zip(lines, self.lines):
            values = line.split()
            bounds = fields * count if repeat else fields
            if len(values) != len(bounds) or not all(
                re.fullmatch(r'[+-]?[0-9]{1,18}', value) and low <= int(value) <= high
                for value, (low, high) in zip(values, bounds)
            ):
                return None
            if not output:
                count = int(values[0])
            output.append(' '.join(str(int(value)) for value in values))
        return '\n'.join(output) + '\n'

    def generate(self, seed):
        rng = random.Random(seed)
        for iteration in itertools.count():
            output = []
            count = 0
            for repeat, fields in self.lines:
                values = []
                for low, high in fields * count if repeat else fields:
                    edges = [low, min(low + 1, high), min(low + 2, high), high, max(low, high - 1)]
                    mode = iteration % 4
                    if mode == 0:
                        value = rng.randint(low, high)
                    elif mode == 1:
                        value = rng.choice(edges)
                    else:
                        radius = min(high-low, (1 << rng.randrange(0, (high-low).bit_length()+1))-1)
                        value = low + rng.randint(0, radius) if mode == 2 else high - rng.randint(0, radius)
                    values.append(value)
                if not output:
                    count = values[0]
                output.append(' '.join(map(str, values)))
            yield '\n'.join(output) + '\n'
