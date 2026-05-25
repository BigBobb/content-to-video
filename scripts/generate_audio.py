#!/usr/bin/env python3
"""
AI 配音生成器 (edge-tts)
将讲演稿分段文本转为 MP3 音频文件

用法:
  python generate_audio.py --segments segments.json --out audio/
  python generate_audio.py --segments segments.json --out audio/ --voice zh-CN-XiaoxiaoNeural --rate +0%

segments.json 格式:
  ["第1段讲稿文本", "第2段讲稿文本", ...]

也可作为模块导入:
  from generate_audio import generate_audio_segments
"""

import asyncio
import subprocess
import os
import sys
import argparse
import json


async def generate_audio_segments(segments, output_dir, voice="zh-CN-YunyangNeural", rate="-5%",
                                   pitch="+0Hz", force=False):
    """生成分段音频，每段一个 MP3 文件"""
    os.makedirs(output_dir, exist_ok=True)

    for i, text in enumerate(segments):
        seg_file = os.path.join(output_dir, f"slide_{i + 1:02d}.mp3")
        if os.path.exists(seg_file) and not force:
            print(f"  [{i + 1:02d}/{len(segments)}] exists, skip")
            continue

        cmd = [
            "edge-tts", "--voice", voice,
            f"--rate={rate}", f"--pitch={pitch}",
            "--text", text.strip(),
            "--write-media", seg_file,
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            print(f"  [{i + 1:02d}/{len(segments)}] ERROR: {stderr.decode()[:150]}")
        else:
            kb = os.path.getsize(seg_file) / 1024
            print(f"  [{i + 1:02d}/{len(segments)}] OK ({len(text)} chars, {kb:.0f}KB)")

    print(f"\nGenerated to {output_dir}/")


async def main_async(args):
    with open(args.segments, encoding="utf-8") as f:
        segments = json.load(f)

    if not isinstance(segments, list):
        print("ERROR: segments file must contain a JSON array of strings")
        sys.exit(1)

    print(f"Voice: {args.voice} | Rate: {args.rate} | Segments: {len(segments)}")
    await generate_audio_segments(segments, args.out, args.voice, args.rate, args.pitch, args.force)


def main():
    parser = argparse.ArgumentParser(description="Generate voiceover audio via edge-tts")
    parser.add_argument("--segments", required=True, help="JSON file with speech segments array")
    parser.add_argument("--out", default="./audio", help="Output directory")
    parser.add_argument("--voice", default="zh-CN-YunyangNeural",
                        help="TTS voice (default: zh-CN-YunyangNeural)")
    parser.add_argument("--rate", default="-5%", help="Speech rate (default: -5%%)")
    parser.add_argument("--pitch", default="+0Hz", help="Pitch adjustment")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files")
    args = parser.parse_args()

    asyncio.run(main_async(args))

if __name__ == "__main__":
    main()
