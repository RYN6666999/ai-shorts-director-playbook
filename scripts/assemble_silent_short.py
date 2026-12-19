#!/usr/bin/env python3
"""
assemble_silent_short.py — Zero-Text 4-Act Silent Comedy Assembler & Mastering Pipeline

Implements:
  - Frames-locked physical transition stitching (0.12s-0.24s clean anchor blends, zero flash-white)
  - Real BGM beat-drop alignment: offset = drop_sec - act3_cut_sec
  - 3-Layer Sound Arc: Diegetic original audio + Hit SFX + Dynamic ENV BGM (with comedic quiet Act 4)
  - Optional zero-LLM SFX matching via adudir-open/sfx_recommender.py
  - Mastering chain: SFX highpass(60Hz) -> bus alimiter(0.92) -> loudnorm(I=-15.5, TP=-1.2, LRA=9) @ 48kHz
  - Mandatory ebur128 loudness/true-peak verification + 3x3 seam & emotion-beat visual audit sheet
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

W, H, FPS = 1080, 1920, 30


def run_cmd(cmd: list[str], capture: bool = False) -> str:
    res = subprocess.run(cmd, check=True, text=True, capture_output=capture)
    return (res.stdout or "") + (res.stderr or "") if capture else ""


def ffprobe_duration(path: Path) -> float:
    return float(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            text=True,
        ).strip()
    )


def build_sfx_catalog(sfx_dir: Path) -> list[dict]:
    catalog = []
    if not sfx_dir.exists():
        return catalog
    for wav in sorted(sfx_dir.rglob("*.wav")):
        cat, stem = wav.parent.name, wav.stem
        tags = [t for t in re.split(r"[_\-\s]+", f"{cat} {stem}".lower()) if t and not t.isdigit()]
        catalog.append({
            "id": str(wav),
            "title": stem,
            "category": cat,
            "tags": sorted(set(tags)),
            "durationSec": ffprobe_duration(wav),
        })
    return catalog


def pick_sfx(catalog: list[dict], keywords: list[str], recommend_fn=None) -> Path | None:
    if not catalog:
        return None
    if recommend_fn:
        hits = recommend_fn(" ".join(keywords), catalog, limit=2)
        if hits:
            return Path(hits[0]["id"])
    for kw in keywords:
        for item in catalog:
            if kw in item["id"].lower():
                return Path(item["id"])
    return Path(catalog[0]["id"])


def normalize_clip(src: Path, dst: Path, start: float = 0.0, dur: float | None = None, vf_extra: str = "") -> None:
    vf = [f"scale={W}:{H}:force_original_aspect_ratio=increase", f"crop={W}:{H}", f"fps={FPS}", "setsar=1"]
    if vf_extra:
        vf.append(vf_extra)
    vf.append("format=yuv420p")
    cmd = ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}"]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += [
        "-i", str(src), "-vf", ",".join(vf),
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", str(dst),
    ]
    run_cmd(cmd)


def main() -> None:
    p = argparse.ArgumentParser(description="Assemble a zero-text 4-act AI Short with 3-layer audio arc & seam audit.")
    p.add_argument("--shot1", type=Path, required=True, help="Act 1 setup/disrespect clip")
    p.add_argument("--shot2", type=Path, required=True, help="Act 2 turning point/morph clip")
    p.add_argument("--shot3", type=Path, required=True, help="Act 3 climax (Peak) clip")
    p.add_argument("--shot4", type=Path, required=True, help="Act 4 payoff/twist (Final Image) clip")
    p.add_argument("--bgm", type=Path, required=True, help="Real BGM audio/video file (no synthetic WAV)")
    p.add_argument("--drop-sec", type=float, required=True, help="Timestamp (sec) of main beat drop in BGM")
    p.add_argument("--sfx-dir", type=Path, default=None, help="Directory of .wav SFX files (optional)")
    p.add_argument("--adudir-open", type=Path, default=None, help="Optional path to adudir-open repo for sfx_recommender")
    p.add_argument("--out-dir", type=Path, default=Path("./output"), help="Output directory")
    args = p.parse_args()

    recommend_fn = None
    if args.adudir_open and args.adudir_open.is_dir():
        sys.path.insert(0, str(args.adudir_open))
        try:
            from sfx_recommender import recommend_sfx  # type: ignore
            recommend_fn = recommend_sfx
        except Exception:
            recommend_fn = None

    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = out_dir / "_tmp_build"
    tmp.mkdir(parents=True, exist_ok=True)

    s1, s2, s3, s4 = tmp / "s1.mp4", tmp / "s2.mp4", tmp / "s3.mp4", tmp / "s4.mp4"
    normalize_clip(args.shot1, s1)
    normalize_clip(args.shot2, s2)
    normalize_clip(args.shot3, s3, vf_extra="eq=contrast=1.08:saturation=1.10")
    normalize_clip(args.shot4, s4)

    d1, d2, d3, d4 = ffprobe_duration(s1), ffprobe_duration(s2), ffprobe_duration(s3), ffprobe_duration(s4)

    t12, t23, t34 = 0.12, 0.14, 0.24
    o12 = d1 - t12
    o23 = o12 + d2 - t23
    o34 = o23 + d3 - t34
    total_dur = o34 + d4

    v_master = tmp / "video_master.mp4"
    fc_v = (
        f"[0:v][1:v]xfade=transition=fade:duration={t12}:offset={o12:.3f}[v01];"
        f"[v01][2:v]xfade=transition=fade:duration={t23}:offset={o23:.3f}[v02];"
        f"[v02][3:v]xfade=transition=smoothup:duration={t34}:offset={o34:.3f},format=yuv420p[vout];"
        f"[0:a][1:a]acrossfade=d={t12}:c1=tri:c2=tri[a01];"
        f"[a01][2:a]acrossfade=d={t23}:c1=tri:c2=tri[a02];"
        f"[a02][3:a]acrossfade=d={t34}:c1=tri:c2=tri[aout]"
    )
    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(s1), "-i", str(s2), "-i", str(s3), "-i", str(s4),
        "-filter_complex", fc_v, "-map", "[vout]", "-map", "[aout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", str(v_master),
    ])

    drop_hit = o23
    bgm_offset = max(0.0, args.drop_sec - drop_hit)

    vol_expr = (
        f"if(lt(t,{o12:.3f}),0.35,"
        f"if(lt(t,{drop_hit-0.25:.3f}),0.65,"
        f"if(lt(t,{drop_hit+0.55:.3f}),1.15,"
        f"if(lt(t,{o34:.3f}),0.92,0.22))))"
    )
    orig_expr = f"if(gt(t,{o34:.3f}),0.95,0.68)"

    catalog = build_sfx_catalog(args.sfx_dir) if args.sfx_dir else []
    sfx_inputs: list[str] = []
    sfx_filters: list[str] = []
    sfx_labels: list[str] = []

    if catalog:
        hits_spec = [
            (["tick", "click", "clink"], 1450, 0.85, 120),
            (["riser", "swell"], max(0, int((drop_hit - 1.05) * 1000)), 0.95, 60),
            (["punch", "crash", "impact"], max(0, int((drop_hit - 0.02) * 1000)), 1.18, 60),
            (["sub", "drop"], max(0, int(drop_hit * 1000)), 1.12, 45),
            (["whoosh", "swipe"], max(0, int((o34 - 0.12) * 1000)), 0.88, 60),
            (["pop", "bubble"], int((o34 + 2.65) * 1000), 0.85, 80),
        ]
        idx = 2
        for kws, delay_ms, gain, hp in hits_spec:
            fp = pick_sfx(catalog, kws, recommend_fn)
            if fp:
                sfx_inputs += ["-i", str(fp)]
                lbl = f"s{idx}"
                sfx_filters.append(
                    f"[{idx}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                    f"highpass=f={hp},volume={gain},adelay={delay_ms}|{delay_ms}[{lbl}]"
                )
                sfx_labels.append(f"[{lbl}]")
                idx += 1

    out_mp4 = out_dir / "silent_short_master.mp4"
    out_2x = out_dir / "silent_short_master_2x_loop.mp4"
    audit_jpg = out_dir / "audit_seams.jpg"

    base_a = [
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,highpass=f=70,volume='{orig_expr}':eval=frame[orig]",
        f"[1:a]atrim=start={bgm_offset:.3f}:duration={total_dur:.3f},asetpts=PTS-STARTPTS,"
        f"aformat=sample_rates=48000:channel_layouts=stereo,volume='{vol_expr}':eval=frame,"
        f"afade=t=in:st=0:d=0.08,afade=t=out:st={max(0, total_dur-0.15):.3f}:d=0.15[bgm]",
    ]
    if sfx_labels:
        base_a += sfx_filters
        base_a.append(f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:duration=longest:normalize=0[sfx]")
        mix_line = "[orig][bgm][sfx]amix=inputs=3:duration=first:normalize=0,"
    else:
        mix_line = "[orig][bgm]amix=inputs=2:duration=first:normalize=0,"

    base_a.append(
        mix_line + "alimiter=limit=0.92:level=false,loudnorm=I=-15.5:TP=-1.2:LRA=9,aresample=48000[aout]"
    )

    run_cmd([
        "ffmpeg", "-y", "-v", "error",
        "-i", str(v_master), "-i", str(args.bgm), *sfx_inputs,
        "-filter_complex", ";".join(base_a),
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "256k",
        "-movflags", "+faststart", str(out_mp4),
    ])
    run_cmd(["ffmpeg", "-y", "-v", "error", "-stream_loop", "1", "-i", str(out_mp4), "-c", "copy", str(out_2x)])

    ebur = run_cmd(["ffmpeg", "-i", str(out_mp4), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"], capture=True)
    i_m = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", ebur)
    tp_m = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", ebur)

    stamps = [0.4, 1.8, o12, o12 + 1.4, o23, o23 + 1.8, o34, o34 + 2.0, total_dur - 0.1]
    frames = []
    for k, ts in enumerate(stamps, 1):
        fp = tmp / f"beat_{k:02d}.jpg"
        run_cmd([
            "ffmpeg", "-y", "-v", "error",
            "-ss", f"{max(0.02, min(total_dur - 0.05, ts)):.3f}",
            "-i", str(out_mp4), "-frames:v", "1", "-vf", "scale=270:480", str(fp),
        ])
        frames.append(fp)
    inp = [x for fp in frames for x in ("-i", str(fp))]
    run_cmd([
        "ffmpeg", "-y", "-v", "error", *inp,
        "-filter_complex",
        "[0:v][1:v][2:v]hstack=inputs=3[r0];[3:v][4:v][5:v]hstack=inputs=3[r1];"
        "[6:v][7:v][8:v]hstack=inputs=3[r2];[r0][r1][r2]vstack=inputs=3[out]",
        "-map", "[out]", "-q:v", "3", str(audit_jpg),
    ])

    print(json.dumps({
        "output_mp4": str(out_mp4),
        "output_2x_loop": str(out_2x),
        "audit_sheet": str(audit_jpg),
        "duration_sec": round(total_dur, 3),
        "bgm_offset_sec": round(bgm_offset, 3),
        "integrated_lufs": float(i_m[-1]) if i_m else None,
        "true_peak_dbfs": float(tp_m[-1]) if tp_m else None,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
