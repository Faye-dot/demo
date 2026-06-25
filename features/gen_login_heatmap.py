#!/usr/bin/env python3
"""Generate login × reading heatmap SVG → PNG"""
import subprocess, os

out_dir = "/Users/lava/功能库/static"

rows = [
    ("0次", [184, 0, 0, 0, 0, 0, 0]),
    ("1～3次", [84, 71, 17, 9, 6, 4, 9]),
    ("4～6次", [43, 50, 24, 17, 12, 10, 13]),
    ("7～10次", [19, 50, 15, 10, 10, 4, 29]),
    ("11～15次", [19, 28, 15, 11, 8, 9, 33]),
    ("16～20次", [13, 27, 7, 9, 9, 4, 31]),
    ("21～30次", [18, 26, 11, 11, 9, 7, 46]),
    ("31～50次", [9, 29, 11, 11, 5, 7, 70]),
    ("50次+", [24, 24, 17, 14, 10, 9, 125]),
]
cols = ["0条", "1～10", "11～20", "21～30", "31～40", "41～50", "50条+"]

all_vals = [v for r in rows for v in r[1]]
max_val = max(all_vals)

# Totals
row_tot = [sum(r[1]) for r in rows]
col_tot = [sum(rows[ri][1][ci] for ri in range(len(rows))) for ci in range(len(cols))]
grand = sum(row_tot)

# === Key metrics ===
login0 = row_tot[0]  # never logged in
logged_in_read0 = sum(rows[ri][1][0] for ri in range(1, len(rows)))  # logged in but read 0
high_both = rows[-1][1][-1]  # 50+ login, 50+ read
low_login_high_read = sum(rows[ri][1][-1] for ri in range(1, 4))  # 1-10 login, 50+ read

# === Suggested re-bucketing ===
# Current: 9 buckets. Suggested: 6 buckets (merge adjacent low-traffic)
new_buckets = [
    ("0次", [184, 0, 0, 0, 0, 0, 0]),
    ("1～5次", [84+43, 71+50, 17+24, 9+17, 6+12, 4+10, 9+13]),  # merge 1-3 + 4-6
    ("6～15次", [19+19, 50+28, 15+15, 10+11, 10+8, 4+9, 29+33]),  # merge 7-10 + 11-15
    ("16～30次", [13+18, 27+26, 7+11, 9+11, 9+9, 4+7, 31+46]),  # merge 16-20 + 21-30
    ("31～50次", [9, 29, 11, 11, 5, 7, 70]),
    ("50次+", [24, 24, 17, 14, 10, 9, 125]),
]

# ===== SVG =====
def heat_color(val, mx):
    if val == 0: return "#14181f"
    t = val / mx
    r = int(20 + t * 235); g = int(50 + t * 60); b = int(185 - t * 160)
    return f"#{r:02x}{g:02x}{b:02x}"

def text_hex(val, mx):
    return "#ffffff" if val > mx * 0.33 else "#c0c6e0"

cell_w, cell_h = 88, 44
left_m = 100; top_m = 60; row_hw = 82

# Helper: render a heatmap matrix into SVG fragments
def render_matrix(rx, ry, rlabels, rdata, clabels, ctots, rtots, gtot, title="", show_title=True):
    frags = []
    if show_title and title:
        frags.append(f'<text x="{rx + 400}" y="{ry + 24}" text-anchor="middle" fill="#e4e6f0" font-size="15" font-weight="bold" font-family="PingFang SC, sans-serif">{title}</text>')
    # Col headers
    for ci, cl in enumerate(clabels):
        x = rx + ci * cell_w
        frags.append(f'<text x="{x + cell_w/2}" y="{ry + top_m - 14}" text-anchor="middle" fill="#8b8fa8" font-size="10" font-weight="bold" font-family="PingFang SC, sans-serif">{cl}</text>')
    # Cells
    for ri, (rl, rd) in enumerate(zip(rlabels, rdata)):
        y = ry + top_m + ri * cell_h
        frags.append(f'<rect x="{rx}" y="{y}" width="{row_hw}" height="{cell_h}" fill="#161822" rx="4"/>')
        frags.append(f'<text x="{rx + row_hw/2}" y="{y + cell_h/2 + 5}" text-anchor="middle" fill="#a5b4fc" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">{rl}</text>')
        for ci, val in enumerate(rd):
            x = rx + row_hw + 4 + ci * cell_w
            color = heat_color(val, max_val)
            frags.append(f'<rect x="{x}" y="{y}" width="{cell_w - 4}" height="{cell_h - 4}" fill="{color}" rx="5"/>')
            t = "—" if val == 0 else str(val)
            tc = "#2a3040" if val == 0 else text_hex(val, max_val)
            frags.append(f'<text x="{x + (cell_w-4)/2}" y="{y + (cell_h-4)/2 + 5}" text-anchor="middle" fill="{tc}" font-size="12" font-weight="bold" font-family="PingFang SC, sans-serif">{t}</text>')
        # Row total
        tx = rx + row_hw + 4 + len(clabels) * cell_w + 4
        frags.append(f'<rect x="{tx}" y="{y}" width="42" height="{cell_h}" fill="#161822" rx="4"/>')
        frags.append(f'<text x="{tx + 21}" y="{y + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">{rtots[ri]}</text>')
    # Col totals
    ty = ry + top_m + len(rlabels) * cell_h + 4
    frags.append(f'<rect x="{rx}" y="{ty}" width="{row_hw}" height="{cell_h}" fill="#161822" rx="4"/>')
    frags.append(f'<text x="{rx + row_hw/2}" y="{ty + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">合计</text>')
    for ci, ct in enumerate(ctots):
        x = rx + row_hw + 4 + ci * cell_w
        frags.append(f'<rect x="{x}" y="{ty}" width="{cell_w - 4}" height="{cell_h - 4}" fill="#161822" rx="5"/>')
        frags.append(f'<text x="{x + (cell_w-4)/2}" y="{ty + (cell_h-4)/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">{ct}</text>')
    tx = rx + row_hw + 4 + len(clabels) * cell_w + 4
    frags.append(f'<rect x="{tx}" y="{ty}" width="42" height="{cell_h}" fill="#1a1d2a" rx="4"/>')
    frags.append(f'<text x="{tx + 21}" y="{ty + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="14" font-weight="bold" font-family="PingFang SC, sans-serif">{gtot}</text>')
    return frags, ry + top_m + (len(rlabels)+1) * cell_h + 4

# Compute new bucket totals
nb_rtot = [sum(r[1]) for r in new_buckets]
nb_ctot = [sum(new_buckets[ri][1][ci] for ri in range(len(new_buckets))) for ci in range(len(cols))]
nb_grand = sum(nb_rtot)

W = 860
H = 680
svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
svg.append(f'<rect width="{W}" height="{H}" fill="#0f1117"/>')
svg.append(f'<text x="{W/2}" y="20" text-anchor="middle" fill="#e4e6f0" font-size="18" font-weight="bold" font-family="PingFang SC, sans-serif">系统登陆次数 × 线索阅读 人数分布分析</text>')

# Panel 1: Current
f1, y1_end = render_matrix(10, 30, [r[0] for r in rows], [r[1] for r in rows],
    cols, col_tot, row_tot, grand, "当前分组（9档）")

# Panel 2: Suggested
f2, y2_end = render_matrix(10, y1_end + 16, [r[0] for r in new_buckets], [r[1] for r in new_buckets],
    cols, nb_ctot, nb_rtot, nb_grand, "建议合并为（6档）")

# Insights box
iy = y2_end + 24
insights = [
    f"📌 总人数 {grand}｜零登陆 {login0}人({round(login0/grand*100)}%) → 全部阅读0条，激活是首要问题",
    f"📌 已登陆但阅读0条: {logged_in_read0}人({round(logged_in_read0/grand*100)}%) — 登陆了但未转化，需优化内容推荐",
    f"📌 登陆50+且阅读50+: {high_both}人 — 核心活跃用户，应重点维护",
    f"📌 登陆1~10次但阅读50+: {low_login_high_read}人 — 低频高价值，可能为外部引流",
    f"📌 建议合并理由: 原9档中 1-3/4-6/7-10/11-15/16-20 各有100-200人，过于均匀分散，合并为 1-5/6-15/16-30 三档后每档~400人，更清晰",
]
for i, ins in enumerate(insights):
    svg.append(f'<text x="14" y="{iy + i*22}" fill="#8b8fa8" font-size="12" font-family="PingFang SC, sans-serif">{ins}</text>')

svg.append('</svg>')

svg_path = os.path.join(out_dir, "login_heatmap.svg")
with open(svg_path, "w") as f:
    f.write("\n".join(svg))

png_path = os.path.join(out_dir, "login_heatmap.png")
result = subprocess.run(["qlmanage", "-t", "-s", "1720", "-o", out_dir, svg_path], capture_output=True, text=True, timeout=15)
thumb = os.path.join(out_dir, "login_heatmap.svg.png")
if os.path.exists(thumb):
    os.rename(thumb, png_path)
    print(f"PNG: {png_path} ({os.path.getsize(png_path)} bytes)")
else:
    print(f"qlmanage failed: {result.stderr}")

# Print analysis text
print(f"\n===== 数据分析 =====")
print(f"总人数: {grand}")
print(f"零登陆: {login0}人 ({round(login0/grand*100)}%) — 全部阅读0")
print(f"已登陆但阅读0: {logged_in_read0}人 ({round(logged_in_read0/grand*100)}%)")
print(f"登陆50+ & 阅读50+: {high_both}人")
print(f"登陆1-10 & 阅读50+: {low_login_high_read}人")

print(f"\n当前9档分布:")
for rl, rt in zip([r[0] for r in rows], row_tot):
    bar = "█" * round(rt / max(row_tot) * 30)
    print(f"  {rl:>8s}  {rt:>4d}  {bar}")

print(f"\n建议6档分布:")
for rl, rt in zip([r[0] for r in new_buckets], nb_rtot):
    bar = "█" * round(rt / max(nb_rtot) * 30)
    print(f"  {rl:>8s}  {rt:>4d}  {bar}")
