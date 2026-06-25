#!/usr/bin/env python3
"""Generate heatmap SVG, convert to PNG via macOS qlmanage"""
import subprocess, os

out_dir = "/Users/lava/功能库/static"
svg_path = os.path.join(out_dir, "heatmap.svg")
png_path = os.path.join(out_dir, "heatmap.png")

rows = [
    ("0条", [57, 0, 0, 0, 0, 0, 0]),
    ("1～100", [45, 26, 1, 2, 0, 0, 0]),
    ("101～300", [65, 35, 12, 10, 6, 5, 15]),
    ("301～500", [81, 93, 39, 22, 20, 14, 57]),
    ("500+", [165, 202, 74, 62, 45, 36, 286]),
]
cols = ["0条", "1～10", "11～20", "21～30", "31～40", "41～50", "50+"]

all_vals = [v for r in rows for v in r[1]]
max_val = max(all_vals)

def heat_color(val, mx):
    if val == 0: return "#1a1d2a"
    t = val / mx
    r = int(30 + t * 225)
    g = int(55 + t * 50)
    b = int(180 - t * 155)
    return f"#{r:02x}{g:02x}{b:02x}"

def text_hex(val, mx):
    return "#ffffff" if val > mx * 0.35 else "#c8cce0"

# Layout
W, H = 780, 420
cell_w, cell_h = 90, 50
left_margin = 100
top_margin = 60
row_header_w = 85

# Row/col totals
row_tot = [sum(r[1]) for r in rows]
col_tot = [sum(rows[ri][1][ci] for ri in range(len(rows))) for ci in range(len(cols))]
grand_total = sum(row_tot)

svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">']
svg.append(f'<rect width="{W}" height="{H}" fill="#0f1117"/>')

# Title
svg.append(f'<text x="{W/2}" y="28" text-anchor="middle" fill="#e4e6f0" font-size="17" font-weight="bold" font-family="PingFang SC, sans-serif">线索分配 × 阅读 人数分布热力图</text>')
svg.append(f'<text x="{W/2}" y="48" text-anchor="middle" fill="#8b8fa8" font-size="11" font-family="PingFang SC, sans-serif">行=分配量 | 列=阅读量 | 单位=人</text>')

# Column headers
for ci, col in enumerate(cols):
    x = left_margin + ci * cell_w
    svg.append(f'<text x="{x + cell_w/2}" y="{top_margin - 10}" text-anchor="middle" fill="#8b8fa8" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">{col}</text>')

# Column total header
tx = left_margin + len(cols) * cell_w
svg.append(f'<text x="{tx + 50}" y="{top_margin - 10}" text-anchor="middle" fill="#fbbf24" font-size="11" font-weight="bold" font-family="PingFang SC, sans-serif">合计</text>')

# Grid lines and cells
for ri, (rlabel, rdata) in enumerate(rows):
    y = top_margin + ri * cell_h
    # Row header
    svg.append(f'<rect x="5" y="{y}" width="{row_header_w}" height="{cell_h}" fill="#161822" rx="4"/>')
    svg.append(f'<text x="{row_header_w/2 + 5}" y="{y + cell_h/2 + 5}" text-anchor="middle" fill="#a5b4fc" font-size="12" font-weight="bold" font-family="PingFang SC, sans-serif">{rlabel}</text>')

    for ci, val in enumerate(rdata):
        x = left_margin + ci * cell_w
        color = heat_color(val, max_val)
        svg.append(f'<rect x="{x}" y="{y}" width="{cell_w - 4}" height="{cell_h - 4}" fill="{color}" rx="6"/>')
        txt = "—" if val == 0 else str(val)
        txt_color = "#3a3d50" if val == 0 else text_hex(val, max_val)
        svg.append(f'<text x="{x + (cell_w-4)/2}" y="{y + (cell_h-4)/2 + 5}" text-anchor="middle" fill="{txt_color}" font-size="13" font-weight="bold" font-family="PingFang SC, sans-serif">{txt}</text>')

    # Row total
    svg.append(f'<rect x="{tx}" y="{y}" width="50" height="{cell_h}" fill="#161822" rx="4"/>')
    svg.append(f'<text x="{tx + 25}" y="{y + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="13" font-weight="bold" font-family="PingFang SC, sans-serif">{row_tot[ri]}</text>')

# Column totals row
ty = top_margin + len(rows) * cell_h + 6
svg.append(f'<rect x="5" y="{ty}" width="{row_header_w}" height="{cell_h}" fill="#161822" rx="4"/>')
svg.append(f'<text x="{row_header_w/2 + 5}" y="{ty + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="12" font-weight="bold" font-family="PingFang SC, sans-serif">合计</text>')
for ci, ct in enumerate(col_tot):
    x = left_margin + ci * cell_w
    svg.append(f'<rect x="{x}" y="{ty}" width="{cell_w - 4}" height="{cell_h - 4}" fill="#161822" rx="6"/>')
    svg.append(f'<text x="{x + (cell_w-4)/2}" y="{ty + (cell_h-4)/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="12" font-weight="bold" font-family="PingFang SC, sans-serif">{ct}</text>')
svg.append(f'<rect x="{tx}" y="{ty}" width="50" height="{cell_h}" fill="#1a1d2a" rx="4"/>')
svg.append(f'<text x="{tx + 25}" y="{ty + cell_h/2 + 5}" text-anchor="middle" fill="#fbbf24" font-size="15" font-weight="bold" font-family="PingFang SC, sans-serif">{grand_total}</text>')

# Legend
ly = ty + cell_h + 20
svg.append(f'<text x="10" y="{ly + 10}" fill="#8b8fa8" font-size="10" font-family="PingFang SC, sans-serif">少</text>')
for i in range(10):
    t = i / 9
    r = int(30 + t * 225); g = int(55 + t * 50); b = int(180 - t * 155)
    svg.append(f'<rect x="{35 + i * 18}" y="{ly}" width="18" height="10" fill="#{r:02x}{g:02x}{b:02x}" rx="2"/>')
svg.append(f'<text x="{35 + 10*18 + 6}" y="{ly + 10}" fill="#8b8fa8" font-size="10" font-family="PingFang SC, sans-serif">多</text>')

svg.append('</svg>')

with open(svg_path, "w") as f:
    f.write("\n".join(svg))
print(f"SVG saved: {svg_path}")

# Convert to PNG via qlmanage
try:
    result = subprocess.run(
        ["qlmanage", "-t", "-s", "1560", "-o", out_dir, svg_path],
        capture_output=True, text=True, timeout=15
    )
    thumb = os.path.join(out_dir, "heatmap.svg.png")
    if os.path.exists(thumb):
        os.rename(thumb, png_path)
        print(f"PNG saved: {png_path} ({os.path.getsize(png_path)} bytes)")
    else:
        print(f"qlmanage output: {result.stdout}\n{result.stderr}")
        # Fallback: try sips (macOS image tool)
        print("Trying sips...")
        subprocess.run(["sips", "-s", "format", "png", svg_path, "--out", png_path], timeout=10)
except Exception as e:
    print(f"qlmanage failed: {e}")
