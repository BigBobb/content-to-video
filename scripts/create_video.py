#!/usr/bin/env python3
"""
视频合成器 (ffmpeg + NVENC GPU)
幻灯片图片 + 分段音频 + SRT 字幕 → MP4 视频

用法:
  python create_video.py \
    --slides-dir slides/ --audio-dir audio/ \
    --segments segments.json --video-out output.mp4 --srt-out subtitles.srt

也可作为模块导入:
  from create_video import generate_srt, compose_video
"""

import subprocess
import os
import sys
import json
import argparse
import re


# ═══════════════════════════════════════════
# SRT 字幕生成
# ═══════════════════════════════════════════

def _split_text(text, max_chars=20):
    """将文本按标点分割为字幕行，每行不超过 max_chars"""
    parts = re.split(r'([。，！？；：、])', text)
    chunks = []
    buf = ""

    for p in parts:
        if p in '。，！？；：、':
            buf += p
            if len(buf) >= 8:
                chunks.append(buf)
                buf = ""
        else:
            if buf and len(buf) + len(p) > max_chars:
                chunks.append(buf)
                buf = p
            else:
                buf += p
            # 长无标点文本强制切分，但避免留下尾部碎片（如 "缓，"）
            while len(buf) > max_chars:
                # 如果尾部剩余不到 6 字符，不切这一刀，宁可多带几个字
                if len(buf) - max_chars < 6:
                    break
                chunks.append(buf[:max_chars])
                buf = buf[max_chars:]

    if buf:
        chunks.append(buf)

    merged = []
    for c in chunks:
        if merged and len(merged[-1]) + len(c) <= max_chars:
            merged[-1] += c
        else:
            merged.append(c)
    return merged


def _fmt_srt_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",")


def generate_srt(durations, segments, output_srt, max_chars=20, gap=0.06,
                 no_subtitle_slides=None):
    """
    生成 SRT 字幕文件，按字符数比例分配时长。
    durations: [(slide_index, duration_seconds), ...]
    segments:  ["slide 1 spoken text", ...]
    no_subtitle_slides: set of slide indices (1-based) to skip subtitles for
    """
    if no_subtitle_slides is None:
        no_subtitle_slides = set()
    entries = []
    time_offset = 0.0

    for slide_idx, dur in durations:
        if slide_idx in no_subtitle_slides:
            time_offset += dur
            continue

        text = segments[slide_idx - 1].strip()
        chunks = _split_text(text, max_chars)
        if not chunks:
            time_offset += dur
            continue

        total_chars = sum(len(c) for c in chunks)
        usable_dur = dur - gap * (len(chunks) + 1)
        char_dur = usable_dur / total_chars if total_chars > 0 else 0

        slide_start = time_offset
        time_offset += gap
        for j, chunk in enumerate(chunks):
            chunk_duration = len(chunk) * char_dur
            start = time_offset
            end = start + chunk_duration
            if j == len(chunks) - 1:
                end = slide_start + dur - gap
            entries.append((start, end, chunk))
            time_offset = end + gap

    with open(output_srt, "w", encoding="utf-8") as f:
        for idx, (start, end, text) in enumerate(entries, 1):
            f.write(f"{idx}\n")
            f.write(f"{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}\n")
            f.write(f"{text}\n\n")

    print(f"  SRT: {len(entries)} entries → {output_srt}")
    return output_srt


# ═══════════════════════════════════════════
# 视频合成
# ═══════════════════════════════════════════

def _get_audio_duration(audio_file):
    result = subprocess.run([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_entries", "format=duration", audio_file
    ], capture_output=True, text=True)
    return float(json.loads(result.stdout)["format"]["duration"])


def _detect_encoder(preferred):
    if preferred == "h264_nvenc":
        result = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True)
        if "h264_nvenc" in result.stdout:
            return "h264_nvenc", "p2"
    return "libx264", "medium"


def compose_video(slides_dir, audio_dir, segments, output_video, srt_file,
                  encoder="h264_nvenc", preset="p2", bitrate="6000k",
                  subtitle_style=None, no_subtitle_slides=None):
    """合成视频：每张幻灯片 → 独立视频片段 → 无损拼接 → 烧录字幕
    no_subtitle_slides: set of slide indices (1-based) to skip subtitles for
    """
    out_dir = os.path.dirname(os.path.abspath(output_video))
    tmp_dir = os.path.join(out_dir, ".videotmp")
    os.makedirs(tmp_dir, exist_ok=True)

    # 1. 收集音频文件并获取时长
    audio_files = sorted(f for f in os.listdir(audio_dir) if f.endswith(".mp3"))
    durations = []
    for af in audio_files:
        idx = int(af.replace("slide_", "").replace(".mp3", ""))
        dur = _get_audio_duration(os.path.join(audio_dir, af))
        durations.append((idx, dur))
        print(f"  [{idx:02d}] {dur:.1f}s")

    if not durations:
        print("ERROR: No audio files found")
        return False

    # 2. 检测编码器
    encoder, preset = _detect_encoder(encoder)
    print(f"\n  Encoder: {encoder} | Preset: {preset} | Bitrate: {bitrate}")

    # 3. 生成 SRT (在编码前完成，避免占用 GPU)
    generate_srt(durations, segments, srt_file, no_subtitle_slides=no_subtitle_slides)

    # 4. 每张幻灯片 → 独立短视频片段 (loop 到对应时长)
    print("\n[Step 1/4] Generating per-slide video clips...")
    video_clips = []
    for idx, dur in durations:
        clip_file = os.path.join(tmp_dir, f"slide_{idx:02d}.mp4")
        if os.path.exists(clip_file):
            print(f"  [{idx:02d}] clip exists, skip")
            video_clips.append(clip_file)
            continue

        img = os.path.join(slides_dir, f"slide_{idx:02d}.png")
        r = subprocess.run([
            "ffmpeg", "-y",
            "-loop", "1", "-i", img,
            "-c:v", encoder, "-preset", preset,
            "-b:v", bitrate, "-maxrate", bitrate, "-bufsize", bitrate,
            "-rc", "cbr",
            "-t", str(dur), "-r", "24",
            "-pix_fmt", "yuv420p",
            "-g", "12", "-keyint_min", "12",
            clip_file
        ], capture_output=True, text=True)
        if r.returncode != 0:
            print(f"  [{idx:02d}] ERROR:\n{r.stderr[-300:]}")
            return False
        video_clips.append(clip_file)
        print(f"  [{idx:02d}] {dur:.1f}s clip done")

    # 5. 无损拼接视频片段 + 音频 → 基础视频
    print("\n[Step 2/4] Concatenating video clips (lossless)...")
    vlist_file = os.path.join(tmp_dir, "videos.txt")
    with open(vlist_file, "w") as f:
        for vc in video_clips:
            f.write(f"file '{vc}'\n")

    merged_video = os.path.join(tmp_dir, "merged_video.mp4")
    r = subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", vlist_file,
        "-c", "copy", merged_video
    ], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"Video concat ERROR:\n{r.stderr[-400:]}")
        return False
    print(f"  Merged video: {os.path.getsize(merged_video)/1024/1024:.1f}MB")

    # 6. 拼接音频
    print("[Step 3/4] Concatenating audio...")
    alist_file = os.path.join(tmp_dir, "audios.txt")
    with open(alist_file, "w") as f:
        for idx, _ in durations:
            aud = os.path.abspath(os.path.join(audio_dir, f"slide_{idx:02d}.mp3"))
            f.write(f"file '{aud}'\n")

    merged_audio = os.path.join(tmp_dir, "merged_audio.mp3")
    r = subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alist_file,
        "-c", "copy", merged_audio
    ], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"Audio concat ERROR:\n{r.stderr[-400:]}")
        return False

    # 7. 合并视频+音频 → 基础文件
    base_file = os.path.join(tmp_dir, "base.mp4")
    r = subprocess.run([
        "ffmpeg", "-y",
        "-i", merged_video, "-i", merged_audio,
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        base_file
    ], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"Mux ERROR:\n{r.stderr[-400:]}")
        return False
    print(f"  Muxed base: {os.path.getsize(base_file)/1024/1024:.1f}MB")

    # 8. 烧录字幕
    print("[Step 4/4] Burning subtitles...")
    if subtitle_style is None:
        subtitle_style = ("FontName=Noto Sans SC,FontSize=22,Alignment=2,"
                          "Outline=1,Shadow=1,BorderStyle=1,OutlineColour=&H33000000")

    subtitle_vf = f"subtitles={srt_file}:force_style='{subtitle_style}'"

    r = subprocess.run([
        "ffmpeg", "-y",
        "-i", base_file,
        "-vf", subtitle_vf,
        "-c:v", encoder, "-preset", preset,
        "-b:v", bitrate, "-maxrate", bitrate, "-bufsize", bitrate,
        "-rc", "cbr",
        "-g", "12", "-keyint_min", "12",
        "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        output_video
    ], capture_output=True, text=True)

    # 清理临时文件
    import shutil
    shutil.rmtree(tmp_dir, ignore_errors=True)

    if r.returncode != 0:
        print(f"Subtitle burn ERROR:\n{r.stderr[-500:]}")
        return False

    mb = os.path.getsize(output_video) / 1024 / 1024
    total_dur = sum(d for _, d in durations)
    actual_brate = os.path.getsize(output_video) * 8 / total_dur / 1000
    print(f"\n  Video: {output_video} ({mb:.1f}MB)")
    print(f"  Duration: {int(total_dur // 60)}m {int(total_dur % 60)}s")
    print(f"  Actual bitrate: {actual_brate:.0f} kbps")
    return True


# ═══════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Composite video from slides + audio")
    parser.add_argument("--slides-dir", required=True, help="Directory with slide_*.png files")
    parser.add_argument("--audio-dir", required=True, help="Directory with slide_*.mp3 files")
    parser.add_argument("--segments", required=True, help="JSON file with speech segments")
    parser.add_argument("--video-out", default="./output.mp4", help="Output video path")
    parser.add_argument("--srt-out", default="./subtitles.srt", help="Output SRT path")
    parser.add_argument("--encoder", default="h264_nvenc", help="Video encoder")
    parser.add_argument("--preset", default="p2", help="Encoder preset")
    parser.add_argument("--bitrate", default="6000k", help="Video bitrate")
    parser.add_argument("--subtitle-style", help="ASS subtitle style override")
    parser.add_argument("--max-chars", type=int, default=20, help="Max chars per subtitle line")
    parser.add_argument("--gap", type=float, default=0.06, help="Gap between subtitles (seconds)")
    parser.add_argument("--no-subtitle-slides", default="", help="Comma-separated slide indices to skip subtitles (e.g. '1,3')")
    args = parser.parse_args()

    with open(args.segments, encoding="utf-8") as f:
        segments = json.load(f)

    no_sub = set()
    if args.no_subtitle_slides:
        for s in args.no_subtitle_slides.split(","):
            no_sub.add(int(s.strip()))

    ok = compose_video(
        slides_dir=args.slides_dir,
        audio_dir=args.audio_dir,
        segments=segments,
        output_video=args.video_out,
        srt_file=args.srt_out,
        encoder=args.encoder,
        preset=args.preset,
        bitrate=args.bitrate,
        subtitle_style=args.subtitle_style,
        no_subtitle_slides=no_sub,
    )

    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
