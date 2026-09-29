// Procedural comic art as inline SVG: hero and villain busts, scene
// backdrops. Thick black keylines and halftone dots, never gradients.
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

  function emblem(kind, color, initial) {
    const s = 'fill="' + color + '" stroke="' + INK + '" stroke-width="3" stroke-linejoin="round"';
    switch (kind) {
      case 0: return '<polygon ' + s + ' points="100,168 108,186 128,187 112,199 118,218 100,207 82,218 88,199 72,187 92,186"/>';
      case 1: return '<polygon ' + s + ' points="106,166 84,196 98,196 92,222 118,188 103,188 112,166"/>';
      case 2: return '<circle ' + s + ' cx="100" cy="194" r="22"/><text x="100" y="204" text-anchor="middle" font-family="Bangers, Impact, sans-serif" font-size="28" fill="' + INK + '">' + initial + '</text>';
      case 3: return '<polygon ' + s + ' points="100,166 124,194 100,222 76,194"/>';
      case 4: return '<path ' + s + ' d="M74 190 q13 -16 26 0 t26 0 v14 q-13 -16 -26 0 t-26 0z"/>';
      default: return '<polygon ' + s + ' points="72,176 100,196 128,176 128,192 100,214 72,192"/>';
    }
  }

  function hair(style, color) {
    const s = 'fill="' + color + '" stroke="' + INK + '" stroke-width="4" stroke-linejoin="round"';
    switch (style) {
      case 0: return '<path ' + s + ' d="M62 88 q0 -44 40 -46 q40 2 38 46 q-8 -18 -20 -22 q-14 10 -40 6 q-12 4 -18 16z"/>';
      case 1: return '<path ' + s + ' d="M60 92 q-4 -52 46 -52 q34 2 36 40 q-24 -22 -56 -8 q-18 6 -26 20z"/>';
      case 2: return '<path ' + s + ' d="M58 120 q-10 -80 44 -80 q54 0 42 80 q-6 -30 -10 -44 q-30 -16 -64 0 q-6 14 -12 44z"/>';
      default: return '';
    }
  }

  // costume: {suit, trim, skin, hair, hairStyle, emblem, mask}
  function hero(costume, opts) {
    opts = opts || {};
    const id = 'ht' + uid++;
    const c = costume;
    const initial = (opts.initial || 'H').charAt(0).toUpperCase();
    const bg = opts.bg || c.trim;
    let head = '';
    // cape collar behind shoulders
    head += '<path d="M40 240 L52 150 Q100 128 148 150 L160 240Z" fill="' + c.trim + '" stroke="' + INK + '" stroke-width="5" stroke-linejoin="round"/>';
    // torso
    head += '<path d="M30 240 Q34 168 70 154 L100 162 L130 154 Q166 168 170 240Z" fill="' + c.suit + '" stroke="' + INK + '" stroke-width="5" stroke-linejoin="round"/>';
    head += '<path d="M56 186 Q60 168 70 162" fill="none" stroke="' + INK + '" stroke-width="3"/><path d="M144 186 Q140 168 130 162" fill="none" stroke="' + INK + '" stroke-width="3"/>';
    head += emblem(c.emblem, c.trim, initial);
    // neck + head
    head += '<path d="M86 132 L86 160 Q100 168 114 160 L114 132Z" fill="' + c.skin + '" stroke="' + INK + '" stroke-width="4"/>';
    if (c.mask === 1) {
      // full cowl
      head += '<path d="M60 96 Q58 40 100 38 Q142 40 140 96 Q142 132 118 146 Q100 154 82 146 Q58 132 60 96Z" fill="' + c.suit + '" stroke="' + INK + '" stroke-width="5"/>';
      head += '<path d="M76 110 Q100 100 124 110 Q124 140 100 146 Q76 140 76 110Z" fill="' + c.skin + '" stroke="' + INK + '" stroke-width="3"/>';
      head += '<path d="M68 52 L62 26 L80 44Z M132 52 L138 26 L120 44Z" fill="' + c.suit + '" stroke="' + INK + '" stroke-width="4" stroke-linejoin="round"/>';
      head += '<path d="M76 92 L94 94 L92 100 L78 98Z M124 92 L106 94 L108 100 L122 98Z" fill="#fff" stroke="' + INK + '" stroke-width="2.5"/>';
    } else {
      head += '<ellipse cx="100" cy="96" rx="40" ry="50" fill="' + c.skin + '" stroke="' + INK + '" stroke-width="5"/>';
      head += hair(c.hairStyle, c.hair);
      // shading dots on one cheek
      head += '<path d="M126 90 Q138 110 126 132 Q118 140 108 144 Q128 120 126 90Z" fill="url(#' + id + 'd)" opacity=".6"/>';
      if (c.mask === 2) {
        head += '<path d="M56 84 L144 84 L140 104 L60 104Z" fill="' + c.trim + '" stroke="' + INK + '" stroke-width="4" stroke-linejoin="round"/>';
        head += '<path d="M66 90 L134 90" stroke="#fff" stroke-width="4" opacity=".7"/>';
      } else {
        head += '<path d="M58 88 Q100 72 142 88 L138 106 Q120 100 100 108 Q80 100 62 106Z" fill="' + c.suit + '" stroke="' + INK + '" stroke-width="4" stroke-linejoin="round"/>';
        head += '<path d="M72 92 L92 94 L90 101 L74 99Z M128 92 L108 94 L110 101 L126 99Z" fill="#fff" stroke="' + INK + '" stroke-width="2.5"/>';
      }
    }
    // jaw and grin
    head += '<path d="M88 128 Q100 136 114 126" fill="none" stroke="' + INK + '" stroke-width="3.5" stroke-linecap="round"/>';
    return wrap(id, bg, head, opts);
  }

  const VILLAIN_SUITS = ['#6d2ea3', '#2fae4d', '#16120f', '#8a1c2b', '#3a3f7a'];
  function villain(v, opts) {
    opts = opts || {};
    const id = 'vl' + uid++;
    const rng = HC.rngFromString('villain:' + (v.id || v.name));
    const suit = rng.pick(VILLAIN_SUITS);
    const accent = rng.pick(['#ffd21f', '#8fe0f0', '#e4222b', '#2fae4d']);
    const style = v.style || 'brute';
    let g = '';
    g += '<path d="M24 240 Q28 160 72 148 L100 158 L128 148 Q172 160 176 240Z" fill="' + suit + '" stroke="' + INK + '" stroke-width="5" stroke-linejoin="round"/>';
    g += '<path d="M66 150 L100 206 L134 150" fill="none" stroke="' + accent + '" stroke-width="7"/><path d="M66 150 L100 206 L134 150" fill="none" stroke="' + INK + '" stroke-width="2"/>';
    if (style === 'mystic') {
      g += '<path d="M48 150 Q46 34 100 26 Q154 34 152 150 Q130 120 100 120 Q70 120 48 150Z" fill="' + suit + '" stroke="' + INK + '" stroke-width="5"/>';
      g += '<path d="M70 132 Q70 70 100 68 Q130 70 130 132 Q100 146 70 132Z" fill="' + INK + '"/>';
    } else if (style === 'tech') {
      g += '<rect x="60" y="44" width="80" height="100" rx="18" fill="#8a96a8" stroke="' + INK + '" stroke-width="5"/>';
      g += '<rect x="68" y="80" width="64" height="22" rx="6" fill="' + INK + '"/>';
      g += '<path d="M100 44 L100 20 M100 20 m-6 0 a6 6 0 1 0 12 0 a6 6 0 1 0 -12 0" stroke="' + INK + '" stroke-width="4" fill="' + accent + '"/>';
    } else if (style === 'monster') {
      g += '<path d="M50 150 Q40 60 100 44 Q160 60 150 150 Q100 170 50 150Z" fill="' + suit + '" stroke="' + INK + '" stroke-width="5"/>';
      g += '<path d="M70 124 L78 138 L86 124 L94 138 L102 124 L110 138 L118 124 L126 138 L132 124" fill="#fff" stroke="' + INK + '" stroke-width="3" stroke-linejoin="round"/>';
      g += '<path d="M62 60 L48 22 L78 50 Z M138 60 L152 22 L122 50Z" fill="' + accent + '" stroke="' + INK + '" stroke-width="4" stroke-linejoin="round"/>';
    } else {
      g += '<ellipse cx="100" cy="96" rx="42" ry="52" fill="' + suit + '" stroke="' + INK + '" stroke-width="5"/>';
      g += '<path d="M60 70 Q100 40 140 70" fill="none" stroke="' + accent + '" stroke-width="6"/>';
      if (style === 'mastermind') g += '<path d="M54 56 L146 56 L136 30 L64 30Z" fill="' + INK + '" stroke="' + INK + '" stroke-width="4"/><rect x="40" y="52" width="120" height="10" rx="4" fill="' + INK + '"/>';
      g += '<path d="M78 128 Q100 116 122 128" fill="none" stroke="' + INK + '" stroke-width="4" stroke-linecap="round"/>';
    }
    // glowing eyes
    g += '<path d="M72 86 L94 94 L92 102 L74 96Z M128 86 L106 94 L108 102 L126 96Z" fill="' + accent + '" stroke="' + INK + '" stroke-width="3" stroke-linejoin="round"/>';
    return wrap(id, opts.bg || '#6d2ea3', g, opts);
  }

  function wrap(id, bg, inner, opts) {
    const dots = opts.gray ? '#00000033' : '#ffffff55';
    return (
      '<svg class="' + (opts.cls || 'portrait') + '" viewBox="0 0 200 240" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' + (opts.label || 'portrait') + '"' + (opts.gray ? ' style="filter:grayscale(1) contrast(1.15)"' : '') + '>' +
      '<defs>' + halftone(id + 'b', dots, 3.2, 10) + halftone(id + 'd', INK, 1.6, 6) + '</defs>' +
      (opts.noBg ? '' : '<rect width="200" height="240" fill="' + bg + '"/><rect width="200" height="240" fill="url(#' + id + 'b)"/>') +
      inner +
      '</svg>'
    );
  }

  // Scene backdrops behind the event text.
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

  HC.art = { hero, villain, scene, INK };
})((globalThis.HC = globalThis.HC || {}));
