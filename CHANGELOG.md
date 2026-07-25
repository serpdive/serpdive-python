# Changelog

## 0.2.1 — 2026-07-25

Fixes `serpdive.__version__`, which still reported `0.1.1` inside the 0.2.0
release: the constant was hand-written next to a version in `pyproject.toml`
and the two drifted the moment one was bumped alone. It is now read from the
installed distribution's metadata, so there is one source of truth and it
cannot go stale again.

## 0.2.0 — 2026-07-25

Adds **krill**, the free tier.

`model: "krill"` is free and unlimited under fair use: no card, no credits, no
trial clock. It returns the shortest set of sentences that still answers (about
700 tokens a search, roughly half what the usual alternatives send), one request
at a time, at low priority, and no written answer. `mako` stays the default and
is unchanged, so nothing breaks by upgrading.

- Client docstrings document the free tier. No functional change: the model is
  a plain string, so `krill` already worked.
