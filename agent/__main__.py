"""First local contest loop for tasks with a verified integer-vector contract."""
import argparse
import hashlib
import itertools
import json
import random
import re
from pathlib import Path

from model.client import propose
from runner.sandbox import execute
from submission.adapter import reconcile
from tasks import rows


def valid(data, bounds):
    values = data.split()
    return len(values) == len(bounds) and all(
        re.fullmatch(r"[+-]?[0-9]{1,18}", value) and low <= int(value) <= high
        for value, (low, high) in zip(values, bounds)
    )


def candidates(bounds, seed):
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
    oracles = [p for p in task.glob(f"{task_id}-correct.*") if p.suffix in {".py", ".cpp"}]
    opened = {
        path.stem: path for path in sorted(task.iterdir())
        if path.suffix in {".py", ".cpp"} and re.fullmatch(rf"{task_id}-[0-9]+", path.stem)
    }
    if len(oracles) != 1 or not opened:
        raise ValueError("Expected one Python or C++ oracle and numbered solutions")
    oracle = oracles[0]
    bounds = [tuple(map(int, value.split(":"))) for value in args.bounds.split(",")]
    if any(len(pair) != 2 or pair[0] > pair[1] for pair in bounds):
        raise ValueError("Expected one ordered min:max range per field")
    args.output.mkdir(parents=True, exist_ok=False)
    tried = set()

    def check(data):
        if args.max_rows is not None:
            data = rows.normalize(data, bounds, args.max_rows)
            if data is None:
                return
        else:
            if not valid(data, bounds):
                return
            data = ("\n" if args.one_per_line else " ").join(data.split()) + "\n"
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
                    "pair": pair, "input_sha256": hashlib.sha256(data.encode()).hexdigest(),
                    "status": "runtime_error" if status == "error" else "wrong_answer",
                    "expected": expected.decode(errors="replace"),
                    "actual": actual.decode(errors="replace"),
                }, indent=2))
                print(f"{pair}: found_local", flush=True)
                del opened[pair]

    examples = re.findall(r"\*\*Ввод\*\*\s*```[^\n]*\n(.*?)```", statement, re.S)
    generated = (rows.generate(bounds, args.max_rows, args.seed) if args.max_rows is not None
                 else candidates(bounds, args.seed))
    for data in itertools.islice(itertools.chain(examples, generated), args.inputs):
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
    for stem in (f"{task.name}-correct", pair):
        sources = [p for p in task.glob(f"{stem}.*") if p.suffix in {".py", ".cpp"}]
        if len(sources) != 1:
            raise ValueError(f"Expected one source for {stem}")
        source = sources[0]
        status, output = execute(source, data, args.timeout)
        print(f"{source.name}: {status} {output.decode(errors='replace').strip()}")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    search = commands.add_parser("run")
    search.add_argument("--tasks", required=True, type=Path)
    search.add_argument("--bounds", required=True, help="Verified independent integer bounds, e.g. 1:10,0:5")
    search.add_argument("--output", required=True, type=Path)
    layouts = search.add_mutually_exclusive_group()
    layouts.add_argument("--one-per-line", action="store_true", help="Write each integer on its own line")
    layouts.add_argument("--max-rows", type=int, help="Use a count header and up to this many rows")
    search.add_argument("--inputs", type=int, default=30)
    search.add_argument("--seed", type=int, default=0)
    search.add_argument("--timeout", type=float, default=5)
    search.add_argument("--requests", type=int, default=0)
    search.add_argument("--max-tokens", type=int, help="Optional cap per Qwen response")
    reproduction = commands.add_parser("replay")
    reproduction.add_argument("--tasks", required=True, type=Path)
    reproduction.add_argument("--input", required=True, type=Path)
    reproduction.add_argument("--timeout", type=float, default=5)
    submission = commands.add_parser("submit", help="Explicitly submit or reconcile a saved finding")
    submission.add_argument("--client", required=True, type=Path)
    submission.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "submit":
        print(json.dumps(reconcile(args.client, args.input), ensure_ascii=False))
        return
    if args.command == "replay":
        replay(args)
        return
    if args.inputs < 0 or args.requests < 0 or (args.max_tokens is not None and args.max_tokens <= 0) or args.timeout <= 0:
        parser.error("Search budgets must be nonnegative and execution limits positive")
    if args.max_rows is not None and not 1 <= args.max_rows <= 1_000_000:
        parser.error("--max-rows must be between 1 and 1000000")
    run(args)


if __name__ == "__main__":
    main()
