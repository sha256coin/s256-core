#!/usr/bin/env python3
# Copyright (c) 2026-present The SHA256Coin developers
# Distributed under the MIT software license, see the accompanying
# file COPYING or http://www.opensource.org/licenses/mit-license.php.
"""Generate the SHA256Coin application icons from the 1024 px master icon.

The master is src/qt/res/icons/bitcoin.png: an RGBA orange coin whose "B" and
S256 chip lettering are transparent cut-outs. This script
  * fills those cut-outs opaque white (so the icon looks the same on light and
    dark backgrounds), and
  * builds a simplified variant (coin + white B, no chip) for 16/20/32/48 px,
    where the chip and its lettering are unreadable.

Small sizes: 16/20 px show a single bold "S", 32/48 px show "S256" (no chip); the
text is rendered with DejaVu Sans Condensed Bold (fonts-dejavu-core 2.37-8,
DejaVuSansCondensed-Bold.ttf), so the output depends on that font being installed.
testnet/signet are 20% darker below 64 px so the white label keeps its contrast.

Generated with (from the repository root):
  python3 contrib/devtools/gen-icons.py --write

File names are unchanged (bitcoin*.png/.xpm/.ico/.icns); only contents are
generated. Requires Pillow (pip install pillow).

  gen-icons.py --preview OUT.png   render current (git HEAD) vs generated, write nothing
  gen-icons.py --write             write the generated files into the tree

Generated:
  share/pixmaps/bitcoin{16,32,64,128,256}.png and .xpm
  share/pixmaps/bitcoin.ico                (NSIS installer, Linux)
  src/qt/res/icons/bitcoin.ico             (Windows application icon)
  src/qt/res/icons/bitcoin.icns            (macOS)
  src/qt/res/icons/window_{16,20,32,48,64,128,256}.png  (runtime window/tray icon, see networkstyle.cpp)
  src/qt/res/icons/bitcoin_testnet.ico     (hue-shifted: green)
  src/qt/res/icons/bitcoin_signet.ico      (hue-shifted: olive yellow)

src/qt/res/icons/bitcoin.png (the master) is not touched.
"""
import argparse
import io
import re
import struct
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageStat

TOP = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], check=True,
                          capture_output=True, text=True).stdout.strip())
MASTER = TOP / "src/qt/res/icons/bitcoin.png"

SMALL_MAX = 48          # sizes up to this use the simplified variants (plain coin + white label)
PIXMAP_SIZES = (16, 32, 64, 128, 256)
WIN_ICO_SIZES = (16, 20, 32, 48, 64, 128, 256)
NET_ICO_SIZES = (16, 32, 48, 64, 128, 256)
ICNS_SIZES = (16, 32, 64, 128, 256, 512, 1024)
WINDOW_ICON_SIZES = (16, 20, 32, 48, 64, 128, 256)   # src/qt/res/icons/window_<N>.png, the runtime window/tray icon

# testnet/signet: hue rotation (degrees) from the orange master, plus
# saturation/value factors to keep them calmer than a pure hue shift.
TESTNET = dict(hue=64, sat=0.90, val=0.82)    # green
SIGNET = dict(hue=22, sat=0.90, val=0.78)     # olive yellow, like upstream's signet icon


SMALL_DARKEN = 0.80     # testnet/signet are darker at small sizes so the white label keeps contrast


def load_master():
    im = Image.open(MASTER).convert("RGBA")
    assert im.size == (1024, 1024), im.size
    return im


def resize(im, size):
    """Downscale RGBA without dark fringes (resize in premultiplied alpha)."""
    if im.size == (size, size):
        return im.copy()
    return im.convert("RGBa").resize((size, size), Image.LANCZOS).convert("RGBA")


def components(mask):
    """Label 4-connected components of the 255-pixels of an L mask: list of (area, bbox, mask)."""
    work = mask.copy()
    w, h = work.size
    out = []
    px = work.load()
    for y in range(h):
        for x in range(w):
            if px[x, y] == 255:
                ImageDraw.floodfill(work, (x, y), 128)
                comp = work.point(lambda v: 255 if v == 128 else 0)
                work.paste(0, mask=comp)
                out.append((comp.histogram()[255], comp.getbbox(), comp))
    return out


def analyse(master):
    """Split the transparent parts of the master into outside, the B and the chip lettering."""
    alpha = master.getchannel("A")
    transparent = alpha.point(lambda v: 255 if v < 128 else 0)
    comps = sorted(components(transparent), key=lambda c: -c[0])
    inner = comps[1:]
    # the B is the largest interior hole whose centre is in the upper half
    inner_up = [c for c in inner if (c[1][1] + c[1][3]) / 2 < 560]
    b = max(inner_up, key=lambda c: c[0])
    letters = Image.new("L", master.size, 0)
    for c in inner:
        if c is not b:
            letters = ImageChops.lighter(letters, c[2])
    return b[2], letters, b[1]


def fill_opaque(master, *cores):
    """Make the given cut-outs (and their anti-aliased rim) opaque white."""
    alpha = master.getchannel("A")
    region = Image.new("L", master.size, 0)
    for core in cores:
        grown = core.filter(ImageFilter.MaxFilter(5))
        rim = ImageChops.multiply(grown, alpha.point(lambda v: 255 if v < 255 else 0))
        region = ImageChops.lighter(region, ImageChops.lighter(core, rim))
    on_white = Image.new("RGBA", master.size, (255, 255, 255, 255))
    on_white.alpha_composite(master)
    out = master.copy()
    out.paste(on_white, mask=region)
    return out, region


def coin_fill(master, box):
    """Opaque vertical gradient in the coin's own colour (top/bottom sampled) over `box`."""
    top, bottom = master.getpixel((512, 70)), master.getpixel((512, 955))
    x0, y0, x1, y1 = box
    g = Image.new("RGBA", (x1 - x0, y1 - y0))
    d = ImageDraw.Draw(g)
    for y in range(y1 - y0):
        t = min(1, max(0, (y0 + y - 70) / (955 - 70)))
        d.line([(0, y), (x1 - x0, y)], fill=tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,))
    return g


def draw_b():
    """A clean white "B" (two bowls, two tick marks, 10 degree slant) as an L mask, 1024 px.

    Drawn from geometry, not taken from the master (whose B is cut off by the chip) and
    not from a font, so the result is identical on every machine."""
    k = 2                                       # supersampling
    m = Image.new("L", (1024 * k, 1024 * k), 0)
    d = ImageDraw.Draw(m)
    x0, x1, y0, y1, ym = 345, 695, 285, 745, 515
    sw, t, ov = 88, 80, 20                      # stem width, bowl stroke, bowl overlap
    w_up, w_lo = x1 - 40, x1                    # the lower bowl is wider
    def box(*v):
        return [c * k for c in v]
    d.rounded_rectangle(box(x0, y0, w_up, ym + ov), radius=95 * k, fill=255)
    d.rounded_rectangle(box(x0, ym - ov, w_lo, y1), radius=110 * k, fill=255)
    d.rectangle(box(x0, y0, x0 + sw, y1), fill=255)
    d.rounded_rectangle(box(x0 + sw, y0 + t, w_up - t, ym - t // 2 + ov), radius=40 * k, fill=0)
    d.rounded_rectangle(box(x0 + sw, ym + t // 2 - ov, w_lo - t, y1 - t), radius=55 * k, fill=0)
    d.rectangle(box(x0, ym - 10, x0 + sw + 20, ym + 10), fill=255)
    for x in (x0 + 55, x0 + 175):               # ticks above and below
        d.rectangle(box(x, y0 - 60, x + 34, y0), fill=255)
        d.rectangle(box(x, y1, x + 34, y1 + 60), fill=255)
    m = m.resize((1024, 1024), Image.LANCZOS)
    # slant by 10 degrees around the centre of the B
    cx, cy = 520, 515
    sh = -0.176
    return m.transform(m.size, Image.AFFINE, (1, -sh, sh * cy + 0 * cx, 0, 1, 0), Image.BICUBIC)


FONTS = ("DejaVuSansCondensed-Bold.ttf", "DejaVuSans-Bold.ttf", "LiberationSansNarrow-Bold.ttf",
         "LiberationSans-Bold.ttf", "Arial Bold.ttf")
COIN_C, COIN_R = (512, 512), 442          # centre and radius of the coin in the 1024 px master


def find_font(size):
    from PIL import ImageFont
    for name in FONTS:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    sys.exit("no bold condensed font found (tried %s)" % ", ".join(FONTS))


def draw_text(text, fill_ratio=0.93):
    """White bold text as an L mask (1024 px), as large as fits inside the coin, centred."""
    lo, hi = 20, 1400
    while hi - lo > 2:                      # largest size whose bbox corners stay inside the coin
        mid = (lo + hi) // 2
        x0, y0, x1, y1 = find_font(mid).getbbox(text)
        if ((x1 - x0) / 2) ** 2 + ((y1 - y0) / 2) ** 2 <= (COIN_R * fill_ratio) ** 2:
            lo = mid
        else:
            hi = mid
    font = find_font(lo)
    x0, y0, x1, y1 = font.getbbox(text)
    k = 2
    m = Image.new("L", (1024 * k, 1024 * k), 0)
    ImageDraw.Draw(m).text((COIN_C[0] * k - (x0 + x1) * k / 2, COIN_C[1] * k - (y0 + y1) * k / 2),
                           text, font=find_font(lo * k), fill=255)
    return m.resize((1024, 1024), Image.LANCZOS)


def small_coin(master, label):
    """Plain coin (no chip, no cut-outs) carrying a white label: 'B' (drawn) or text such as 'S256'."""
    b, letters, _ = analyse(master)
    full, _ = fill_opaque(master, b, letters)
    small = coin_fill(master, (0, 0, 1024, 1024))
    small.putalpha(full.getchannel("A"))
    small.paste((255, 255, 255, 255), mask=draw_b() if label == "B" else draw_text(label))
    return small


def variants(master, label="S256"):
    """Return (full, small): white B + chip with the master's lettering, and a plain coin + label."""
    b, letters, _ = analyse(master)
    full, _ = fill_opaque(master, b, letters)
    return full, small_coin(master, label)


def hue_shift(im, hue, sat, val):
    """Rotate the hue of an RGBA image (degrees) and scale saturation/value; alpha is kept."""
    alpha = im.getchannel("A")
    h, s, v = im.convert("RGB").convert("HSV").split()
    shift = round(hue * 256 / 360)
    h = h.point(lambda x: (x + shift) % 256)
    s = s.point(lambda x: min(255, round(x * sat)))
    v = v.point(lambda x: round(x * val))
    rgb = Image.merge("HSV", (h, s, v)).convert("RGB")
    # keep the B / letters white
    whitemask = ImageChops.multiply(ImageChops.multiply(*[im.getchannel(c).point(lambda x: 255 if x > 235 else 0) for c in "RG"]),
                                    im.getchannel("B").point(lambda x: 255 if x > 235 else 0))
    rgb.paste((255, 255, 255), mask=whitemask)
    rgb.putalpha(alpha)
    return rgb


def frames(full, small, sizes):
    """Frames per size. `small` is one image, or (tiny, mid): tiny up to 20 px, mid up to SMALL_MAX."""
    tiny, mid = small if isinstance(small, tuple) else (small, small)
    return {s: resize(full if s > SMALL_MAX else tiny if s <= 20 else mid, s) for s in sizes}


def png_bytes(im):
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def ico_bytes(frame_map):
    """ICO with one PNG frame per size (256 px is stored as 0 in the directory)."""
    blobs = [(s, png_bytes(im)) for s, im in sorted(frame_map.items())]
    out = struct.pack("<HHH", 0, 1, len(blobs))
    offset = 6 + 16 * len(blobs)
    for s, blob in blobs:
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    return out + b"".join(blob for _, blob in blobs)


# ICNS PNG slots: type -> pixel size (16@2x is 32 px, 32@2x is 64 px, ...)
ICNS_SLOTS = (("icp4", 16), ("icp5", 32), ("icp6", 64), ("ic07", 128), ("ic08", 256), ("ic09", 512),
              ("ic10", 1024), ("ic11", 32), ("ic12", 64), ("ic13", 256), ("ic14", 512))


def icns_bytes(frame_map):
    """ICNS with one PNG per slot, each taken from the frame of exactly that pixel size."""
    body = b""
    for kind, px in ICNS_SLOTS:
        blob = png_bytes(frame_map[px])
        body += kind.encode() + struct.pack(">I", 8 + len(blob)) + blob
    return b"icns" + struct.pack(">I", 8 + len(body)) + body


def xpm_bytes(im, name):
    """XPM with at most 255 colours plus a transparent entry (2 chars per pixel)."""
    # Quantise the straight (un-blended) colours: blending the anti-aliased edge against black
    # would leave dark pixels on the border. Transparent pixels get the mean coin colour so they
    # do not pull the palette.
    opaque = im.getchannel("A").point(lambda v: 255 if v >= 128 else 0)
    mean = ImageStat.Stat(im.convert("RGB"), mask=opaque).mean
    flat = im.convert("RGB")
    flat.paste(tuple(round(c) for c in mean), mask=ImageChops.invert(opaque))
    pal = flat.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    palette = pal.getpalette()
    w, h = im.size
    chars = [chr(c) for c in range(35, 127) if chr(c) not in '"\\']
    keys = [a + b for a in chars for b in chars]
    pixels = pal.tobytes()
    alphas = im.getchannel("A").tobytes()
    used = sorted(set(pixels))
    index = {c: keys[i + 1] for i, c in enumerate(used)}
    lines = ["/* XPM */", f"static char *{name}[] = {{",
             "/* columns rows colors chars-per-pixel */",
             f'"{w} {h} {len(used) + 1} 2",', f'"{keys[0]} c None",']
    for c in used:
        r, g, b = palette[3 * c:3 * c + 3]
        lines.append(f'"{index[c]} c #{r:02X}{g:02X}{b:02X}",')
    lines.append("/* pixels */")
    for y in range(h):
        row = "".join(keys[0] if alphas[y * w + x] < 128 else index[pixels[y * w + x]] for x in range(w))
        lines.append(f'"{row}"' + ("," if y < h - 1 else ""))
    lines.append("};")
    return ("\n".join(lines) + "\n").encode()


def xpm_name(path):
    m = re.search(r"static char \*(\w+)\[\]", (TOP / path).read_text())
    return m.group(1) if m else "bitcoin__"


def build(master=None):
    master = master or load_master()
    full, mid = variants(master, "S256")
    small = (small_coin(master, "S"), mid)      # "S" at 16/20 px, "S256" at 32/48 px
    out = {}
    for s, im in frames(full, small, PIXMAP_SIZES).items():
        out[f"share/pixmaps/bitcoin{s}.png"] = png_bytes(im)
        out[f"share/pixmaps/bitcoin{s}.xpm"] = xpm_bytes(im, xpm_name(f"share/pixmaps/bitcoin{s}.xpm"))
    win = ico_bytes(frames(full, small, WIN_ICO_SIZES))
    for s, im in frames(full, small, WINDOW_ICON_SIZES).items():
        out[f"src/qt/res/icons/window_{s}.png"] = png_bytes(im)
    out["share/pixmaps/bitcoin.ico"] = win
    out["src/qt/res/icons/bitcoin.ico"] = win
    out["src/qt/res/icons/bitcoin.icns"] = icns_bytes(frames(full, small, ICNS_SIZES))
    for name, tone in (("testnet", TESTNET), ("signet", SIGNET)):
        f = {s: hue_shift(im, **(dict(tone, val=tone["val"] * SMALL_DARKEN) if s <= SMALL_MAX else tone))
             for s, im in frames(full, small, NET_ICO_SIZES).items()}
        out[f"src/qt/res/icons/bitcoin_{name}.ico"] = ico_bytes(f)
    return out


# ---------------------------------------------------------------- preview

def git_head(path):
    return subprocess.run(["git", "show", f"HEAD:{path}"], cwd=TOP, check=True, capture_output=True).stdout


def read_xpm(data):
    """Minimal XPM reader (Pillow only reads 1 char per pixel): returns RGBA."""
    rows = re.findall(r'"([^"]*)"', data.decode())
    w, h, n, cpp = map(int, rows[0].split())
    pal = {}
    for r in rows[1:1 + n]:
        key, col = r[:cpp], r[cpp:].split()[-1]
        pal[key] = (0, 0, 0, 0) if col.lower() == "none" else ImageColor.getrgb(re.sub(r"gr[ae]y(\d+)$", lambda m: "hsl(0,0%%,%s%%)" % m.group(1), col)) + (255,)
    im = Image.new("RGBA", (w, h))
    im.putdata([pal[r[x:x + cpp]] for r in rows[1 + n:1 + n + h] for x in range(0, w * cpp, cpp)])
    return im


def icns_slot(data, size):
    """PNG bytes of the ICNS slot whose pixel size is `size`."""
    pos = 8
    while pos < len(data):
        kind, n = data[pos:pos + 4].decode(), struct.unpack(">I", data[pos + 4:pos + 8])[0]
        if dict(ICNS_SLOTS).get(kind) == size:
            return data[pos + 8:pos + n]
        pos += n
    raise KeyError(size)


def frame(data, size):
    if data.startswith(b"/* XPM */"):
        im = read_xpm(data)
        return im if im.size[0] == size else resize(im, size)
    """The frame closest to `size` px of a PNG/ICO/ICNS blob, as RGBA at that size."""
    im = Image.open(io.BytesIO(data))
    if im.format == "ICO":
        avail = sorted(im.info.get("sizes") or {im.size})
        im.size = min(avail, key=lambda t: (abs(t[0] - size), -t[0]))
    elif im.format == "ICNS":
        try:
            im = Image.open(io.BytesIO(icns_slot(data, size)))
        except KeyError:                    # old-style icns (git HEAD): let Pillow pick a frame
            avail = sorted(im.info["sizes"], key=lambda t: t[0] * t[2])
            w, h, scale = next((t for t in avail if t[0] * t[2] >= size), avail[-1])
            im.size = (w, h)
            im.load(scale=scale)
    im = im.convert("RGBA")
    return im if im.size[0] == size else resize(im, size)


def strip(label, imgs, light=(255, 255, 255), dark=(32, 34, 40), pad=6):
    """Tiles of each image on light then dark, plus 4x nearest zoom of the 16/32 px ones."""
    tiles = []
    for im in imgs:
        s = im.size[0]
        for bg in (light, dark):
            t = Image.new("RGB", (s + 2 * pad, s + 2 * pad), bg)
            t.paste(im, (pad, pad), im)
            tiles.append(t)
    for im in imgs:
        s = im.size[0]
        if s in (16, 32):
            big = im.resize((s * 4, s * 4), Image.NEAREST)
            t = Image.new("RGB", (s * 4 + 2 * pad, s * 4 + 2 * pad), light)
            t.paste(big, (pad, pad), big)
            tiles.append(t)
    return label, tiles


def preview(path_out, new, designs=True):
    master = load_master()
    full, small = variants(master)
    sizes_main = (16, 20, 32, 48, 64, 128, 256)
    strips = [] if not designs else [
        strip("MAIN A: master as is\n(transparent B + letters)", [resize(master, s) for s in sizes_main]),
        strip("MAIN B: opaque white B\n+ letters, with chip", [resize(full, s) for s in sizes_main]),
        strip("SMALL variant: coin +\nwhite B, no chip", [resize(small, s) for s in sizes_main]),
    ]
    groups = [
        ("pixmaps/bitcoin<N>.png", lambda s: "share/pixmaps/bitcoin%d.png" % s, PIXMAP_SIZES),
        ("pixmaps/bitcoin<N>.xpm", lambda s: "share/pixmaps/bitcoin%d.xpm" % s, PIXMAP_SIZES),
        ("pixmaps/bitcoin.ico", lambda s: "share/pixmaps/bitcoin.ico", WIN_ICO_SIZES),
        ("qt/res/icons/bitcoin.ico", lambda s: "src/qt/res/icons/bitcoin.ico", WIN_ICO_SIZES),
        ("bitcoin_testnet.ico", lambda s: "src/qt/res/icons/bitcoin_testnet.ico", NET_ICO_SIZES),
        ("bitcoin_signet.ico", lambda s: "src/qt/res/icons/bitcoin_signet.ico", NET_ICO_SIZES),
        ("bitcoin.icns", lambda s: "src/qt/res/icons/bitcoin.icns", (16, 32, 64, 128, 256, 512)),
    ]
    for label, key, sizes in groups:
        for which in ("current", "new"):
            imgs = [frame(git_head(key(s)) if which == "current" else new[key(s)], s) for s in sizes]
            strips.append(strip(f"{label}\n{which.upper()}", imgs))
    label_w, gap = 190, 4
    row_h = [max(t.height for t in tiles) for _, tiles in strips]
    width = label_w + max(sum(t.width + gap for t in tiles) for _, tiles in strips) + 10
    sheet = Image.new("RGB", (width, sum(row_h) + 8 * len(strips) + 40), (225, 225, 225))
    d = ImageDraw.Draw(sheet)
    d.text((6, 6), "Real size on white / dark pairs, then 16 and 32 px magnified 4x (nearest). CURRENT = git HEAD, NEW = generated.", fill=(0, 0, 0))
    y = 28
    for (label, tiles), h in zip(strips, row_h):
        d.text((6, y + 4), label, fill=(0, 0, 0))
        x = label_w
        for t in tiles:
            sheet.paste(t, (x, y))
            x += t.width + gap
        y += h + 8
    sheet.save(path_out)


def preview_small(path_out):
    master = load_master()
    full, _ = variants(master)
    opts = [("a) S256", "S256"), ("b) 256", "256"), ("c) S", "S"), ("d) B", "B")]
    smalls = {lab: small_coin(master, lab) for _, lab in opts}
    strips = []
    for pal, tone in (("MAIN", None), ("TESTNET", TESTNET), ("SIGNET", SIGNET)):
        def tint(im):
            return im if tone is None else hue_shift(im, **dict(tone, val=tone["val"] * SMALL_DARKEN))
        for name, lab in opts:
            sizes = (16, 20, 32, 48) if lab == "S256" else (16, 20)
            strips.append(strip(f"{pal}  {name}", [tint(resize(smalls[lab], s)) for s in sizes]))
    label_w, gap = 150, 6
    row_h = [max(t.height for t in tiles) for _, tiles in strips]
    width = label_w + max(sum(t.width + gap for t in tiles) for _, tiles in strips) + 10
    sheet = Image.new("RGB", (width, sum(row_h) + 8 * len(strips) + 30), (225, 225, 225))
    d = ImageDraw.Draw(sheet)
    d.text((6, 6), "Small sizes: white/dark pairs at real size, then 16 and 32 px at 4x (nearest). 32/48 px only for S256.", fill=(0, 0, 0))
    y = 24
    for (label, tiles), h in zip(strips, row_h):
        d.text((6, y + 4), label, fill=(0, 0, 0))
        x = label_w
        for t in tiles:
            sheet.paste(t, (x, y))
            x += t.width + gap
        y += h + 8
    sheet.save(path_out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--preview", metavar="OUT.png")
    g.add_argument("--preview-small", metavar="OUT.png")
    g.add_argument("--preview-tree", metavar="OUT.png", help="preview the files now in the tree against git HEAD")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args()
    if args.preview_small:
        preview_small(args.preview_small)
        print("preview written to", args.preview_small)
        return
    if args.preview_tree:
        preview(args.preview_tree, {p: (TOP / p).read_bytes() for p in build()}, designs=False)
        print("preview written to", args.preview_tree)
        return
    new = build()
    if args.write:
        for p, data in new.items():
            (TOP / p).write_bytes(data)
            print("wrote", p, len(data))
    else:
        preview(args.preview, new)
        print("preview written to", args.preview)


if __name__ == "__main__":
    sys.exit(main())
