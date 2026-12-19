"""Small helpers shared by every experiment: confidence intervals and stamped tables."""
import csv
import math

from scipy import stats

from config import RESULTS


def mean_ci(xs, conf=0.95):
    """Mean and half-width of a t-based confidence interval.
    Why t, not 1.96: with n = 30 samples the t-distribution is the correct small-sample choice."""
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0:
        return float("nan"), float("nan")
    m = sum(xs) / n
    if n == 1:
        return m, 0.0
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / (n - 1))
    return m, stats.t.ppf((1 + conf) / 2, n - 1) * sd / math.sqrt(n)


def wilson(k, n, conf=0.95):
    """Wilson score interval for a proportion k/n (win/draw/loss rates).
    Why Wilson: the simple p +/- 1.96*sqrt(p(1-p)/n) breaks near 0% or 100%; Wilson does not."""
    if n == 0:
        return 0.0, 0.0, 0.0
    z = stats.norm.ppf((1 + conf) / 2)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return p, max(0.0, centre - half), min(1.0, centre + half)


def fmt_ci(xs, digits=1):
    """'mean ± ci' string for a table cell."""
    m, h = mean_ci(xs)
    return f"{m:.{digits}f} ± {h:.{digits}f}"


def save_table(name, header, rows, stamp, title="", notes=""):
    """Write results/<name>.md (for the report) and results/<name>.csv (raw data), both stamped.
    Why both: markdown pastes straight into the report; CSV can be re-analysed in Excel/pandas."""
    out = RESULTS
    out.mkdir(exist_ok=True)
    md = [f"# {title or name}", "", stamp, ""]
    if notes:
        md += [notes, ""]
    md += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    (out / f"{name}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow([f"# {stamp}"])
        wr.writerow(header)
        wr.writerows(rows)
    print(f"\n{title or name}   [{stamp}]")
    print(" | ".join(header))
    for r in rows:
        print(" | ".join(str(c) for c in r))
