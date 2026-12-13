"""
Writes the report of a Checker as text (.txt) and HTML (.html, plots embedded), as in the original.

    txt_path, html_path = write_reports(check, "reports/setpoint_test_testcase2")
    print(summary_text(check))
"""
import datetime
import os
import platform

import numpy as np
import pandas as pd

from analyzer.loader import TIME_COLUMN
from analyzer.quality import recording_info, signal_table, used_signals

WIDTH = 100
ZOOM_PAD = 0.5          # seconds shown before/after a failure in the zoom plot


# ---- shared information ------------------------------------------------------------

def info(check):
    """[(label, text), ...] for the head of the report."""
    lines = [("Testcase", check.testcase), ("Data", os.path.abspath(check.csv_path))]
    if TIME_COLUMN in check.signals:
        t = check.signals[TIME_COLUMN][TIME_COLUMN]
        lines.append(("Lines", "{:,}   ({:.3f} s ... {:.3f} s)".format(len(t), t.min(), t.max())))
    lines.append(("Signals", "{} in the recording".format(len([n for n in check.signals if n != TIME_COLUMN]))))
    lines.append(("Created", "{:%Y-%m-%d %H:%M:%S}   (Python {}, pandas {}, numpy {})".format(
        datetime.datetime.now(), platform.python_version(), pd.__version__, np.__version__)))
    if check.timing:
        lines.append(("Run time", ", ".join("{} {:.2f} s".format(k, v) for k, v in check.timing.items())))
    return lines


def quality(check):
    """(info lines, (headers, rows)) of the data quality part."""
    return recording_info(check.signals), signal_table(check.signals, used_signals(check))


def counts_text(check):
    text = ", ".join("{} {}".format(n, s) for s, n in check.counts().items() if n) or "no requirements"
    n_warn = sum(len(r.warnings) for r in check.results)
    return text + ("; {} warning(s)".format(n_warn) if n_warn else "")


def checked_text(r):
    """'60 checked, 1 failed, max delay 0.290 s (limit 0.300 s)'"""
    if not r.n_checked:
        return ""
    parts = ["{} checked, {} failed".format(r.n_checked, r.n_failed)]
    if r.delays is not None and len(r.delays):
        parts.append("max delay {:.3f} s".format(float(np.max(r.delays))) +
                     (" (limit {:.3f} s)".format(r.limit) if r.limit is not None else ""))
    if r.warnings:
        parts.append("{} warning(s)".format(len(r.warnings)))
    return ", ".join(parts)


def delay_text(r):
    """'delays: min 0.040 s, mean 0.045 s, max 0.050 s (limit 0.100 s, smallest margin 0.050 s)'"""
    if r.delays is None or not len(r.delays):
        return ""
    d = r.delays
    text = "delays: min {:.3f} s, mean {:.3f} s, max {:.3f} s".format(d.min(), d.mean(), d.max())
    if r.limit is not None:
        margin = r.limit - float(d.max())
        text += " (limit {:.3f} s, smallest margin {:.3f} s)".format(r.limit, 0.0 if abs(margin) < 1e-9 else margin)
    return text


# ---- text -----------------------------------------------------------------------------

def summary_text(check):
    """The result table (also printed on the console)."""
    w = max([3] + [len(r.id) for r in check.results])
    lines = [" RESULT: {}   ({})".format(check.overall(), counts_text(check)), "",
             " {:<{w}}  {:<12}  {}".format("Req", "Status", "Description", w=w),
             " {}  {}  {}".format("-" * w, "-" * 12, "-" * 40)]
    for r in check.results:
        notes = " [{} warning(s)]".format(len(r.warnings)) if r.warnings else ""
        lines.append(" {:<{w}}  {:<12}  {}{}".format(r.id, r.status(), r.description, notes, w=w))
    return "\n".join(lines)


def _table_lines(headers, rows):
    cells = [list(map(str, headers))] + [list(map(str, row)) for row in rows]
    widths = [max(len(row[i]) for row in cells) for i in range(len(headers))]

    def fmt(row):
        return "  ".join(c.ljust(w) for c, w in zip(row, widths))
    return [fmt(cells[0]), fmt(["-" * w for w in widths])] + [fmt(row) for row in cells[1:]]


def text_report(check):
    out = ["=" * WIDTH, " " + check.title, "=" * WIDTH]
    out += [" {:<9}: {}".format(k, v) for k, v in info(check)]
    out += ["", summary_text(check), ""]
    if check.plots:
        out.append(" Plots (in the HTML report): " + "; ".join(p[0] for p in check.plots))
    q_info, (q_head, q_rows) = quality(check)
    out += ["", "=" * WIDTH, " Data quality", "=" * WIDTH]
    out += [" {}: {}".format(k, v) for k, v in q_info]
    if q_rows:
        out += [""] + ["  " + line for line in _table_lines(q_head, q_rows)]
    out += ["", "=" * WIDTH, " Details", "=" * WIDTH]
    for r in check.results:
        out += ["", "[{}] {}  -  {}".format(r.id, r.status(), r.description)]
        out += ["    " + s for s in (r.summary, r.reason, checked_text(r)) if s]
        if r.where:
            out.append("    defined in " + r.where)
        out += ["    WARNING: " + w for w in r.warnings]
        if delay_text(r):
            out.append("    " + delay_text(r))
        for title, lines, n, mark in (("Failed", r.failed_lines, r.n_failed, "FAIL"),
                                      ("Passed", r.passed_lines, r.n_passed, "ok  ")):
            if lines:
                out.append("    {}:".format(title))
                out += ["      {}  {}".format(mark, line) for line in lines]
                if n > len(lines):
                    out.append("      ... and {} more".format(n - len(lines)))
        out += ["    " + note for note in r.notes]
    return "\n".join(out) + "\n"


# ---- plots ------------------------------------------------------------------------------

def make_plots(check):
    """{'custom': [(title, png), ...], <result index>: png}.  Empty if matplotlib is missing."""
    try:
        from analyzer.plotting import plot_png
    except ImportError:
        return {}
    times = check.signals[TIME_COLUMN][TIME_COLUMN] if TIME_COLUMN in check.signals else None
    start = float(times.min()) if times is not None else 0.0
    end = float(times.max()) if times is not None else float("inf")

    plots = {"custom": []}
    for title, names, t0, t1 in check.plots:
        if names:     # None or a time outside the recording = start / end of the recording
            t0 = start if t0 is None else max(t0, start)
            t1 = end if t1 is None else min(t1, end)
            plots["custom"].append((title, plot_png(check.signals, names, t0, t1, title)))
    for i, r in enumerate(check.results):
        names = [n for n in r.signals if n in check.signals]
        if r.n_failed and r.zoom and names:
            z0, z1 = r.zoom
            pad = max(ZOOM_PAD, 0.25 * (z1 - z0))
            t0, t1 = max(start, z0 - pad), min(end, z1 + pad)
            plots[i] = plot_png(check.signals, names, t0, t1, "{} - first failure".format(r.id),
                                [t for t in r.fail_times if t0 <= t <= t1], band=(z0, z1))
    return plots


def write_reports(check, base_path):
    """Write <base_path>.txt and <base_path>.html; returns both paths."""
    from analyzer.html_report import html_report

    os.makedirs(os.path.dirname(base_path) or ".", exist_ok=True)
    txt, htm = base_path + ".txt", base_path + ".html"
    with open(txt, "w", encoding="utf-8") as f:
        f.write(text_report(check))
    with open(htm, "w", encoding="utf-8") as f:
        f.write(html_report(check, make_plots(check)))
    return txt, htm
