"""greet: says hello to someone, as text or as JSON."""

import argparse


def greeting(name, times):
    """The lines to print: one greeting per time asked."""
    return [f"Hello, {name}!" for _ in range(times)]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Say hello.")
    parser.add_argument("--name", default="world", help="who to greet")
    parser.add_argument("--times", type=int, default=1, help="how many times")
    parser.add_argument("--json", action="store_true", help="print the greetings as a JSON list")
    # Recieve the arguments, then print each greeting on its own line.
    args = parser.parse_args(argv)
    for line in greeting(args.name, args.times):
        print(line)


if __name__ == "__main__":
    main()
