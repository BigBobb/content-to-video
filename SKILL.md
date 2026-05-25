---
name: content-to-video
description: "Use this skill when the user wants to create a narrated video presentation from content — market analysis reports, operations reviews, research findings, or any structured data. Triggers on mentions of \"制作视频\", \"生成汇报视频\", \"数据报告视频\", \"市场分析视频\", \"运营汇报\", or requests to turn reports/PPT into video with voiceover and subtitles. Covers the full pipeline: report → PPT slides → speech script → AI voiceover → video with subtitles."
---

# Content-to-Video Pipeline

## Quick Reference

| Stage | Input | Output | Tool |
|-------|-------|--------|------|
| 1. Report | Topic / data / URLs | `_调研报告.md` | Claude + WebSearch |
| 2. PPT | Report MD | `_报告.pptx` + slide PNGs | `scripts/create_pptx.js` + `scripts/create_slides.py` |
| 3. Script | Report MD | `_讲演稿.md` (timed) | Claude |
| 4. Audio | Script segments | `slide_*.mp3` | `scripts/generate_audio.py` (edge-tts) |
| 5. Video | PNGs + MP3s + SRT | `_视频.mp4` | `scripts/create_video.py` (ffmpeg+NVENC) |

## Pipeline Architecture

```
[Entry A: Topic/URLs]          [Entry B: Existing data]
       ↓                                ↓
  WebSearch → Claude             Claude analyzes files
       ↓                                ↓
  ┌─────────────────────────────────────┐
  │  Stage 1: Structured Report (MD)    │  ← Claude generates
  └─────────────────────────────────────┘
       ↓
  ┌─────────────────────────────────────┐
  │  Stage 2: PPT Slides               │  ← pptxgenjs + Pillow
  │  - create_pptx.js (design-heavy)    │
  │  - create_slides.py (auto-layout)   │     or auto-layout fallback
  └─────────────────────────────────────┘
       ↓
  ┌─────────────────────────────────────┐
  │  Stage 3: Speech Script             │  ← Claude generates
  │  - Compress to target duration      │
  │  - Split into slide segments        │
  └─────────────────────────────────────┘
       ↓
  ┌─────────────────────────────────────┐
  │  Stage 4: Voiceover Audio           │  ← edge-tts
  │  - One MP3 per slide segment        │
  └─────────────────────────────────────┘
       ↓
  ┌─────────────────────────────────────┐
  │  Stage 5: Video Composition         │  ← ffmpeg (NVENC/CPU)
  │  - Render slides to PNG (Pillow)    │
  │  - Character-proportional SRT subs  │
  │  - Two-pass encoding + burn-in      │
  └─────────────────────────────────────┘
```

Stages 2-5 are scripted and reproducible. Stage 1 and 3 are Claude-driven (requires judgment).

## Prerequisites Check

Before starting, verify:

```bash
# Check fonts (Chinese support required)
fc-list | grep -i "noto.*sans.*sc\|Noto Sans SC" || echo "MISSING: ~/.fonts/NotoSansSC.ttf"

# Check tools
which edge-tts || echo "MISSING: pip install edge-tts"
which ffmpeg || echo "MISSING: apt install ffmpeg"
which pdftoppm || echo "MISSING: apt install poppler-utils"

# Check GPU encoder (optional)
ffmpeg -encoders 2>/dev/null | grep h264_nvenc || echo "NVENC unavailable, will use libx264"

# Check Node.js deps for PPT generation
npm list -g pptxgenjs 2>/dev/null || echo "MISSING: npm install -g pptxgenjs react-icons sharp react react-dom"
```

Missing dependencies → tell user what to install. Do NOT proceed without fonts and ffmpeg.

## Stage 1: Report Generation (Claude)

**When to skip**: User provides a ready report MD file.

**For topic-based research**:
1. Use WebSearch to gather data from multiple sources
2. Use WebFetch on key pages for detailed data points
3. Structure findings into a report with these sections:
   - Executive summary (3-5 key takeaways)
   - Core data (tables with numbers, years, growth rates)
   - Analysis dimensions (market, technology, competition, regions)
   - Risks and outlook
4. Write to `{output_dir}/{topic}_调研报告.md`

**For data-driven analysis** (CSV, Excel, JSON, existing reports):
1. Read and analyze the provided data files
2. Extract key metrics, trends, comparisons
3. Structure into the same report format
4. Write to `{output_dir}/{topic}_调研报告.md`

**Report format requirements**:
- Use `##` for sections, `###` for sub-sections
- Numbers must include source attribution
- Tables preferred over prose for data
- Target: 2000-5000 words

## Stage 2: PPT Generation

Three modes:

### Mode A: Layout Library (recommended for most cases)

Use `scripts/layouts.py` — pre-built slide layouts with declarative API. Claude writes a thin `my_slides.py` that only declares content, no coordinates.

Available layouts:
| Layout | Function | Use for |
|--------|----------|---------|
| Cover | `layout_cover(title, subtitle, tags=[])` | Opening slide, chapter dividers |
| Bullets | `layout_bullets(title, bullets=[], subtitle="")` | Key points, feature lists |
| KPI Cards | `layout_kpi_cards(title, kpis=[(val, label, color_key)])` | Data highlights, metrics |
| Cards | `layout_cards(title, cards=[(title, body)])` | Tool comparisons, explanations |
| Timeline | `layout_timeline(title, phases=[(phase, heading, detail)])` | Roadmaps, step-by-step |
| Closing | `layout_closing(summary="", call_to_action="")` | Summary, thank-you |

Example:
```python
# my_slides.py
from layouts import *
def s1(): return layout_cover("AI提升生产力", "5个方法", tags=["写作","自动化"])
def s2(): return layout_kpi_cards("核心数据", kpis=[("60%","时间节省","primary"),("3亿","用户","blue")])
def s3(): return layout_cards("工具对比", cards=[("ChatGPT","对话AI"),("Claude","长文分析")])
def s4(): return layout_bullets("行动建议", bullets=["第一周：试用","第一月：建流程"])
def s5(): return layout_closing("从现在开始", "让AI为你工作")
SLIDES = [s1, s2, s3, s4, s5]
```

Run: `python scripts/create_slides.py --slides my_slides.py --out slides/ --theme ocean-gradient`

### Theme Auto-Selection (Claude responsibility)

**Claude MUST analyze the report content and pick the best theme.** Do NOT ask the user — auto-select based on these rules (from `config.yaml` `theme_rules`):

| Content keywords | Theme | Why |
|-----------------|-------|-----|
| 商业/金融/企业/市场/投资 | `midnight-executive` | Deep blue professional |
| 技术/AI/数据/代码/算法/模型 | `ocean-gradient` | Tech blue-green |
| 自然/环保/健康/医疗/农业 | `forest-moss` | Natural green |
| 产品/发布/创业/营销/品牌 | `cherry-bold` | Bold and eye-catching |
| 教育/培训/教程/学习/指南 | `claude-light` | Warm and approachable |

Pass the selected theme via `--theme {name}` to `create_slides.py`.

### Mode B: Manual Layout (full control)

Write slide functions directly using `create_slides.py` drawing helpers. Gives pixel-level control over every element. Use only when the layout library doesn't cover the needed design.

### Mode C: pptxgenjs (design-heavy, < 20 slides)

Use `scripts/create_pptx.js` with pptxgenjs. Requires Node.js deps.

## Stage 3: Speech Script (Claude)

Claude generates the timed speech script from the report:

1. Extract key content from each report section
2. Map sections to slides
3. Compress to target duration (~2500 chars ≈ 10 min at normal speed)
4. Output format: one text segment per slide in a Python list

```python
# Expected output format in scripts/generate_audio.py
SCRIPT_SEGMENTS = [
    "Slide 1 spoken text...",
    "Slide 2 spoken text...",
    ...
]
```

**Timing guideline**: Chinese speech ~4.5 chars/second at normal rate. Target ~250 chars per slide segment for 10-minute total.

## Stage 4: Audio Generation

```bash
python scripts/generate_audio.py \
  --segments SEGMENTS_LIST \
  --voice zh-CN-YunyangNeural \
  --rate -5% \
  --out audio/
```

Uses edge-tts (free Microsoft Edge TTS). Each segment → one MP3 file.

**Available voices**: `zh-CN-YunyangNeural` (male, professional), `zh-CN-XiaoxiaoNeural` (female, warm), `zh-CN-YunjianNeural` (male, passionate).

## Stage 5: Video Composition

```bash
python scripts/create_video.py \
  --slides-dir slides/ \
  --audio-dir audio/ \
  --srt-out subtitles.srt \
  --video-out output.mp4 \
  --encoder h264_nvenc \
  --preset p2 \
  --resolution 1920x1080
```

**Two-pass encoding** (required for correct subtitle timing):
1. Pass 1: Concat slide images + audio → temp_base.mp4 (proper unified timeline)
2. Pass 2: Burn SRT subtitles onto temp_base.mp4 → final video

**Subtitle algorithm**: Character-proportional timing. Each chunk's duration = `(chunk_chars / slide_total_chars) × slide_duration`. Correlation between char count and display duration should be > 0.95.

**Encoder fallback**: If `h264_nvenc` unavailable, fall back to `libx264` with `-preset medium`.

## Configuration

Copy `config.yaml` to project directory and customize:

```yaml
output:
  resolution: "1920x1080"
  fps: 24
video:
  encoder: "h264_nvenc"     # or "libx264"
  preset: "p2"              # NVENC preset (p1-p7)
  bitrate: "3000k"
  pixel_format: "yuv420p"
audio:
  engine: "edge-tts"
  voice: "zh-CN-YunyangNeural"
  rate: "-5%"
subtitle:
  font: "Noto Sans SC"
  font_size: 22
  max_chars_per_line: 20
  gap_seconds: 0.06
  style: "Alignment=2,Outline=1,Shadow=1,BorderStyle=1"
ppt:
  default_palette: "claude-light"
  fonts:
    title: "Arial Black"
    body: "Calibri"
  design_mode: "custom"     # "custom" or "auto"
```

## QA (Required After Video Generation)

### Content QA
Check the SRT file for timing anomalies:
```bash
python scripts/qa_subtitles.py --srt subtitles.srt
```
This verifies: char-duration correlation > 0.95, no overlapping entries, no gaps > 1s.

### Visual QA
Extract frames at 30s intervals and inspect:
```bash
python scripts/qa_frames.py --video output.mp4 --interval 30 --out qa_frames/
```

**Use a subagent with fresh eyes** to inspect these frames. Prompt:
```
Visually inspect these video frames. Assume there are issues.

Look for:
- Subtitles overlapping with slide content
- Text cut off at edges
- Low contrast between subtitles and background
- Slide rendering issues (missing Chinese characters, layout breaks)
- Uneven spacing or alignment

For each frame, list issues or report "clean".
```

## One-Shot Mode

For simple cases where the user says "make a video about X":

```bash
# Full pipeline (Claude orchestrates stages 1→2→3→4→5)
python scripts/pipeline.py --mode full \
  --topic "topic" \
  --output-dir ./output/ \
  --palette claude-light \
  --voice zh-CN-YunyangNeural
```

## Partial Reruns

Re-run specific stages without regenerating everything:

```bash
# Regenerate only audio (changed voice or rate)
python scripts/generate_audio.py --segments ... --voice zh-CN-XiaoxiaoNeural

# Regenerate only video (changed subtitle style or encoder)
python scripts/create_video.py --slides-dir slides/ --audio-dir audio/ --encoder libx264
```

Artifacts from previous stages are preserved on disk. Only overwrite when the user explicitly wants to.
