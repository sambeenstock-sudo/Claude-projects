"""Render a shareable PNG summary card for a team's draft."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

from .grading import TeamReport

LOGO_CACHE = Path(__file__).resolve().parent.parent / "data" / "cache" / "logos"
_failed: set[str] = set()


def fetch_logo(url: str | None, size: int) -> Image.Image | None:
    """Download (and disk-cache) a logo, returned as an RGBA thumbnail; None if unavailable."""
    if not url or str(url) == "nan" or url in _failed:
        return None
    path = LOGO_CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
    try:
        if not path.exists():
            r = requests.get(url, timeout=4)
            r.raise_for_status()
            LOGO_CACHE.mkdir(parents=True, exist_ok=True)
            path.write_bytes(r.content)
        img = Image.open(path).convert("RGBA")
        img.thumbnail((size, size))
        return img
    except Exception:  # noqa: BLE001 - offline, blocked, or bad image: card renders without it
        _failed.add(url)
        return None

W = 1200
_FONT_CANDIDATES = {
    True: ["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
           "/Library/Fonts/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"],
    False: ["DejaVuSans.ttf", "Arial.ttf", "arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/Library/Fonts/Arial.ttf", "C:/Windows/Fonts/arial.ttf"],
}


def _font(size: int, bold: bool = False):
    for name in _FONT_CANDIDATES[bold]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _grade_color(g: str) -> tuple[int, int, int]:
    return {"A": (34, 160, 90), "B": (70, 130, 220), "C": (225, 170, 40), "D": (230, 110, 40)}.get(g[0], (200, 50, 50))


def _fit(draw, text, font, max_w):
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def render_card(report: TeamReport, team_name: str, primary: str, secondary: str, year: int = 2027,
                team_logo: str | None = None, school_logos: dict[str, str] | None = None, fetch=fetch_logo) -> bytes:
    trade_lines = sum(1 + (len(t["gave"]) + len(t["got"]) > 2) for t in report.trades)
    h = 250 + 64 * max(1, len(report.picks)) + (70 + 52 * trade_lines if report.trades else 0) + 70
    img = Image.new("RGB", (W, h), (18, 20, 26))
    d = ImageDraw.Draw(img)
    p, s = _hex(primary), _hex(secondary)
    if sum(p) < 90:  # very dark primary (e.g. black) -> use secondary for the band
        p, s = s, p

    # header band
    d.rectangle([0, 0, W, 170], fill=p)
    d.rectangle([0, 170, W, 178], fill=s)
    x0 = 40
    tl = fetch(team_logo, 130)
    if tl is not None:
        img.paste(tl, (30, 20 + (130 - tl.height) // 2), tl)
        x0 = 180
    d.text((x0, 30), f"{year} NFL DRAFT", font=_font(26, True), fill=(255, 255, 255))
    d.text((x0, 66), _fit(d, team_name.upper(), _font(54, True), W - x0 - 240), font=_font(54, True),
           fill=(255, 255, 255))
    # overall grade badge
    gc = _grade_color(report.grade)
    d.rounded_rectangle([W - 210, 25, W - 40, 150], radius=18, fill=(255, 255, 255))
    d.text((W - 125, 60), "GRADE", font=_font(20, True), fill=(60, 60, 60), anchor="mm")
    d.text((W - 125, 108), report.grade, font=_font(60, True), fill=gc, anchor="mm")

    y = 200
    hdr = _font(20, True)
    for x, t in ((40, "RD"), (100, "PICK"), (190, "PLAYER"), (630, "POS"), (730, "SCHOOL"), (980, "BOARD"),
                 (1090, "GRADE")):
        d.text((x, y), t, font=hdr, fill=(150, 155, 170))
    y += 36
    body, bold = _font(26), _font(26, True)
    if not report.picks:
        d.text((40, y + 10), "No picks made.", font=body, fill=(220, 220, 220))
        y += 64
    for i, pk in enumerate(report.picks):
        if i % 2 == 0:
            d.rectangle([20, y - 6, W - 20, y + 52], fill=(28, 31, 40))
        d.text((40, y + 8), str(pk["round"]), font=body, fill=(220, 220, 220))
        d.text((100, y + 8), f"#{pk['pick']}", font=body, fill=(220, 220, 220))
        d.text((190, y + 8), _fit(d, pk["name"], bold, 430), font=bold, fill=(255, 255, 255))
        d.text((630, y + 8), pk["pos"], font=body, fill=s if sum(s) > 200 else (220, 220, 220))
        sl = fetch((school_logos or {}).get(pk["school"]), 36)
        sx = 730
        if sl is not None:
            img.paste(sl, (730, y + 4 + (36 - sl.height) // 2), sl)
            sx = 774
        d.text((sx, y + 8), _fit(d, pk["school"], body, 965 - sx), font=body, fill=(200, 200, 210))
        d.text((980, y + 8), f"#{pk['rank']}", font=body, fill=(200, 200, 210))
        d.text((1090, y + 8), pk["grade"], font=bold, fill=_grade_color(pk["grade"]))
        y += 64

    if report.trades:
        y += 16
        d.text((40, y), "TRADES", font=_font(24, True), fill=(150, 155, 170))
        y += 44
        small = _font(22)
        for t in report.trades:
            line = f"With {t['partner']}: sent {', '.join(t['gave'])}  |  got {', '.join(t['got'])}"
            if d.textlength(line, font=small) > W - 200:
                d.text((40, y), _fit(d, f"With {t['partner']}: sent {', '.join(t['gave'])}", small, W - 200),
                       font=small, fill=(220, 220, 220))
                y += 52
                d.text((70, y), _fit(d, f"got {', '.join(t['got'])}", small, W - 230), font=small,
                       fill=(220, 220, 220))
            else:
                d.text((40, y), line, font=small, fill=(220, 220, 220))
            d.text((W - 110, y), t["grade"], font=_font(26, True), fill=_grade_color(t["grade"]))
            y += 52

    d.text((40, h - 50), "Made with NFL Draft Simulator", font=_font(20), fill=(120, 125, 140))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
