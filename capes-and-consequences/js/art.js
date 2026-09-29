// Procedural comic art as inline SVG: scene backdrops behind each panel.
// Character portraits live in portraits.js.
(function (HC) {
  'use strict';

  const INK = '#16120f';
  let uid = 0;

  function halftone(id, color, dot, size) {
    return (
      '<pattern id="' + id + '" width="' + size + '" height="' + size + '" patternUnits="userSpaceOnUse">' +
      '<circle cx="' + size / 2 + '" cy="' + size / 2 + '" r="' + dot + '" fill="' + color + '"/></pattern>'
    );
  }


  function scene(kind, run, cur) {
    const id = 'sc' + uid++;
    const W = 400;
    const H = 260;
    const sky = (h) => {
      let s = '';
      const rng = HC.rngFromString('sky:' + (cur ? cur.id : kind) + h);
      let x = -10;
      while (x < W) {
        const w = rng.int(28, 60);
        const bh = rng.int(50, 140);
        s += '<rect x="' + x + '" y="' + (H - bh) + '" width="' + w + '" height="' + bh + '" fill="' + INK + '"/>';
        for (let wy = H - bh + 10; wy < H - 10; wy += 16) {
          for (let wx = x + 7; wx < x + w - 8; wx += 12) if (rng.chance(0.35)) s += '<rect x="' + wx + '" y="' + wy + '" width="5" height="7" fill="#ffd21f" opacity=".85"/>';
        }
        x += w + rng.int(-4, 4);
      }
      return s;
    };
    let g = '';
    switch (kind) {
      case 'city':
        g = sky(0);
        break;
      case 'fire':
        g = sky(1) + '<path d="M40 260 Q60 150 90 200 Q100 110 140 190 Q170 90 200 180 Q230 120 250 200 Q280 140 300 260Z" fill="#e4222b" stroke="' + INK + '" stroke-width="4"/><path d="M90 260 Q110 190 130 220 Q150 160 180 220 Q200 180 220 260Z" fill="#ffd21f" stroke="' + INK + '" stroke-width="3"/>';
        break;
      case 'crowd': {
        const rng = HC.rngFromString('crowd' + (cur ? cur.id : ''));
        g = sky(2);
        for (let x = -10; x < W; x += 26) {
          const y = 210 + rng.int(-10, 10);
          g += '<circle cx="' + x + '" cy="' + y + '" r="14" fill="' + INK + '"/><rect x="' + (x - 18) + '" y="' + (y + 10) + '" width="36" height="60" rx="14" fill="' + INK + '"/>';
        }
        break;
      }
      case 'home':
        g = '<rect x="60" y="30" width="170" height="150" fill="#1a2a55" stroke="' + INK + '" stroke-width="8"/><path d="M145 30 V180 M60 105 H230" stroke="' + INK + '" stroke-width="6"/><circle cx="195" cy="65" r="16" fill="#ffd21f"/>' +
          '<path d="M300 260 L300 150 M280 150 L320 150 L310 120 L290 120Z" stroke="' + INK + '" stroke-width="6" fill="#ffd21f"/>';
        break;
      case 'press':
        g = '<g stroke="' + INK + '" stroke-width="5">' +
          [140, 200, 260].map((x, i) => '<line x1="' + x + '" y1="260" x2="' + (180 + (i - 1) * 14) + '" y2="150"/><rect x="' + (170 + (i - 1) * 14) + '" y="130" width="20" height="30" rx="8" fill="' + ['#e4222b', '#1a9fd8', '#ffd21f'][i] + '"/>').join('') +
          '</g><path d="M40 40 l14 30 l30 -10 l-18 26 l24 20 l-32 0 l-4 32 l-16 -28 l-28 14 l10 -30 l-26 -16 l32 -6z" fill="#fff" stroke="' + INK + '" stroke-width="3"/>';
        break;
      case 'hospital':
        g = '<rect x="150" y="40" width="100" height="100" fill="#fff" stroke="' + INK + '" stroke-width="6"/><path d="M185 60 h30 v25 h25 v30 h-25 v25 h-30 v-25 h-25 v-30 h25z" fill="#e4222b" stroke="' + INK + '" stroke-width="4"/>' +
          '<path d="M30 250 L30 200 L370 200 L370 250" fill="none" stroke="' + INK + '" stroke-width="8"/><rect x="30" y="180" width="200" height="22" fill="#fff" stroke="' + INK + '" stroke-width="5"/>';
        break;
      case 'money':
        g = '<text x="200" y="210" text-anchor="middle" font-family="Bangers, Impact, sans-serif" font-size="210" fill="#2fae4d" stroke="' + INK + '" stroke-width="6" paint-order="stroke">$</text>';
        break;
      default:
        g = '';
    }
    return (
      '<svg class="scene-art" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMax slice" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">' +
      '<defs>' + halftone(id, '#ffffff40', 2.4, 9) + '</defs>' +
      '<rect width="' + W + '" height="' + H + '" fill="url(#' + id + ')"/>' +
      '<g opacity=".95">' + g + '</g></svg>'
    );
  }

  HC.art = Object.assign(HC.art || {}, { scene, halftone, INK });
})((globalThis.HC = globalThis.HC || {}));
