#!/usr/bin/env python3
"""Generate a findings summary report from scan JSON files.

Usage: findings-report.py file1.json file2.json ...

Each input file is expected to be a JSON object mapping image keys
(e.g. "repo/name:tag") to objects that contain a "findings_detail"
array of rows: {identifier, severity, status, package, packagePath, ...}.

Report sections:
  * All findings (before deduplication): within each file, rows that are
    identical on (identifier, severity, status, package, packagePath) are
    collapsed to one; the surviving rows are summed across all files.
  * Unique findings (after deduplication): each distinct "identifier"
    counted once, placed in its highest severity bucket and given its
    worst status. Severity rank: Critical > High > Medium > Low.
    Status rank (worst first): Needs Justification > Justified > Verified.

for REPO_DIR in $(find "$IRON_BANK_PARENT_PATH" -mindepth 1 -maxdepth 1 -type d); do
    pushd "$REPO_DIR" >/dev/null 2>&1 || continue

    REPO_NAME="$(basename "$(git config --get remote.origin.url)")"
    REPO_NAME="${REPO_NAME%.git}"

    gitlab-artifacts-download.py \
        -p "$REPO_NAME" \
        -b master \
        -j vat \
        -L \
        -F json > "$FINDINGS_PATH/$REPO_NAME.json"

    popd >/dev/null 2>&1
done

"""

import json
import sys
from collections import Counter
from pathlib import Path

SEVERITIES = ["Critical", "High", "Medium", "Low"]
STATUSES = ["Verified", "Justified", "Needs Justification"]
# Lower rank = worse. Worst severity wins; worst status wins.
SEV_RANK = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
STATUS_RANK = {"Needs Justification": 0, "Justified": 1, "Verified": 2}
UNKNOWN_SEV = len(SEVERITIES)
UNKNOWN_STATUS = len(STATUSES)


def sev_rank(s):
    return SEV_RANK.get(s, UNKNOWN_SEV)


def status_rank(s):
    return STATUS_RANK.get(s, UNKNOWN_STATUS)


def load_rows(path):
    """Yield finding-detail rows from one input file."""
    data = json.loads(Path(path).read_text())
    rows = []
    if isinstance(data, dict):
        images = data.values()
    elif isinstance(data, list):
        images = data
    else:
        raise ValueError(f"{path}: unexpected top-level JSON type")
    for img in images:
        rows.extend(img.get("findings_detail") or [])
    return rows


def count(rows):
    """counts[severity][status] = number of rows."""
    counts = {sev: Counter() for sev in SEVERITIES}
    for r in rows:
        counts[r.get("severity", "unknown")][r.get("status", "unknown")] += 1
    return counts


def fmt_table(counts, label):
    """Print the header, four severity bullets and a 'By status' bullet."""
    sev_totals = {}
    grand = Counter()
    sev_lines = []
    for sev in SEVERITIES:
        c = counts.get(sev, Counter())
        v, j, n = c.get("Verified", 0), c.get("Justified", 0), c.get("Needs Justification", 0)
        total = v + j + n
        sev_totals[sev] = total
        for k, val in c.items():
            grand[k] += val
        sev_lines.append(f"    * {sev}: {total:,} ({v:,} Verified, {j:,} Justified, {n:,} Needs Justification)")
    grand_total = sum(sev_totals.values())
    verified_plus_justified = grand.get("Verified", 0) + grand.get("Justified", 0)
    print(
        f"* {label}: {grand_total:,} total, "
        f"{verified_plus_justified:,} Verified/Justified vs. "
        f"{grand.get('Needs Justification', 0):,} Needs Justification"
    )
    print("\n".join(sev_lines))
    print(
        f"    * By status: {grand.get('Verified', 0):,} Verified, "
        f"{grand.get('Justified', 0):,} Justified, "
        f"{grand.get('Needs Justification', 0):,} Needs Justification"
    )


def dedup_unique(all_rows):
    """Collapse rows that share an identifier, keeping worst severity/status."""
    best = {}
    for r in all_rows:
        ident = r.get("identifier")
        sev, st = r.get("severity"), r.get("status")
        key = best.get(ident)
        if key is None:
            best[ident] = (sev, st)
            continue
        cur_sev, cur_status = key
        if sev_rank(sev) < sev_rank(cur_sev) or (
            sev_rank(sev) == sev_rank(cur_sev) and status_rank(st) < status_rank(cur_status)
        ):
            best[ident] = (sev, st)
    return [(ident, sev, st) for ident, (sev, st) in best.items()]


def dedup_within_files(per_file_rows):
    """Drop exact duplicate (identifier, severity, status, package, packagePath)
    rows within each file, preserving counts across files."""
    out = []
    for rows in per_file_rows:
        seen = set()
        for r in rows:
            key = (r.get("identifier"), r.get("severity"), r.get("status"), r.get("package"), r.get("packagePath"))
            if key not in seen:
                seen.add(key)
                out.append(r)
    return out


def main(argv):
    if len(argv) < 2:
        print(f"Usage: {Path(argv[0]).name} file.json [file.json ...]", file=sys.stderr)
        return 2

    per_file_rows = [load_rows(p) for p in argv[1:]]
    all_rows = [r for rows in per_file_rows for r in rows]
    before_rows = dedup_within_files(per_file_rows)
    unique_rows = dedup_unique(all_rows)

    before_counts = count(before_rows)
    unique_counts = {sev: Counter() for sev in SEVERITIES}
    for _ident, sev, st in unique_rows:
        unique_counts[sev][st] += 1

    fmt_table(unique_counts, "Unique findings (after deduplication)")
    fmt_table(before_counts, "All findings (before deduplication)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
