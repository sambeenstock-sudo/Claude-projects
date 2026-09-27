"""Build the image assets for Layla's bath animation from the source photo.

Inputs (paths given on the command line):
  photo  - the original sink photo (1125x1500)
  mask   - a soft cat matte produced by BiRefNet (rembg "birefnet-general")

Outputs (written to ../assets):
  plate.jpg - the empty, decluttered sink (no cat, jacket, tray, toothpaste, jar or mirror)
  cat.webp  - the cat cut out with decontaminated edge colours, cropped to CROP
  shadow.png - blurred matte at half resolution, used for a soft contact shadow
  aux.png   - per-pixel data for the shader, same crop:
              R = distance inside the silhouette (0..64 px -> 0..255)
              G = tail mask (soft)
              B = fur-aligned streak noise (line-integral convolution along the fur direction)

Usage: python3 build_assets.py photo.jpg mask.png
"""
import sys
import os
import numpy as np
import cv2
from PIL import Image
from scipy import ndimage

CROP = (130, 400, 1125, 1170)  # x0, y0, x1, y1 of the cat layer in photo coordinates
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def push_pull(img, known):
    """Fill unknown pixels smoothly from known ones (Gortler push-pull)."""
    w = known.astype(np.float32)
    c = img * w[..., None]

    def rec(c, w):
        h, wd = w.shape
        if min(h, wd) <= 4:
            tot = w.sum()
            col = c.reshape(-1, 3).sum(0) / max(tot, 1e-6)
            return np.broadcast_to(col, c.shape).astype(np.float32).copy()
        cd = cv2.pyrDown(c) * 4
        wdn = cv2.pyrDown(w) * 4
        s = np.minimum(1, wdn) / np.maximum(wdn, 1e-6)
        cd *= s[..., None]
        wdn = np.minimum(1, wdn)
        coarse = rec(cd, wdn)
        up = cv2.pyrUp(coarse, dstsize=(wd, h))
        wc = np.clip(w, 0, 1)
        out = c + (1 - wc)[..., None] * up
        return out

    return np.clip(rec(c, w), 0, 1)


def highpass(img, sigma):
    return img - cv2.GaussianBlur(img, (0, 0), sigma)


def main(photo_path, mask_path):
    os.makedirs(OUT, exist_ok=True)
    I = np.asarray(Image.open(photo_path).convert('RGB')).astype(np.float32) / 255
    A = np.asarray(Image.open(mask_path).convert('L')).astype(np.float32) / 255
    H, W = A.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    lum = I.mean(2)
    rng = np.random.default_rng(7)

    cat_core = A > 0.03
    cat_fill = cv2.dilate(cat_core.astype(np.uint8), np.ones((25, 25), np.uint8)) > 0

    # ---------- clutter masks ----------
    jacket = (lum < 0.3) & (xx < 195) & (yy > 330) & (yy < 1420) & (A < 0.5)
    jacket = cv2.morphologyEx(jacket.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    jacket = ndimage.binary_fill_holes(jacket)
    lab, n = ndimage.label(jacket)
    if n:
        sizes = ndimage.sum(jacket, lab, range(1, n + 1))
        jacket = lab == (1 + int(np.argmax(sizes)))
    jacket = (cv2.dilate(jacket.astype(np.uint8), np.ones((33, 33), np.uint8)) > 0) & (A < 0.3)
    # the strap and cotton swab poking out above the jacket
    swab = (xx < 135) & (yy > 345) & (yy < 462)
    tray_a = (xx > 1008) & (yy > 228) & (yy < 458)
    tray_b = (xx > 1045) & (yy >= 458) & (yy < 508)
    tray = tray_a | tray_b
    tooth = (xx > 648) & (xx < 972) & (yy > 296) & (yy < 487)
    mirror = yy < 76
    faucet_cols = (xx >= 531) & (xx <= 655)
    mirror &= ~faucet_cols

    # ---------- left side (behind the jacket): parametric counter + sink edge ----------
    # the jacket's soft shadow on the counter below it
    halo = (xx < 270) & (yy > 1135) & (cv2.GaussianBlur(lum, (0, 0), 4) < 0.81) & (A < 0.3)
    halo = cv2.dilate(halo.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    left = jacket | swab | halo
    # counter texture from the clean front counter, rotated so it runs vertically
    tex = highpass(I, 12)[1230:1460, 190:1120]  # away from the front edge so no edge halo leaks in
    tex_v = np.rot90(tex, 1)
    tex_v = np.concatenate([tex_v, tex_v[::-1]], 0)
    th, tw = tex_v.shape[:2]
    reps = int(np.ceil(W / tw)) + 1
    tile = np.concatenate([tex_v if i % 2 == 0 else tex_v[:, ::-1] for i in range(reps)], 1)[:, :W]
    tile = np.concatenate([tile, tile[::-1]], 0)
    tex_left = tile[:H]

    counter_rgb = I[1200:1320, 200:400].reshape(-1, 3).mean(0)
    wall_rgb = I[498:528, 144:152].reshape(-1, 3).mean(0)
    floor_rgb = I[1000:1100, 250:320].reshape(-1, 3).mean(0)

    def rim_x(y):
        return 142.0 - 0.088 * (y - 510.0)

    def front_y(x):
        return 1177.0 - 0.0308 * x

    top_rim = 468.0 + 0.0308 * (850 - xx)  # y of the top rim (tilted with the camera)
    rx = rim_x(yy)
    s = xx - rx  # >0 inside the sink
    # rounded top-left corner
    cr = 38.0
    ccx, ccy = rim_x(np.float32(510)) + cr, 468.0 + 0.0308 * 700 + cr
    in_corner = (yy < ccy) & (xx < ccx)
    dcorner = np.hypot(xx - ccx, yy - ccy) - cr
    s = np.where(in_corner, -dcorner, s)
    inside_top = yy - top_rim
    s = np.minimum(s, np.where(xx > ccx, inside_top, 1e4))
    fy = front_y(xx)
    below_front = yy > fy

    wall_w = 30 + 0.045 * (yy - 510)
    # profile from the counter into the sink
    prof = np.zeros_like(lum)
    col_left = np.zeros_like(I)
    lf_known = ~(left | cat_fill | tray | tooth | mirror)
    lowfreq = push_pull(I, lf_known)
    right_rim = 1068 + 0.15 * (yy - 560)
    sink_zone = (s > -4) & (yy < fy + 4) & (yy > top_rim - 4) & (xx < right_rim + 4)
    faucet_zone = (xx > 515) & (xx < 668) & (yy < 430)
    tray_shadow = (xx > 995) & (yy < 512)
    counter_known = lf_known & ~sink_zone & (yy > 300) & ~faucet_zone & ~tray_shadow
    counter_lf = push_pull(cv2.GaussianBlur(I, (0, 0), 6), counter_known)
    c_counter = counter_lf
    # wall: lit gradient from rim to floor
    t_wall = np.clip(s / np.maximum(wall_w, 1), 0, 1)
    wall_col = (wall_rgb[None, None, :] * (1.08 - 0.28 * t_wall[..., None]))
    edge_hi = np.exp(-((s - 1.5) / 1.6) ** 2)[..., None]
    junction = np.exp(-((s - wall_w) / 2.2) ** 2)[..., None]
    floor_col = lowfreq
    col_left = np.where((s <= 0)[..., None], c_counter, np.where((s < wall_w)[..., None], wall_col, floor_col))
    col_left = col_left + edge_hi * 0.05 - junction * 0.12
    # anti-alias the counter/wall boundary
    aa = smooth(-1.2, 1.2, s)[..., None]
    col_left = c_counter * (1 - aa) + col_left * aa
    # front counter overrides everything below the front edge
    fa = smooth(fy - 1.5, fy + 1.5, yy)[..., None]
    col_left = col_left * (1 - fa) + c_counter * fa
    col_left = col_left - np.exp(-((yy - fy + 2) / 1.5) ** 2)[..., None] * 0.05
    # texture on the counter parts
    counter_part = np.clip(1 - aa[..., 0] + fa[..., 0], 0, 1)[..., None]
    col_left = col_left + tex_left * counter_part * 1.0 + tex_left * (1 - counter_part) * 0.25

    plate = I.copy()
    lm = left.astype(np.float32)
    lm = cv2.GaussianBlur(lm, (0, 0), 1.5)[..., None]
    plate = plate * (1 - lm) + col_left * lm

    # the jacket shaded the floor beside it; lift that shade back up
    shade_zone = (xx > 150) & (xx < 280) & (yy > 780) & (yy < 1172) & ~cat_core
    gain = 1 + 0.22 * smooth(275, 170, xx) * smooth(780, 900, yy) * (yy < front_y(xx) - 2)
    plate = np.where(shade_zone[..., None], np.clip(plate * gain[..., None], 0, 1), plate)

    # ---------- toothpaste / jar region ----------
    # Extend each row from the clean counter just right of the clutter (tilt-corrected), darken
    # toward the faucet to keep its soft shadow, and add marble texture.
    rows = np.arange(H, dtype=np.float32)
    PR = plate[:, 976:992].mean(1)
    fill = plate.copy()
    for x in range(630, 1000):
        yr = rows + 0.0308 * (x - 984)
        for c in range(3):
            fill[:, x, c] = np.interp(yr, rows, PR[:, c])
    shade = 1 - 0.16 * smooth(730, 650, xx) * smooth(340, 420, yy) * (yy < 460)
    fill = np.clip(fill * shade[..., None] + tex_left * 0.9, 0, 1)
    m = cv2.GaussianBlur(tooth.astype(np.float32), (0, 0), 3)[..., None]
    plate = plate * (1 - m) + fill * m

    # ---------- tray ----------
    # upper part: extend each row from just left of the tray (keeps the tilted ledge lines straight)
    ext = plate.copy()
    PT = plate[:, 976:998].mean(1)
    for x in range(995, W):
        yt = rows + 0.0308 * (x - 987)
        for c in range(3):
            ext[:, x, c] = np.interp(yt, rows, PT[:, c])
    ext = np.clip(ext + tex_left, 0, 1)
    m = cv2.GaussianBlur(tray_a.astype(np.float32), (0, 0), 3)[..., None]
    plate = plate * (1 - m) + ext * m
    # lower corner: plain counter
    m = cv2.GaussianBlur(tray_b.astype(np.float32), (0, 0), 3)[..., None]
    plate = plate * (1 - m) + np.clip(counter_lf + tex_left, 0, 1) * m

    # ---------- mirror strip -> plain wall ----------
    wall_row = I[82:96, :].mean(0)  # colour of the ledge just below the mirror
    for y in range(0, 76):
        k = 0.9 + 0.1 * (y / 76)
        plate[y] = np.where(mirror[y][:, None], wall_row * k, plate[y])
    edge = np.exp(-((yy - 76) / 2) ** 2)[..., None] * mirror.astype(np.float32)[..., None]
    plate = plate - edge * 0.04

    # ---------- empty sink under the cat ----------
    # Deep inside the cat's footprint we want clean, bright porcelain rather than an average of the
    # shadowed pixels around her, so fit a smooth brightness model to the unshadowed sink floor and
    # blend from the real surroundings (near the edge) to that model (deep inside).
    big = cv2.dilate(cat_core.astype(np.uint8), np.ones((47, 47), np.uint8)) > 0
    fy_all = front_y(xx)
    in_sink = (xx > rim_x(yy) + wall_w + 4) & (yy > top_rim + 60) & (yy < fy_all - 3) & (xx < 1120)
    floor_px = in_sink & ~big & ~left
    ys, xs = np.nonzero(floor_px)
    cols = plate[ys, xs]
    Xd = np.stack([np.ones_like(xs), xs / W, ys / H, (xs / W) ** 2, (ys / H) ** 2, xs * ys / (W * H)], 1).astype(np.float32)
    keep = np.ones(len(xs), bool)
    for _ in range(4):  # iteratively drop darker (shadowed) pixels
        coef, *_ = np.linalg.lstsq(Xd[keep], cols[keep], rcond=None)
        pred = Xd @ coef
        res = cols.mean(1) - pred.mean(1)
        keep = res > -0.02
    Xa = np.stack([np.ones_like(xx), xx / W, yy / H, (xx / W) ** 2, (yy / H) ** 2, xx * yy / (W * H)], -1)
    model = np.clip(Xa @ coef, 0, 1).astype(np.float32)
    # back wall band and right wall: interpolate along rows so the horizontal structure continues
    band = plate.copy()
    for y in range(440, 560):
        row_m = big[y]
        if row_m.any() and (~row_m).sum() > 10:
            xk = np.nonzero(~row_m)[0]
            for c in range(3):
                band[y, :, c] = np.interp(np.arange(W), xk, plate[y, xk, c])
    dist_in = cv2.distanceTransform(big.astype(np.uint8), cv2.DIST_L2, 5)
    near = push_pull(plate, ~big)
    wdeep = smooth(6, 40, dist_in)[..., None]
    fillv = near * (1 - wdeep) + model * wdeep
    band_zone = smooth(560, 530, yy)[..., None] * (yy > 440)[..., None]
    fillv = fillv * (1 - band_zone) + band * band_zone
    grain = cv2.GaussianBlur(rng.normal(0, 0.007, (H, W)).astype(np.float32), (0, 0), 0.7)[..., None]
    fillv = np.clip(fillv + grain, 0, 1)
    cm = cv2.GaussianBlur(big.astype(np.float32), (0, 0), 3)[..., None]
    plate = plate * (1 - cm) + fillv * cm
    Image.fromarray((np.clip(plate, 0, 1) * 255).astype(np.uint8)).save(os.path.join(OUT, 'plate.jpg'), quality=90)

    # ---------- cat layer ----------
    # background as it was in the photo (jacket included) for colour decontamination
    B = push_pull(I, ~cat_fill)
    a = A[..., None]
    F = (I - (1 - a) * B) / np.maximum(a, 1e-3)
    F = np.clip(F, 0, 1)
    conf = A > 0.6
    Fc = push_pull(np.where(conf[..., None], I, 0), conf)
    wmix = smooth(0.15, 0.6, A)[..., None]
    F = Fc * (1 - wmix) + F * wmix
    x0, y0, x1, y1 = CROP
    rgba = np.concatenate([F, a], 2)[y0:y1, x0:x1]
    Image.fromarray((np.clip(rgba, 0, 1) * 255).astype(np.uint8), 'RGBA').save(
        os.path.join(OUT, 'cat.webp'), quality=92, alpha_quality=100, method=6)

    # ---------- aux maps ----------
    inside = (A > 0.08).astype(np.uint8)
    dist = cv2.distanceTransform(inside, cv2.DIST_L2, 5)
    dist = np.clip(dist / 64.0, 0, 1)

    tail = (A > 0.3) & (xx > 730) & (yy > 600) & (lum < 0.42) & (I.max(2) - I.min(2) < 0.09)
    tail = cv2.morphologyEx(tail.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    lab, n = ndimage.label(tail)
    if n:
        sizes = ndimage.sum(tail, lab, range(1, n + 1))
        tail = lab == (1 + int(np.argmax(sizes)))
    tail = cv2.morphologyEx(tail.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))
    tail = ndimage.binary_fill_holes(tail).astype(np.float32)
    tail = cv2.GaussianBlur(tail, (0, 0), 14)

    # fur direction from the structure tensor, then LIC of noise along it
    g = cv2.GaussianBlur(lum, (0, 0), 1.2)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    Jxx = cv2.GaussianBlur(gx * gx, (0, 0), 9)
    Jyy = cv2.GaussianBlur(gy * gy, (0, 0), 9)
    Jxy = cv2.GaussianBlur(gx * gy, (0, 0), 9)
    ang = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy) + np.pi / 2  # along the hairs, not across
    vx, vy = np.cos(ang), np.sin(ang)
    sub = (slice(y0, y1), slice(x0, x1))
    vx, vy = vx[sub], vy[sub]
    h, w = vx.shape
    noise = rng.random((h, w)).astype(np.float32)
    noise = cv2.GaussianBlur(noise, (0, 0), 1.6)
    noise = (noise - noise.min()) / (noise.max() - noise.min())
    acc = noise.copy()
    cnt = 1
    py0, px0 = np.mgrid[0:h, 0:w].astype(np.float32)
    for sign in (1, -1):
        px, py = px0.copy(), py0.copy()
        dxp, dyp = None, None
        for i in range(18):
            ix = np.clip(px, 0, w - 1).astype(np.int32)
            iy = np.clip(py, 0, h - 1).astype(np.int32)
            dx, dy = vx[iy, ix], vy[iy, ix]
            if dxp is not None:
                flip = (dx * dxp + dy * dyp) < 0
                dx = np.where(flip, -dx, dx)
                dy = np.where(flip, -dy, dy)
            dxp, dyp = dx, dy
            px += sign * dx * 1.2
            py += sign * dy * 1.2
            acc += ndimage.map_coordinates(noise, [py, px], order=1, mode='reflect')
            cnt += 1
    lic = acc / cnt
    lic = (lic - lic.mean()) / (lic.std() * 4) + 0.5
    lic = np.clip(lic, 0, 1)

    # soft contact shadow: blurred matte, half resolution
    sh = cv2.GaussianBlur(A, (0, 0), 11)[sub]
    sh = cv2.resize(sh, (sh.shape[1] // 2, sh.shape[0] // 2), interpolation=cv2.INTER_AREA)
    Image.fromarray((np.clip(sh, 0, 1) * 255).astype(np.uint8), 'L').save(os.path.join(OUT, 'shadow.png'), optimize=True)

    aux = np.stack([dist[sub], tail[sub], lic], 2)
    Image.fromarray((aux * 255).astype(np.uint8), 'RGB').save(os.path.join(OUT, 'aux.png'), optimize=True)
    print('wrote', OUT, 'crop', CROP, 'tail px', int(tail.sum()))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
