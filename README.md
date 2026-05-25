# Content-to-Video Pipeline

> 从主题/数据到带 AI 配音和字幕的讲解视频，分步可控的自动化管线

## 它能做什么

把一份内容（主题、报告、数据）自动变成 **AI 配音 + 烧录字幕的 MP4 视频**。

| 输入 | 示例 |
|------|------|
| 一个话题 | "AI如何提升生产力"、"吃早餐的好处" |
| 数据文件 | CSV / Excel / JSON |
| 写好的报告 | Markdown 调研文档 |

**输出**: 1920×1080 H.264 MP4，字幕烧录进画面，可直接转发。

## 安装

### 必装

```bash
# 系统工具
sudo apt install ffmpeg fonts-noto-cjk fonts-wqy-zenhei

# Python 包
pip install edge-tts Pillow pyyaml
```

### 字体

```bash
mkdir -p ~/.fonts
wget -O ~/.fonts/NotoSansSC.ttf \
  "https://github.com/google/fonts/raw/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf"
fc-cache -fv ~/.fonts
```

### 验证

```bash
fc-list :lang=zh | head -3    # 必须有中文字体
which edge-tts ffmpeg          # 必须有这两个
```

## 快速开始

```bash
# 1. 写幻灯片内容（纯声明式，无需坐标/配色）
cat > my_slides.py << 'PYEOF'
from layouts import *

def s1():
    return layout_cover("我的视频标题", "副标题", tags=["标签1", "标签2"])

def s2():
    return layout_kpi_cards("核心数据",
        kpis=[("60%", "效率提升", "primary"), ("3亿", "用户数", "blue")])

def s3():
    return layout_bullets("关键要点",
        bullets=["第一条要点内容", "第二条要点内容", "第三条要点内容"])

def s4():
    return layout_cards("方案对比",
        cards=[("方案A", "详细说明文字"), ("方案B", "详细说明文字")])

def s5():
    return layout_closing("总结一句话", "从今天开始行动")

SLIDES = [s1, s2, s3, s4, s5]
TOTAL = 5
PYEOF

# 2. 写讲稿（一段对应一页）
cat > segments.json << 'EOF'
[
  "第一页讲稿文本，约120字左右",
  "第二页讲稿文本，约140字左右",
  "第三页讲稿文本，约160字左右",
  "第四页讲稿文本，约140字左右",
  "第五页讲稿文本，约100字左右"
]
EOF

# 3. 生成幻灯片（Claude 自动选主题）
python3 ~/.claude/skills/content-to-video/scripts/create_slides.py \
  --slides my_slides.py --out slides --theme cherry-bold

# 4. 生成配音
python3 ~/.claude/skills/content-to-video/scripts/generate_audio.py \
  --segments segments.json --out audio --voice zh-CN-XiaoyiNeural

# 5. 合成视频
python3 ~/.claude/skills/content-to-video/scripts/create_video.py \
  --slides-dir slides --audio-dir audio \
  --segments segments.json \
  --video-out output.mp4 --srt-out subtitles.srt
```

## 管线流程

```
[主题/数据] → [讲稿+分段] → [幻灯片PNG] → [AI配音] → [字幕+视频]
     ↑              ↑            ↑            ↑           ↑
  Claude        Claude     create_slides  edge-tts   ffmpeg NVENC
                           + layouts.py
```

| 阶段 | 做什么 | 工具 |
|------|--------|------|
| 1. 内容 | 研究主题，写报告和讲稿 | Claude |
| 2. 幻灯片 | 版式函数 + 主题配色 → PNG | `create_slides.py` + `layouts.py` |
| 3. 配音 | 分段文本 → edge-tts 神经语音 | `generate_audio.py` |
| 4. 视频 | 图片+音频+字幕 → 两遍编码 | `create_video.py` |

每阶段产物落盘，改哪步重跑哪步。

## 版式库（6种预置布局）

用户只写内容，不写坐标和颜色。所有版式自动适配当前主题配色。

| 版式 | 函数 | 适用场景 |
|------|------|----------|
| 封面 | `layout_cover(title, subtitle, tags=[])` | 首页、章节分隔 |
| 要点 | `layout_bullets(title, bullets=[], subtitle="")` | 列表、要点归纳 |
| 指标卡 | `layout_kpi_cards(title, kpis=[(val, label, color_key)])` | 数据展示 |
| 卡片 | `layout_cards(title, cards=[(title, body)])` | 对比、说明 |
| 时间线 | `layout_timeline(title, phases=[(phase, heading, detail)])` | 流程、步骤 |
| 结束 | `layout_closing(summary="", call_to_action="")` | 总结、行动号召 |

## 主题配色（5套 + Claude 自动选择）

Claude 根据内容关键词自动匹配主题，用户无需指定。

| 主题 | 关键词 | 风格 |
|------|--------|------|
| `claude-light` | 教育、培训、教程、通用 | 温暖亲和 |
| `midnight-executive` | 商业、金融、企业、市场 | 深蓝专业 |
| `ocean-gradient` | 技术、AI、数据、代码 | 科技蓝绿 |
| `forest-moss` | 自然、环保、健康 | 自然绿色 |
| `cherry-bold` | 产品、发布、创业、品牌 | 醒目大胆 |

手动指定: `--theme cherry-bold`

## 配音角色（8种）

| 角色 | 性别 | 风格 |
|------|------|------|
| `YunyangNeural` | 男 | 专业可靠，适合商业汇报 |
| `YunxiNeural` | 男 | 阳光活泼，适合轻松科普 |
| `YunjianNeural` | 男 | 激情澎湃，适合演讲、宣传 |
| `YunxiaNeural` | 男 | 可爱风格，适合卡通故事 |
| `XiaoxiaoNeural` | 女 | 温暖亲和，适合培训科普 |
| `XiaoyiNeural` | 女 | 活泼灵动，适合生活类内容 |
| `XiaobeiNeural` | 女 | 东北话方言，幽默 |
| `XiaoniNeural` | 女 | 陕西话方言，明亮 |

用法: `--voice zh-CN-XiaoyiNeural`

## 字幕技术细节

- **按字符数比例分配时长**（非均分）：每段字幕的显示时间 = `(该段字数 ÷ 总字数) × 页面时长`
- 字符-时长相关性 > 0.99
- 长无标点文本自动切分，避免尾部分碎片（< 6 字符不单独切出）
- 支持 `--no-subtitle-slides 1,5` 跳过指定页字幕

## 质量检查

```bash
# 字幕质量
python3 scripts/qa_subtitles.py --srt subtitles.srt
# 预期: correlation > 0.95, ✓ All checks passed

# 视觉检查（提取关键帧）
python3 scripts/qa_frames.py --video output.mp4 --interval 30 --out qa_frames/
```

## 脚本说明

```
~/.claude/skills/content-to-video/
├── SKILL.md              # AI 使用指南
├── README.md             # 本文档
├── config.yaml           # 主题配色 + 默认参数
└── scripts/
    ├── create_slides.py  # 幻灯片渲染（主题加载 + Pillow 绘图工具）
    ├── layouts.py        # 6种预置版式（封面/要点/KPI/卡片/时间线/结束）
    ├── generate_audio.py # edge-tts 配音
    ├── create_video.py   # ffmpeg 视频合成 + 字符比例字幕
    ├── qa_subtitles.py   # 字幕质量检查
    └── qa_frames.py      # 关键帧提取
```

每个脚本可独立调用，不依赖编排器。

## 常见问题

**Q: 字幕和语音对不上？**
A: 字幕按字符数比例分配时长，相关性应 > 0.95。检查 `segments.json` 文本顺序是否和音频文件一致。

**Q: 中文显示方块/乱码？**
A: 安装中文字体：`sudo apt install fonts-noto-cjk fonts-wqy-zenhei`

**Q: 没有 NVIDIA 显卡？**
A: 自动回退到 `libx264` CPU 编码，仅速度变慢。

**Q: 想换语音/语速，需要重做全部吗？**
A: 不需要。只重跑 `generate_audio.py` → `create_video.py`，幻灯片无需重做。

**Q: 视频超过 20 分钟？**
A: 压缩讲稿。中文 ~4.5 字/秒，10 分钟 ≈ 2700 字。

**Q: 播放器显示两行字幕？**
A: 字幕已烧录进画面，删除同目录下的 `.srt` 文件即可（播放器自动加载了外挂字幕）。
