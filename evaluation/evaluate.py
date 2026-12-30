"""Evaluation of the Gesture-Key Garage Door (Scenario A vs Scenario B).

Input:  garage.messages.json  (MongoDB Atlas -> garage.messages -> Export Data -> JSON)
Output: the numbers for the report table, printed, and three graphs:
        b_rate.png, b_latency.png, cdf.png

Run:    pip install matplotlib
        python evaluate.py garage.messages.json
"""
import collections
import json
import statistics as st
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLUE, ORANGE, TEXT, TEXT2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"


def load(path):
    msgs = json.load(open(path))
    for m in msgs:
        m["rt"] = datetime.fromisoformat(m["received_at"]["$date"].replace("Z", "+00:00")).timestamp()
    return sorted(msgs, key=lambda m: m["rt"])


def split_runs(msgs):
    """The Pico starts seq from 1 after every restart, so a new run starts when
    seq drops back, or after a pause of more than 2 hours."""
    runs, prev = [], None
    for m in msgs:
        if prev is None or m["seq"] == 1 or m["seq"] < 0.5 * prev["seq"] or m["rt"] - prev["rt"] > 7200:
            runs.append([])
        runs[-1].append(m)
        prev = m
    return runs


def percentile(values, p):
    v = sorted(values)
    k = (len(v) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return v[f] + (v[c] - v[f]) * (k - f)


def lost(run):
    """Every gap between consecutive seq numbers = lost messages."""
    s = sorted(set(m["seq"] for m in run))
    return sum(b - a - 1 for a, b in zip(s, s[1:]))


def relative(run):
    """Latency minus the lowest latency of the run (removes the Pico/laptop clock offset)."""
    base = min(m["latency_ms"] for m in run)
    return [m["latency_ms"] - base for m in run]


def report(name, runs):
    msgs = [m for r in runs for m in r]
    rel = [x for r in runs for x in relative(r)]
    dur = sum(r[-1]["rt"] - r[0]["rt"] for r in runs)
    sent = sum(len(set(m["seq"] for m in r)) + lost(r) for r in runs)
    n_lost = sum(lost(r) for r in runs)
    print(f"\n=== Scenario {name} ===")
    print(f"runs: {len(runs)}   total time: {dur:.1f} s")
    print(f"received: {len(msgs)}   sent: {sent}   lost: {n_lost} ({100 * n_lost / sent:.1f} %)")
    print(f"messages per second: {len(msgs) / dur:.2f}")
    print("lowest measured latency per run (clock offset):", [min(m["latency_ms"] for m in r) for r in runs])
    print(f"relative latency: median {st.median(rel):.0f} ms, average {st.mean(rel):.0f} ms, "
          f"95 % below {percentile(rel, 95):.0f} ms, highest {max(rel):.0f} ms")
    return rel


def style():
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
                         "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
                         "grid.linewidth": 0.6})


def main(path):
    msgs = load(path)
    a_runs = split_runs([m for m in msgs if m.get("sc") == "A"])
    b = [m for m in msgs if m.get("sc") == "B"]
    rel_a = report("A (events only)", a_runs)
    rel_b = report("B (events + gyro readings)", [b])

    style()
    t0 = b[0]["rt"]
    end = b[-1]["rt"] - t0

    # 1) Scenario B: messages received per second
    per_sec = collections.Counter(int(m["rt"] - t0) for m in b)
    xs = range(int(end) + 1)
    fig, ax = plt.subplots(figsize=(6.4, 2.2))
    ax.plot(xs, [per_sec.get(i, 0) for i in xs], color=BLUE, lw=1.2)
    ax.set_xlabel("Time since start of test (s)")
    ax.set_ylabel("Messages per second")
    ax.set_xlim(0, end)
    ax.set_ylim(0, max(per_sec.values()) + 8)
    fig.tight_layout()
    fig.savefig("b_rate.png", dpi=150)
    plt.close(fig)

    # 2) Scenario B: relative latency over time
    base = min(m["latency_ms"] for m in b)
    fig, ax = plt.subplots(figsize=(6.4, 2.6))
    ax.plot([m["rt"] - t0 for m in b], [m["latency_ms"] - base for m in b], color=BLUE, lw=0.8)
    ax.set_xlabel("Time since start of test (s)")
    ax.set_ylabel("Relative latency (ms)")
    ax.set_xlim(0, end)
    fig.tight_layout()
    fig.savefig("b_latency.png", dpi=150)
    plt.close(fig)

    # 3) Both scenarios: share of messages within a given relative latency
    fig, ax = plt.subplots(figsize=(6.4, 2.8))
    for values, color, label in ((sorted(rel_a), ORANGE, "Scenario A (events only)"),
                                 (sorted(rel_b), BLUE, "Scenario B (events + gyro)")):
        ax.step(values, [(i + 1) / len(values) * 100 for i in range(len(values))],
                where="post", color=color, lw=2, label=label)
    ax.set_xlim(0, 1000)
    ax.set_ylim(0, 101)
    ax.set_xlabel("Relative latency (ms)")
    ax.set_ylabel("Messages at or below (%)")
    ax.legend(frameon=False, loc="lower right", labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig("cdf.png", dpi=150)
    plt.close(fig)
    print("\nSaved b_rate.png, b_latency.png and cdf.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "garage.messages.json")
