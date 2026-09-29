// Character portraits in an animated-series look: clean dark linework, flat
// colors with a single hard-edged cel shadow, real facial anatomy, and white
// lenses on masks. Light comes from the upper left, so shadows fall right.
(function (HC) {
  'use strict';

  const LINE = '#1d1a24';
  const SW = 2.4;
  let uid = 0;

  // Lighten (amt > 0) or darken (amt < 0) a #rrggbb color.
  function shade(hex, amt) {
    const n = parseInt(hex.slice(1), 16);
    const ch = [n >> 16, (n >> 8) & 255, n & 255].map((c) => Math.round(amt < 0 ? c * (1 + amt) : c + (255 - c) * amt));
    return '#' + ch.map((v) => Math.max(0, Math.min(255, v)).toString(16).padStart(2, '0')).join('');
  }
  // Cel shadow: darker and nudged toward violet, like animation shadow passes.
  function shadow(hex) {
    const d = shade(hex, -0.3);
    const a = parseInt(d.slice(1), 16);
    const mix = (c, t) => Math.round(c * 0.85 + t * 0.15);
    const r = mix(a >> 16, 58);
    const g = mix((a >> 8) & 255, 42);
    const b = mix(a & 255, 96);
    return '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('');
  }
  const ink = (fill, w) => 'fill="' + fill + '" stroke="' + LINE + '" stroke-width="' + (w || SW) + '" stroke-linejoin="round" stroke-linecap="round"';
  const flat = (fill) => 'fill="' + fill + '"';
  const line = (w, color) => 'fill="none" stroke="' + (color || LINE) + '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round"';

  // ---------------------------------------------------------------- shared anatomy
  const FACES = [
    { cw: 29, jw: 13, chin: 146 }, // narrow
    { cw: 32, jw: 17, chin: 145 }, // average
    { cw: 35, jw: 22, chin: 144 }, // square
    { cw: 38, jw: 27, chin: 143 }, // heavy (brutes)
  ];
  function headPath(f) {
    const { cw, jw, chin } = f;
    return (
      'M' + (100 - cw) + ' 84 Q' + (100 - cw - 1) + ' 44 100 42 Q' + (100 + cw + 1) + ' 44 ' + (100 + cw) + ' 84 ' +
      'L' + (100 + cw - 2) + ' 104 Q' + (100 + jw + 7) + ' 130 ' + (100 + jw) + ' 137 Q106 ' + chin + ' 100 ' + chin + ' Q94 ' + chin + ' ' + (100 - jw) + ' 137 ' +
      'Q' + (100 - jw - 7) + ' 130 ' + (100 - cw + 2) + ' 104 Z'
    );
  }
  function faceShadow(f) {
    const { cw, jw, chin } = f;
    return (
      'M' + (100 + cw - 7) + ' 66 Q' + (100 + cw) + ' 74 ' + (100 + cw) + ' 84 L' + (100 + cw - 2) + ' 104 Q' + (100 + jw + 7) + ' 130 ' + (100 + jw) + ' 137 ' +
      'Q106 ' + chin + ' 100 ' + chin + ' Q' + (100 + jw) + ' 126 ' + (100 + cw - 11) + ' 106 Q' + (100 + cw - 5) + ' 88 ' + (100 + cw - 7) + ' 66Z'
    );
  }
  function ears(f, skin) {
    const { cw } = f;
    const l = 100 - cw;
    const r = 100 + cw;
    return (
      '<path ' + ink(skin) + ' d="M' + (l + 1) + ' 90 Q' + (l - 9) + ' 86 ' + (l - 8) + ' 99 Q' + (l - 6) + ' 111 ' + (l + 2) + ' 110"/>' +
      '<path ' + ink(shadow(skin)) + ' d="M' + (r - 1) + ' 90 Q' + (r + 9) + ' 86 ' + (r + 8) + ' 99 Q' + (r + 6) + ' 111 ' + (r - 2) + ' 110"/>'
    );
  }
  function neck(skin, thick) {
    const w = thick ? 24 : 17;
    return (
      '<path ' + ink(skin) + ' d="M' + (100 - w) + ' 122 L' + (100 - w - 2) + ' 166 Q100 176 ' + (100 + w + 2) + ' 166 L' + (100 + w) + ' 122Z"/>' +
      '<path ' + flat(shadow(skin)) + ' d="M' + (100 - w + 1) + ' 128 Q100 152 ' + (100 + w - 1) + ' 128 L' + (100 + w + 1) + ' 160 Q100 166 ' + (100 - w) + ' 152Z"/>'
    );
  }
  function eyes(eyeColor, mood) {
    let s = '';
    for (const x of [84, 116]) {
      const d = x < 100 ? -1 : 1;
      s += '<path ' + flat('#fdfbf6') + ' d="M' + (x - 9) + ' 96 Q' + x + ' 89 ' + (x + 9) + ' 95 Q' + x + ' 100 ' + (x - 9) + ' 96Z"/>';
      s += '<circle cx="' + (x + d * 0.5) + '" cy="95" r="3.3" fill="' + eyeColor + '"/><circle cx="' + (x + d * 0.5) + '" cy="95" r="1.5" fill="' + LINE + '"/>';
      s += '<path ' + line(2.8) + ' d="M' + (x - 10) + ' 96 Q' + x + ' 87 ' + (x + 10) + ' 94"/>';
      if (mood === 'angry') s += '<path ' + line(1.3) + ' d="M' + (x - 7) + ' 99 Q' + x + ' 101 ' + (x + 7) + ' 98"/>';
    }
    return s;
  }
  function brows(color, mood) {
    if (mood === 'angry') return '<path ' + line(4.2, color) + ' d="M73 83 L94 90"/><path ' + line(4.2, color) + ' d="M127 83 L106 90"/>';
    if (mood === 'smug') return '<path ' + line(4, color) + ' d="M73 86 Q84 82 94 86"/><path ' + line(4, color) + ' d="M106 82 Q117 76 127 80"/>';
    return '<path ' + line(4, color) + ' d="M73 86 Q84 80 95 85"/><path ' + line(4, color) + ' d="M105 85 Q116 80 127 86"/>';
  }
  function nose(skin) {
    return '<path ' + flat(shadow(skin)) + ' d="M101 98 L106 112 Q103 115 100 114Z"/><path ' + line(1.8) + ' d="M100 96 L96 112 Q100 116 105 112"/>';
  }
  function mouth(skin, mood) {
    const lip = '<path ' + line(1.3, shadow(skin)) + ' d="M95 132 Q100 134 105 132"/>';
    if (mood === 'sneer') return '<path ' + line(2.2) + ' d="M88 127 Q97 123 104 126 Q109 124 113 121"/>' + lip;
    if (mood === 'grin') return '<path ' + ink('#fdfbf6', 2) + ' d="M88 124 Q100 131 112 123 Q100 128 88 124Z"/>' + lip;
    if (mood === 'smug') return '<path ' + line(2.2) + ' d="M90 127 Q101 129 112 122"/>' + lip;
    return '<path ' + line(2.2) + ' d="M90 126 Q100 129 110 125"/>' + lip;
  }

  // ---------------------------------------------------------------- hair
  function hair(style, color, f, back) {
    const { cw } = f;
    const L = 100 - cw;
    const R = 100 + cw;
    const sh = shadow(color);
    const hi = shade(color, 0.35);
    if (back) {
      if (style === 2) return '<path ' + ink(color) + ' d="M' + (L - 7) + ' 152 Q' + (L - 15) + ' 60 100 36 Q' + (R + 15) + ' 60 ' + (R + 7) + ' 152 Q' + (R - 4) + ' 142 ' + (R - 2) + ' 110 L' + (L + 2) + ' 110 Q' + (L + 4) + ' 142 ' + (L - 7) + ' 152Z"/>';
      if (style === 5) return '<circle ' + ink(color) + ' cx="100" cy="34" r="13"/><circle ' + flat(sh) + ' cx="105" cy="37" r="7"/>';
      return '';
    }
    const glint = '<path ' + line(3, hi) + ' d="M82 48 Q94 42 108 45"/>';
    switch (style) {
      case 0:
      case 5:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 84 Q' + (L - 3) + ' 40 100 36 Q' + (R + 3) + ' 40 ' + R + ' 84 Q' + (R - 3) + ' 64 ' + (R - 14) + ' 58 Q112 64 100 60 Q86 64 76 58 Q' + (L + 5) + ' 66 ' + L + ' 84Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 12) + ' 46 Q' + (R + 2) + ' 56 ' + R + ' 82 Q' + (R - 3) + ' 64 ' + (R - 14) + ' 58Z"/>' + glint
        );
      case 1:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 82 Q' + (L - 7) + ' 40 94 30 L102 22 L106 32 L118 28 L116 38 Q' + (R + 8) + ' 44 ' + R + ' 82 Q' + (R - 2) + ' 62 118 56 L112 64 L104 54 Q90 64 80 58 Q' + (L + 4) + ' 64 ' + L + ' 82Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 10) + ' 42 Q' + (R + 4) + ' 56 ' + R + ' 80 Q' + (R - 3) + ' 62 118 56Z"/>' + glint
        );
      case 2:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 92 Q' + (L - 3) + ' 40 100 37 Q' + (R + 3) + ' 40 ' + R + ' 94 Q' + (R - 6) + ' 66 104 56 Q88 72 ' + L + ' 92Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 10) + ' 46 Q' + (R + 2) + ' 60 ' + R + ' 92 Q' + (R - 6) + ' 66 ' + (R - 16) + ' 58Z"/>' + glint
        );
      case 3:
        return '<path ' + line(3, shade(color, 0.5)) + ' d="M84 50 Q96 45 110 48"/>';
      default: {
        // curls
        let s = '';
        const pts = [[L + 2, 72], [L + 6, 56], [L + 16, 44], [88, 38], [100, 35], [112, 38], [R - 16, 44], [R - 6, 56], [R - 2, 72]];
        for (const [x, y] of pts) s += '<circle ' + ink(color) + ' cx="' + x + '" cy="' + y + '" r="12"/>';
        s += '<path ' + flat(color) + ' d="M' + (L + 4) + ' 74 Q100 40 ' + (R - 4) + ' 74 Q100 60 ' + (L + 4) + ' 74Z"/>';
        s += '<circle ' + flat(sh) + ' cx="' + (R - 8) + '" cy="60" r="7"/>';
        return s;
      }
    }
  }

  // ---------------------------------------------------------------- masks
  function mask(kind, suit, trim, f) {
    const { cw } = f;
    const L = 100 - cw;
    const R = 100 + cw;
    const lens = (x, tilt) =>
      '<path ' + ink('#fdfbf6', 2) + ' d="M' + (x - 10) + ' ' + (95 - tilt) + ' Q' + x + ' 87 ' + (x + 10) + ' ' + (95 + tilt) + ' Q' + x + ' 101 ' + (x - 10) + ' ' + (95 - tilt) + 'Z"/>';
    switch (kind) {
      case 0: // domino
        return (
          '<path ' + ink(suit) + ' d="M' + (L + 1) + ' 88 Q84 80 100 88 Q116 80 ' + (R - 1) + ' 88 L' + (R - 4) + ' 103 Q116 107 104 100 L100 104 L96 100 Q84 107 ' + (L + 4) + ' 103Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + (R - 1) + ' 88 L' + (R - 4) + ' 103 Q116 107 108 102 Q' + (R - 8) + ' 96 ' + (R - 1) + ' 88Z"/>' +
          lens(84, 1) + lens(116, -1)
        );
      case 1: // half mask with framed lenses
        return (
          '<path ' + ink(suit) + ' d="M' + L + ' 78 Q100 70 ' + R + ' 78 L' + (R - 1) + ' 102 Q118 108 100 113 Q82 108 ' + (L + 1) + ' 102Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + R + ' 78 L' + (R - 1) + ' 102 Q118 108 104 112 Q' + (R - 10) + ' 96 ' + (R - 4) + ' 78Z"/>' +
          '<ellipse ' + ink(trim, 2) + ' cx="84" cy="94" rx="13" ry="10"/><ellipse ' + ink(trim, 2) + ' cx="116" cy="94" rx="13" ry="10"/>' +
          '<ellipse ' + ink('#fdfbf6', 1.6) + ' cx="84" cy="94" rx="9.5" ry="6.5"/><ellipse ' + ink('#fdfbf6', 1.6) + ' cx="116" cy="94" rx="9.5" ry="6.5"/>' +
          '<path ' + line(2, '#c9d6e3') + ' d="M78 92 Q84 90 88 91"/><path ' + line(2, '#c9d6e3') + ' d="M110 92 Q116 90 120 91"/>'
        );
      case 2: // cowl
        return (
          '<path ' + ink(suit) + ' d="M' + (L - 3) + ' 110 Q' + (L - 5) + ' 42 100 38 Q' + (R + 5) + ' 42 ' + (R + 3) + ' 110 Q' + (R - 6) + ' 112 ' + (R - 12) + ' 118 L112 104 Q100 110 88 104 L' + (L + 12) + ' 118 Q' + (L + 6) + ' 112 ' + (L - 3) + ' 110Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + (R - 8) + ' 46 Q' + (R + 5) + ' 60 ' + (R + 3) + ' 110 Q' + (R - 6) + ' 112 ' + (R - 12) + ' 118 L112 104 Q' + (R - 4) + ' 90 ' + (R - 8) + ' 46Z"/>' +
          '<path ' + ink(trim, 2) + ' d="M' + (L + 4) + ' 58 L' + (L - 2) + ' 30 L' + (L + 16) + ' 48Z"/><path ' + ink(shadow(trim), 2) + ' d="M' + (R - 4) + ' 58 L' + (R + 2) + ' 30 L' + (R - 16) + ' 48Z"/>' +
          lens(84, 2) + lens(116, -2) +
          '<path ' + line(1.6, shade(suit, 0.35)) + ' d="M84 52 Q100 46 112 50"/>'
        );
      default:
        return '';
    }
  }

  // ---------------------------------------------------------------- torso and costume
  function torso(suit, trim, pattern, cape, build) {
    const sw = build ? 8 : 0; // wider for brutes
    const sh = shadow(suit);
    let s = '';
    if (cape) {
      s += '<path ' + ink(shade(trim, -0.15)) + ' d="M' + (14 - sw) + ' 240 Q' + (24 - sw) + ' 168 66 150 L134 150 Q' + (176 + sw) + ' 168 ' + (186 + sw) + ' 240Z"/>';
      s += '<path ' + ink(trim) + ' d="M60 172 Q52 146 76 140 L84 160Z"/><path ' + ink(shadow(trim)) + ' d="M140 172 Q148 146 124 140 L116 160Z"/>';
    }
    s += '<path ' + ink(suit) + ' d="M' + (4 - sw) + ' 240 L' + (9 - sw) + ' 200 Q' + (16 - sw) + ' 176 ' + (50 - sw / 2) + ' 169 L81 159 Q100 170 119 159 L' + (150 + sw / 2) + ' 169 Q' + (184 + sw) + ' 176 ' + (191 + sw) + ' 200 L' + (196 + sw) + ' 240Z"/>';
    s += '<path ' + flat(sh) + ' d="M119 160 L' + (150 + sw / 2) + ' 170 Q' + (184 + sw) + ' 177 ' + (190 + sw) + ' 200 L' + (194 + sw) + ' 238 L146 238 Q150 206 124 172Z"/>';
    switch (pattern) {
      case 0: // shoulder yokes
        s += '<path ' + ink(trim, 2) + ' d="M' + (9 - sw) + ' 200 Q' + (16 - sw) + ' 176 ' + (50 - sw / 2) + ' 169 L72 163 Q60 188 ' + (24 - sw) + ' 208Z"/>';
        s += '<path ' + ink(shadow(trim), 2) + ' d="M' + (191 + sw) + ' 200 Q' + (184 + sw) + ' 176 ' + (150 + sw / 2) + ' 169 L128 163 Q140 188 ' + (176 + sw) + ' 208Z"/>';
        break;
      case 1: // chest V
        s += '<path ' + ink(trim, 2) + ' d="M78 160 L100 200 L122 160 L113 158 L100 184 L87 158Z"/>';
        break;
      case 2: // sash
        s += '<path ' + ink(trim, 2) + ' d="M52 170 L68 166 L150 240 L128 240Z"/><path ' + flat(shadow(trim)) + ' d="M118 214 L150 240 L138 240 L112 216Z"/>';
        break;
      default: // side panels
        s += '<path ' + ink(trim, 2) + ' d="M' + (9 - sw) + ' 206 Q' + (20 - sw) + ' 214 30 240 L' + (4 - sw) + ' 240Z"/><path ' + ink(shadow(trim), 2) + ' d="M' + (191 + sw) + ' 206 Q' + (180 + sw) + ' 214 170 240 L' + (196 + sw) + ' 240Z"/>';
    }
    s += '<path ' + line(1.6, sh) + ' d="M58 206 Q77 214 96 208"/><path ' + line(1.6, sh) + ' d="M104 208 Q123 214 142 206"/>';
    s += '<path ' + line(2.4) + ' d="M81 159 Q100 172 119 159"/>';
    return s;
  }

  function emblem(kind, color, initial) {
    const st = ink(color, 2);
    const sh = flat(shadow(color));
    switch (kind) {
      case 0: return '<polygon ' + st + ' points="100,194 106,206 119,207 109,215 113,228 100,220 87,228 91,215 81,207 94,206"/>';
      case 1: return '<polygon ' + st + ' points="104,192 88,213 98,213 94,230 113,207 102,207 109,192"/>';
      case 2:
        return '<circle ' + st + ' cx="100" cy="212" r="16"/><path ' + sh + ' d="M108 199 A16 16 0 0 1 108 225 Q114 212 108 199Z"/>' +
          '<text x="100" y="219" text-anchor="middle" font-family="Bangers, Impact, sans-serif" font-size="20" fill="' + LINE + '">' + initial + '</text>';
      case 3: return '<polygon ' + st + ' points="100,192 116,212 100,232 84,212"/><polygon ' + sh + ' points="100,192 116,212 100,232 104,212"/>';
      case 4: return '<path ' + st + ' d="M76 200 L94 206 L100 196 L106 206 L124 200 L112 214 L100 232 L88 214Z"/><path ' + sh + ' d="M100 196 L106 206 L124 200 L112 214 L100 232Z"/>';
      default: return '<path ' + st + ' d="M80 200 L100 214 L120 200 L120 212 L100 228 L80 212Z"/>';
    }
  }

  function frame(id, bg, inner, opts) {
    const glow = shade(bg, 0.22);
    return (
      '<svg class="' + (opts.cls || 'portrait') + '" viewBox="0 0 200 240" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' + (opts.label || 'portrait') + '"' +
      (opts.gray ? ' style="filter:grayscale(1) contrast(1.1)"' : '') + '>' +
      (opts.noBg ? '' : '<rect width="200" height="240" fill="' + bg + '"/><circle cx="100" cy="104" r="92" fill="' + glow + '"/><path d="M0 240 L0 196 Q100 176 200 196 L200 240Z" fill="' + shade(bg, -0.18) + '"/>') +
      inner +
      '</svg>'
    );
  }

  // ---------------------------------------------------------------- heroes
  // costume: {suit, trim, skin, hair, hairStyle, emblem, mask, face?, pattern?, cape?, eyes?}
  function hero(c, opts) {
    opts = opts || {};
    const id = 'p' + uid++;
    const h = HC.hashString(JSON.stringify([c.suit, c.trim, c.skin, c.hair, c.hairStyle, c.emblem, c.mask]));
    const face = FACES[c.face != null ? c.face : h % 3];
    const pattern = c.pattern != null ? c.pattern : (h >> 3) % 4;
    const cape = c.cape != null ? c.cape : ((h >> 6) & 1) === 1;
    const eyeColor = c.eyes || ['#5a3a1e', '#2f6f9f', '#3f7a4a', '#6b4a2a'][(h >> 8) % 4];
    const hairStyle = c.hairStyle % 6;
    const initial = (opts.initial || 'H').charAt(0).toUpperCase();
    const maskKind = c.mask % 4;
    let g = '';
    g += torso(c.suit, c.trim, pattern, cape, false);
    g += emblem(c.emblem % 6, c.trim, initial);
    g += neck(c.skin, false);
    if (maskKind !== 2) g += hair(hairStyle, c.hair, face, true);
    g += ears(face, c.skin);
    g += '<path ' + ink(c.skin) + ' d="' + headPath(face) + '"/>';
    g += '<path ' + flat(shadow(c.skin)) + ' d="' + faceShadow(face) + '"/>';
    if (maskKind === 3) g += eyes(eyeColor) + brows(c.hair);
    else if (maskKind !== 2) g += brows(c.hair);
    g += nose(c.skin) + mouth(c.skin, opts.mood || 'calm');
    g += mask(maskKind, c.suit, c.trim, face);
    if (maskKind !== 2) g += hair(hairStyle, c.hair, face, false);
    return frame(id, opts.bg || shade(c.trim, -0.05), g, opts);
  }

  // ---------------------------------------------------------------- villains
  const V_SUITS = ['#5b2a86', '#2a6b3f', '#23222b', '#7c1d2a', '#2f3a78', '#5e4a2a'];
  const V_ACCENTS = ['#ffd21f', '#8fe0f0', '#ff4a3d', '#7dff6a', '#ff8ad8'];
  const HUMAN = ['#f2c7a5', '#e0a878', '#c68652', '#8d5a36', '#5e3a22'];
  const EXOTIC = ['#8fbf6a', '#9aa3ad', '#6fb3b8', '#c07ad0', '#e2874a'];

  function villain(v, opts) {
    opts = opts || {};
    const id = 'v' + uid++;
    const rng = HC.rngFromString('villain:' + (v.id || v.name));
    const suit = rng.pick(V_SUITS);
    const accent = rng.pick(V_ACCENTS);
    const style = v.style || 'brute';
    const hairC = rng.pick(['#16120f', '#e8e2d4', '#8a1c2b', '#3a2a1a', '#c9a14a']);
    let g = '';
    if (style === 'brute') {
      const skin = rng.chance(0.5) ? rng.pick(EXOTIC) : rng.pick(HUMAN);
      const f = FACES[3];
      g += '<path ' + ink(skin) + ' d="M-10 240 L-4 196 Q6 168 52 160 L76 152 Q100 164 124 152 L148 160 Q194 168 204 196 L210 240Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M124 152 L148 160 Q194 168 204 196 L208 238 L150 238 Q156 200 128 166Z"/>';
      g += '<path ' + ink(suit) + ' d="M40 240 L46 186 L66 170 Q100 196 134 170 L154 186 L160 240Z"/><path ' + flat(shadow(suit)) + ' d="M120 182 L134 170 L154 186 L160 240 L130 240Z"/>';
      g += '<path ' + line(2, shadow(skin)) + ' d="M30 200 Q40 190 52 196"/><path ' + line(2, shadow(skin)) + ' d="M170 200 Q160 190 148 196"/>';
      g += neck(skin, true) + ears(f, skin);
      g += '<path ' + ink(skin) + ' d="' + headPath(f) + '"/><path ' + flat(shadow(skin)) + ' d="' + faceShadow(f) + '"/>';
      g += '<path ' + ink(shade(skin, -0.12), 2) + ' d="M66 86 Q100 74 134 86 L130 92 Q100 84 70 92Z"/>';
      g += eyes(accent, 'angry') + brows(LINE, 'angry') + nose(skin) + mouth(skin, 'sneer');
      g += '<path ' + line(2, shadow(skin)) + ' d="M118 104 L128 124"/><path ' + line(1.4, shadow(skin)) + ' d="M120 110 L126 108 M122 116 L128 114"/>';
      if (rng.chance(0.5)) g += hair(3, hairC, f, false);
    } else if (style === 'tech') {
      const metal = rng.pick(['#9aa7b8', '#b08a3e', '#6f7c8c', '#c2c8cf']);
      g += torso(metal, suit, 0, false, false);
      g += '<circle ' + ink(accent, 2) + ' cx="100" cy="212" r="13"/><circle ' + flat('#fdfbf6') + ' cx="97" cy="209" r="4"/>';
      g += '<path ' + line(1.6, shadow(metal)) + ' d="M40 214 L62 206 M160 214 L138 206 M70 232 L130 232"/>';
      g += neck(shade(metal, -0.2), true);
      g += '<path ' + ink(metal) + ' d="M60 120 Q56 40 100 36 Q144 40 140 120 Q132 144 100 148 Q68 144 60 120Z"/>';
      g += '<path ' + flat(shadow(metal)) + ' d="M124 44 Q142 60 140 120 Q132 144 104 148 Q128 118 124 44Z"/>';
      g += '<path ' + ink(LINE, 2) + ' d="M66 86 Q100 78 134 86 L132 104 Q100 98 68 104Z"/>';
      g += '<path ' + flat(accent) + ' d="M72 90 Q100 83 128 90 L127 98 Q100 93 73 98Z"/><path ' + line(2, shade(accent, 0.6)) + ' d="M78 90 L96 88"/>';
      g += '<path ' + line(1.8) + ' d="M100 36 L100 78 M82 118 L118 118 M86 126 L114 126 M90 134 L110 134"/>';
      g += '<path ' + ink(accent, 2) + ' d="M100 36 L100 20"/><circle ' + ink(accent, 2) + ' cx="100" cy="18" r="4"/>';
    } else if (style === 'mystic') {
      const skin = rng.pick(['#d9d3c6', '#b8a99a', '#8fa3a8']);
      const f = FACES[0];
      g += '<path ' + ink(suit) + ' d="M-4 240 L4 196 Q16 168 60 160 L100 176 L140 160 Q184 168 196 196 L204 240Z"/>';
      g += '<path ' + flat(shadow(suit)) + ' d="M110 170 L140 160 Q184 168 196 196 L202 238 L150 238 Q146 200 118 176Z"/>';
      g += '<path ' + ink(accent, 2) + ' d="M100 190 L112 206 L100 226 L88 206Z"/><path ' + line(1.6) + ' d="M100 176 L100 190"/>';
      g += '<path ' + ink(suit) + ' d="M50 170 Q40 70 100 30 Q160 70 150 170 Q130 150 124 120 Q100 128 76 120 Q70 150 50 170Z"/>';
      g += '<path ' + flat(shadow(suit)) + ' d="M112 40 Q160 70 150 170 Q134 154 128 120 Q132 76 112 40Z"/>';
      g += '<path ' + ink(shade(skin, -0.45)) + ' d="' + headPath(f) + '"/>';
      g += '<path ' + flat(skin) + ' d="M78 114 Q100 108 122 114 L118 132 Q106 145 100 145 Q94 145 82 132Z"/>';
      g += '<path ' + ink(suit) + ' d="M66 110 Q66 50 100 44 Q134 50 134 110 Q120 76 100 74 Q80 76 66 110Z"/>';
      g += '<ellipse ' + flat(accent) + ' cx="86" cy="98" rx="7" ry="3"/><ellipse ' + flat(accent) + ' cx="114" cy="98" rx="7" ry="3"/>';
      g += '<path ' + line(1.6, accent) + ' d="M86 88 L86 80 M114 88 L114 80"/>';
      g += mouth(skin, 'smug');
    } else if (style === 'mastermind') {
      const skin = rng.pick(HUMAN);
      const f = FACES[1];
      g += '<path ' + ink('#23222b') + ' d="M4 240 L9 200 Q16 176 50 169 L81 159 L100 200 L119 159 L150 169 Q184 176 191 200 L196 240Z"/>';
      g += '<path ' + flat(shadow('#23222b')) + ' d="M119 160 L150 170 Q184 177 190 200 L194 238 L146 238 Q150 206 124 172Z"/>';
      g += '<path ' + ink('#fdfbf6', 2) + ' d="M81 159 L100 200 L119 159 Q100 168 81 159Z"/>';
      g += '<path ' + ink(accent, 2) + ' d="M96 170 L104 170 L108 200 L100 212 L92 200Z"/>';
      g += '<path ' + ink(suit, 2) + ' d="M81 159 L66 176 L90 214Z"/><path ' + ink(shadow(suit), 2) + ' d="M119 159 L134 176 L110 214Z"/>';
      g += neck(skin, false) + ears(f, skin);
      g += '<path ' + ink(skin) + ' d="' + headPath(f) + '"/><path ' + flat(shadow(skin)) + ' d="' + faceShadow(f) + '"/>';
      g += eyes('#3a2a1a') + brows(hairC, 'smug') + nose(skin) + mouth(skin, 'smug');
      g += '<path ' + ink(hairC, 2) + ' d="M92 134 Q100 150 108 134 Q100 140 92 134Z"/>';
      g += '<circle ' + line(2.4, '#c9a14a') + ' cx="116" cy="95" r="11"/><path ' + line(1.4, '#c9a14a') + ' d="M127 98 Q134 130 128 160"/>';
      g += '<path ' + ink(hairC) + ' d="M' + (100 - f.cw) + ' 80 Q' + (100 - f.cw - 2) + ' 38 100 36 Q' + (100 + f.cw + 4) + ' 38 ' + (100 + f.cw) + ' 80 Q' + (100 + f.cw - 6) + ' 56 100 54 Q80 54 ' + (100 - f.cw) + ' 80Z"/>';
      g += '<path ' + line(2, shade(hairC, 0.4)) + ' d="M78 50 Q96 42 118 46 M80 58 Q98 50 120 54"/>';
    } else {
      // monster
      const skin = rng.pick(EXOTIC);
      g += '<path ' + ink(skin) + ' d="M-6 240 L0 196 Q10 168 56 160 L80 150 Q100 160 120 150 L144 160 Q190 168 200 196 L206 240Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M120 150 L144 160 Q190 168 200 196 L204 238 L150 238 Q156 200 126 164Z"/>';
      g += '<path ' + ink(suit, 2) + ' d="M50 170 Q100 150 150 170 L140 196 Q100 180 60 196Z"/>';
      g += '<path ' + ink(skin) + ' d="M58 110 Q50 40 100 30 Q150 40 142 110 Q140 150 100 160 Q60 150 58 110Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M118 36 Q150 46 142 110 Q140 150 104 160 Q134 120 118 36Z"/>';
      g += '<path ' + ink(accent, 2) + ' d="M62 70 L40 40 L76 56Z"/><path ' + ink(shadow(accent), 2) + ' d="M138 70 L160 40 L124 56Z"/>';
      if (rng.chance(0.5)) {
        g += '<ellipse ' + ink('#fdfbf6') + ' cx="100" cy="86" rx="20" ry="15"/><circle cx="100" cy="87" r="8" fill="' + accent + '"/><circle cx="100" cy="87" r="3.5" fill="' + LINE + '"/>';
        g += '<path ' + line(3) + ' d="M78 76 Q100 62 122 76"/>';
      } else {
        g += '<path ' + ink(accent, 2) + ' d="M72 84 L94 92 L92 100 L74 94Z"/><path ' + ink(accent, 2) + ' d="M128 84 L106 92 L108 100 L126 94Z"/>';
      }
      g += '<path ' + ink('#3a1520', 2) + ' d="M74 122 Q100 112 126 122 Q118 142 100 144 Q82 142 74 122Z"/>';
      g += '<path ' + ink('#fdfbf6', 1.4) + ' d="M78 122 L83 132 L88 120 L93 131 L98 118 L103 131 L108 118 L113 131 L118 120 L122 128 Q100 116 78 122Z"/>';
      g += '<path ' + line(1.6, shadow(skin)) + ' d="M70 104 Q76 110 72 116 M130 104 Q124 110 128 116"/>';
    }
    return frame(id, opts.bg || rng.pick(['#3b2458', '#2a3346', '#3a1e24', '#1f3a33', '#2e2440']), g, opts);
  }

  HC.art = Object.assign(HC.art || {}, { hero, villain, shade });
})((globalThis.HC = globalThis.HC || {}));
