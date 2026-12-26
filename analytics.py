"""Deterministic analytics for reports (DEF-014).

The AI must not do arithmetic in its head for professional reports. This module reads an export (CSV/XLSX),
cleans the numbers, and calculates totals, averages, rates, percentage changes, comparisons and rankings in code.
Every result carries how many rows it used and what was skipped, so nothing is silently made up.
"""
from __future__ import annotations

import csv
import datetime as dt
import math
import re
from pathlib import Path

MAX_ROWS = 50_000
NUM_RX = re.compile(r"^\(?-?[\d,]*\.?\d+\)?%?$")


# ------------------------------------------------------------------ loading ---
def load_table(path, sheet=None):
    """(headers, rows as dicts, notes). Blank lines skipped; header names trimmed; duplicate headers made unique."""
    p = Path(path)
    notes = []
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl
        wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
        ws = wb[sheet] if sheet and sheet in wb.sheetnames else wb.worksheets[0]
        if sheet and sheet not in wb.sheetnames:
            notes.append(f"No sheet '{sheet}'; used '{ws.title}'.")
        raw = [list(r) for r in ws.iter_rows(values_only=True)]
    elif p.suffix.lower() in (".csv", ".txt"):
        with open(p, newline="", encoding="utf-8-sig", errors="replace") as fh:
            sample = fh.read(4096); fh.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
            except csv.Error:
                dialect = csv.excel
            raw = [r for r in csv.reader(fh, dialect)]
    else:
        raise ValueError("I can calculate from .csv and .xlsx exports.")
    raw = [r for r in raw if any(c not in (None, "") and str(c).strip() for c in r)]
    if not raw:
        raise ValueError("That file has no rows.")
    headers, seen = [], {}
    for i, h in enumerate(raw[0]):
        h = str(h).strip() if h not in (None, "") else f"column {i + 1}"
        if h.lower() in seen:
            seen[h.lower()] += 1
            notes.append(f"Duplicate column '{h}' renamed '{h} ({seen[h.lower()]})'.")
            h = f"{h} ({seen[h.lower()]})"
        else:
            seen[h.lower()] = 1
        headers.append(h)
    rows = []
    for r in raw[1:MAX_ROWS + 1]:
        rows.append({h: (r[i] if i < len(r) else None) for i, h in enumerate(headers)})
    if len(raw) - 1 > MAX_ROWS:
        notes.append(f"Only the first {MAX_ROWS} rows were used.")
    return headers, rows, notes


def number(v):
    """A clean float, or None for blank, or the string 'invalid' when it isn't a number."""
    if v is None:
        return None
    if isinstance(v, bool):
        return "invalid"
    if isinstance(v, (int, float)):
        return None if (isinstance(v, float) and math.isnan(v)) else float(v)
    s = str(v).strip().replace(" ", "").replace(" ", "")
    if s in ("", "-", "–", "—", "n/a", "N/A", "NA", "null", "None"):
        return None
    neg = s.startswith("(") and s.endswith(")")
    s2 = s.strip("()")
    pct = s2.endswith("%")
    s2 = s2.rstrip("%").replace(",", "")
    for suf, mul in (("k", 1e3), ("K", 1e3), ("m", 1e6), ("M", 1e6)):
        if s2.endswith(suf) and re.fullmatch(r"-?\d*\.?\d+", s2[:-1] or "x"):
            s2 = str(float(s2[:-1]) * mul)
    try:
        x = float(s2)
    except ValueError:
        return "invalid"
    if pct:
        x /= 100.0
    return -x if neg else x


def find_col(headers, name):
    if name is None:
        return None
    n = str(name).strip().lower()
    for h in headers:
        if h.lower() == n:
            return h
    for h in headers:
        if n in h.lower():
            return h
    raise ValueError(f"No column like '{name}'. Columns: {', '.join(headers)}.")


def as_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    s = str(v or "").strip()
    for f in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            continue
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


# ------------------------------------------------------------------ maths ---
def pct_change(new, old):
    """(new-old)/old as a fraction, or None when there's no meaningful base."""
    if new is None or old is None or old == 0:
        return None
    return (new - old) / abs(old)


def ratio(num, den):
    if num is None or den is None or den == 0:
        return None
    return num / den


def fmt(x, kind="number"):
    if x is None:
        return "n/a"
    if kind == "percent":
        return f"{x * 100:.2f}%"
    if abs(x - round(x)) < 1e-9:
        return f"{int(round(x)):,}"
    return f"{x:,.2f}"


def _clean_key(v):
    return re.sub(r"\s+", " ", str(v if v is not None else "(blank)").strip()) or "(blank)"


def summarise(rows, headers, metrics, rates, group_by=None):
    """Totals/averages/counts per metric, rates computed from TOTALS (not averages of row rates)."""
    issues, groups, display = [], {}, {}
    gcol = find_col(headers, group_by) if group_by else None
    for i, r in enumerate(rows, start=2):
        key = _clean_key(r.get(gcol)).lower() if gcol else "all"
        display.setdefault(key, set()).add(_clean_key(r.get(gcol)) if gcol else "All rows")
        g = groups.setdefault(key, {m: {"sum": 0.0, "n": 0, "missing": 0, "invalid": 0} for m in metrics})
        for m in metrics:
            v = number(r.get(m))
            if v is None:
                g[m]["missing"] += 1
            elif v == "invalid":
                g[m]["invalid"] += 1
                if len(issues) < 20:
                    issues.append(f"Row {i}, {m}: '{r.get(m)}' isn't a number (skipped).")
            else:
                g[m]["sum"] += v; g[m]["n"] += 1
    out = []
    for key, g in groups.items():
        names = sorted(display[key])
        if len(names) > 1:
            issues.append(f"Grouped spellings together: {', '.join(names)}.")
        item = {"group": names[0], "metrics": {}, "rates": {}}
        for m in metrics:
            s = g[m]
            item["metrics"][m] = {"total": s["sum"] if s["n"] else None, "average": (s["sum"] / s["n"]) if s["n"] else None,
                                  "values_used": s["n"], "missing": s["missing"], "invalid": s["invalid"]}
        for rt in rates:
            num = item["metrics"].get(rt["numerator"], {}).get("total")
            den = item["metrics"].get(rt["denominator"], {}).get("total")
            val = ratio(num, den)
            item["rates"][rt["name"]] = {"value": val, "shown": fmt(val, "percent") if val is not None else
                                         ("n/a (denominator is 0)" if den == 0 else "n/a (missing data)")}
        out.append(item)
    return out, issues


def analyze(path, metrics=None, rates=None, group_by=None, compare=None, rank_by=None, top=10, sheet=None, filters=None,
            compare_path=None):
    headers, rows, notes = load_table(path, sheet)
    if filters:
        for col, want in filters.items():
            c = find_col(headers, col)
            rows = [r for r in rows if _clean_key(r.get(c)).lower() == str(want).strip().lower()]
        notes.append(f"Filtered to {len(rows)} row(s).")
    numeric = [h for h in headers if sum(1 for r in rows[:200] if isinstance(number(r.get(h)), float)) >= max(1, len(rows[:200]) // 2)]
    metrics = [find_col(headers, m) for m in (metrics or [])] or numeric
    rates = [{"name": r.get("name") or f"{r['numerator']} / {r['denominator']}", "numerator": find_col(headers, r["numerator"]),
              "denominator": find_col(headers, r["denominator"])} for r in (rates or [])]
    for rt in rates:
        for k in ("numerator", "denominator"):
            if rt[k] not in metrics:
                metrics.append(rt[k])
    result = {"file": Path(path).name, "rows_used": len(rows), "columns": headers, "metrics": metrics, "notes": notes}
    groups, issues = summarise(rows, headers, metrics, rates, group_by)
    result["groups"] = groups
    if group_by:
        result["overall"], _ = summarise(rows, headers, metrics, rates, None)
        result["overall"] = result["overall"][0] if result["overall"] else None
    result["data_issues"] = issues
    if rank_by:
        key = str(rank_by)
        def score(g):
            if key in g["rates"]:
                return g["rates"][key]["value"]
            m = find_col(headers, key)
            return g["metrics"].get(m, {}).get("total")
        ranked = sorted([g for g in groups if score(g) is not None], key=lambda g: -score(g))[:max(1, int(top or 10))]
        result["ranking"] = [{"rank": i + 1, "group": g["group"], "value": score(g),
                              "shown": fmt(score(g), "percent" if key in g["rates"] else "number")} for i, g in enumerate(ranked)]
        result["ranking_by"] = key
        missing = [g["group"] for g in groups if score(g) is None]
        if missing:
            result["ranking_excluded"] = missing
    # comparison: two date windows in this file, or this file vs another export
    periods = []
    if compare and compare.get("periods"):
        dcol = find_col(headers, compare.get("date_column") or "date")
        for per in compare["periods"][:2]:
            a, b = as_date(per.get("from")), as_date(per.get("to"))
            if not a or not b:
                raise ValueError("Comparison periods need from/to dates (YYYY-MM-DD).")
            sel = [r for r in rows if (d := as_date(r.get(dcol))) and a <= d <= b]
            undated = sum(1 for r in rows if not as_date(r.get(dcol)))
            g, _ = summarise(sel, headers, metrics, rates, None)
            periods.append({"label": per.get("label") or f"{a}–{b}", "rows": len(sel), "summary": g[0] if g else None,
                            "undated_rows_ignored": undated})
    elif compare_path:
        h2, rows2, n2 = load_table(compare_path, sheet)
        g_now, _ = summarise(rows, headers, metrics, rates, None)
        try:
            m2 = {m: find_col(h2, m) for m in metrics}
        except ValueError as ex:
            raise ValueError(f"The comparison file doesn't have the same columns: {ex}")
        r2 = [{**rt, "numerator": m2[rt["numerator"]], "denominator": m2[rt["denominator"]]} for rt in rates]
        g_prev, _ = summarise(rows2, h2, list(m2.values()), r2, None)
        prev = g_prev[0] if g_prev else None
        if prev:
            prev = {**prev, "metrics": {m: prev["metrics"][m2[m]] for m in metrics}}
        periods = [{"label": Path(compare_path).name, "rows": len(rows2), "summary": prev},
                   {"label": Path(path).name, "rows": len(rows), "summary": g_now[0] if g_now else None}]
        notes += [f"Comparison file: {x}" for x in n2]
    if len(periods) == 2 and periods[0]["summary"] and periods[1]["summary"]:
        old, new = periods[0]["summary"], periods[1]["summary"]
        changes = {}
        for m in metrics:
            o = (old["metrics"].get(m) or {}).get("total")
            n = (new["metrics"].get(m) or {}).get("total")
            c = pct_change(n, o)
            changes[m] = {"before": o, "after": n, "difference": (n - o) if (n is not None and o is not None) else None,
                          "percent_change": c, "shown": fmt(c, "percent") if c is not None else ("n/a (before was 0)" if o == 0 else "n/a (missing data)")}
        for rt in rates:
            o = old["rates"].get(rt["name"], {}).get("value"); n = new["rates"].get(rt["name"], {}).get("value")
            changes[rt["name"]] = {"before": o, "after": n,
                                   "points_change": (n - o) * 100 if (n is not None and o is not None) else None,
                                   "shown": (f"{(n - o) * 100:+.2f} percentage points" if (n is not None and o is not None) else "n/a")}
        result["comparison"] = {"before": periods[0]["label"], "after": periods[1]["label"], "rows": [periods[0]["rows"], periods[1]["rows"]],
                                "changes": changes}
    elif periods:
        result["comparison"] = {"error": "One of the periods has no rows to compare.", "periods": [(p["label"], p["rows"]) for p in periods]}
    return result


def to_text(res):
    """Compact, exact text for the AI to quote. Raw numbers are kept beside the formatted ones."""
    L = [f"File {res['file']}: {res['rows_used']} row(s) used. Calculated by code; quote these figures exactly."]
    for n in res["notes"]:
        L.append("Note: " + n)
    def block(g):
        parts = []
        for m, v in g["metrics"].items():
            extra = []
            if v["missing"]:
                extra.append(f"{v['missing']} blank")
            if v["invalid"]:
                extra.append(f"{v['invalid']} invalid skipped")
            parts.append(f"{m}: total {fmt(v['total'])}, average {fmt(v['average'])} over {v['values_used']} value(s)"
                         + (f" ({', '.join(extra)})" if extra else ""))
        for rn, rv in g["rates"].items():
            parts.append(f"{rn}: {rv['shown']}")
        return "; ".join(parts)
    for g in res["groups"]:
        L.append(f"- {g['group']}: {block(g)}")
    if res.get("overall"):
        L.append(f"- OVERALL: {block(res['overall'])}")
    if res.get("ranking"):
        L.append(f"Ranking by {res['ranking_by']}: " + ", ".join(f"{r['rank']}. {r['group']} ({r['shown']})" for r in res["ranking"]))
        if res.get("ranking_excluded"):
            L.append("Not ranked (no value): " + ", ".join(res["ranking_excluded"]))
    c = res.get("comparison")
    if c:
        if c.get("error"):
            L.append("Comparison: " + c["error"])
        else:
            L.append(f"Comparison {c['before']} ({c['rows'][0]} rows) → {c['after']} ({c['rows'][1]} rows):")
            for k, v in c["changes"].items():
                if "percent_change" in v:
                    L.append(f"  {k}: {fmt(v['before'])} → {fmt(v['after'])} ({v['shown']})")
                else:
                    L.append(f"  {k}: {fmt(v['before'], 'percent')} → {fmt(v['after'], 'percent')} ({v['shown']})")
    for i in res["data_issues"]:
        L.append("Data issue: " + i)
    return "\n".join(L)
