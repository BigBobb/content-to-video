#!/usr/bin/env python3
"""
幻灯片图片渲染器
将幻灯片布局函数渲染为 1920x1080 PNG 图片

用法:
  python create_slides.py --slides my_slides.py --out slides/
  python create_slides.py --slides my_slides.py --out slides/ --resolution 1920x1080

也可作为模块导入:
  from create_slides import generate_slide_images, W, H, BG, ORANGE, ...
"""

import os
import sys
import argparse
import importlib.util
import yaml
from PIL import Image, ImageDraw, ImageFont

# ─── 设计参数 ───
W, H = 1920, 1080
MARGIN = 60
CARD_RADIUS = 8

# ─── 主题加载 ───

def _get_config_path(config_arg=None):
    """查找 config.yaml 路径"""
    if config_arg and os.path.exists(config_arg):
        return config_arg
    skill_config = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")
    if os.path.exists(skill_config):
        return skill_config
    return None

def load_theme(name="claude-light", config_path=None):
    """从 config.yaml 加载指定主题配色，返回 COLORS 字典"""
    path = _get_config_path(config_path)
    if not path:
        return _default_colors()

    with open(path) as f:
        cfg = yaml.safe_load(f)

    palettes = cfg.get("palettes", {})
    if name in palettes:
        return dict(palettes[name])
    # Fallback to first available palette or default
    if palettes:
        first = list(palettes.keys())[0]
        return dict(palettes[first])
    return _default_colors()

def _default_colors():
    return {
        "bg": "#FFFDFB", "primary": "#D97757", "primary_deep": "#E67D22",
        "dark": "#1A1A1A", "body": "#374151", "muted": "#6B7280",
        "card": "#FEF5F0", "white": "#FFFFFF", "blue": "#2563EB",
        "green": "#059669", "shadow": "#E8E3DF", "divider": "#E5E0DB",
    }

# 全局配色（用 _default_colors 初始化，load_theme 会 update 更新）
COLORS = _default_colors()
_initial_theme = load_theme()
if _initial_theme:
    COLORS.update(_initial_theme)

# ─── 字体 ───
def _find_font():
    candidates = [
        os.path.expanduser("~/.fonts/NotoSansSC.ttf"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[-1]

def _find_title_font():
    """标题专用：文泉驿正黑优先，回退到正文字体"""
    candidates = [
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        os.path.expanduser("~/.fonts/NotoSansSC.ttf"),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return _find_font()

FONT_BOLD = _find_title_font()
FONT_REG = _find_font()

# 临时 draw 用于计算文字宽度
_draw_temp = ImageDraw.Draw(Image.new("RGB", (1, 1)))


# ═══════════════════════════════════════════
# 可复用绘制工具
# ═══════════════════════════════════════════

def draw_rounded_rect(draw, xy, fill, radius=8):
    draw.rounded_rectangle(xy, radius=radius, fill=fill)

def draw_bottom_bar(draw, color=None):
    draw.rectangle([0, H - 20, W, H], fill=color or COLORS["primary"])

def draw_top_bar(draw, color=None):
    draw.rectangle([0, 0, W, 6], fill=color or COLORS["primary"])

def draw_left_bar(draw, color=None):
    draw.rectangle([0, 6, 10, H], fill=color or COLORS["primary"])

def draw_slide_number(draw, num, total=14):
    try:
        f = ImageFont.truetype(FONT_REG, 18)
    except Exception:
        f = ImageFont.load_default()
    text = f"{num} / {total}"
    bbox = draw.textbbox((0, 0), text, font=f)
    tw = bbox[2] - bbox[0]
    draw.text((W - MARGIN - tw, H - 50), text, fill=COLORS["muted"], font=f)

def draw_section_title(draw, title, subtitle="", color=None):
    c = color or COLORS["primary"]
    draw.rectangle([MARGIN, 55, MARGIN + 5, 55 + 80], fill=c)
    try:
        f_title = ImageFont.truetype(FONT_BOLD, 48)
        f_sub = ImageFont.truetype(FONT_REG, 20)
    except Exception:
        f_title = f_sub = ImageFont.load_default()
    draw.text((MARGIN + 25, 55), title, fill=COLORS["dark"], font=f_title)
    if subtitle:
        draw.text((MARGIN + 25, 115), subtitle, fill=COLORS["muted"], font=f_sub)

def draw_card(draw, x, y, w, h, accent_color=None):
    draw_rounded_rect(draw, [x + 3, y + 3, x + w + 3, y + h + 3], COLORS["shadow"], radius=CARD_RADIUS)
    draw_rounded_rect(draw, [x, y, x + w, y + h], COLORS["white"], radius=CARD_RADIUS)
    if accent_color:
        draw.rectangle([x, y, x + w, y + 4], fill=accent_color)

def draw_tag(draw, x, y, w, h, text, bg, fg):
    draw_rounded_rect(draw, [x, y, x + w, y + h], bg, radius=4)
    try:
        f = ImageFont.truetype(FONT_REG, 16)
    except Exception:
        f = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((x + (w - tw) // 2, y + (h - th) // 2 - 2), text, fill=fg, font=f)

def draw_text(draw, xy, text, fill, bold=False, size=20, font_file=None):
    try:
        f = ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)
    except Exception:
        f = ImageFont.load_default()
    draw.text(xy, text, fill=fill, font=f)

def draw_bullet(draw, x, y, color=None):
    """绘制圆点"""
    c = color or COLORS["primary"]
    draw.ellipse([x, y + 8, x + 15, y + 23], fill=c)

def draw_divider(draw, y):
    """横向分割线"""
    draw.line([(MARGIN, y), (W - MARGIN, y)], fill=COLORS["divider"], width=1)

def draw_kpi_grid(draw, kpis, start_x, start_y, card_w=420, card_h=280, gap=30):
    """KPI 卡片网格，kpis = [(value, label, color), ...]
    color 可以是 hex 值或 COLORS 键名 (如 "primary", "blue")"""
    for i, (val, label, color) in enumerate(kpis):
        x = start_x + i * (card_w + gap)
        c = COLORS.get(color, color)  # 将键名解析为 hex 值
        draw_card(draw, x, start_y, card_w, card_h, c)
        draw_text(draw, (x + 30, start_y + 20), val, c, bold=True, size=48)
        draw_text(draw, (x + 30, start_y + 120), label, COLORS["muted"], size=20)
    return start_y + card_h + 20

def draw_text_card(draw, items, start_x, start_y, card_w, card_h, gap=20, accent=None):
    """文本卡片列表，items = [(title, body), ...]"""
    for i, (title, body) in enumerate(items):
        if isinstance(card_h, list):
            ch = card_h[i]
        else:
            ch = card_h
        y = start_y + i * (ch + gap)
        draw_card(draw, start_x, y, card_w, ch, accent_color=accent or COLORS["primary"])
        draw_text(draw, (start_x + 30, y + 25), title, COLORS["dark"], bold=True, size=28)
        draw_text(draw, (start_x + 30, y + 100), body, COLORS["body"], size=20)
    return start_y + len(items) * (card_h + gap)


# ═══════════════════════════════════════════
# 图片生成
# ═══════════════════════════════════════════

def generate_slide_images(slide_funcs, output_dir, total=None):
    """执行幻灯片渲染函数列表，输出 PNG 文件"""
    os.makedirs(output_dir, exist_ok=True)
    n = total or len(slide_funcs)

    for i, fn in enumerate(slide_funcs):
        img_file = os.path.join(output_dir, f"slide_{i + 1:02d}.png")
        if os.path.exists(img_file):
            print(f"  [{i + 1:02d}/{n}] exists, skip")
            continue
        img = fn()
        img.save(img_file, "PNG")
        print(f"  [{i + 1:02d}/{n}] OK ({img.width}x{img.height})")


# ═══════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="Render slide functions to PNG images")
    parser.add_argument("--slides", required=True, help="Python file with SLIDES list of (func, total_pages)")
    parser.add_argument("--out", default="./slides", help="Output directory")
    parser.add_argument("--resolution", default="1920x1080", help="Output resolution WxH")
    parser.add_argument("--theme", default="claude-light", help="Color theme from config.yaml")
    parser.add_argument("--config", help="Path to custom config.yaml")
    args = parser.parse_args()

    # 加载主题配色（用 update 而非重新赋值，保证已导入的引用同步更新）
    global COLORS
    new_colors = load_theme(args.theme, args.config)
    COLORS.update(new_colors)
    print(f"Theme: {args.theme}")

    # Dynamic import of slides file
    spec = importlib.util.spec_from_file_location("slides_module", args.slides)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    slide_funcs = getattr(module, "SLIDES", None)
    if not slide_funcs:
        print(f"ERROR: {args.slides} must define SLIDES list")
        sys.exit(1)

    total = getattr(module, "TOTAL", len(slide_funcs))
    print(f"Rendering {len(slide_funcs)} slides → {args.out}/")
    generate_slide_images(slide_funcs, args.out, total)
    print("Done.")

# 当脚本作为 __main__ 运行时，将其注册为 'create_slides'，
# 防止 layouts.py 等模块 import create_slides 时重复加载（双份 COLORS）
if __name__ == "__main__":
    sys.modules["create_slides"] = sys.modules["__main__"]
    main()
