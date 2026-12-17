"""Fig. 10 (fig:s7-savings): highest savings reported for AI control of data centers, as 3D bars
for non-technical readers. One bar per kind of saving (cooling or facility energy, carbon, other)
and kind of evidence (real data centers = grade E1, the company report of Evans and Gao, simulations
and other sites = grade E2); the value is printed on each bar, and an empty tile marks the missing
field test for carbon. Reads data_savings.csv. Chosen by the user on 2026-12-08 (option 3D-A of
fig10_3d_options.py); the earlier 2D dot plot is kept in backups/pre-fig10-3d-20261208/."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, r"c:\My PC\Reviews\2\paper\scripts")
import paper_style as ps
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ps.apply()
W = ps.TEXT_WIDTH["elsevier"]
STEM = r"c:\My PC\Reviews\2\paper\figures\fig_s7_savings"
EV = [("field", "Real data\ncenters", "#2CA02C"),
      ("company", "Company\nclaim", "#9A9A9A"),
      ("sim", "Simulations and\nother sites", "#FF7F0E")]
QX = [("energy", "Cooling and\nfacility energy"), ("carbon", "Carbon\nemissions"),
      ("other", "Other: GPU power,\nbattery wear")]

with open(r"c:\My PC\Reviews\2\paper\scripts\data_savings.csv", newline="", encoding="utf-8") as f:
    ROWS = list(csv.DictReader(f))
for r in ROWS:
    r["q"] = {"cooling energy": "energy", "carbon": "carbon"}.get(r["saved_quantity"], "other")
    r["high"] = float(r["high"])
    r["ev"] = "company" if r["key"] == "evans2016deepmind" else ("field" if r["grade"] == "E1" else "sim")


def tag(ax, x, y, z, s):
    ax.text(x, y, z, s, ha="center", va="bottom", zorder=20,
            bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))


def trim(stem, margin_pt=2.0):
    """Cut the white margin that the 3D box leaves above the plot: find the inked area on a
    raster of the PDF and copy that area, still as vectors, onto a page of its own size."""
    import pymupdf
    from PIL import Image
    pdf = stem + ".pdf"
    src = pymupdf.open("pdf", Path(pdf).read_bytes())
    page = src[0]
    zoom = 3
    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
    x0, y0, x1, y1 = (v / zoom for v in img.point(lambda v: 255 if v < 245 else 0).getbbox())
    clip = pymupdf.Rect(x0 - margin_pt, y0 - margin_pt, x1 + margin_pt, y1 + margin_pt) & page.rect
    out = pymupdf.open()
    new = out.new_page(width=clip.width, height=clip.height)
    new.show_pdf_page(new.rect, src, 0, clip=clip)
    data = out.tobytes()
    out.close()
    src.close()
    Path(pdf).write_bytes(data)
    doc = pymupdf.open(pdf)
    doc[0].get_pixmap(dpi=300).save(stem + ".png")
    doc.close()


fig = plt.figure(figsize=(W, 4.0))
ax = fig.add_subplot(projection="3d")
ax.set_proj_type("ortho")
# Every edge of the 3D box in black, like the full frame of the 2D figures (user request,
# 2026-12-17: the left edge was missing).
for a in (ax.xaxis, ax.yaxis):
    a.pane.set_facecolor((1, 1, 1, 0))
    a.pane.set_edgecolor("black")
    a.pane.set_linewidth(0.8)
ax.zaxis.pane.set_facecolor((0.965, 0.965, 0.965, 1))
ax.zaxis.pane.set_edgecolor("black")
ax.zaxis.pane.set_linewidth(0.8)
ax.tick_params(axis="both", pad=1)

dx, dy = 0.5, 0.42
for xi, (q, _) in enumerate(QX):
    for yi, (e, _, col) in enumerate(EV):
        rs = [r for r in ROWS if r["q"] == q and r["ev"] == e]
        x0, y0 = xi - dx / 2, yi - dy / 2
        if rs:
            h = max(r["high"] for r in rs)
            ax.bar3d(x0, y0, 0, dx, dy, h, color=col, shade=True, edgecolor=ps.shade(col, 0.7), lw=0.3)
            tag(ax, xi, yi, h + 1.5, f"up to {round(h)}%")
        elif e == "field":
            xs, ys = [x0, x0 + dx, x0 + dx, x0, x0], [y0, y0, y0 + dy, y0 + dy, y0]
            ax.plot(xs, ys, [0] * 5, color="#555555", lw=0.9, ls=(0, (3, 2)))
            tag(ax, xi, yi, 1.5, "no field test")

ax.set_xticks(range(len(QX)))
ax.set_xticklabels([lab for _, lab in QX], ha="center", va="top")
ax.set_yticks(range(len(EV)))
ax.set_yticklabels([lab for _, lab, _ in EV], ha="left", va="center")
ax.set_zlim(0, 75)
ax.set_zticks([0, 20, 40, 60])
ax.set_zlabel("Saving reported (%)", labelpad=4)
ax.set_xlim(-0.6, 2.6)
ax.set_ylim(-0.6, 2.6)
ax.set_box_aspect((3.2, 2.4, 1.6))
ax.view_init(elev=22, azim=-58)
# matplotlib leaves out the front-left vertical edge of the box, so the frame is drawn here: that
# edge, the top edges of the two back walls and the back corner, in black like the axis lines.
X0, X1, Y0, Y1, ZT = -0.6, 2.6, -0.6, 2.6, 75
for xs, ys, zs in (([X0, X0], [Y0, Y0], [0, ZT]),
                   ([X0, X0], [Y0, Y1], [ZT, ZT]),
                   ([X0, X1], [Y1, Y1], [ZT, ZT]),
                   ([X0, X0], [Y1, Y1], [44, ZT])):    # back corner above the bars; below 44 % the bars
    # and the 48 % label cover it, and a full line would be painted over them
    ax.plot(xs, ys, zs, color="black", lw=0.8, zorder=30)

h = [Patch(facecolor=c, edgecolor="none", label=lab.replace("\n", " ")) for _, lab, c in EV]
fig.legend(handles=h, loc="lower center", bbox_to_anchor=(0.5, 0.02), ncol=3, frameon=False,
           columnspacing=1.8, handletextpad=0.5)
fig.subplots_adjust(left=0.0, right=0.97, top=1.1, bottom=0.07)
ps.save(fig, STEM)
trim(STEM)
print("written", STEM)
