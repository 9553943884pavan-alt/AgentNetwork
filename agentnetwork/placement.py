"""CSV policy v1. Two independent calculation implementations are deliberately separate."""
import csv
import hashlib
import io
import math
import random
import statistics
from collections import Counter

FIELDS = ["student_id", "branch", "eligible", "placed", "ctc_lpa"]
BRANCHES = ("IT", "ECE", "IT-BI")


def sha(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def read_csv(blob: bytes, max_rows: int = 20000) -> list[dict]:
    try:
        text = blob.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("CSV_UTF8_REQUIRED") from exc
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("REQUIRED_COLUMNS")
        rows = []
        for row in reader:
            if len(rows) >= max_rows:
                raise ValueError("TOO_MANY_ROWS")
            if None in row or any(v is None for v in row.values()):
                raise ValueError("MALFORMED_ROW")
            rows.append(row)
        return rows
    except csv.Error as exc:
        raise ValueError("INVALID_CSV") from exc


def oracle_report(blob: bytes, max_rows: int = 20000) -> dict:
    """Authoritative stdlib-only oracle; never reads Analyst intermediate outputs."""
    rows = read_csv(blob, max_rows)
    seen = Counter(r["student_id"].strip() for r in rows if r["student_id"].strip())
    groups = {branch: {"eligible": 0, "placed": 0, "salaries": []} for branch in BRANCHES}
    bad = []
    valid = 0
    for index, row in enumerate(rows, 1):
        sid = row["student_id"].strip()
        branch = row["branch"]
        reasons = []
        if not sid:
            reasons.append("MISSING_ID")
        elif seen[sid] > 1:
            reasons.append("DUPLICATE_ID")
        if branch not in BRANCHES:
            reasons.append("INVALID_BRANCH")
        if row["eligible"] not in ("true", "false") or row["placed"] not in ("true", "false"):
            reasons.append("INVALID_BOOLEAN")
        eligible = row["eligible"] == "true"
        placed = row["placed"] == "true"
        if placed and not eligible:
            reasons.append("PLACED_NOT_ELIGIBLE")
        salary = None
        if placed:
            try:
                salary = float(row["ctc_lpa"])
                if not math.isfinite(salary) or salary <= 0:
                    reasons.append("INVALID_SALARY")
            except (ValueError, TypeError):
                reasons.append("INVALID_SALARY")
        elif row["ctc_lpa"] != "":
            reasons.append("UNPLACED_HAS_SALARY")
        if reasons:
            bad.append({"row": index, "student_id": sid, "reasons": sorted(set(reasons))})
            continue
        valid += 1
        group = groups[branch]
        group["eligible"] += int(eligible)
        group["placed"] += int(placed)
        if placed:
            group["salaries"].append(salary)
    branches = {}
    for branch, data in groups.items():
        e, p, salaries = data["eligible"], data["placed"], data["salaries"]
        branches[branch] = {
            "eligible_count": e, "placed_count": p,
            "placement_rate_pct": 100 * p / e if e else None,
            "mean_ctc_lpa": statistics.mean(salaries) if salaries else None,
            "median_ctc_lpa": statistics.median(salaries) if salaries else None,
        }
    return {
        "schema_version": "placement-report-v1", "dataset_sha256": sha(blob),
        "raw_count": len(rows), "valid_count": valid, "invalid_count": len(bad),
        "branches": branches, "invalid_records": bad,
    }


def analyst_report(blob: bytes, max_rows: int = 20000) -> dict:
    """Independent pandas-based worker implementation; never calls oracle_report."""
    import pandas as pd
    import numpy as np
    df = pd.read_csv(io.BytesIO(blob), dtype=str, keep_default_na=False)
    if list(df.columns) != FIELDS:
        raise ValueError("REQUIRED_COLUMNS")
    if len(df) > max_rows:
        raise ValueError("TOO_MANY_ROWS")
    duplicates = df["student_id"].str.strip().value_counts()
    good, bad = [], []
    for index, data in df.iterrows():
        row = data.to_dict()
        sid = row["student_id"].strip()
        reasons = []
        if not sid:
            reasons.append("MISSING_ID")
        elif duplicates.get(sid, 0) > 1:
            reasons.append("DUPLICATE_ID")
        if row["branch"] not in BRANCHES:
            reasons.append("INVALID_BRANCH")
        if row["eligible"] not in ("true", "false") or row["placed"] not in ("true", "false"):
            reasons.append("INVALID_BOOLEAN")
        eligible, placed = row["eligible"] == "true", row["placed"] == "true"
        if placed and not eligible:
            reasons.append("PLACED_NOT_ELIGIBLE")
        salary = None
        if placed:
            try:
                salary = float(row["ctc_lpa"])
                if not np.isfinite(salary) or salary <= 0:
                    reasons.append("INVALID_SALARY")
            except (ValueError, TypeError):
                reasons.append("INVALID_SALARY")
        elif row["ctc_lpa"] != "":
            reasons.append("UNPLACED_HAS_SALARY")
        if reasons:
            bad.append({"row": int(index) + 1, "student_id": sid, "reasons": sorted(set(reasons))})
        else:
            good.append({"branch": row["branch"], "eligible": eligible, "placed": placed, "salary": salary})
    branches = {}
    for branch in BRANCHES:
        subset = [r for r in good if r["branch"] == branch]
        e = sum(int(r["eligible"]) for r in subset)
        p = sum(int(r["placed"]) for r in subset)
        salaries = sorted(r["salary"] for r in subset if r["placed"])
        mid = len(salaries) // 2
        median = ((salaries[mid] + salaries[~mid]) / 2) if salaries else None
        branches[branch] = {
            "eligible_count": e, "placed_count": p,
            "placement_rate_pct": p / e * 100 if e else None,
            "mean_ctc_lpa": sum(salaries) / len(salaries) if salaries else None,
            "median_ctc_lpa": median,
        }
    return {
        "schema_version": "placement-report-v1", "dataset_sha256": sha(blob),
        "raw_count": len(df), "valid_count": len(good), "invalid_count": len(bad),
        "branches": branches, "invalid_records": bad,
    }


def report_differences(actual: dict, expected: dict, tol: float = 1e-6) -> list[dict]:
    diffs = []
    def visit(a, b, key=""):
        if isinstance(b, dict):
            if not isinstance(a, dict):
                diffs.append({"path": key, "reason": "WRONG_TYPE"})
            else:
                for item in sorted(set(a) | set(b)):
                    if item not in a or item not in b:
                        diffs.append({"path": f"{key}.{item}", "reason": "MISSING_OR_EXTRA"})
                    else:
                        visit(a[item], b[item], f"{key}.{item}")
        elif isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                diffs.append({"path": key, "reason": "LIST_LENGTH"})
            else:
                for i, (aa, bb) in enumerate(zip(a, b)):
                    visit(aa, bb, f"{key}[{i}]")
        elif isinstance(b, (float, int)) and not isinstance(b, bool):
            if not isinstance(a, (float, int)) or isinstance(a, bool) or abs(float(a) - float(b)) > tol:
                diffs.append({"path": key, "reason": "NUMBER_MISMATCH"})
        elif a != b:
            diffs.append({"path": key, "reason": "VALUE_MISMATCH"})
    visit(actual, expected)
    return diffs


def demo_csv() -> bytes:
    rng = random.Random(20261227)
    rows = []
    for branch in BRANCHES:
        for i in range(160):
            eligible = (i % 13 != 0)
            placed = eligible and rng.random() < 0.72
            ctc = round(rng.uniform(5, 30), 4) if placed else ""
            rows.append([f"S{len(rows)+1:04}", branch, str(eligible).lower(), str(placed).lower(), str(ctc)])
    for i in range(4):
        for _ in range(2):
            rows.append([f"DUP{i}", "IT", "true", "true", "10"])
    for _ in range(3): rows.append(["", "ECE", "true", "false", ""])
    for i in range(3): rows.append([f"UNKNOWN{i}", "UNKNOWN", "true", "false", ""])
    for i in range(3): rows.append([f"STATE{i}", "IT-BI", "false", "true", "12"])
    for i in range(3): rows.append([f"SAL{i}", "ECE", "true", "true", "-2"])
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")
