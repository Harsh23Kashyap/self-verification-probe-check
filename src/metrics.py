"""Pooled and within-trace ranking metrics, calibration, and a problem-cluster bootstrap."""
import numpy as np


def _pair_counts(pos, neg):
    """(wins + 0.5 * ties, number of pairs) for scores of positives against negatives."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return 0.0, 0
    neg_sorted = np.sort(neg)
    below = np.searchsorted(neg_sorted, pos, side="left")
    at_or_below = np.searchsorted(neg_sorted, pos, side="right")
    return float(below.sum() + 0.5 * (at_or_below - below).sum()), len(pos) * len(neg)


def auc(scores, labels):
    scores, labels = np.asarray(scores, float), np.asarray(labels, bool)
    w, n = _pair_counts(scores[labels], scores[~labels])
    return w / n if n else float("nan")


def within_auc(scores, labels, groups, weighting="pairs"):
    """AUC over pairs that share a group (trace). 'pairs' weights every discordant pair
    equally; 'groups' averages the per-trace AUCs over traces that have both classes."""
    scores, labels, groups = np.asarray(scores, float), np.asarray(labels, bool), np.asarray(groups)
    wins = total = 0.0
    per = []
    for g in np.unique(groups):
        m = groups == g
        w, n = _pair_counts(scores[m & labels], scores[m & ~labels])
        if n:
            wins += w
            total += n
            per.append(w / n)
    if weighting == "groups":
        return float(np.mean(per)) if per else float("nan")
    return wins / total if total else float("nan")


def pair_split(labels, groups):
    """(within-trace discordant pairs, all discordant pairs, traces with both classes)."""
    labels, groups = np.asarray(labels, bool), np.asarray(groups)
    within, mixed = 0, 0
    for g in np.unique(groups):
        m = groups == g
        p, q = int((m & labels).sum()), int((m & ~labels).sum())
        within += p * q
        mixed += int(p > 0 and q > 0)
    return within, int(labels.sum()) * int((~labels).sum()), mixed


def ece(labels, probs, n_bins=10):
    """Equal-width bins on [0, 1) as in the authors' evaluation script (a score of exactly 1.0 falls in no bin)."""
    y, p = np.asarray(labels, float), np.asarray(probs, float)
    edges = np.linspace(0, 1, n_bins + 1)
    total = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (p >= lo) & (p < hi)
        if m.any():
            total += abs(y[m].mean() - p[m].mean()) * m.sum()
    return total / len(y)


def brier(labels, probs):
    y, p = np.asarray(labels, float), np.asarray(probs, float)
    return float(np.mean((p - y) ** 2))


def cluster_bootstrap(stat, groups, n_boot=10000, seed=0):
    """Resample whole groups with replacement. stat(idx, copy_ids) -> float, where copy_ids gives
    each resampled copy of a group its own id so a duplicated trace never pairs with its copy.
    Returns (draws, 2.5th percentile, 97.5th percentile)."""
    groups = np.asarray(groups)
    uniq = np.unique(groups)
    members = [np.flatnonzero(groups == g) for g in uniq]
    rng = np.random.default_rng(seed)
    draws = np.empty(n_boot)
    for b in range(n_boot):
        pick = rng.integers(0, len(uniq), size=len(uniq))
        idx = np.concatenate([members[j] for j in pick])
        copy_ids = np.repeat(np.arange(len(pick)), [len(members[j]) for j in pick])
        draws[b] = stat(idx, copy_ids)
    finite = draws[np.isfinite(draws)]
    return draws, float(np.percentile(finite, 2.5)), float(np.percentile(finite, 97.5))
