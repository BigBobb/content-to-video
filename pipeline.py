#!/usr/bin/env python3
"""
Content-to-Video Pipeline Orchestrator
分步可控的管线编排器，每个阶段调用独立脚本，产物落盘可复用。

用法:
  # 检查环境
  python pipeline.py --stage env

  # 单步执行
  python pipeline.py --stage slides --design-script my_slides.py --slides-dir slides/
  python pipeline.py --stage audio  --segments-file segments.json --audio-dir audio/
  python pipeline.py --stage video --slides-dir slides/ --audio-dir audio/ --segments-file segments.json

  # 全流程 (需要 --design-script 和 --segments-file)
  python pipeline.py --design-script my_slides.py --segments-file segments.json
"""

import argparse
import subprocess
import os
import sys

SKILL_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.join(SKILL_DIR, "scripts")


def check_env():
    """检查依赖，返回 (missing_list, has_nvenc)"""
    missing = []

    font_path = os.path.expanduser("~/.fonts/NotoSansSC.ttf")
    if not os.path.exists(font_path):
        missing.append("Noto Sans SC font: download from Google Fonts to ~/.fonts/NotoSansSC.ttf")

    for tool, pkg in [("edge-tts", "pip install edge-tts"),
                       ("ffmpeg", "apt install ffmpeg"),
                       ("ffprobe", "apt install ffmpeg (includes ffprobe)")]:
        if subprocess.run(["which", tool], capture_output=True).returncode != 0:
            missing.append(f"{tool}: {pkg}")

    result = subprocess.run(["ffmpeg", "-encoders"], capture_output=True, text=True)
    has_nvenc = "h264_nvenc" in result.stdout if result.returncode == 0 else False

    return missing, has_nvenc


def run_script(script_name, args_list):
    """Run a script from SCRIPTS_DIR"""
    script_path = os.path.join(SCRIPTS_DIR, script_name)
    cmd = [sys.executable, script_path] + args_list
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    return result.returncode == 0


def stage_env():
    missing, has_nvenc = check_env()
    if missing:
        print("Missing dependencies:")
        for m in missing:
            print(f"  ✗ {m}")
    else:
        print("✓ All dependencies available")
    print(f"NVENC GPU encoder: {'✓ available' if has_nvenc else '✗ not available (will use libx264)'}")
    return len(missing) == 0


def stage_slides(slides_dir, resolution, design_script):
    if not design_script:
        print("ERROR: --design-script required for slides stage")
        return False
    return run_script("create_slides.py", [
        "--slides", design_script,
        "--out", slides_dir,
        "--resolution", resolution,
    ])


def stage_audio(audio_dir, voice, rate, segments_file, force=False):
    if not segments_file:
        print("ERROR: --segments-file required for audio stage")
        return False
    args = ["--segments", segments_file, "--out", audio_dir, "--voice", voice, "--rate", rate]
    if force:
        args.append("--force")
    return run_script("generate_audio.py", args)


def stage_video(slides_dir, audio_dir, segments_file, video_out, srt_out,
                encoder, preset, bitrate):
    if not segments_file:
        print("ERROR: --segments-file required for video stage (needed for SRT generation)")
        return False
    return run_script("create_video.py", [
        "--slides-dir", slides_dir,
        "--audio-dir", audio_dir,
        "--segments", segments_file,
        "--video-out", video_out,
        "--srt-out", srt_out,
        "--encoder", encoder,
        "--preset", preset,
        "--bitrate", bitrate,
    ])


def main():
    parser = argparse.ArgumentParser(description="Content-to-Video Pipeline")
    parser.add_argument("--stage", choices=["env", "slides", "audio", "video"],
                        help="Run specific stage only")
    parser.add_argument("--slides-dir", default="./slides")
    parser.add_argument("--audio-dir", default="./audio")
    parser.add_argument("--video-out", default="./output.mp4")
    parser.add_argument("--srt-out", default="./subtitles.srt")
    parser.add_argument("--voice", default="zh-CN-YunyangNeural")
    parser.add_argument("--rate", default="-5%")
    parser.add_argument("--encoder", default="h264_nvenc")
    parser.add_argument("--preset", default="p2")
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--bitrate", default="3000k")
    parser.add_argument("--segments-file", help="JSON file with speech segments array")
    parser.add_argument("--design-script", help="Python script with SLIDES list of render functions")
    parser.add_argument("--force", action="store_true", help="Force overwrite existing files")

    args = parser.parse_args()

    # Env check always runs first
    if args.stage == "env":
        ok = stage_env()
        sys.exit(0 if ok else 1)

    ok = stage_env()
    if not ok:
        print("\nFix missing dependencies before proceeding.")
        sys.exit(1)

    stage_runners = {
        "slides": lambda: stage_slides(args.slides_dir, args.resolution, args.design_script),
        "audio": lambda: stage_audio(args.audio_dir, args.voice, args.rate, args.segments_file, args.force),
        "video": lambda: stage_video(args.slides_dir, args.audio_dir, args.segments_file,
                                     args.video_out, args.srt_out, args.encoder, args.preset, args.bitrate),
    }

    if args.stage:
        ok = stage_runners[args.stage]()
    else:
        print("\nRunning full pipeline...")
        for name in ["slides", "audio", "video"]:
            print(f"\n── Stage: {name} ──")
            if not stage_runners[name]():
                sys.exit(1)

    if ok:
        print("\nPipeline complete.")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()
