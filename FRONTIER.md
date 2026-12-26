# Frontier coding agents

**Hosted Inference Notes · 26 December 2026**

[Read the bound volume](pdf/frontier-coding-agents.pdf) or open an
individual manuscript in [preprints](preprints/). Each LaTeX file is a
standalone article with its bibliography included. Working papers have
no external submission or review status implied.

## Where to start

* [30 · Retry order](preprints/30-verified-retries.pdf) includes an
  [offline CSV tool](supplement/research-frontier/README.md). It estimates
  savings from reordering two attempts and bounds the effect of their
  unknown pairing. Use only when a reliable check is available.
* [31 · Waiting](preprints/31-waiting.pdf) measures a host extension for
  processes that finish soon after the initial wait. See its
  [zero-gain control](supplement/research-poll/README.md).
* [32 · Effort](preprints/32-reasoning-effort.pdf) tests specification
  length against a randomized effort mix and a second model family.
* [33 · File writes](preprints/33-literal-writes.pdf) tests an exact
  shell rewrite and the risks of old source views.
* [34 · Retry signals](preprints/34-retry-signals.pdf) checks the actual
  utility of a recent shell failure as a trigger for a fresh attempt.
* [35 · Explicit waits](preprints/35-explicit-waits.pdf) bounds a
  possible explanation for the serial time penalty in paper 30.
* [36 · Claude Code accounting](preprints/36-cache-accounting.pdf) includes
  an [offline meter](supplement/research-usage/README.md) for recorded
  Opus 5.5 usage. A client estimate is distinct from an invoice.

## Verify offline

From the directory containing this guide, run with Python 3.13 or 3.15.

```sh
python3 -B supplement/verify_frontier.py
python3 -B supplement/verify_frontier.py 30 36 --verbose
```

The first command uses bundled observations, digests, frozen estimates and
unit tests. The second selects two studies. Neither command calls a model
or downloads data. Some studies release aggregates only. The individual
study guides distinguish arithmetic and fixture checks from regeneration
with separate pinned input archives. Full model traces are not distributed.

## Build the papers

With TeX Live, latexmk, pdfLaTeX, microtype and uv available, run

```sh
uv run build_frontier.py
uv run build_frontier.py verify
```

The build compiles the single-file sources, creates one self-contained
`.tar.gz` per manuscript in `dist/frontier-manuscripts`, then rebuilds each
in isolation. It compares the PDF bytes between builds. It checks text,
rendered pages, fonts, bookmarks and internal links in the combined PDF.
The review archive is written to `downloads/frontier-coding-agents.zip`.
The archive includes those source packages under `manuscripts/`.
The verification command checks a built archive without invoking TeX.
If PyMuPDF 1.26.5 is installed, `python3 -B build_frontier.py` also works.
Nothing is uploaded by these commands.
