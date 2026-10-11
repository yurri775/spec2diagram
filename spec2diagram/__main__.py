"""Command line: python -m spec2diagram spec.json -o diagram.svg [-o diagram.pptx]"""
import argparse
import sys

from . import SpecError, render


def main() -> int:
    ap = argparse.ArgumentParser(prog="spec2diagram", description=__doc__)
    ap.add_argument("spec", help="path to a JSON spec")
    ap.add_argument("-o", "--out", action="append", required=True, help="output file (.svg or .pptx), repeatable")
    args = ap.parse_args()
    try:
        for out in args.out:
            print(render(args.spec, out))
    except SpecError as e:
        print(f"invalid spec: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
