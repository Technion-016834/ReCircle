"""Train/test split and grouped CV folds for M3 (ReCircle).

Rows that share an identical Description_ML, an identical Name or an Entity_Group
are one group, and a group never appears on both sides of a split.
Folds are also balanced by class. (sklearn's StratifiedGroupKFold does the same
job, but only from version 1.0; this version also runs on sklearn 0.22.)
"""
import numpy as np

SEED = 42          # fixed before any model was run
TEST_FOLDS = 3     # test = 1 of 3 folds, about a third of the rows


def make_groups(df, cols=("Description_ML", "Name", "Entity_Group")):
    """Connected components: rows linked by an equal value in any of cols."""
    parent = list(range(len(df)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for c in cols:
        first = {}
        for i, v in enumerate(df[c]):
            if isinstance(v, str) and v.strip():
                j = first.setdefault(v.strip(), i)
                parent[find(i)] = find(j)
    return np.array([find(i) for i in range(len(df))])


def grouped_folds(y, groups, k, seed):
    """Fold number (0..k-1) per row. Big groups are placed first, each in the
    fold that currently has the fewest rows of the group's main class."""
    y, groups = np.asarray(y), np.asarray(groups)
    rng = np.random.RandomState(seed)
    ids, sizes = np.unique(groups, return_counts=True)
    order = rng.permutation(len(ids))
    order = order[np.argsort(-sizes[order], kind="stable")]
    count = {c: np.zeros(k) for c in np.unique(y)}
    total = np.zeros(k)
    fold = np.empty(len(y), dtype=int)
    for g in ids[order]:
        rows = np.where(groups == g)[0]
        classes, n = np.unique(y[rows], return_counts=True)
        main = classes[n.argmax()]
        tie_break = rng.rand(k)
        best = np.lexsort((tie_break, total, count[main]))[0]
        fold[rows] = best
        for c, m in zip(classes, n):
            count[c][best] += m
        total[best] += len(rows)
    return fold


def train_test_mask(df, target="Primary_Category"):
    """Boolean arrays (is_train, is_test)."""
    fold = grouped_folds(df[target], make_groups(df), TEST_FOLDS, SEED)
    return fold != 0, fold == 0
