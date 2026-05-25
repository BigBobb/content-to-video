#!/usr/bin/env python3
"""视频关键帧提取器 — 用于视觉 QA"""
import subprocess
import os
import sys
import argparse

def extract_frames(video_path, interval, output_dir):
    os.makedirs(output_dir, exist_ok=True)

    # Get video duration
    result = subprocess.run([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_entries", "format=duration", video_path
    ], capture_output=True, text=True)
    import json
    total_dur = float(json.loads(result.stdout)["format"]["duration"])

    timestamps = [t for t in range(interval, int(total_dur), interval)]

    for ts in timestamps:
        out_file = os.path.join(output_dir, f"frame_{ts:04d}s.jpg")
        subprocess.run([
            "ffmpeg", "-y", "-ss", str(ts),
            "-i", video_path,
            "-vframes", "1", "-update", "1",
            "-q:v", "2",
            out_file
        ], capture_output=True)
        if os.path.exists(out_file):
            print(f"  [{ts//60:02d}:{ts%60:02d}] → {out_file}")

    print(f"\nExtracted {len(timestamps)} frames to {output_dir}/")
    return timestamps

def main():
    parser = argparse.ArgumentParser(description="Extract frames from video for visual QA")
    parser.add_argument("--video", required=True, help="Path to video file")
    parser.add_argument("--interval", type=int, default=30, help="Seconds between frames")
    parser.add_argument("--out", default="qa_frames", help="Output directory")
    args = parser.parse_args()

    print(f"Video: {args.video}")
    print(f"Interval: {args.interval}s")
    extract_frames(args.video, args.interval, args.out)

if __name__ == "__main__":
    main()
