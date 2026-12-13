"""
Timeline plots (as in the original sigcheck): one lane per signal.

    on/off signals (only 0/1)   filled step lane
    text signals (IDLE, ...)    coloured bars with the state name
    numeric signals             step line

Every signal keeps its colour in all plots of a report, and every state (IDLE, TESTING, ...)
keeps its colour too.  Red is left for failures: red dashed lines mark failures, a red band
marks the time window of the first failure.  Dots mark the actual reports (when there are not
too many).  Short pulses are drawn at least MIN_WIDTH wide, so they stay visible.

plot_png(signals, names, t0, t1, ...) -> PNG bytes for the HTML report
"""
import io
from collections import namedtuple

import numpy as np

from analyzer.loader import TIME_COLUMN

# no red in the palettes: red marks failures
SIGNAL_COLOURS = ["#1F77B4", "#FF7F0E", "#2CA02C", "#9467BD", "#8C564B", "#17BECF", "#BCBD22", "#E377C2"]
STATE_COLOURS = ["#4C78A8", "#F58518", "#54A24B", "#B279A2", "#72B7B2", "#9D755D", "#D37295"]
NEUTRAL_STATES = {"idle", "off"}         # drawn grey
NEUTRAL_COLOUR = "#9E9E9E"
MAX_DOTS = 300          # draw report dots only if a lane has fewer reports in view
MAX_POINTS = 3000       # numeric lanes with more points are reduced (min/max per pixel)
MIN_WIDTH = 0.003       # minimum drawn width of a pulse/state, as fraction of the time axis

_signal_colours = {}    # signal name -> colour, for the whole run
_state_colours = {}     # state text (lower case) -> colour

Lane = namedtuple("Lane", ["name", "times", "values", "is_text"])


def lane(signals, name):
    """The data of one signal as numpy arrays (times, values)."""
    s = signals[name]
    values = s[name].to_numpy()
    is_text = values.dtype == object
    return Lane(name, s[TIME_COLUMN].to_numpy(dtype=float), values if is_text else values.astype(float), is_text)


def signal_colour(name):
    """The colour of a signal; the same in every plot."""
    if name not in _signal_colours:
        _signal_colours[name] = SIGNAL_COLOURS[len(_signal_colours) % len(SIGNAL_COLOURS)]
    return _signal_colours[name]


def state_colour(value):
    """The colour of a state (text value); the same in every plot and every signal."""
    key = str(value).strip().lower()
    if key in NEUTRAL_STATES:
        return NEUTRAL_COLOUR
    if key not in _state_colours:
        _state_colours[key] = STATE_COLOURS[len(_state_colours) % len(STATE_COLOURS)]
    return _state_colours[key]


def _darker(colour, factor=0.6):
    """The same colour, darker (for the report dots)."""
    from matplotlib.colors import to_rgb
    return tuple(c * factor for c in to_rgb(colour))


def _window(sig, t0, t1):
    """Reports visible in [t0, t1], starting with the value held at t0."""
    i0 = max(int(np.searchsorted(sig.times, t0, side="right")) - 1, 0)
    i1 = int(np.searchsorted(sig.times, t1, side="right"))
    return sig.times[i0:i1].copy(), sig.values[i0:i1], i1 - int(np.searchsorted(sig.times, t0))


def _only_changes(t, v):
    keep = np.ones(len(v), dtype=bool)
    keep[1:] = v[1:] != v[:-1]
    return t[keep], v[keep]


def _reduce(t, v, t0, t1):
    """Keep the min and max of each of ~1500 time buckets (looks the same, draws fast)."""
    if len(t) <= MAX_POINTS:
        return t, v
    bucket = ((t - t0) / max(t1 - t0, 1e-12) * 1500).astype(int)
    keep = {0, len(t) - 1}
    for part in np.split(np.arange(len(t)), np.flatnonzero(np.diff(bucket)) + 1):
        keep.update((part[np.argmin(v[part])], part[np.argmax(v[part])]))
    idx = np.array(sorted(keep))
    return t[idx], v[idx]


def _wrap_from_end(parts, width):
    lines, line = [], ""
    for part in reversed(parts):
        piece = part if not line else part + "_"
        if line and len(line) + len(piece) > width:
            lines.insert(0, line)
            line = part + "_"
        else:
            line = piece + line
    return [line] + lines


def lane_label(label, width=22, max_lines=3):
    """Long names are wrapped at '_' into lines of similar length; the end of the name stays together:
    MR_QUICK_LOOK_NOGO_FLAG -> 'MR_QUICK_\\nLOOK_NOGO_FLAG'"""
    if len(label) <= width:
        return label
    parts = label.replace(":", "_").split("_")
    lines = _wrap_from_end(parts, width)
    for w in range(-(-len(label) // len(lines)), width):       # balance the lines
        balanced = _wrap_from_end(parts, w)
        if len(balanced) == len(lines):
            lines = balanced
            break
    if len(lines) > max_lines:
        lines = lines[-max_lines:]
        lines[0] = "..." + lines[0]
    return "\n".join(lines)


def _draw_lane(ax, sig, t0, t1):
    """Draw one signal into `ax` for the window [t0, t1]."""
    ax.set_ylabel(lane_label(sig.name), rotation=0, ha="right", va="center", fontsize=9, linespacing=0.95)
    ax.grid(axis="x", color="#e5e5e5", linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    t, v, n_in_view = _window(sig, t0, t1)
    if not len(t):
        ax.set_yticks([])
        ax.text(0.5, 0.5, "no reports", transform=ax.transAxes, ha="center", va="center",
                color="#999999", fontsize=8)
        return
    t[0] = max(t[0], t0)
    min_w = MIN_WIDTH * (t1 - t0)
    dots = n_in_view <= MAX_DOTS
    colour = signal_colour(sig.name)

    if sig.is_text:                                          # coloured state bars
        ct, cv = _only_changes(t, v)
        ends = np.append(ct[1:], t1)
        order = np.argsort(-(ends - ct), kind="stable")      # short states last = on top
        for start, end, value in zip(ct[order], ends[order], cv[order]):
            ax.broken_barh([(start, max(end - start, min_w))], (0.1, 0.8), color=state_colour(value))
            if end - start > 0.06 * (t1 - t0):
                ax.text((start + end) / 2, 0.5, str(value), ha="center", va="center",
                        fontsize=8, color="white", fontweight="bold", clip_on=True)
        ax.set_ylim(0, 1)
        ax.set_yticks([])
    elif set(np.unique(v).tolist()) <= {0.0, 1.0}:           # on/off lane
        ct, cv = _only_changes(t, v)
        ends = np.append(ct[1:], t1)
        on = cv == 1
        ax.broken_barh([(s, max(e - s, min_w)) for s, e in zip(ct[on], ends[on])], (0, 1),
                       color=colour, alpha=0.25)
        ax.step(np.append(ct, t1), np.append(cv, cv[-1]), where="post", color=colour, linewidth=1.5)
        if dots:
            ax.scatter(t, v, s=12, color=_darker(colour), zorder=3)
        ax.set_ylim(-0.15, 1.25)
        ax.set_yticks([0, 1])
        ax.tick_params(axis="y", labelsize=7)
    else:                                                    # numeric step line
        rt, rv = _reduce(t, v, t0, t1)
        ax.step(np.append(rt, t1), np.append(rv, rv[-1]), where="post", color=colour, linewidth=1.4)
        if dots:
            ax.scatter(t, v, s=12, color=_darker(colour), zorder=3)
        ax.tick_params(axis="y", labelsize=7)
        ax.locator_params(axis="y", nbins=3)


def _draw_all(axes, lanes, t0, t1, marks, band):
    for ax, sig in zip(axes, lanes):
        _draw_lane(ax, sig, t0, t1)
        if band is not None:
            ax.axvspan(band[0], max(band[1], band[0] + MIN_WIDTH * (t1 - t0)), color="#E53935", alpha=0.12)
        for m in marks:
            ax.axvline(m, color="#E53935", linestyle="--", linewidth=1.0)
    axes[-1].set_xlim(t0, t1)
    axes[-1].set_xlabel("Time [s]")


def plot_png(signals, names, t0, t1, title="", marks=(), band=None):
    """PNG (bytes) with one lane per signal.  marks = failure times; band = (start, end) to highlight."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    if t1 <= t0:
        t0, t1 = t0 - 0.5, t1 + 0.5
    lanes = [lane(signals, n) for n in names]
    fig = Figure(figsize=(11, 0.75 * len(lanes) + 1.0))
    FigureCanvasAgg(fig)
    axes = fig.subplots(len(lanes), 1, sharex=True, squeeze=False)[:, 0]
    _draw_all(axes, lanes, t0, t1, list(marks), band)
    if title:
        fig.suptitle(title, fontsize=11, fontweight="bold", x=0.01, ha="left")
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=90)
    return buf.getvalue()
