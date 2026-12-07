# Session 10: eXplainable Artificial Intelligence (XAI) for making predictions in exposomics

Materials of Session 10 of the *Multi-Omics Data Integration in Human Exposome Studies*
Workshop Series (ISGlobal).

- Date: Wednesday 2 December 2026, 16:00-18:00 CET
- Format: online, live
- Speakers: María Arteaga Jover (University of Granada / ISGlobal) and
  Iván Sevillano (DaSCI, University of Granada)

The session has two halves. Part 1 (Iván Sevillano) is the theory: machine-learning basics,
metrics, when an explanation is worth trusting, and how the toolbox behaves on exposome data.
Part 2 (María Arteaga Jover) is the applied half: imbalanced regression, relevance-aware
metrics, missing data, and a hands-on session on a public exposome cohort.

## Start here

| I want to | Open |
| --- | --- |
| Work through the hands-on session | [`hands_on/XAI_Exposomics_HandsOn.html`](hands_on/XAI_Exposomics_HandsOn.html) |
| Read the R code on its own | [`hands_on/XAI_Exposomics_HandsOn.R`](hands_on/XAI_Exposomics_HandsOn.R) |
| Read the slides | [`slides/xai_exposomics.pdf`](slides/xai_exposomics.pdf) |
| Read the session outline and references | [`guion.md`](guion.md) |
| Check an exposomics term | [`docs/glosario-exposomica.md`](docs/glosario-exposomica.md) |

## The hands-on session

`hands_on/XAI_Exposomics_HandsOn.html` is a single self-contained file: figures, code and
results are embedded, so it opens in any browser with no server and no installation. It covers
missing data and imputation, imbalanced regression and relevance-based metrics, resampling with
SMOGN and SMOTER, predictive modelling, and global and local explanations including SHAP.
Topics, data and terms of use are detailed in [`hands_on/README.md`](hands_on/README.md).

To run the code yourself:

1. Download `exposome_NA.RData` and `codebook.xlsx` from the
   [ISGlobal Exposome Data Challenge 2021](https://github.com/isglobal-exposomeHub/ExposomeDataChallenge2021)
   and place both in a `data/` directory next to the script.
2. Open `hands_on/XAI_Exposomics_HandsOn.R` in RStudio and run it section by section. The
   script installs any missing package on its first run.

The data is **not** redistributed here; it stays under its own terms at the source above.

## The slides

`slides/xai_exposomics.pptx` is the deck, 40 slides, and `slides/xai_exposomics.pdf` is the
same file exported for reading. Every slide has speaker notes with the talking points and the
minutes it should take; Part 1 runs in six blocks with about 44.5 minutes of material for a
45-minute slot.

## Reproducing the deck

The deck is generated, not hand-edited: `guion.md` holds the content, and the build draws the
figures and writes the slides.

```
python3 -m venv .venv && .venv/bin/pip install -r scripts/requirements.txt
.venv/bin/python scripts/make_figures.py         # slides/figures/*.png and numbers.json, about 1.5 min
.venv/bin/python scripts/build_deck.py           # slides/xai_exposomics.pptx
.venv/bin/python scripts/build_deck.py --check   # the deck on disk still matches numbers.json
```

- `slides/template.pptx` is the untouched template the build starts from, so running it twice
  gives the same file.
- Every number the deck quotes from a simulation (the toy cohort, the metrics, the Shapley
  shares, the block counts, the Part 1 clock) is read from `slides/figures/numbers.json`,
  written by the same run that draws the figures.
- The deck records a sha256 of `numbers.json` and of every figure it was built from.
  `--check` recomputes it and fails when the figures or the numbers changed and the deck was
  not rebuilt; the build also fails, naming the slide, when a text does not fit its box.
- The deck uses Aptos. LibreOffice and Google Slides substitute it, so check the file in the
  application you present from before re-exporting.
- The `.pptx` is binary: git cannot diff or merge it. Never edit it by hand; rebuild it.

## Licence and credits

See [`LICENSE.md`](LICENSE.md). The hands-on material is © 2026 María Arteaga Jover and is
published here at her request; its terms of use, including the non-commercial restriction, are
in [`hands_on/README.md`](hands_on/README.md). Code adapted from the `uba` package remains
under GPL-2, see `hands_on/LICENSE-uba.txt`.
