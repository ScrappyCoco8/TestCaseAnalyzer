"""The HTML report (one file, plots embedded), as in the original.  Called by report.write_reports."""
import base64
import html

from analyzer.report import checked_text, counts_text, delay_text, info, quality

CSS = """
body { font-family: "Segoe UI", Roboto, Arial, sans-serif; margin: 2rem auto; max-width: 1150px;
       padding: 0 1rem; color: #1f2937; background: #f8fafc; }
.card { background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 1rem 1.4rem;
        margin-bottom: 1.2rem; }
h1 { margin: 0 0 .5rem 0; } h2 { margin: .2rem 0 .6rem 0; font-size: 1.15rem; }
.meta td { padding: .1rem 1rem .1rem 0; color: #475569; border: none; }
.badge { display: inline-block; padding: .15rem .6rem; border-radius: 999px; font-weight: 700;
         font-size: .78rem; white-space: nowrap; }
.PASS { background: #dcfce7; color: #166534; } .FAIL { background: #fee2e2; color: #991b1b; }
.INFO { background: #dbeafe; color: #1e40af; } .ERROR { background: #fde68a; color: #92400e; }
.NOT-TESTABLE, .INCOMPLETE { background: #e5e7eb; color: #374151; }
table { border-collapse: collapse; width: 100%; font-size: .9rem; }
th, td { text-align: left; padding: .4rem .6rem; border-bottom: 1px solid #e2e8f0; vertical-align: top; }
th { background: #f1f5f9; }
.lines { font-family: Consolas, monospace; font-size: .82rem; margin: .3rem 0; padding-left: 1.2rem; }
.lines.fail li { color: #991b1b; } .summary { color: #475569; margin: .2rem 0 .5rem 0; }
.warn { background: #fef3c7; border-color: #fcd34d; }
.rwarn { background: #fef3c7; border-left: 4px solid #f59e0b; padding: .35rem .7rem; margin: .4rem 0;
         font-size: .88rem; border-radius: 4px; }
.where { color: #94a3b8; font-size: .78rem; float: right; }
img { max-width: 100%; border: 1px solid #e2e8f0; border-radius: 6px; margin-top: .5rem; }
a { color: #2563eb; text-decoration: none; }
"""


def _badge(status):
    return '<span class="badge {}">{}</span>'.format(status.replace(" ", "-"), html.escape(status))


def _img(png):
    return '<img src="data:image/png;base64,{}">'.format(base64.b64encode(png).decode("ascii"))


def _list(lines, n, css=""):
    if not lines:
        return ""
    items = "".join("<li>{}</li>".format(html.escape(x)) for x in lines)
    more = "<li>... and {} more</li>".format(n - len(lines)) if n > len(lines) else ""
    return '<ul class="lines {}">{}{}</ul>'.format(css, items, more)


def html_report(check, plots):
    e = html.escape
    overall = check.overall()
    parts = ["<!DOCTYPE html><html><head><meta charset='utf-8'><title>{} - {}</title>"
             "<style>{}</style></head><body>".format(e(check.title), e(overall), CSS)]
    meta = "".join("<tr><td><b>{}</b></td><td>{}</td></tr>".format(e(k), e(str(v))) for k, v in info(check))
    parts.append('<div class="card"><h1>{} {}</h1><table class="meta">{}</table></div>'.format(
        e(check.title), _badge(overall), meta))
    if not plots:
        parts.append('<div class="card warn">No plots: matplotlib is not installed.</div>')

    rows = "".join("<tr><td><a href='#r{}'>{}</a></td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
        i, e(r.id), _badge(r.status()), e(r.description), e(checked_text(r) or r.reason or r.summary))
        for i, r in enumerate(check.results))
    parts.append('<div class="card"><h2>Result: {} &nbsp; <small>({})</small></h2><table>'
                 '<tr><th>Req</th><th>Status</th><th>Description</th><th>Result</th></tr>{}'
                 '</table></div>'.format(_badge(overall), e(counts_text(check)), rows))
    for title, png in plots.get("custom", []):
        parts.append('<div class="card"><h2>{}</h2>{}</div>'.format(e(title), _img(png)))

    q_info, (q_head, q_rows) = quality(check)
    q_meta = "".join("<tr><td><b>{}</b></td><td>{}</td></tr>".format(e(k), e(v)) for k, v in q_info)
    q_table = ""
    if q_rows:
        q_table = "<table><tr>{}</tr>{}</table>".format(
            "".join("<th>{}</th>".format(e(str(h))) for h in q_head),
            "".join("<tr>{}</tr>".format("".join("<td>{}</td>".format(e(str(c))) for c in row)) for row in q_rows))
    parts.append('<div class="card"><details><summary><b>Data quality</b> (time stamps and the {} signal(s) '
                 'used)</summary><table class="meta">{}</table>{}</details></div>'.format(len(q_rows), q_meta, q_table))

    for i, r in enumerate(check.results):
        body = ['<h2 id="r{}">{} {} &nbsp;{}{}</h2>'.format(
            i, _badge(r.status()), e(r.id), e(r.description),
            '<span class="where">{}</span>'.format(e(r.where)) if r.where else "")]
        body += ['<div class="summary">{}</div>'.format(e(s)) for s in (r.summary, r.reason, checked_text(r)) if s]
        body += ['<div class="rwarn">&#9888; {}</div>'.format(e(w)) for w in r.warnings]
        if delay_text(r):
            body.append('<div class="summary">{}</div>'.format(e(delay_text(r))))
        body.append(_list(r.failed_lines, r.n_failed, "fail"))
        if i in plots:
            body.append(_img(plots[i]))
        body += ['<div class="summary">{}</div>'.format(e(n)) for n in r.notes]
        if r.passed_lines:
            body.append("<details><summary>Passed ({})</summary>{}</details>".format(
                r.n_passed, _list(r.passed_lines, r.n_passed)))
        parts.append('<div class="card">{}</div>'.format("".join(body)))
    parts.append("</body></html>")
    return "".join(parts)
