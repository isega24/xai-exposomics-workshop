#!/usr/bin/env python3
"""Draw every figure of the deck into slides/figures/, plus numbers.json.

The numbers quoted on the slides come from numbers.json, written by the same run that draws
the figures, so a slide and its figure cannot drift apart.

Run:  python scripts/make_figures.py   (packages in scripts/requirements.txt)
"""
import json
import pathlib

from figures import basics, explain, exposomics, metrics, toolbox, trust

OUT = pathlib.Path(__file__).resolve().parents[1] / "slides" / "figures"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    numbers = {}
    for module in (basics, metrics, explain, toolbox, exposomics, trust):
        name = module.__name__.rsplit(".", 1)[-1]
        numbers[name] = module.make(OUT)
        print(f"{name}: done")
    (OUT / "numbers.json").write_text(json.dumps(numbers, indent=2) + "\n")
    print(f"wrote {len(list(OUT.glob('*.png')))} figures to {OUT}")


if __name__ == "__main__":
    main()
