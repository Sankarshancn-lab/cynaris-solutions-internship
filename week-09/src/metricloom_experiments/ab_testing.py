"""Simulated fixed-horizon randomized checkout experiment. No customer data."""
from math import sqrt

import numpy as np
from scipy.stats import norm

PARAMS = {
    "seed": 74,
    "per_arm": 4000,
    "control_probability": 0.12,
    "treatment_probability": 0.135,
    "alpha": 0.05,
    "control": "standard checkout",
    "treatment": "simplified checkout",
    "metric": "completion per simulated visitor",
    "design": "SIMULATED, fixed horizon, randomized 1:1",
}


def compare(a: int, n: int, b: int, m: int, alpha: float = 0.05) -> dict:
    """Two-sided pooled z test and unpooled large-sample interval for B minus A."""
    if not 0 < alpha < 1 or min(a, n - a, b, m - b) < 10:
        raise ValueError("Require valid alpha and at least 10 successes and failures per arm")
    pa, pb = a / n, b / m
    pooled = (a + b) / (n + m)
    diff = pb - pa
    z = diff / sqrt(pooled * (1 - pooled) * (1 / n + 1 / m))
    width = float(norm.isf(alpha / 2)) * sqrt(pa * (1 - pa) / n + pb * (1 - pb) / m)
    return {
        "control_successes": int(a), "treatment_successes": int(b),
        "control_rate": pa, "treatment_rate": pb, "effect_pp": 100 * diff,
        "ci_low_pp": 100 * (diff - width), "ci_high_pp": 100 * (diff + width),
        "z_statistic": z, "p_value": float(2 * norm.sf(abs(z))),
    }


def simulate() -> dict:
    rng = np.random.default_rng(PARAMS["seed"])
    n = PARAMS["per_arm"]
    assigned = rng.permutation(2 * n) < n
    probs = np.where(assigned, PARAMS["treatment_probability"], PARAMS["control_probability"])
    outcomes = rng.random(2 * n) < probs
    a = int(outcomes[~assigned].sum())
    b = int(outcomes[assigned].sum())
    return compare(a, n, b, n, PARAMS["alpha"])


def interpretation(metrics: dict) -> str:
    decision = ("Reject equal completion rates" if metrics["p_value"] < PARAMS["alpha"]
                else "Insufficient evidence to reject equal completion rates")
    return (f"SIMULATED only. {decision} at alpha 0.05. "
            f"B minus A: {metrics['effect_pp']:+.2f} percentage points "
            f"(95% CI {metrics['ci_low_pp']:+.2f} to {metrics['ci_high_pp']:+.2f}). "
            "Synthetic probabilities were specified in advance. No real sales impact inferred.")


def plot(metrics: dict):
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.3), layout="constrained")
    fig.suptitle("SIMULATED checkout experiment", fontweight="bold")
    rates = [100 * metrics[k + "_rate"] for k in ("control", "treatment")]
    bars = axes[0].bar(["Standard", "Simplified"], rates, color=["#435676", "#008376"])
    axes[0].bar_label(bars, fmt="%.2f%%", padding=4)
    axes[0].set_ylim(0, max(rates) * 1.2)
    axes[0].set_ylabel("Visitors completing checkout (%)")
    effect = metrics["effect_pp"]
    axes[1].axvline(0, linestyle="--", color="grey")
    axes[1].errorbar(effect, 0, xerr=[[effect - metrics["ci_low_pp"]],
                                     [metrics["ci_high_pp"] - effect]],
                     fmt="o", capsize=7, color="#008376")
    axes[1].set_yticks([])
    axes[1].set_xlabel("B minus A (percentage points)")
    axes[1].set_title(f"95% interval, two-sided p = {metrics['p_value']:.4f}")
    return fig
