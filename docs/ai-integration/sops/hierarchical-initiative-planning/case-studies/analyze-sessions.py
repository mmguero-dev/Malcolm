#!/usr/bin/env python3
"""Parse Claude Code JSONL session files for the norns planning case study.

Extracts per-turn token usage, tool calls, compaction events, subagent activity,
and computes session-level and derived metrics.

Usage:
    python analyze-sessions.py [--output-dir DIR]

Reads the 3 primary norns planning session files from the default Claude
projects directory.
"""

import json
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

PROJECTS_DIR = Path.home() / ".claude/projects/-home-rcooley--workspace-50-projects-31-SMART-clustersetup-dev"

SESSION_IDS = {
    "b26cc242": "b26cc242-bff2-4c56-89a2-5f1e6b7ccdb7",
    "c74be6da": "c74be6da-6acd-4cd3-b605-8c07fb014c86",
    "d5bbebcc": "d5bbebcc-baba-49e3-9142-562fe3fd1e9e",
}

# Milestone coverage per session (from transcript analysis)
SESSION_MILESTONES = {
    "b26cc242": ["M1", "M3"],
    "c74be6da": ["M2"],
    "d5bbebcc": ["M1", "M3"],
}


def parse_timestamp(ts_str):
    """Parse ISO timestamp string to datetime."""
    if not ts_str:
        return None
    try:
        return datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def extract_tool_calls(content):
    """Extract tool call names from assistant message content blocks."""
    tools = []
    if not isinstance(content, list):
        return tools
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_use":
            tools.append(block.get("name", "unknown"))
    return tools


def is_compaction_event(entry):
    """Check if an entry is a /compact command or system compaction."""
    if entry.get("type") == "user":
        msg = entry.get("message", {})
        content = msg.get("content", "")
        if isinstance(content, str) and "compact" in content.lower():
            return True
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and "compact" in block.get("text", "").lower():
                    return True
    if entry.get("type") == "system":
        # System entries near compaction events
        return True  # We'll filter more precisely below
    return False


def parse_session(session_key, session_id):
    """Parse a single JSONL session file and return structured data."""
    filepath = PROJECTS_DIR / f"{session_id}.jsonl"
    if not filepath.exists():
        print(f"WARNING: {filepath} not found", file=sys.stderr)
        return None

    turns = []
    entry_type_counts = Counter()
    compaction_events = []
    all_tool_calls = Counter()
    sidechain_count = 0
    errors = []

    total_input = 0
    total_output = 0
    total_cache_read = 0
    total_cache_write = 0

    first_ts = None
    last_ts = None
    turn_number = 0

    with open(filepath) as f:
        for line_num, line in enumerate(f, 1):
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                errors.append({"line": line_num, "error": "invalid JSON"})
                continue

            entry_type = entry.get("type", "unknown")
            entry_type_counts[entry_type] += 1
            ts = parse_timestamp(entry.get("timestamp"))

            if ts:
                if first_ts is None or ts < first_ts:
                    first_ts = ts
                if last_ts is None or ts > last_ts:
                    last_ts = ts

            # Track sidechain entries
            if entry.get("isSidechain"):
                sidechain_count += 1

            # Compaction detection
            if entry_type == "user":
                msg = entry.get("message", {})
                content = msg.get("content", "")
                text = ""
                if isinstance(content, str):
                    text = content
                elif isinstance(content, list):
                    text = " ".join(
                        b.get("text", "") for b in content if isinstance(b, dict)
                    )
                if "/compact" in text.lower() or "<command-name>/compact" in text:
                    compaction_events.append({
                        "timestamp": entry.get("timestamp"),
                        "type": "user_compact_command",
                        "turn": turn_number,
                    })

            # Assistant turns with token usage
            if entry_type == "assistant" and "message" in entry:
                msg = entry["message"]
                usage = msg.get("usage", {})
                content = msg.get("content", [])
                model = msg.get("model", "unknown")
                tool_calls = extract_tool_calls(content)

                inp = usage.get("input_tokens", 0)
                out = usage.get("output_tokens", 0)
                cr = usage.get("cache_read_input_tokens", 0)
                cw = usage.get("cache_creation_input_tokens", 0)

                total_input += inp
                total_output += out
                total_cache_read += cr
                total_cache_write += cw

                for tc in tool_calls:
                    all_tool_calls[tc] += 1

                turn_number += 1
                turn_data = {
                    "turn": turn_number,
                    "timestamp": entry.get("timestamp"),
                    "model": model,
                    "input_tokens": inp,
                    "output_tokens": out,
                    "cache_read": cr,
                    "cache_write": cw,
                    "total_tokens": inp + out + cr + cw,
                    "tool_calls": tool_calls,
                    "tool_count": len(tool_calls),
                    "is_sidechain": entry.get("isSidechain", False),
                }
                turns.append(turn_data)

            # Check for error patterns in tool results
            if entry_type == "user" and entry.get("userType") == "tool_result":
                # This is actually a result entry
                pass

    duration_seconds = (last_ts - first_ts).total_seconds() if first_ts and last_ts else 0

    return {
        "session_key": session_key,
        "session_id": session_id,
        "milestones_covered": SESSION_MILESTONES.get(session_key, []),
        "first_timestamp": first_ts.isoformat() if first_ts else None,
        "last_timestamp": last_ts.isoformat() if last_ts else None,
        "duration_seconds": duration_seconds,
        "duration_hours": round(duration_seconds / 3600, 1),
        "entry_type_counts": dict(entry_type_counts),
        "assistant_turns": turn_number,
        "sidechain_entries": sidechain_count,
        "compaction_events": compaction_events,
        "compaction_count": len(compaction_events),
        "token_totals": {
            "input": total_input,
            "output": total_output,
            "cache_read": total_cache_read,
            "cache_write": total_cache_write,
            "total": total_input + total_output + total_cache_read + total_cache_write,
        },
        "tool_call_counts": dict(all_tool_calls.most_common()),
        "total_tool_calls": sum(all_tool_calls.values()),
        "turns": turns,
        "errors": errors,
    }


def compute_derived_metrics(sessions):
    """Compute cross-session and derived metrics."""
    metrics = {}

    # Aggregate across all sessions
    total_tokens = sum(s["token_totals"]["total"] for s in sessions.values())
    total_output = sum(s["token_totals"]["output"] for s in sessions.values())
    total_turns = sum(s["assistant_turns"] for s in sessions.values())
    total_tool_calls = sum(s["total_tool_calls"] for s in sessions.values())
    total_duration_h = sum(s["duration_hours"] for s in sessions.values())
    total_compactions = sum(s["compaction_count"] for s in sessions.values())

    # Aggregate tool calls
    agg_tools = Counter()
    for s in sessions.values():
        agg_tools.update(s["tool_call_counts"])

    # Count milestones planned (unique)
    all_milestones = set()
    for s in sessions.values():
        all_milestones.update(s["milestones_covered"])

    metrics["aggregate"] = {
        "total_tokens": total_tokens,
        "total_output_tokens": total_output,
        "total_assistant_turns": total_turns,
        "total_tool_calls": total_tool_calls,
        "total_duration_hours": round(total_duration_h, 1),
        "total_compactions": total_compactions,
        "total_sessions": len(sessions),
        "milestones_covered_in_sessions": sorted(all_milestones),
        "tool_call_distribution": dict(agg_tools.most_common()),
    }

    # Per-milestone estimates (rough — based on session→milestone mapping)
    # M1+M3 split across b26cc242 (and d5bbebcc if not duplicate)
    # M2 in c74be6da
    metrics["per_milestone_estimate"] = {
        "M1": {
            "primary_session": "b26cc242",
            "tokens_session_total": sessions["b26cc242"]["token_totals"]["total"],
            "note": "Shared session with M3; ~50% attribution estimated",
        },
        "M2": {
            "primary_session": "c74be6da",
            "tokens_session_total": sessions["c74be6da"]["token_totals"]["total"],
            "note": "Dedicated session; full attribution",
        },
        "M3": {
            "primary_session": "b26cc242",
            "tokens_session_total": sessions["b26cc242"]["token_totals"]["total"],
            "note": "Shared session with M1; ~50% attribution estimated",
        },
    }

    # Token efficiency
    if total_turns > 0:
        metrics["efficiency"] = {
            "avg_tokens_per_turn": round(total_tokens / total_turns),
            "avg_output_per_turn": round(total_output / total_turns),
            "avg_tool_calls_per_turn": round(total_tool_calls / total_turns, 1),
            "cache_hit_rate": round(
                sum(s["token_totals"]["cache_read"] for s in sessions.values())
                / total_tokens * 100, 1
            ) if total_tokens > 0 else 0,
        }

    # Context growth analysis per session
    for key, session in sessions.items():
        turns = session["turns"]
        if not turns:
            continue
        # Track cumulative cache_read as proxy for context size
        cache_reads = [t["cache_read"] for t in turns]
        if cache_reads:
            metrics[f"context_growth_{key}"] = {
                "min_cache_read": min(cache_reads),
                "max_cache_read": max(cache_reads),
                "median_cache_read": sorted(cache_reads)[len(cache_reads) // 2],
                "turns_with_zero_cache": sum(1 for c in cache_reads if c == 0),
                "total_turns": len(turns),
            }

    return metrics


def write_csv(sessions, output_dir):
    """Write per-turn CSV for all sessions."""
    csv_path = output_dir / "session-turns.csv"
    with open(csv_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "session_key", "turn", "timestamp", "model",
            "input_tokens", "output_tokens", "cache_read", "cache_write",
            "total_tokens", "tool_count", "tools_used", "is_sidechain",
        ])
        for key in sorted(sessions.keys()):
            for turn in sessions[key]["turns"]:
                writer.writerow([
                    key,
                    turn["turn"],
                    turn["timestamp"],
                    turn["model"],
                    turn["input_tokens"],
                    turn["output_tokens"],
                    turn["cache_read"],
                    turn["cache_write"],
                    turn["total_tokens"],
                    turn["tool_count"],
                    "|".join(turn["tool_calls"]) if turn["tool_calls"] else "",
                    turn["is_sidechain"],
                ])
    return csv_path


def main():
    output_dir = Path(__file__).parent
    if len(sys.argv) > 2 and sys.argv[1] == "--output-dir":
        output_dir = Path(sys.argv[2])

    print(f"Parsing {len(SESSION_IDS)} session files...")
    sessions = {}
    for key, sid in SESSION_IDS.items():
        print(f"  Parsing {key} ({sid[:12]}...)...", end=" ")
        result = parse_session(key, sid)
        if result:
            sessions[key] = result
            print(f"{result['assistant_turns']} turns, "
                  f"{result['token_totals']['total']:,} tokens, "
                  f"{result['compaction_count']} compactions")
        else:
            print("SKIPPED")

    print(f"\nComputing derived metrics...")
    metrics = compute_derived_metrics(sessions)

    # Write JSON summary
    summary = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "sessions": {k: {kk: vv for kk, vv in v.items() if kk != "turns"}
                     for k, v in sessions.items()},
        "metrics": metrics,
    }
    json_path = output_dir / "session-analysis.json"
    with open(json_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    print(f"  JSON summary: {json_path}")

    # Write CSV
    csv_path = write_csv(sessions, output_dir)
    print(f"  CSV turns: {csv_path}")

    # Print summary to stdout
    print("\n" + "=" * 70)
    print("SESSION SUMMARY")
    print("=" * 70)
    for key in sorted(sessions.keys()):
        s = sessions[key]
        print(f"\n--- {key} (milestones: {', '.join(s['milestones_covered'])}) ---")
        print(f"  Duration: {s['duration_hours']}h")
        print(f"  Turns: {s['assistant_turns']}")
        print(f"  Tokens: {s['token_totals']['total']:,}")
        print(f"  Tool calls: {s['total_tool_calls']}")
        print(f"  Compactions: {s['compaction_count']}")
        print(f"  Top tools: {', '.join(f'{k}({v})' for k, v in list(s['tool_call_counts'].items())[:5])}")
        print(f"  Entry types: {dict(s['entry_type_counts'])}")

    print(f"\n--- AGGREGATE ---")
    agg = metrics["aggregate"]
    print(f"  Total tokens: {agg['total_tokens']:,}")
    print(f"  Total turns: {agg['total_assistant_turns']}")
    print(f"  Total tool calls: {agg['total_tool_calls']}")
    print(f"  Total duration: {agg['total_duration_hours']}h")
    print(f"  Total compactions: {agg['total_compactions']}")

    if "efficiency" in metrics:
        eff = metrics["efficiency"]
        print(f"\n--- EFFICIENCY ---")
        print(f"  Avg tokens/turn: {eff['avg_tokens_per_turn']:,}")
        print(f"  Avg output/turn: {eff['avg_output_per_turn']:,}")
        print(f"  Avg tools/turn: {eff['avg_tool_calls_per_turn']}")
        print(f"  Cache hit rate: {eff['cache_hit_rate']}%")


if __name__ == "__main__":
    main()
