import argparse
from . import models, benchmark


def main():
    parser = argparse.ArgumentParser(prog="python -m opendive")
    sub = parser.add_subparsers(dest="cmd")
    serve = sub.add_parser("serve")
    serve.add_argument("--port", type=int, default=8734)
    sub.add_parser("models")
    bench = sub.add_parser("benchmark")
    bench.add_argument("--model", action="append", help="Repeat to compare models. Defaults to all local models.")
    bench.add_argument("--suite", choices=(*benchmark.SUITES, *benchmark.EXTENDED, "core", "extended", "all"), default="core")
    bench.add_argument("--seed", type=int, default=0, help="Vary extended cases. Public leaderboard uses seed 0.")
    bench.add_argument("--out", default="results.json")
    args = parser.parse_args()
    if args.cmd == "models":
        for item in models.available():
            print(item["id"], item["provider"], "vision" if item["vision"] else "sandbox")
    elif args.cmd == "benchmark":
        available = models.available()
        names = args.model or [m["id"] for m in available if m["id"] != "rules"]
        chosen = [m for m in available if m["id"] in names]
        if not chosen or set(names) != {m["id"] for m in chosen}:
            parser.error("Check local model IDs with python -m opendive models.")
        if args.suite in benchmark.VISUAL and not all(m["vision"] for m in chosen):
            if args.model:
                parser.error("Select vision-capable models for this suite.")
            chosen = [m for m in chosen if m["vision"]]
            if not chosen:
                parser.error("No local vision models available.")
        suites = {"core": list(benchmark.SUITES), "extended": list(benchmark.EXTENDED),
                  "all": [*benchmark.SUITES, *benchmark.EXTENDED]}.get(args.suite,[args.suite])
        if not 0<=args.seed<2**32 or (args.seed and not benchmark.EXTENDED.keys() & set(suites)):
            parser.error("Use a nonnegative 32-bit seed with the extended suites.")
        benchmark.run(chosen, suites, args.out, seed=args.seed)
    else:
        from .server import serve
        serve(getattr(args, "port", 8734))


if __name__ == "__main__":
    main()
