"""First local contest loop for tasks with a verified integer-vector contract."""
import argparse
import itertools
import json
import random
import re
from pathlib import Path

from model.client import propose
from runner.sandbox import execute


def valid(data, bounds):
    values = data.split()
    return len(values) == len(bounds) and all(
        re.fullmatch(r"[+-]?[0-9]{1,18}", value) and low <= int(value) <= high
        for value, (low, high) in zip(values, bounds)
    )


def candidates(statement, bounds, seed):
    yield from re.findall(r"\*\*Ввод\*\*\s*```[^\n]*\n(.*?)```", statement, re.S)
    for edge in itertools.product(*(sorted({low, min(low + 1, high), high}) for low, high in bounds)):
        yield " ".join(map(str, edge)) + "\n"
    randomizer = random.Random(seed)
    while True:
        yield " ".join(str(randomizer.randint(low, high)) for low, high in bounds) + "\n"


def run(args):
    task = args.tasks.resolve()
    task_id = task.name
    if not task_id.isdecimal():
        raise ValueError("Expected a numeric task directory")
    statement = (task / "statement.md").read_text()
    oracle = task / f"{task_id}-correct.py"
    opened = {path.stem: path for path in sorted(task.glob(f"{task_id}-[0-9]*.py"))}
    if not oracle.is_file() or not opened:
        raise ValueError("This runner requires Python solutions and a Python oracle")
    bounds = [tuple(map(int, value.split(":"))) for value in args.bounds.split(",")]
    if any(len(pair) != 2 or pair[0] > pair[1] for pair in bounds):
        raise ValueError("Expected one ordered min:max range per field")
    args.output.mkdir(parents=True, exist_ok=False)
    tried = set()

    def check(data):
        if not valid(data, bounds):
            return
        data = " ".join(data.split()) + "\n"
        if data in tried:
            return
        tried.add(data)
        status, expected = execute(oracle, data, args.timeout)
        if status != "ok":
            return
        for pair, solution in list(opened.items()):
            status, actual = execute(solution, data, args.timeout)
            if status == "error" or (status == "ok" and actual.split() != expected.split()):
                (args.output / f"{pair}.in").write_text(data)
                (args.output / f"{pair}.json").write_text(json.dumps({
                    "pair": pair, "status": "runtime_error" if status == "error" else "wrong_answer",
                    "expected": expected.decode(errors="replace"),
                    "actual": actual.decode(errors="replace"),
                }, indent=2))
                print(f"{pair}: found_local", flush=True)
                del opened[pair]

    for data in itertools.islice(candidates(statement, bounds, args.seed), args.inputs):
        if not opened:
            break
        check(data)
    for solution in itertools.islice(list(opened.values()), args.requests):
        if solution.stem in opened:
            try:
                proposed = propose(statement, solution.read_text(), sorted(tried)[:12], args.max_tokens)
            except (KeyError, ValueError, OSError) as error:
                print(f"Qwen paused: {type(error).__name__}")
                break
            for data in proposed:
                if opened:
                    check(data)
    print("Open pairs:", ", ".join(opened) or "none")


def replay(args):
    task = args.tasks.resolve()
    pair = args.input.stem
    if not re.fullmatch(rf"{re.escape(task.name)}-[0-9]+", pair):
        raise ValueError("Input filename must identify a pair in this task")
    data = args.input.read_text()
    for source in (task / f"{task.name}-correct.py", task / f"{pair}.py"):
        status, output = execute(source, data, args.timeout)
        print(f"{source.name}: {status} {output.decode(errors='replace').strip()}")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("run")
    search.add_argument("--tasks", required=True, type=Path)
    search.add_argument("--bounds", required=True, help="Verified independent integer bounds, e.g. 1:10,0:5")
    search.add_argument("--output", required=True, type=Path)
    search.add_argument("--inputs", type=int, default=30)
    search.add_argument("--seed", type=int, default=0)
    search.add_argument("--timeout", type=float, default=5)
    search.add_argument("--requests", type=int, default=0)
    search.add_argument("--max-tokens", type=int, default=512)
    reproduction = commands.add_parser("replay")
    reproduction.add_argument("--tasks", required=True, type=Path)
    reproduction.add_argument("--input", required=True, type=Path)
    reproduction.add_argument("--timeout", type=float, default=5)
    args = parser.parse_args()
    if args.command == "replay":
        replay(args)
        return
    if args.inputs < 0 or args.requests < 0 or args.max_tokens <= 0 or args.timeout <= 0:
        parser.error("Search budgets must be nonnegative and execution limits positive")
    run(args)


if __name__ == "__main__":
    main()
