#!/usr/bin/env python3
"""SRT 字幕质量检查：验证字符-时长相关性、无重叠、无大间隙"""
import sys
import statistics

def parse_srt(path):
    entries = []
    with open(path, encoding="utf-8") as f:
        blocks = f.read().strip().split("\n\n")
    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) < 3:
            continue
        time_part = lines[1]
        text = lines[2]
        start_str, end_str = time_part.split(" --> ")
        def to_sec(t):
            h, m, s = t.split(":")
            return int(h)*3600 + int(m)*60 + float(s.replace(",", "."))
        entries.append((to_sec(start_str), to_sec(end_str), text))
    return entries

def main():
    if len(sys.argv) < 2:
        print("Usage: python qa_subtitles.py --srt <file.srt>")
        sys.exit(1)

    srt_file = sys.argv[sys.argv.index("--srt") + 1] if "--srt" in sys.argv else sys.argv[1]
    entries = parse_srt(srt_file)

    print(f"Entries: {len(entries)}")
    issues = []

    # 1. Check character-duration correlation
    data = [(len(t), e - s, t[:30]) for s, e, t in entries]
    chars = [c for c, _, _ in data]
    durs = [d for _, d, _ in data]
    rates = [c/d for c, d, _ in data]
    mean_rate = statistics.mean(rates)
    stdev_rate = statistics.stdev(rates) if len(rates) > 1 else 0

    # Pearson correlation
    n = len(chars)
    sum_c, sum_d = sum(chars), sum(durs)
    sum_cd = sum(c*d for c, d in zip(chars, durs))
    sum_c2 = sum(c*c for c in chars)
    sum_d2 = sum(d*d for d in durs)
    r = (n*sum_cd - sum_c*sum_d) / ((n*sum_c2 - sum_c*sum_c)**0.5 * (n*sum_d2 - sum_d*sum_d)**0.5) if n > 1 else 0

    print(f"Char-duration correlation: {r:.4f} (target > 0.95)")
    print(f"Mean rate: {mean_rate:.1f} chars/sec (stdev: {stdev_rate:.2f})")
    if r < 0.95:
        issues.append(f"LOW CORRELATION: {r:.4f} < 0.95 — subtitle timing not proportional to text length")

    # 2. Check for overlaps
    for i in range(len(entries) - 1):
        _, prev_end, _ = entries[i]
        next_start, _, _ = entries[i + 1]
        if next_start < prev_end - 0.01:
            issues.append(f"OVERLAP: entry {i+1} ends at {prev_end:.3f}s but entry {i+2} starts at {next_start:.3f}s")

    # 3. Check for large gaps
    for i in range(len(entries) - 1):
        _, prev_end, _ = entries[i]
        next_start, _, _ = entries[i + 1]
        gap = next_start - prev_end
        if gap > 1.0:
            issues.append(f"LARGE GAP: {gap:.2f}s between entry {i+1} and {i+2} ({entries[i][2][:20]} → {entries[i+1][2][:20]})")

    # 4. Check for outliers (rate too fast or too slow)
    for i, (c, d, text) in enumerate(data):
        rate = c / d
        if rate < mean_rate * 0.5 or rate > mean_rate * 1.5:
            issues.append(f"RATE OUTLIER: entry {i+1} — {c} chars in {d:.2f}s = {rate:.1f} chars/s (mean: {mean_rate:.1f}) — {text}")

    # Report
    if issues:
        print(f"\n{len(issues)} ISSUES FOUND:")
        for issue in issues:
            print(f"  ✗ {issue}")
        sys.exit(1)
    else:
        print("\n✓ All checks passed")
        sys.exit(0)

if __name__ == "__main__":
    main()
