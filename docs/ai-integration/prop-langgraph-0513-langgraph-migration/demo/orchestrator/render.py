#!/usr/bin/env python3
"""Render the Malcolm AI demo from demo.yaml.

Pipeline:
  1. Parse demo.yaml.
  2. For each clip, dispatch to Playwright or VHS, producing a mp4 in
     output_dir at the clip's output: filename.
  3. Normalize every per-clip mp4 to a common width/height/fps.
  4. Stitch via ffmpeg — either an xfade chain (if transition.duration > 0)
     or the concat demuxer (hard cuts).

Usage:
    python -m orchestrator.render                # full pipeline
    python -m orchestrator.render --skip-render  # only re-stitch from existing mp4s
    python -m orchestrator.render --only act2    # only acts/clips with id prefix "act2"
    python -m orchestrator.render --no-stitch    # render clips, skip the final stitch
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEMO_ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader — KEY=VALUE per line, # comments, no shell escapes.
    Values set in the parent environment win over .env (standard precedence)."""
    if not path.exists():
        return
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


_load_dotenv(DEMO_ROOT / ".env")


@dataclass
class Clip:
    id: str
    type: str               # "playwright" | "vhs" | "title"
    output: str
    spec: str | None = None
    tape: str | None = None
    duration: float | None = None
    transition: dict | None = None
    narration: str | None = None
    title_text: str | None = None       # only for type=="title"
    subtitle_text: str | None = None    # only for type=="title"


@dataclass
class Spec:
    project: str
    final_output: str
    output_dir: Path
    defaults: dict[str, Any]
    clips: list[Clip]


def load_spec(path: Path) -> Spec:
    raw = yaml.safe_load(path.read_text())
    output_dir = (DEMO_ROOT / raw.get("output_dir", "output")).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    clips: list[Clip] = []
    title_duration = float(raw.get("defaults", {}).get("title_duration", 3.0))
    for act in raw.get("acts", []):
        # Auto-insert a title card before each act with a title:.
        if act.get("title"):
            clips.append(
                Clip(
                    id=f'_title-{act["id"]}',
                    type="title",
                    output=f'_title-{act["id"]}.mp4',
                    duration=title_duration,
                    title_text=act["title"],
                    subtitle_text=act.get("subtitle"),
                )
            )
        for c in act.get("clips", []):
            clips.append(
                Clip(
                    id=c["id"],
                    type=c["type"],
                    output=c["output"],
                    spec=c.get("spec"),
                    tape=c.get("tape"),
                    duration=c.get("duration"),
                    transition=c.get("transition"),
                    narration=c.get("narration"),
                )
            )

    return Spec(
        project=raw.get("project", "demo"),
        final_output=raw.get("final_output", "demo.mp4"),
        output_dir=output_dir,
        defaults=raw.get("defaults", {}),
        clips=clips,
    )


def log(msg: str) -> None:
    print(f"[render] {msg}", flush=True)


def render_vhs(clip: Clip) -> Path:
    tape_path = DEMO_ROOT / clip.tape  # type: ignore[arg-type]
    if not tape_path.exists():
        raise FileNotFoundError(f"VHS tape not found: {tape_path}")
    log(f"vhs   {clip.id}  ({tape_path.name})")
    subprocess.run(["vhs", str(tape_path)], cwd=DEMO_ROOT, check=True)
    expected = (DEMO_ROOT / clip.tape).parent.parent / clip.output  # tapes/.. -> demo/
    # Tapes use 'Output output/<name>.mp4' relative to demo/, matching clip.output.
    candidate = DEMO_ROOT / "output" / clip.output
    if candidate.exists():
        return candidate
    raise FileNotFoundError(
        f"VHS did not produce {candidate}; check the Output directive in {tape_path}"
    )


def render_playwright(clip: Clip, spec: Spec) -> Path:
    spec_path = DEMO_ROOT / clip.spec  # type: ignore[arg-type]
    if not spec_path.exists():
        raise FileNotFoundError(f"Playwright spec not found: {spec_path}")

    # Playwright clears its --output dir at the start of every run. Keep
    # this outside spec.output_dir so the orchestrator's final mp4s and
    # _normalized/ cache aren't collateral damage.
    pw_root = DEMO_ROOT / ".pw-results"
    pw_root.mkdir(exist_ok=True)
    per_clip_dir = pw_root / clip.id
    if per_clip_dir.exists():
        shutil.rmtree(per_clip_dir)
    per_clip_dir.mkdir(parents=True)

    log(f"play  {clip.id}  ({spec_path.name})")
    env = {**os.environ, "PLAYWRIGHT_OUTPUT_DIR": str(per_clip_dir)}
    subprocess.run(
        [
            "npx",
            "playwright",
            "test",
            str(spec_path.relative_to(DEMO_ROOT)),
            "--output",
            str(per_clip_dir),
            "--reporter=line",
        ],
        cwd=DEMO_ROOT,
        env=env,
        check=True,
    )

    # Playwright writes video.webm per test artefact. We expect one per clip; if
    # the spec has multiple tests, we concat them in directory-sort order.
    webms = sorted(per_clip_dir.rglob("video.webm"))
    if not webms:
        raise FileNotFoundError(f"No video.webm produced under {per_clip_dir}")

    final = spec.output_dir / clip.output
    if len(webms) == 1:
        _ffmpeg_convert(webms[0], final)
    else:
        _ffmpeg_concat(webms, final)
    return final


def _ffmpeg_convert(src: Path, dst: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-r", "30",
            "-an",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _ffmpeg_concat(srcs: list[Path], dst: Path) -> None:
    list_file = dst.with_suffix(".concat.txt")
    list_file.write_text("".join(f"file '{s}'\n" for s in srcs))
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-an",
            str(dst),
        ],
        check=True,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    list_file.unlink()


_FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
]


def _find_font() -> str | None:
    for f in _FONT_CANDIDATES:
        if Path(f).exists():
            return f
    return None


def render_title(clip: Clip, spec: Spec) -> Path:
    """Generate a title-card mp4: dark navy bg, white title, gold subtitle."""
    out = spec.output_dir / clip.output
    width = int(spec.defaults.get("width", 1920))
    height = int(spec.defaults.get("height", 1080))
    fps = int(spec.defaults.get("fps", 30))
    duration = float(clip.duration or 3.0)

    # Write title + subtitle to temp files so ffmpeg's drawtext doesn't
    # need to escape colons, apostrophes, percents, etc.
    title_file = spec.output_dir / f"{clip.id}.title.txt"
    title_file.write_text((clip.title_text or "") + "\n")
    sub_file = None
    if clip.subtitle_text:
        sub_file = spec.output_dir / f"{clip.id}.sub.txt"
        sub_file.write_text(clip.subtitle_text + "\n")

    font = _find_font()
    font_arg = f"fontfile='{font}':" if font else ""

    has_sub = bool(clip.subtitle_text)
    title_y = "(h-text_h)/2-60" if has_sub else "(h-text_h)/2"
    drawtexts = [
        f"drawtext={font_arg}textfile='{title_file}':fontcolor=white:"
        f"fontsize=84:x=(w-text_w)/2:y={title_y}"
    ]
    if has_sub:
        drawtexts.append(
            f"drawtext={font_arg}textfile='{sub_file}':fontcolor=0xc5a44e:"
            f"fontsize=40:x=(w-text_w)/2:y=(h-text_h)/2+40"
        )

    log(f"title {clip.id}  ({clip.title_text!r})")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"color=0x1a1a2e:size={width}x{height}:duration={duration}:rate={fps}",
            "-vf", ",".join(drawtexts),
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
            "-t", str(duration),
            str(out),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    title_file.unlink(missing_ok=True)
    if sub_file:
        sub_file.unlink(missing_ok=True)
    return out


def _ffprobe_duration(path: Path) -> float:
    """Return container duration in seconds via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        check=True, capture_output=True, text=True,
    )
    return float(result.stdout.strip())


def _normalize_clip(src: Path, dst: Path, width: int, height: int, fps: int) -> None:
    """Re-encode/scale a clip to uniform width/height/fps so xfade can chain them.
    xfade requires identical timebase, resolution, and SAR — Playwright captures
    are 1920x1080 but VHS output may differ per tape (Set Width/Height)."""
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(src),
            "-vf", f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                   f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
            "-an", str(dst),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _resolve_transition(
    clip: Clip, defaults_transition: dict | None
) -> tuple[str, float]:
    """Return (name, duration) for the transition AFTER `clip`.

    Per-clip `transition:` field wins over `defaults.transition`. A name of
    "none"/null or a duration of 0 means hard-cut at that boundary."""
    t = clip.transition if clip.transition is not None else defaults_transition
    if t is None:
        return ("none", 0.0)
    name = t.get("name") or "none"
    dur = float(t.get("duration", 0.0) or 0.0)
    if name == "none" or dur == 0:
        return ("none", 0.0)
    return (name, dur)


def stitch(spec: Spec) -> Path:
    """Concatenate per-clip mp4s into the final demo via ffmpeg.

    Boundary mode is decided per pair (clip[i], clip[i+1]) by reading
    clip[i].transition (overriding defaults.transition). Any mix of
    xfades and hard cuts is supported via a single filter_complex graph;
    the "all hard cuts" case takes a fast concat-demuxer shortcut.
    """
    missing = [c.id for c in spec.clips if not (spec.output_dir / c.output).exists()]
    if missing:
        raise RuntimeError(
            f"Cannot stitch — missing rendered clips: {', '.join(missing)}"
        )

    width = int(spec.defaults.get("width", 1920))
    height = int(spec.defaults.get("height", 1080))
    fps = int(spec.defaults.get("fps", 30))
    defaults_transition = spec.defaults.get(
        "transition", {"name": "fade", "duration": 0.4}
    )

    final = spec.output_dir / spec.final_output

    # Step 1 — normalize every clip to common width/height/fps.
    norm_dir = spec.output_dir / "_normalized"
    norm_dir.mkdir(exist_ok=True)
    norm_paths: list[Path] = []
    for clip in spec.clips:
        src = spec.output_dir / clip.output
        dst = norm_dir / clip.output
        if not dst.exists() or dst.stat().st_mtime < src.stat().st_mtime:
            log(f"normalize {clip.id}")
            _normalize_clip(src, dst, width, height, fps)
        norm_paths.append(dst)

    # Single clip — just copy normalized output.
    if len(norm_paths) == 1:
        log(f"single clip → {final}")
        shutil.copy(norm_paths[0], final)
        return final

    # Resolve a transition per boundary i ∈ [0, N-2]:
    #   boundary i = transition AFTER clip[i] = clip[i].transition or defaults
    boundaries = [
        _resolve_transition(spec.clips[i], defaults_transition)
        for i in range(len(spec.clips) - 1)
    ]

    # Fast path — every boundary is a hard cut: concat demuxer, no re-encode.
    if all(name == "none" for name, _ in boundaries):
        log(f"stitch (concat, {len(norm_paths)} clips, all hard cuts) → {final}")
        list_file = spec.output_dir / "concat.txt"
        list_file.write_text("".join(f"file '{p}'\n" for p in norm_paths))
        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_file),
                "-c", "copy", str(final),
            ],
            check=True,
        )
        list_file.unlink()
        return final

    # Mixed / xfade path — single filter_complex graph, one boundary at a time.
    #
    # `concat` and `xfade` disagree on default timebase: concat outputs at
    # AV_TIME_BASE (1/1000000) while xfade preserves its input's timebase
    # (typically 1/15360 from our normalized clips). When the two are
    # chained, downstream xfade aborts with a timebase-mismatch error.
    # Workaround: pre-normalize every input to a common timebase, and
    # append `settb=AVTB,fps=<fps>` after every filter step so output
    # labels remain interchangeable.
    durations = [_ffprobe_duration(p) for p in norm_paths]
    inputs: list[str] = []
    for p in norm_paths:
        inputs.extend(["-i", str(p)])

    norm_suffix = f",settb=AVTB,fps={fps}"

    filters: list[str] = []
    # Pre-normalize each input label so the chain starts from a known timebase.
    for i in range(len(norm_paths)):
        filters.append(f"[{i}:v]settb=AVTB,fps={fps}[n{i}]")

    prev_label = "[n0]"
    cumulative = durations[0]
    summary: list[str] = []
    for i in range(1, len(norm_paths)):
        name, dur = boundaries[i - 1]
        out_label = "[vout]" if i == len(norm_paths) - 1 else f"[v{i}]"
        if name == "none":
            filters.append(
                f"{prev_label}[n{i}]concat=n=2:v=1:a=0{norm_suffix}{out_label}"
            )
            cumulative += durations[i]
            summary.append(f"{i - 1}→{i} cut")
        else:
            offset = cumulative - dur
            filters.append(
                f"{prev_label}[n{i}]xfade=transition={name}"
                f":duration={dur}:offset={offset:.3f}{norm_suffix}{out_label}"
            )
            cumulative += durations[i] - dur
            summary.append(f"{i - 1}→{i} {name}({dur}s)")
        prev_label = out_label

    log(
        f"stitch (filter chain, {len(norm_paths)} clips) → {final}  "
        f"[{', '.join(summary)}]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", *inputs,
            "-filter_complex", ";".join(filters),
            "-map", "[vout]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
            "-r", str(fps),
            str(final),
        ],
        check=True,
    )
    return final


def matches(clip_id: str, prefix: str | None) -> bool:
    return prefix is None or clip_id.startswith(prefix)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--spec", default="demo.yaml", help="Path to spec YAML (relative to demo/)")
    p.add_argument("--only", help="Only render clips whose id starts with this prefix")
    p.add_argument("--skip-render", action="store_true", help="Skip clip rendering, only stitch")
    p.add_argument("--no-stitch", action="store_true", help="Render clips but skip the final ffmpeg stitch")
    p.add_argument("--force", action="store_true", help="Re-render clips even if their mp4 already exists")
    args = p.parse_args(argv)

    spec = load_spec(DEMO_ROOT / args.spec)
    log(f"spec={args.spec}  clips={len(spec.clips)}  out={spec.output_dir}")

    if not args.skip_render:
        for clip in spec.clips:
            if not matches(clip.id, args.only):
                continue
            out_path = spec.output_dir / clip.output
            if out_path.exists() and not args.force:
                log(f"skip  {clip.id}  ({clip.output} exists; --force to re-render)")
                continue
            try:
                if clip.type == "playwright":
                    render_playwright(clip, spec)
                elif clip.type == "vhs":
                    render_vhs(clip)
                elif clip.type == "title":
                    render_title(clip, spec)
                else:
                    raise ValueError(f"Unknown clip type: {clip.type}")
            except subprocess.CalledProcessError as exc:
                log(f"FAIL  {clip.id}: {exc}")
                return 2

    if args.no_stitch:
        log("--no-stitch set, skipping final ffmpeg stitch")
        return 0

    if args.only:
        log("--only set, skipping final stitch (would render an incomplete demo)")
        return 0

    final = stitch(spec)
    log(f"done  -> {final}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
