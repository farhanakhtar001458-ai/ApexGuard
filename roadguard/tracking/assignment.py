"""Linear assignment (Hungarian / Kuhn-Munkres) for track↔detection matching.

Self-contained implementation (ADR-004): no SciPy dependency.
Validated by tests/test_tracking.py against brute-force optimal cost for small matrices.
"""

from __future__ import annotations

import numpy as np


def hungarian(cost: np.ndarray) -> list[tuple[int, int]]:
    """Solve the assignment problem for a rectangular cost matrix.

    Returns list of (row, col) pairs with minimum total cost.
    Rows/cols not matched are simply absent (dummy assignments cost 0 are skipped).
    """
    if cost.size == 0:
        return []
    cost = np.asarray(cost, dtype=np.float64)
    n_rows, n_cols = cost.shape
    n = max(n_rows, n_cols)
    # pad to square with a large constant so dummy pairs are never preferred
    pad_value = cost.max() + 1.0 + abs(cost.min()) if cost.size else 1.0
    a = np.full((n, n), pad_value, dtype=np.float64)
    a[:n_rows, :n_cols] = cost

    # --- Hungarian algorithm (potential formulation, O(n^3)) ---
    u = np.zeros(n + 1)
    v = np.zeros(n + 1)
    p = np.zeros(n + 1, dtype=int)   # p[j] = row assigned to column j
    way = np.zeros(n + 1, dtype=int)
    INF = float("inf")
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = np.full(n + 1, INF)
        used = np.zeros(n + 1, dtype=bool)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta = INF
            j1 = -1
            for j in range(1, n + 1):
                if not used[j]:
                    cur = a[i0 - 1, j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            for j in range(n + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1

    pairs: list[tuple[int, int]] = []
    for j in range(1, n + 1):
        i = p[j]
        if i == 0:
            continue
        r, c = i - 1, j - 1
        if r < n_rows and c < n_cols and a[r, c] < pad_value:
            pairs.append((r, c))
    return sorted(pairs)


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Pairwise IoU between xyxy boxes. a:(N,4) b:(M,4) → (N,M)."""
    if a.size == 0 or b.size == 0:
        return np.zeros((len(a), len(b)), dtype=np.float64)
    ax1, ay1, ax2, ay2 = a[:, 0:1], a[:, 1:2], a[:, 2:3], a[:, 3:4]
    bx1, by1, bx2, by2 = b[:, 0], b[:, 1], b[:, 2], b[:, 3]
    ix1 = np.maximum(ax1, bx1)
    iy1 = np.maximum(ay1, by1)
    ix2 = np.minimum(ax2, bx2)
    iy2 = np.minimum(ay2, by2)
    iw = np.maximum(0.0, ix2 - ix1)
    ih = np.maximum(0.0, iy2 - iy1)
    inter = iw * ih
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union = area_a + area_b - inter
    return np.where(union > 0, inter / union, 0.0)
