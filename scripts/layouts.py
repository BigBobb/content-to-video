"""
幻灯片版式库 — 预置布局，声明式调用

用法:
  from layouts import *

  def s1(): return layout_cover("标题", "副标题", tags=["标签1","标签2"])
  def s2(): return layout_bullets("要点", bullets=["第一条","第二条"])
  def s3(): return layout_kpi_cards("数据", kpis=[("60%","说明","primary")])

  SLIDES = [s1, s2, s3]
"""

from PIL import Image, ImageDraw
from create_slides import (W, H, MARGIN, CARD_RADIUS, COLORS,
                           draw_bottom_bar, draw_slide_number, draw_section_title,
                           draw_card, draw_tag, draw_text, draw_bullet, draw_kpi_grid,
                           draw_text_card, FONT_BOLD, FONT_REG)


# ═══════════════════════════════════════════
# 封面页
# ═══════════════════════════════════════════

def layout_cover(title, subtitle="", tags=None):
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 6], fill=COLORS["primary"])
    draw.rectangle([0, 0, 10, H], fill=COLORS["primary"])
    draw_bottom_bar(draw)

    draw_text(draw, (80, 280), title, COLORS["dark"], bold=True, size=56)
    if subtitle:
        draw_text(draw, (80, 360), subtitle, COLORS["primary"], bold=True, size=56)

    if tags:
        y = 500
        for i, tag in enumerate(tags):
            x = 80 + i * 135
            draw_tag(draw, x, y, 120, 30, tag, COLORS["white"], COLORS["primary"])

    draw_slide_number(draw, 1)
    return img


# ═══════════════════════════════════════════
# 要点列表页
# ═══════════════════════════════════════════

def layout_bullets(title, bullets, subtitle="", image=None):
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw_bottom_bar(draw)

    draw_section_title(draw, title, subtitle)

    y = 220
    for item in bullets:
        draw_bullet(draw, MARGIN + 5, y + 5)
        draw_text(draw, (MARGIN + 30, y), item, COLORS["body"], size=22)
        y += 60

    if image:
        draw_card(draw, W - MARGIN - 500, 220, 440, H - 300, COLORS["primary"])
        draw_text(draw, (W - MARGIN - 480, 240), "[插图区域]", COLORS["muted"], size=18)

    return img


# ═══════════════════════════════════════════
# KPI 指标卡片页
# ═══════════════════════════════════════════

def layout_kpi_cards(title, kpis, subtitle=""):
    """kpis: [(value_str, label_str, color_key), ...]  color_key in {primary, blue, green}"""
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw_bottom_bar(draw)

    draw_section_title(draw, title, subtitle)

    n = len(kpis)
    card_w = min(440, (W - 2 * MARGIN - (n - 1) * 30) // n)
    draw_kpi_grid(draw, kpis, MARGIN, 200, card_w=card_w, card_h=200, gap=30)

    return img


# ═══════════════════════════════════════════
# 文字卡片列表页
# ═══════════════════════════════════════════

def layout_cards(title, cards, subtitle=""):
    """cards: [(title_str, body_str), ...]"""
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw_bottom_bar(draw)

    draw_section_title(draw, title, subtitle)

    n = len(cards)
    card_h = min(160, (H - 300) // n)
    draw_text_card(draw, cards, MARGIN, 210, W - 2 * MARGIN, card_h, gap=15,
                   accent=COLORS["primary"])

    return img


# ═══════════════════════════════════════════
# 时间线页（三阶段）
# ═══════════════════════════════════════════

def layout_timeline(title, phases, subtitle=""):
    """phases: [(phase_label, heading, detail_multiline_str), ...] 最多 3 阶段"""
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw_bottom_bar(draw)

    draw_section_title(draw, title, subtitle)

    n = len(phases)
    card_w = (W - 2 * MARGIN - (n - 1) * 30) // n
    colors = [COLORS["primary"], COLORS["blue"], COLORS["green"]]

    for i, (phase, heading, detail) in enumerate(phases):
        x = MARGIN + i * (card_w + 30)
        draw_card(draw, x, 200, card_w, 340, accent_color=colors[i % 3])
        draw_tag(draw, x + 30, 220, 100, 32, phase, colors[i % 3], COLORS["white"])
        draw_text(draw, (x + 30, 270), heading, COLORS["dark"], bold=True, size=28)
        for j, line in enumerate(detail.split("\n")):
            if line.strip():
                draw_bullet(draw, x + 25, 320 + j * 35, COLORS["muted"])
                draw_text(draw, (x + 45, 317 + j * 35), line.strip(), COLORS["muted"], size=18)

    return img


# ═══════════════════════════════════════════
# 结束页
# ═══════════════════════════════════════════

def layout_closing(summary="", call_to_action=""):
    img = Image.new("RGB", (W, H), COLORS["bg"])
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, W, 6], fill=COLORS["primary"])
    draw_bottom_bar(draw)

    if summary:
        draw_text(draw, (MARGIN + 20, 350), summary, COLORS["dark"], bold=True, size=40)
    if call_to_action:
        draw_text(draw, (MARGIN + 20, 450), call_to_action, COLORS["primary"], bold=True, size=32)

    draw_text(draw, (MARGIN + 20, 550), "感谢观看", COLORS["muted"], size=22)

    return img
