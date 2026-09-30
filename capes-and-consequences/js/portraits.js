// Character portraits in an animated-series look: clean dark linework, flat
// colors with a single hard-edged cel shadow, real facial anatomy, and white
// lenses on masks. Light comes from the upper left, so shadows fall right.
//
// hero(costume, { wear }) ages the hero: gray hair, wrinkles, scars from real
// injuries, a cracked lens after a near-death, and costume redesigns by era.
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
  function mix(a, b, t) {
    const x = parseInt(a.slice(1), 16);
    const y = parseInt(b.slice(1), 16);
    const c = [16, 8, 0].map((sh) => Math.round(((x >> sh) & 255) * (1 - t) + ((y >> sh) & 255) * t));
    return '#' + c.map((v) => v.toString(16).padStart(2, '0')).join('');
  }
  // Cel shadow: darker and nudged toward violet, like an animation shadow pass.
  const shadow = (hex) => mix(shade(hex, -0.3), '#3a2a60', 0.15);
  const deep = (hex) => mix(shade(hex, -0.5), '#2a1a48', 0.2);
  const ink = (fill, w) => 'fill="' + fill + '" stroke="' + LINE + '" stroke-width="' + (w || SW) + '" stroke-linejoin="round" stroke-linecap="round"';
  const flat = (fill, op) => 'fill="' + fill + '"' + (op != null ? ' opacity="' + op + '"' : '');
  const line = (w, color, op) => 'fill="none" stroke="' + (color || LINE) + '" stroke-width="' + w + '" stroke-linecap="round" stroke-linejoin="round"' + (op != null ? ' opacity="' + op + '"' : '');

  // ---------------------------------------------------------------- anatomy
  // Face shapes. cw: cheek half-width, jw: jaw half-width, chin: chin y,
  // top: crown y, cy: where the cheek turns into the jaw, jy: jaw corner y,
  // sq: how rounded the jaw corner is, cx: chin half-width, co: cheekbone flare.
  const FACE_BASE = { top: 42, cy: 104, jy: 137, sq: 7, cx: 6, co: 0 };
  const FACES = [
    { cw: 29, jw: 13, chin: 146 }, // narrow oval
    { cw: 32, jw: 17, chin: 145 }, // oval
    { cw: 35, jw: 22, chin: 144 }, // strong
    { cw: 38, jw: 27, chin: 143 }, // broad
    { cw: 37, jw: 24, chin: 141, jy: 132, sq: 12, cx: 10, cy: 106 }, // round
    { cw: 35, jw: 29, chin: 141, jy: 138, sq: 3, cx: 14, cy: 108 }, // square
    { cw: 30, jw: 17, chin: 152, top: 38, jy: 142, sq: 7 }, // long
    { cw: 38, jw: 12, chin: 147, jy: 134, sq: 10, cx: 4, cy: 100 }, // heart
    { cw: 33, jw: 15, chin: 146, cy: 100, co: 4 }, // diamond
    { cw: 31, jw: 30, chin: 142, jy: 138, sq: 5, cx: 12, cy: 110 }, // pear, wide jaw
  ].map((f) => Object.assign({}, FACE_BASE, f));
  function headPath(f) {
    const { cw, jw, chin, top, cy, jy, sq, cx, co } = f;
    return (
      'M' + (100 - cw) + ' 84 Q' + (100 - cw - 1) + ' ' + (top + 2) + ' 100 ' + top + ' Q' + (100 + cw + 1) + ' ' + (top + 2) + ' ' + (100 + cw) + ' 84 ' +
      'L' + (100 + cw - 2 + co) + ' ' + cy + ' Q' + (100 + jw + sq) + ' ' + (jy - 7) + ' ' + (100 + jw) + ' ' + jy + ' Q' + (100 + cx) + ' ' + chin + ' 100 ' + chin + ' Q' + (100 - cx) + ' ' + chin + ' ' + (100 - jw) + ' ' + jy + ' ' +
      'Q' + (100 - jw - sq) + ' ' + (jy - 7) + ' ' + (100 - cw + 2 - co) + ' ' + cy + ' Z'
    );
  }
  function faceShadow(f) {
    const { cw, jw, chin, cy, jy, sq, cx, co } = f;
    return (
      'M' + (100 + cw - 7) + ' 66 Q' + (100 + cw) + ' 74 ' + (100 + cw) + ' 84 L' + (100 + cw - 2 + co) + ' ' + cy + ' Q' + (100 + jw + sq) + ' ' + (jy - 7) + ' ' + (100 + jw) + ' ' + jy + ' ' +
      'Q' + (100 + cx) + ' ' + chin + ' 100 ' + chin + ' Q' + (100 + jw) + ' ' + (jy - 11) + ' ' + (100 + cw - 11) + ' ' + (cy + 2) + ' Q' + (100 + cw - 5) + ' 88 ' + (100 + cw - 7) + ' 66Z'
    );
  }
  function faceDetail(f, skin, age, tired, freckles) {
    const { cw, jw, chin } = f;
    const sh = shadow(skin);
    let s = '';
    // cheekbones and jaw planes
    s += '<path ' + line(1.4, sh) + ' d="M' + (100 - cw + 6) + ' 108 Q' + (100 - cw + 12) + ' 114 ' + (100 - jw - 2) + ' 122"/>';
    s += '<path ' + line(1.4, sh) + ' d="M' + (100 + cw - 6) + ' 106 Q' + (100 + cw - 12) + ' 114 ' + (100 + jw + 2) + ' 122"/>';
    // chin cleft and underside
    s += '<path ' + line(1.2, sh) + ' d="M96 ' + (chin - 5) + ' Q100 ' + (chin - 3) + ' 104 ' + (chin - 5) + '"/>';
    // cheek highlight
    s += '<path ' + flat(shade(skin, 0.18), 0.9) + ' d="M' + (100 - cw + 7) + ' 100 Q' + (100 - cw + 12) + ' 97 ' + (100 - cw + 16) + ' 103 Q' + (100 - cw + 11) + ' 106 ' + (100 - cw + 7) + ' 100Z"/>';
    if (age >= 40) s += '<path ' + line(1.3, sh) + ' d="M92 116 Q88 122 90 128"/><path ' + line(1.3, sh) + ' d="M108 116 Q112 122 110 128"/>';
    if (age >= 45) s += '<path ' + line(1.1, sh) + ' d="M69 94 L64 92 M69 98 L64 99"/><path ' + line(1.1, sh) + ' d="M131 94 L136 92 M131 98 L136 99"/>';
    if (age >= 52) s += '<path ' + line(1.2, sh) + ' d="M84 64 Q100 60 116 64 M88 70 Q100 67 112 70"/>';
    if (tired || age >= 58) s += '<path ' + line(1.3, sh) + ' d="M77 102 Q84 105 91 102"/><path ' + line(1.3, sh) + ' d="M109 102 Q116 105 123 102"/>';
    if (freckles) {
      const fc = mix(shade(skin, -0.25), '#8a4a2a', 0.3);
      for (const [x, y] of [[76, 106], [80, 109], [84, 105], [88, 108], [112, 108], [116, 105], [120, 109], [124, 106], [98, 104], [102, 105]]) s += '<circle cx="' + x + '" cy="' + y + '" r="0.9" fill="' + fc + '" opacity=".8"/>';
    }
    return s;
  }
  function ears(f, skin, earring) {
    const { cw } = f;
    const l = 100 - cw;
    const r = 100 + cw;
    let s =
      '<path ' + ink(skin) + ' d="M' + (l + 1) + ' 90 Q' + (l - 9) + ' 86 ' + (l - 8) + ' 99 Q' + (l - 6) + ' 111 ' + (l + 2) + ' 110"/>' +
      '<path ' + line(1.3, shadow(skin)) + ' d="M' + (l - 2) + ' 94 Q' + (l - 5) + ' 99 ' + (l - 2) + ' 105"/>' +
      '<path ' + ink(shadow(skin)) + ' d="M' + (r - 1) + ' 90 Q' + (r + 9) + ' 86 ' + (r + 8) + ' 99 Q' + (r + 6) + ' 111 ' + (r - 2) + ' 110"/>' +
      '<path ' + line(1.3, deep(skin)) + ' d="M' + (r + 2) + ' 94 Q' + (r + 5) + ' 99 ' + (r + 2) + ' 105"/>';
    if (earring) s += '<circle ' + ink('#e8c14a', 1.4) + ' cx="' + (l - 5) + '" cy="114" r="3"/><circle ' + flat('#fff6c8') + ' cx="' + (l - 6) + '" cy="113" r="1"/>';
    return s;
  }
  function neck(skin, thick) {
    const w = thick ? 24 : 17;
    const sh = shadow(skin);
    return (
      '<path ' + ink(skin) + ' d="M' + (100 - w) + ' 122 L' + (100 - w - 2) + ' 166 Q100 176 ' + (100 + w + 2) + ' 166 L' + (100 + w) + ' 122Z"/>' +
      '<path ' + flat(sh) + ' d="M' + (100 - w + 1) + ' 128 Q100 152 ' + (100 + w - 1) + ' 128 L' + (100 + w + 1) + ' 160 Q100 166 ' + (100 - w) + ' 152Z"/>' +
      '<path ' + line(1.3, deep(skin)) + ' d="M' + (100 - w + 5) + ' 140 L94 164"/><path ' + line(1.3, deep(skin)) + ' d="M' + (100 + w - 5) + ' 140 L106 164"/>'
    );
  }
  function eyes(eyeColor, mood, lashes, shape) {
    if (shape === 'void') return alienEyes('void', eyeColor);
    if (shape === 'glow') return alienEyes('glow', eyeColor);
    let s = '';
    const narrow = shape === 1;
    const round = shape === 2;
    for (const x of [84, 116]) {
      const d = x < 100 ? -1 : 1;
      const ix = x + d * 0.5;
      if (narrow) {
        s += '<path ' + flat('#fdfbf6') + ' d="M' + (x - 9) + ' 96 Q' + x + ' 91.5 ' + (x + 9) + ' 95 Q' + x + ' 98.5 ' + (x - 9) + ' 96Z"/>';
        s += '<circle cx="' + ix + '" cy="95.3" r="2.6" fill="' + eyeColor + '"/><circle cx="' + ix + '" cy="95.3" r="1.2" fill="' + LINE + '"/><circle cx="' + (ix - 0.9) + '" cy="94.5" r="0.7" fill="#fff"/>';
        s += '<path ' + line(2.8) + ' d="M' + (x - 10) + ' 96 Q' + x + ' 90 ' + (x + 10) + ' 94"/>';
        s += '<path ' + line(1.1, LINE, 0.5) + ' d="M' + (x - 7) + ' 97.5 Q' + x + ' 99 ' + (x + 7) + ' 97"/>';
        if (lashes) s += '<path ' + line(1.6) + ' d="M' + (x + d * 10) + ' ' + (d > 0 ? 94 : 96) + ' l' + d * 3 + ' -2"/>';
        if (mood === 'angry') s += '<path ' + line(1.3) + ' d="M' + (x - 7) + ' 98 Q' + x + ' 99.5 ' + (x + 7) + ' 97.5"/>';
        continue;
      }
      if (round) {
        s += '<ellipse ' + flat('#fdfbf6') + ' cx="' + x + '" cy="95" rx="8.5" ry="6"/>';
        s += '<circle cx="' + ix + '" cy="95.5" r="4.2" fill="' + shade(eyeColor, -0.35) + '"/><circle cx="' + ix + '" cy="95.5" r="3.3" fill="' + eyeColor + '"/>';
        s += '<circle cx="' + ix + '" cy="95.5" r="1.6" fill="' + LINE + '"/><circle cx="' + (ix - 1.3) + '" cy="94" r="1.1" fill="#fff"/>';
        s += '<path ' + line(2.8) + ' d="M' + (x - 10) + ' 95 Q' + x + ' 86 ' + (x + 10) + ' 94"/>';
        s += '<path ' + line(1.1, LINE, 0.55) + ' d="M' + (x - 7) + ' 99.5 Q' + x + ' 102 ' + (x + 7) + ' 99"/>';
        if (lashes) s += '<path ' + line(1.6) + ' d="M' + (x + d * 10) + ' ' + (d > 0 ? 93 : 95) + ' l' + d * 3 + ' -3"/>';
        if (mood === 'angry') s += '<path ' + line(1.3) + ' d="M' + (x - 7) + ' 100 Q' + x + ' 102 ' + (x + 7) + ' 99"/>';
        continue;
      }
      s += '<path ' + flat('#fdfbf6') + ' d="M' + (x - 9) + ' 96 Q' + x + ' 89 ' + (x + 9) + ' 95 Q' + x + ' 100 ' + (x - 9) + ' 96Z"/>';
      s += '<path ' + flat('#d9d3e6') + ' d="M' + (x - 9) + ' 96 Q' + x + ' 91 ' + (x + 9) + ' 95 Q' + x + ' 93 ' + (x - 9) + ' 96Z"/>';
      s += '<circle cx="' + ix + '" cy="95" r="3.6" fill="' + shade(eyeColor, -0.35) + '"/><circle cx="' + ix + '" cy="95" r="2.8" fill="' + eyeColor + '"/>';
      s += '<circle cx="' + ix + '" cy="95" r="1.4" fill="' + LINE + '"/><circle cx="' + (ix - 1.1) + '" cy="93.8" r="0.9" fill="#fff"/>';
      s += '<path ' + line(2.8) + ' d="M' + (x - 10) + ' 96 Q' + x + ' 87 ' + (x + 10) + ' 94"/>';
      s += '<path ' + line(1.1, LINE, 0.55) + ' d="M' + (x - 7) + ' 98.5 Q' + x + ' 100.5 ' + (x + 7) + ' 97.5"/>';
      s += '<path ' + line(1.1, LINE, 0.4) + ' d="M' + (x - 8) + ' 91 Q' + x + ' 85 ' + (x + 8) + ' 90"/>';
      if (lashes) s += '<path ' + line(1.6) + ' d="M' + (x + d * 10) + ' ' + (d > 0 ? 94 : 96) + ' l' + d * 3 + ' -3"/>';
      if (mood === 'angry') s += '<path ' + line(1.3) + ' d="M' + (x - 7) + ' 99 Q' + x + ' 101 ' + (x + 7) + ' 98"/>';
    }
    return s;
  }
  function brows(color, mood) {
    const c = shade(color, -0.1);
    if (mood === 'angry') return '<path ' + flat(c) + ' d="M72 82 L95 88 L94 92 L73 86Z"/><path ' + flat(c) + ' d="M128 82 L105 88 L106 92 L127 86Z"/>';
    if (mood === 'smug') return '<path ' + flat(c) + ' d="M73 86 Q84 81 95 85 L94 88 Q84 85 74 89Z"/><path ' + flat(c) + ' d="M105 81 Q117 74 128 79 L127 82 Q117 78 106 85Z"/>';
    return '<path ' + flat(c) + ' d="M73 86 Q84 79 96 84 L95 87.5 Q84 83.5 74 89Z"/><path ' + flat(c) + ' d="M104 84 Q116 79 127 86 L126 89 Q116 83.5 105 87.5Z"/>';
  }
  function nose(skin, kind) {
    const sh = shadow(skin);
    if (kind === 'slits') return '<path ' + line(1.6) + ' d="M96 108 Q97 111 98 112 M104 108 Q103 111 102 112"/><path ' + flat(sh, 0.6) + ' d="M100 98 L104 110 L100 110Z"/>';
    if (kind === 1)
      return (
        '<path ' + flat(sh) + ' d="M102 104 Q108 110 104 113 Q101 114 100 112Z"/>' +
        '<path ' + line(1.8) + ' d="M99 102 Q96 110 99 113 Q102 115 105 112"/>' +
        '<path ' + line(1.3) + ' d="M95 110 Q95 113 98 113"/><circle cx="97" cy="108" r="1.6" fill="' + shade(skin, 0.3) + '"/>'
      );
    if (kind === 2)
      return (
        '<path ' + flat(sh) + ' d="M101 94 L109 110 Q106 116 100 115Z"/>' +
        '<path ' + line(1.4, shade(skin, 0.3)) + ' d="M98 96 L95 108"/>' +
        '<path ' + line(1.9) + ' d="M100 92 Q98 100 94 110 Q93 115 97 115 Q100 117 104 115 Q108 115 107 110"/>' +
        '<path ' + line(1.3) + ' d="M91 110 Q91 114 95 114"/><path ' + line(1.3) + ' d="M109 110 Q109 114 105 114"/>'
      );
    return (
      '<path ' + flat(sh) + ' d="M101 97 L107 112 Q104 115 100 114Z"/>' +
      '<path ' + line(1.4, shade(skin, 0.3)) + ' d="M98 98 L96 108"/>' +
      '<path ' + line(1.8) + ' d="M100 96 L96 112 Q100 116 105 112"/>' +
      '<path ' + line(1.3) + ' d="M93 111 Q94 114 97 114"/><path ' + line(1.3) + ' d="M107 111 Q106 114 103 114"/>'
    );
  }
  function mouth(skin, mood) {
    const lipTop = mix(shade(skin, -0.25), '#a0404a', 0.25);
    const lipLow = mix(shade(skin, -0.1), '#c05a60', 0.2);
    const phil = '<path ' + line(1.1, shadow(skin)) + ' d="M98 116 L97.5 121 M102 116 L102.5 121"/>';
    const lower = '<path ' + flat(lipLow) + ' d="M92 127 Q100 133 108 127 Q100 130 92 127Z"/><path ' + line(1.2, shade(skin, 0.35)) + ' d="M97 130 Q100 131 103 130"/>';
    const chinShade = '<path ' + line(1.3, shadow(skin)) + ' d="M95 135 Q100 137 105 135"/>';
    if (mood === 'sneer') return phil + '<path ' + ink(lipTop, 1.6) + ' d="M88 127 Q97 122 104 125 Q109 123 113 120 Q106 126 98 126 Q92 127 88 127Z"/>' + lower + chinShade;
    if (mood === 'grin') return phil + '<path ' + ink('#fdfbf6', 2) + ' d="M88 124 Q100 131 112 123 Q100 128 88 124Z"/>' + chinShade;
    if (mood === 'smug') return phil + '<path ' + ink(lipTop, 1.6) + ' d="M90 127 Q96 124 101 126 Q106 124 112 121 Q104 127 96 127Z"/>' + lower + chinShade;
    return phil + '<path ' + ink(lipTop, 1.6) + ' d="M90 126 Q95 123 100 125 Q105 123 110 125 Q100 128 90 126Z"/>' + lower + chinShade;
  }
  function facialHair(kind, color, f) {
    if (!kind) return '';
    const { jw, chin } = f;
    const c = shade(color, -0.05);
    if (kind === 1) {
      let dots = '';
      for (let x = 100 - jw - 4; x <= 100 + jw + 4; x += 3.2) for (let y = 128; y <= chin - 2; y += 3.2) {
        const dx = Math.abs(x - 100) / (jw + 8);
        if (y > 128 + dx * 10) dots += '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="0.8" fill="' + c + '" opacity=".55"/>';
      }
      return dots;
    }
    if (kind === 2) return '<path ' + ink(c, 1.6) + ' d="M86 124 Q92 117 100 120 Q108 117 114 124 Q108 122 100 123 Q92 122 86 124Z"/>';
    return (
      '<path ' + ink(c, 2) + ' d="M' + (100 - jw - 9) + ' 110 Q' + (100 - jw - 6) + ' 134 ' + (100 - jw) + ' 140 Q100 ' + (chin + 10) + ' ' + (100 + jw) + ' 140 Q' + (100 + jw + 6) + ' 134 ' + (100 + jw + 9) + ' 110 Q' + (100 + jw + 2) + ' 126 108 130 Q100 126 92 130 Q' + (100 - jw - 2) + ' 126 ' + (100 - jw - 9) + ' 110Z"/>' +
      '<path ' + flat(shadow(c)) + ' d="M' + (100 + jw + 9) + ' 110 Q' + (100 + jw + 6) + ' 134 ' + (100 + jw) + ' 140 Q106 ' + (chin + 8) + ' 102 ' + (chin + 8) + ' Q' + (100 + jw) + ' 130 ' + (100 + jw + 9) + ' 110Z"/>' +
      '<path ' + ink(c, 1.6) + ' d="M86 124 Q92 118 100 120 Q108 118 114 124 Q100 122 86 124Z"/>'
    );
  }

  // ---------------------------------------------------------------- hair
  function hair(style, color, f, back, gray) {
    const { cw } = f;
    const L = 100 - cw;
    const R = 100 + cw;
    const sh = shadow(color);
    const hi = shade(color, 0.35);
    const strands = (paths) => paths.map((d) => '<path ' + line(1.3, sh) + ' d="' + d + '"/>').join('');
    const temples = gray > 0 && gray < 0.6 ? '<path ' + flat('#cfcfd4', 0.85) + ' d="M' + (L + 1) + ' 84 Q' + (L - 1) + ' 72 ' + (L + 4) + ' 66 L' + (L + 6) + ' 80Z"/><path ' + flat('#cfcfd4', 0.85) + ' d="M' + (R - 1) + ' 84 Q' + (R + 1) + ' 72 ' + (R - 4) + ' 66 L' + (R - 6) + ' 80Z"/>' : '';
    if (back) {
      if (style === 2) return '<path ' + ink(color) + ' d="M' + (L - 7) + ' 152 Q' + (L - 15) + ' 60 100 36 Q' + (R + 15) + ' 60 ' + (R + 7) + ' 152 Q' + (R - 4) + ' 142 ' + (R - 2) + ' 110 L' + (L + 2) + ' 110 Q' + (L + 4) + ' 142 ' + (L - 7) + ' 152Z"/>' +
        '<path ' + flat(sh) + ' d="M' + (R + 7) + ' 152 Q' + (R + 12) + ' 100 ' + (R - 4) + ' 70 Q' + (R + 2) + ' 110 ' + (R - 2) + ' 146Z"/>' + strands(['M' + (L - 4) + ' 120 Q' + (L - 8) + ' 90 ' + (L + 2) + ' 70', 'M' + (R + 4) + ' 124 Q' + (R + 8) + ' 96 ' + (R - 2) + ' 72']);
      if (style === 5) return '<circle ' + ink(color) + ' cx="100" cy="32" r="13"/><circle ' + flat(sh) + ' cx="105" cy="35" r="7"/><path ' + line(1.3, sh) + ' d="M92 30 Q100 24 108 30"/>';
      return '';
    }
    const glint = '<path ' + line(3, hi) + ' d="M82 48 Q94 42 108 45"/>';
    switch (style) {
      case 0:
      case 5:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 84 Q' + (L - 3) + ' 40 100 36 Q' + (R + 3) + ' 40 ' + R + ' 84 Q' + (R - 3) + ' 64 ' + (R - 14) + ' 58 Q112 64 100 60 Q86 64 76 58 Q' + (L + 5) + ' 66 ' + L + ' 84Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 12) + ' 46 Q' + (R + 2) + ' 56 ' + R + ' 82 Q' + (R - 3) + ' 64 ' + (R - 14) + ' 58Z"/>' +
          strands(['M84 44 Q80 52 78 58', 'M100 40 Q98 50 100 60', 'M114 44 Q118 52 120 58']) + glint + temples
        );
      case 1:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 82 Q' + (L - 7) + ' 40 94 30 L102 22 L106 32 L118 28 L116 38 Q' + (R + 8) + ' 44 ' + R + ' 82 Q' + (R - 2) + ' 62 118 56 L112 64 L104 54 Q90 64 80 58 Q' + (L + 4) + ' 64 ' + L + ' 82Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 10) + ' 42 Q' + (R + 4) + ' 56 ' + R + ' 80 Q' + (R - 2) + ' 62 118 56Z"/>' +
          strands(['M88 40 Q86 48 84 56', 'M102 30 Q100 42 104 52', 'M116 36 Q118 46 116 54']) + glint + temples
        );
      case 2:
        return (
          '<path ' + ink(color) + ' d="M' + L + ' 92 Q' + (L - 3) + ' 40 100 37 Q' + (R + 3) + ' 40 ' + R + ' 94 Q' + (R - 6) + ' 66 104 56 Q88 72 ' + L + ' 92Z"/>' +
          '<path ' + flat(sh) + ' d="M' + (R - 10) + ' 46 Q' + (R + 2) + ' 60 ' + R + ' 92 Q' + (R - 6) + ' 66 ' + (R - 16) + ' 58Z"/>' +
          strands(['M' + (L + 4) + ' 84 Q' + (L + 6) + ' 62 92 50', 'M104 56 Q116 60 ' + (R - 4) + ' 82']) + glint + temples
        );
      case 3:
        return '<path ' + line(3, shade(color, 0.5)) + ' d="M84 50 Q96 45 110 48"/><path ' + flat(shade(color, 0.25), 0.35) + ' d="M' + (L + 4) + ' 70 Q100 30 ' + (R - 4) + ' 70 Q100 50 ' + (L + 4) + ' 70Z"/>';
      default: {
        let s = '';
        const pts = [[L + 2, 72], [L + 6, 56], [L + 16, 44], [88, 38], [100, 35], [112, 38], [R - 16, 44], [R - 6, 56], [R - 2, 72]];
        for (const [x, y] of pts) s += '<circle ' + ink(color) + ' cx="' + x + '" cy="' + y + '" r="12"/>';
        s += '<path ' + flat(color) + ' d="M' + (L + 4) + ' 74 Q100 40 ' + (R - 4) + ' 74 Q100 60 ' + (L + 4) + ' 74Z"/>';
        for (const [x, y] of pts) s += '<path ' + line(1.2, sh) + ' d="M' + (x - 5) + ' ' + (y + 2) + ' q5 -5 10 0"/>';
        s += '<circle ' + flat(sh) + ' cx="' + (R - 8) + '" cy="60" r="7"/><circle ' + flat(hi, 0.6) + ' cx="' + (L + 14) + '" cy="44" r="3"/>';
        return s + temples;
      }
    }
  }

  // ---------------------------------------------------------------- masks
  function lensShape(x, tilt, crack) {
    let s =
      '<path ' + ink('#fdfbf6', 2) + ' d="M' + (x - 10) + ' ' + (95 - tilt) + ' Q' + x + ' 87 ' + (x + 10) + ' ' + (95 + tilt) + ' Q' + x + ' 101 ' + (x - 10) + ' ' + (95 - tilt) + 'Z"/>' +
      '<path ' + flat('#cfe6f5', 0.8) + ' d="M' + (x - 8) + ' ' + (96 - tilt) + ' Q' + x + ' 99 ' + (x + 8) + ' ' + (96 + tilt) + ' Q' + x + ' 97 ' + (x - 8) + ' ' + (96 - tilt) + 'Z"/>' +
      '<path ' + line(1.6, '#ffffff') + ' d="M' + (x - 5) + ' ' + (92 - tilt / 2) + ' L' + (x - 1) + ' 91"/>';
    if (crack) s += '<path ' + line(1.2) + ' d="M' + (x + 6) + ' 90 L' + (x + 2) + ' 94 L' + (x + 5) + ' 96 L' + x + ' 100 M' + (x + 2) + ' 94 L' + (x - 3) + ' 93"/>';
    return s;
  }
  function mask(kind, suit, trim, f, crack) {
    const { cw } = f;
    const L = 100 - cw;
    const R = 100 + cw;
    const seam = (d) => '<path ' + line(1.1, shade(suit, 0.3), 0.8) + ' d="' + d + '"/>';
    switch (kind) {
      case 0:
        return (
          '<path ' + ink(suit) + ' d="M' + (L + 1) + ' 88 Q84 80 100 88 Q116 80 ' + (R - 1) + ' 88 L' + (R - 4) + ' 103 Q116 107 104 100 L100 104 L96 100 Q84 107 ' + (L + 4) + ' 103Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + (R - 1) + ' 88 L' + (R - 4) + ' 103 Q116 107 108 102 Q' + (R - 8) + ' 96 ' + (R - 1) + ' 88Z"/>' +
          seam('M' + (L + 4) + ' 90 Q84 84 98 90') +
          lensShape(84, 1, false) + lensShape(116, -1, crack)
        );
      case 1:
        return (
          '<path ' + ink(suit) + ' d="M' + L + ' 78 Q100 70 ' + R + ' 78 L' + (R - 1) + ' 102 Q118 108 100 113 Q82 108 ' + (L + 1) + ' 102Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + R + ' 78 L' + (R - 1) + ' 102 Q118 108 104 112 Q' + (R - 10) + ' 96 ' + (R - 4) + ' 78Z"/>' +
          seam('M' + (L + 3) + ' 82 Q100 75 ' + (R - 3) + ' 82') + seam('M100 76 L100 86') +
          '<ellipse ' + ink(trim, 2) + ' cx="84" cy="94" rx="13" ry="10"/><ellipse ' + ink(trim, 2) + ' cx="116" cy="94" rx="13" ry="10"/>' +
          '<ellipse ' + flat(shadow(trim)) + ' cx="119" cy="96" rx="9" ry="7"/>' +
          '<ellipse ' + ink('#fdfbf6', 1.6) + ' cx="84" cy="94" rx="9.5" ry="6.5"/><ellipse ' + ink('#fdfbf6', 1.6) + ' cx="116" cy="94" rx="9.5" ry="6.5"/>' +
          '<ellipse ' + flat('#cfe6f5', 0.8) + ' cx="84" cy="96" rx="7.5" ry="3.5"/><ellipse ' + flat('#cfe6f5', 0.8) + ' cx="116" cy="96" rx="7.5" ry="3.5"/>' +
          '<path ' + line(1.8, '#ffffff') + ' d="M78 92 Q82 90 86 90.5"/><path ' + line(1.8, '#ffffff') + ' d="M110 92 Q114 90 118 90.5"/>' +
          (crack ? '<path ' + line(1.2) + ' d="M121 90 L117 94 L120 96 L115 99 M117 94 L112 92"/>' : '')
        );
      case 2:
        return (
          '<path ' + ink(suit) + ' d="M' + (L - 3) + ' 110 Q' + (L - 5) + ' 42 100 38 Q' + (R + 5) + ' 42 ' + (R + 3) + ' 110 Q' + (R - 6) + ' 112 ' + (R - 12) + ' 118 L112 104 Q100 110 88 104 L' + (L + 12) + ' 118 Q' + (L + 6) + ' 112 ' + (L - 3) + ' 110Z"/>' +
          '<path ' + flat(shadow(suit)) + ' d="M' + (R - 8) + ' 46 Q' + (R + 5) + ' 60 ' + (R + 3) + ' 110 Q' + (R - 6) + ' 112 ' + (R - 12) + ' 118 L112 104 Q' + (R - 4) + ' 90 ' + (R - 8) + ' 46Z"/>' +
          '<path ' + ink(trim, 2) + ' d="M' + (L + 4) + ' 58 L' + (L - 2) + ' 30 L' + (L + 16) + ' 48Z"/><path ' + ink(shadow(trim), 2) + ' d="M' + (R - 4) + ' 58 L' + (R + 2) + ' 30 L' + (R - 16) + ' 48Z"/>' +
          seam('M100 40 L100 78') + seam('M' + (L + 2) + ' 96 Q' + (L + 6) + ' 110 ' + (L + 12) + ' 116') +
          '<path ' + line(2.2, shade(suit, 0.4)) + ' d="M78 52 Q90 46 104 46"/>' +
          lensShape(84, 2, false) + lensShape(116, -2, crack)
        );
      default:
        return '';
    }
  }
  function scars(n, skin) {
    if (!n) return '';
    const c = mix(shade(skin, -0.2), '#b05060', 0.3);
    const ticks = (x1, y1, x2, y2) => {
      let s = '';
      for (let t = 0.2; t < 1; t += 0.3) {
        const x = x1 + (x2 - x1) * t;
        const y = y1 + (y2 - y1) * t;
        s += '<path ' + line(1, shade(skin, 0.35)) + ' d="M' + (x - 2) + ' ' + (y - 1) + ' L' + (x + 2) + ' ' + (y + 1) + '"/>';
      }
      return s;
    };
    let s = '<path ' + line(1.8, c) + ' d="M78 78 L82 104"/>' + ticks(78, 78, 82, 104);
    if (n >= 2) s += '<path ' + line(1.8, c) + ' d="M114 110 L126 122"/>' + ticks(114, 110, 126, 122);
    if (n >= 3) s += '<path ' + line(1.8, c) + ' d="M94 136 L104 140"/>';
    return s;
  }

  // ---------------------------------------------------------------- alien species
  // Three spacefaring peoples, for alien and cosmic heroes (or anyone who
  // picks them). Each changes the skin, ears, eyes, nose and adds markings.
  const SPECIES = {
    human: { label: 'Human' },
    verdant: { label: 'Verdant', skins: ['#7fbf6a', '#5fa860', '#9ccf7a', '#6fb08a'], eyes: '#e8b32a', ears: 'fins', mark: 'ridges' },
    azure: { label: 'Azure', skins: ['#6fa8dc', '#5b8fd6', '#84c3e0', '#4f7fc4'], eyes: 'void', ears: 'none', nose: 'slits', mark: 'stripes', bald: true, antennae: true },
    umbral: { label: 'Umbral', skins: ['#9a6fc0', '#b36fb0', '#7d5fa8', '#c283b8'], eyes: 'glow', ears: 'points', mark: 'crest', bald: true },
  };
  function alienEyes(kind, color) {
    let s = '';
    for (const x of [84, 116]) {
      if (kind === 'void') {
        s += '<path ' + ink('#16121f', 2) + ' d="M' + (x - 10) + ' 97 Q' + (x - 2) + ' 84 ' + (x + 10) + ' 92 Q' + (x + 4) + ' 104 ' + (x - 10) + ' 97Z"/>';
        s += '<ellipse cx="' + (x - 3) + '" cy="92" rx="2.6" ry="1.8" fill="#fff"/><circle cx="' + (x + 3) + '" cy="97" r="1" fill="#8fe0f0"/>';
      } else {
        const c = color || '#8fe0f0';
        s += '<path ' + flat(c, 0.35) + ' d="M' + (x - 12) + ' 96 Q' + x + ' 86 ' + (x + 12) + ' 94 Q' + x + ' 103 ' + (x - 12) + ' 96Z"/>';
        s += '<path ' + ink(c, 1.8) + ' d="M' + (x - 9) + ' 96 Q' + x + ' 90 ' + (x + 9) + ' 94 Q' + x + ' 99 ' + (x - 9) + ' 96Z"/>';
        s += '<path ' + line(1.6, '#ffffff') + ' d="M' + (x - 5) + ' 94 L' + (x + 3) + ' 93"/>';
      }
    }
    return s;
  }
  function alienEars(kind, f, skin) {
    const { cw } = f;
    const l = 100 - cw;
    const r = 100 + cw;
    const sh = shadow(skin);
    if (kind === 'fins')
      return (
        '<path ' + ink(skin) + ' d="M' + (l + 2) + ' 88 L' + (l - 22) + ' 70 L' + (l - 14) + ' 88 L' + (l - 20) + ' 100 L' + (l + 2) + ' 108Z"/>' +
        '<path ' + line(1.3, sh) + ' d="M' + (l - 2) + ' 90 L' + (l - 16) + ' 76 M' + (l - 2) + ' 98 L' + (l - 14) + ' 96"/>' +
        '<path ' + ink(sh) + ' d="M' + (r - 2) + ' 88 L' + (r + 22) + ' 70 L' + (r + 14) + ' 88 L' + (r + 20) + ' 100 L' + (r - 2) + ' 108Z"/>' +
        '<path ' + line(1.3, deep(skin)) + ' d="M' + (r + 2) + ' 90 L' + (r + 16) + ' 76 M' + (r + 2) + ' 98 L' + (r + 14) + ' 96"/>'
      );
    if (kind === 'points')
      return (
        '<path ' + ink(skin) + ' d="M' + (l + 1) + ' 90 Q' + (l - 8) + ' 88 ' + (l - 14) + ' 76 Q' + (l - 6) + ' 100 ' + (l + 2) + ' 108Z"/>' +
        '<path ' + ink(sh) + ' d="M' + (r - 1) + ' 90 Q' + (r + 8) + ' 88 ' + (r + 14) + ' 76 Q' + (r + 6) + ' 100 ' + (r - 2) + ' 108Z"/>'
      );
    return '';
  }
  function alienMarks(kind, f, skin, accent) {
    const { cw, jw, chin, top } = f;
    const hi = shade(skin, 0.3);
    const sh = shadow(skin);
    if (kind === 'ridges') {
      let s = '<path ' + line(1.6, sh) + ' d="M86 74 Q100 68 114 74 M88 80 Q100 75 112 80"/>';
      for (const [x, y] of [[74, 104], [78, 110], [126, 104], [122, 110], [100, 64]]) s += '<circle cx="' + x + '" cy="' + y + '" r="1.8" fill="' + shade(skin, -0.25) + '"/>';
      return s;
    }
    if (kind === 'stripes')
      return (
        '<path ' + line(2.2, hi) + ' d="M' + (100 - cw + 6) + ' 102 L' + (100 - cw + 14) + ' 106 M' + (100 - cw + 6) + ' 108 L' + (100 - cw + 14) + ' 112"/>' +
        '<path ' + line(2.2, hi) + ' d="M' + (100 + cw - 6) + ' 102 L' + (100 + cw - 14) + ' 106 M' + (100 + cw - 6) + ' 108 L' + (100 + cw - 14) + ' 112"/>' +
        '<path ' + line(1.6, hi) + ' d="M100 ' + (top + 6) + ' L100 80"/>'
      );
    if (kind === 'crest')
      return (
        '<path ' + ink(shade(skin, -0.12), 2) + ' d="M92 ' + (top + 4) + ' Q100 ' + (top - 14) + ' 108 ' + (top + 4) + ' Q104 70 100 76 Q96 70 92 ' + (top + 4) + 'Z"/>' +
        '<path ' + line(1.3, sh) + ' d="M' + (100 - cw + 6) + ' 62 Q' + (100 - cw + 12) + ' 54 90 50 M' + (100 + cw - 6) + ' 62 Q' + (100 + cw - 12) + ' 54 110 50"/>' +
        '<path ' + line(1.8, accent || '#8fe0f0', 0.9) + ' d="M' + (100 - jw) + ' ' + (chin - 12) + ' L' + (100 - jw + 6) + ' ' + (chin - 6) + ' M' + (100 + jw) + ' ' + (chin - 12) + ' L' + (100 + jw - 6) + ' ' + (chin - 6) + ' M100 ' + (chin - 8) + ' L100 ' + (chin - 2) + '"/>'
      );
    return '';
  }
  function antennae(f, skin, masked) {
    const top = f.top - (masked ? 4 : 0);
    return (
      '<path ' + line(2.6) + ' d="M88 ' + (top + 6) + ' Q80 ' + (top - 14) + ' 70 ' + (top - 22) + '"/><path ' + line(1.2, skin) + ' d="M88 ' + (top + 6) + ' Q80 ' + (top - 14) + ' 70 ' + (top - 22) + '"/>' +
      '<path ' + line(2.6) + ' d="M112 ' + (top + 6) + ' Q120 ' + (top - 14) + ' 130 ' + (top - 22) + '"/><path ' + line(1.2, shadow(skin)) + ' d="M112 ' + (top + 6) + ' Q120 ' + (top - 14) + ' 130 ' + (top - 22) + '"/>' +
      '<circle ' + ink(shade(skin, 0.2), 1.8) + ' cx="69" cy="' + (top - 23) + '" r="4.5"/><circle cx="67.5" cy="' + (top - 24.5) + '" r="1.4" fill="#fff"/>' +
      '<circle ' + ink(shadow(skin), 1.8) + ' cx="131" cy="' + (top - 23) + '" r="4.5"/>'
    );
  }

  // ---------------------------------------------------------------- torso and costume
  function torso(suit, trim, pattern, cape, build, redesign) {
    const sw = build ? 8 : 0;
    const sh = shadow(suit);
    const hi = shade(suit, 0.3);
    let s = '';
    if (cape) {
      s += '<path ' + ink(shade(trim, -0.15)) + ' d="M' + (14 - sw) + ' 240 Q' + (24 - sw) + ' 168 66 150 L134 150 Q' + (176 + sw) + ' 168 ' + (186 + sw) + ' 240Z"/>';
      s += '<path ' + flat(shadow(shade(trim, -0.15))) + ' d="M134 150 Q' + (176 + sw) + ' 168 ' + (186 + sw) + ' 240 L160 240 Q162 190 128 156Z"/>';
      s += '<path ' + ink(trim) + ' d="M60 172 Q52 146 76 140 L84 160Z"/><path ' + ink(shadow(trim)) + ' d="M140 172 Q148 146 124 140 L116 160Z"/>';
    }
    s += '<path ' + ink(suit) + ' d="M' + (4 - sw) + ' 240 L' + (9 - sw) + ' 200 Q' + (16 - sw) + ' 176 ' + (50 - sw / 2) + ' 169 L81 159 Q100 170 119 159 L' + (150 + sw / 2) + ' 169 Q' + (184 + sw) + ' 176 ' + (191 + sw) + ' 200 L' + (196 + sw) + ' 240Z"/>';
    s += '<path ' + flat(sh) + ' d="M119 160 L' + (150 + sw / 2) + ' 170 Q' + (184 + sw) + ' 177 ' + (190 + sw) + ' 200 L' + (194 + sw) + ' 238 L146 238 Q150 206 124 172Z"/>';
    // rim light on the lit shoulder
    s += '<path ' + line(2, hi) + ' d="M' + (12 - sw) + ' 198 Q' + (18 - sw) + ' 180 ' + (48 - sw / 2) + ' 172"/>';
    // deltoids, traps, pecs, abs
    s += '<path ' + line(1.6, sh) + ' d="M' + (22 - sw) + ' 212 Q' + (30 - sw) + ' 190 ' + (54 - sw / 2) + ' 178"/><path ' + line(1.6, deep(suit)) + ' d="M' + (178 + sw) + ' 212 Q' + (170 + sw) + ' 190 ' + (146 + sw / 2) + ' 178"/>';
    s += '<path ' + line(1.4, sh) + ' d="M70 166 Q60 170 54 176"/><path ' + line(1.4, deep(suit)) + ' d="M130 166 Q140 170 146 176"/>';
    s += '<path ' + line(1.6, sh) + ' d="M58 206 Q77 216 96 208"/><path ' + line(1.6, deep(suit)) + ' d="M104 208 Q123 216 142 206"/>';
    s += '<path ' + line(1.4, sh) + ' d="M100 212 L100 240 M86 226 Q93 229 99 227 M101 227 Q107 229 114 226"/>';
    const p = (pattern + (redesign || 0)) % 4;
    switch (p) {
      case 0:
        s += '<path ' + ink(trim, 2) + ' d="M' + (9 - sw) + ' 200 Q' + (16 - sw) + ' 176 ' + (50 - sw / 2) + ' 169 L72 163 Q60 188 ' + (24 - sw) + ' 208Z"/>';
        s += '<path ' + ink(shadow(trim), 2) + ' d="M' + (191 + sw) + ' 200 Q' + (184 + sw) + ' 176 ' + (150 + sw / 2) + ' 169 L128 163 Q140 188 ' + (176 + sw) + ' 208Z"/>';
        s += '<path ' + line(1.1, shade(trim, 0.4)) + ' d="M' + (16 - sw) + ' 196 Q' + (22 - sw) + ' 180 ' + (50 - sw / 2) + ' 172"/>';
        break;
      case 1:
        s += '<path ' + ink(trim, 2) + ' d="M78 160 L100 200 L122 160 L113 158 L100 184 L87 158Z"/><path ' + flat(shadow(trim)) + ' d="M100 184 L113 158 L122 160 L100 200Z"/>';
        break;
      case 2:
        s += '<path ' + ink(trim, 2) + ' d="M52 170 L68 166 L150 240 L128 240Z"/><path ' + flat(shadow(trim)) + ' d="M118 214 L150 240 L138 240 L112 216Z"/>';
        s += '<path ' + line(1.1, shade(trim, 0.4)) + ' d="M58 170 L136 240"/>';
        break;
      default:
        s += '<path ' + ink(trim, 2) + ' d="M' + (9 - sw) + ' 206 Q' + (20 - sw) + ' 214 30 240 L' + (4 - sw) + ' 240Z"/><path ' + ink(shadow(trim), 2) + ' d="M' + (191 + sw) + ' 206 Q' + (180 + sw) + ' 214 170 240 L' + (196 + sw) + ' 240Z"/>';
    }
    if (redesign >= 1) {
      // later-era costume: armored plates and panel seams
      s += '<path ' + line(1.2, shade(suit, 0.35), 0.9) + ' d="M40 190 L60 186 L66 200 M160 190 L140 186 L134 200 M70 230 L82 222 M130 230 L118 222"/>';
      s += '<path ' + ink(shade(suit, -0.1), 1.6) + ' d="M' + (20 - sw) + ' 196 Q' + (26 - sw) + ' 182 ' + (44 - sw / 2) + ' 176 L48 186 Q34 190 ' + (28 - sw) + ' 204Z"/>';
    }
    if (redesign >= 2) s += '<path ' + ink(trim, 1.8) + ' d="M78 158 Q100 150 122 158 L120 164 Q100 158 80 164Z"/>';
    s += '<path ' + line(2.4) + ' d="M81 159 Q100 172 119 159"/>';
    s += '<path ' + line(1.1, shade(trim, 0.1)) + ' d="M84 162 Q100 172 116 162"/>';
    return s;
  }

  function emblem(kind, color, initial) {
    const st = ink(color, 2);
    const sh = flat(shadow(color));
    const hi = line(1.2, shade(color, 0.5));
    switch (kind) {
      case 0: return '<polygon ' + st + ' points="100,194 106,206 119,207 109,215 113,228 100,220 87,228 91,215 81,207 94,206"/><polygon ' + sh + ' points="100,194 106,206 119,207 109,215 113,228 100,220"/><path ' + hi + ' d="M97 202 L99 198"/>';
      case 1: return '<polygon ' + st + ' points="104,192 88,213 98,213 94,230 113,207 102,207 109,192"/><polygon ' + sh + ' points="104,192 109,192 102,207 113,207 94,230 102,210"/><path ' + hi + ' d="M100 199 L94 207"/>';
      case 2:
        return '<circle ' + st + ' cx="100" cy="212" r="16"/><path ' + sh + ' d="M108 199 A16 16 0 0 1 108 225 Q114 212 108 199Z"/><circle ' + line(1.2, shade(color, -0.2)) + ' cx="100" cy="212" r="12.5"/>' +
          '<text x="100" y="219" text-anchor="middle" font-family="Bangers, Impact, sans-serif" font-size="20" fill="' + LINE + '">' + initial + '</text>';
      case 3: return '<polygon ' + st + ' points="100,192 116,212 100,232 84,212"/><polygon ' + sh + ' points="100,192 116,212 100,232 104,212"/><polygon ' + line(1.2, shade(color, -0.25)) + ' points="100,199 110,212 100,225 90,212"/>';
      case 4: return '<path ' + st + ' d="M76 200 L94 206 L100 196 L106 206 L124 200 L112 214 L100 232 L88 214Z"/><path ' + sh + ' d="M100 196 L106 206 L124 200 L112 214 L100 232Z"/><path ' + hi + ' d="M84 204 L92 207"/>';
      default: return '<path ' + st + ' d="M80 200 L100 214 L120 200 L120 212 L100 228 L80 212Z"/><path ' + sh + ' d="M100 214 L120 200 L120 212 L100 228Z"/>';
    }
  }

  // Background: flat color, a soft halo behind the head, and the city skyline.
  function frame(id, bg, inner, opts) {
    if (opts.noBg) return svgOpen(opts) + inner + '</svg>';
    const glow = shade(bg, 0.22);
    const city = shade(bg, -0.28);
    const rng = HC.rngFromString('sky' + bg);
    let sky = '';
    let x = -4;
    while (x < 200) {
      const w = rng.int(14, 26);
      const h = rng.int(30, 76);
      sky += '<rect x="' + x + '" y="' + (240 - h - 20) + '" width="' + w + '" height="' + (h + 20) + '" fill="' + city + '"/>';
      for (let wy = 240 - h - 14; wy < 226; wy += 9) if (rng.chance(0.5)) sky += '<rect x="' + (x + 4) + '" y="' + wy + '" width="3" height="4" fill="' + shade(bg, 0.35) + '" opacity=".7"/>';
      x += w + 1;
    }
    const rays = [-50, -20, 10, 40].map((a) => '<polygon points="100,110 ' + (100 + 260 * Math.cos(((a - 90) * Math.PI) / 180)) + ',' + (110 + 260 * Math.sin(((a - 90) * Math.PI) / 180)) + ' ' + (100 + 260 * Math.cos(((a - 78) * Math.PI) / 180)) + ',' + (110 + 260 * Math.sin(((a - 78) * Math.PI) / 180)) + '" fill="' + glow + '" opacity=".35"/>').join('');
    return svgOpen(opts) + '<rect width="200" height="240" fill="' + bg + '"/>' + rays + '<circle cx="100" cy="104" r="84" fill="' + glow + '" opacity=".75"/>' + sky + inner + '</svg>';
  }
  function svgOpen(opts) {
    return '<svg class="' + (opts.cls || 'portrait') + '" viewBox="0 0 200 240" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="' + (opts.label || 'portrait') + '"' + (opts.gray ? ' style="filter:grayscale(1) contrast(1.1)"' : '') + '>';
  }

  // ---------------------------------------------------------------- heroes
  // costume: {suit, trim, skin, hair, hairStyle, emblem, mask, face?, pattern?, cape?, beard?, lashes?, earring?}
  function hero(c, opts) {
    opts = opts || {};
    const wear = opts.wear || {};
    const age = wear.age || 22;
    const h = HC.hashString(JSON.stringify([c.suit, c.trim, c.skin, c.hair, c.hairStyle, c.emblem, c.mask]));
    const face = FACES[(c.face != null ? c.face : h % 3) % FACES.length];
    const sp = SPECIES[c.species] || SPECIES.human;
    const pattern = c.pattern != null ? c.pattern : (h >>> 3) % 4;
    const cape = c.cape != null ? c.cape : ((h >>> 6) & 1) === 1;
    const eyeColor = sp.eyes && sp.eyes[0] === '#' ? sp.eyes : c.eyes || ['#5a3a1e', '#2f6f9f', '#3f7a4a', '#6b4a2a', '#7a8a96', '#4a3a6a'][(h >>> 8) % 6];
    const eyeShape = sp.eyes && sp.eyes[0] !== '#' ? sp.eyes : c.eyeShape || 0;
    const hairStyle = sp.bald ? 3 : c.hairStyle % 6;
    const gray = Math.max(0, Math.min(0.85, (age - 40) / 26));
    const hairC = gray > 0 ? mix(c.hair, '#c9c9ce', gray) : c.hair;
    const beard = c.beard != null ? c.beard : 0;
    const initial = (opts.initial || 'H').charAt(0).toUpperCase();
    const maskKind = c.mask % 4;
    let g = '';
    g += torso(c.suit, c.trim, pattern, cape, false, wear.redesign || 0);
    g += emblem(c.emblem % 6, c.trim, initial);
    g += neck(c.skin, false);
    if (maskKind !== 2 && !sp.bald) g += hair(hairStyle, hairC, face, true, gray);
    if (sp.ears) g += alienEars(sp.ears, face, c.skin);
    else g += ears(face, c.skin, c.earring && maskKind !== 2);
    g += '<path ' + ink(c.skin) + ' d="' + headPath(face) + '"/>';
    g += '<path ' + flat(shadow(c.skin)) + ' d="' + faceShadow(face) + '"/>';
    g += faceDetail(face, c.skin, age, wear.tired, c.freckles && !sp.mark);
    if (sp.mark) g += alienMarks(sp.mark, face, c.skin, c.trim);
    if (maskKind === 3) g += eyes(eyeColor, opts.mood, c.lashes, eyeShape) + (sp.bald ? '' : brows(hairC));
    else if (maskKind !== 2 && !sp.bald) g += brows(hairC);
    g += nose(c.skin, sp.nose || c.nose || 0) + mouth(c.skin, opts.mood || 'calm');
    if (!sp.bald) g += facialHair(beard, hairC, face);
    g += scars(wear.scars || 0, c.skin);
    g += mask(maskKind, c.suit, c.trim, face, !!wear.crack);
    if (maskKind !== 2 && !sp.bald) g += hair(hairStyle, hairC, face, false, gray);
    if (sp.antennae) g += antennae(face, c.skin, maskKind === 2);
    return frame('p' + uid++, opts.bg || shade(c.trim, -0.05), g, opts);
  }

  // ---------------------------------------------------------------- villains
  const V_SUITS = ['#5b2a86', '#2a6b3f', '#23222b', '#7c1d2a', '#2f3a78', '#5e4a2a'];
  const V_ACCENTS = ['#ffd21f', '#8fe0f0', '#ff4a3d', '#7dff6a', '#ff8ad8'];
  const HUMAN = ['#f2c7a5', '#e0a878', '#c68652', '#8d5a36', '#5e3a22'];
  const EXOTIC = ['#8fbf6a', '#9aa3ad', '#6fb3b8', '#c07ad0', '#e2874a'];

  function villain(v, opts) {
    opts = opts || {};
    const rng = HC.rngFromString('villain:' + (v.id || v.name));
    const suit = rng.pick(V_SUITS);
    const accent = rng.pick(V_ACCENTS);
    const style = v.style || 'brute';
    const hairC = rng.pick(['#16120f', '#e8e2d4', '#8a1c2b', '#3a2a1a', '#c9a14a']);
    const rank = v.rank || 0;
    const nScars = Math.min(3, v.scars || 0);
    let g = '';
    // A villain who keeps winning starts to glow.
    if (rank >= 1) g += '<circle cx="100" cy="100" r="' + (70 + rank * 8) + '" fill="' + accent + '" opacity="' + Math.min(0.35, 0.12 + rank * 0.07) + '"/>';
    if (style === 'brute') {
      const skin = rng.chance(0.5) ? rng.pick(EXOTIC) : rng.pick(HUMAN);
      const f = FACES[rng.pick([3, 5, 9, 2])];
      g += '<path ' + ink(skin) + ' d="M-10 240 L-4 196 Q6 168 52 160 L76 152 Q100 164 124 152 L148 160 Q194 168 204 196 L210 240Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M124 152 L148 160 Q194 168 204 196 L208 238 L150 238 Q156 200 128 166Z"/>';
      g += '<path ' + line(1.8, shadow(skin)) + ' d="M20 214 Q30 186 56 174 M180 214 Q170 186 144 174 M60 200 Q78 210 96 204 M104 204 Q122 210 140 200"/>';
      g += '<path ' + ink(suit) + ' d="M40 240 L46 186 L66 170 Q100 196 134 170 L154 186 L160 240Z"/><path ' + flat(shadow(suit)) + ' d="M120 182 L134 170 L154 186 L160 240 L130 240Z"/>';
      g += '<path ' + line(1.4, LINE) + ' d="M46 200 L50 196 L54 202 L58 196 M146 200 L150 196 L154 202"/>';
      g += '<path ' + ink(accent, 1.6) + ' d="M14 204 Q24 196 36 200 L34 208 Q24 204 16 212Z"/>';
      g += neck(skin, true) + '<path ' + line(1.4, deep(skin)) + ' d="M86 132 Q84 146 88 158 M114 132 Q118 146 112 158"/>';
      g += ears(f, skin);
      g += '<path ' + ink(skin) + ' d="' + headPath(f) + '"/><path ' + flat(shadow(skin)) + ' d="' + faceShadow(f) + '"/>';
      g += faceDetail(f, skin, 45);
      g += '<path ' + ink(shade(skin, -0.12), 2) + ' d="M66 86 Q100 74 134 86 L130 92 Q100 84 70 92Z"/>';
      g += eyes(accent, 'angry', false, rng.pick([0, 1])) + brows(LINE, 'angry') + nose(skin, rng.pick([0, 2])) + mouth(skin, 'sneer');
      g += '<path ' + line(2, shadow(skin)) + ' d="M118 104 L128 124"/><path ' + line(1.4, shadow(skin)) + ' d="M120 110 L126 108 M122 116 L128 114"/>';
      if (rng.chance(0.5)) g += hair(3, hairC, f, false);
      else g += '<path ' + line(1.4, shade(skin, -0.3)) + ' d="M80 56 L84 52 L88 56 L92 52 L96 56 L100 52"/>';
    } else if (style === 'tech') {
      const metal = rng.pick(['#9aa7b8', '#b08a3e', '#6f7c8c', '#c2c8cf']);
      g += torso(metal, suit, 0, false, false, 1);
      g += '<circle ' + ink(accent, 2) + ' cx="100" cy="212" r="13"/><circle ' + flat(shade(accent, 0.5)) + ' cx="100" cy="212" r="7"/><circle ' + flat('#fdfbf6') + ' cx="97" cy="209" r="3"/>';
      g += '<path ' + line(2, accent, 0.9) + ' d="M60 222 L76 222 M124 222 L140 222 M62 228 L74 228 M126 228 L138 228"/>';
      for (const [x, y] of [[40, 196], [160, 196], [58, 180], [142, 180], [72, 236], [128, 236]]) g += '<circle ' + ink(shade(metal, 0.3), 1) + ' cx="' + x + '" cy="' + y + '" r="2.4"/>';
      g += '<path ' + line(3, '#2a2a34') + ' d="M84 150 Q70 136 66 120 M116 150 Q130 136 134 120"/><path ' + line(1.2, accent) + ' d="M84 150 Q70 136 66 120"/>';
      g += neck(shade(metal, -0.2), true);
      g += '<path ' + ink(metal) + ' d="M60 120 Q56 40 100 36 Q144 40 140 120 Q132 144 100 148 Q68 144 60 120Z"/>';
      g += '<path ' + flat(shadow(metal)) + ' d="M124 44 Q142 60 140 120 Q132 144 104 148 Q128 118 124 44Z"/>';
      g += '<path ' + line(2, shade(metal, 0.4)) + ' d="M70 60 Q78 46 94 42"/>';
      g += '<path ' + ink(LINE, 2) + ' d="M66 86 Q100 78 134 86 L132 104 Q100 98 68 104Z"/>';
      g += '<path ' + flat(accent) + ' d="M72 90 Q100 83 128 90 L127 98 Q100 93 73 98Z"/><path ' + line(2, shade(accent, 0.6)) + ' d="M78 90 L96 88"/>';
      g += '<path ' + line(1.8) + ' d="M100 36 L100 78 M82 118 L118 118 M86 126 L114 126 M90 134 L110 134"/>';
      for (const [x, y] of [[66, 70], [134, 70], [64, 112], [136, 112]]) g += '<circle ' + ink(shade(metal, 0.3), 1) + ' cx="' + x + '" cy="' + y + '" r="2.2"/>';
      g += '<path ' + ink(accent, 2) + ' d="M100 36 L100 20"/><circle ' + ink(accent, 2) + ' cx="100" cy="18" r="4"/>';
      if (nScars) g += '<path ' + line(1.6, LINE) + ' d="M112 50 L118 60 L114 66 L120 74"/>';
    } else if (style === 'mystic') {
      const skin = rng.pick(['#d9d3c6', '#b8a99a', '#8fa3a8']);
      const f = FACES[rng.pick([0, 6, 7, 8])];
      g += '<path ' + ink(suit) + ' d="M-4 240 L4 196 Q16 168 60 160 L100 176 L140 160 Q184 168 196 196 L204 240Z"/>';
      g += '<path ' + flat(shadow(suit)) + ' d="M110 170 L140 160 Q184 168 196 196 L202 238 L150 238 Q146 200 118 176Z"/>';
      g += '<path ' + line(1.4, shade(suit, 0.3)) + ' d="M30 200 Q40 220 36 240 M60 180 Q66 210 60 240 M170 200 Q160 220 164 240"/>';
      g += '<path ' + ink(accent, 2) + ' d="M100 190 L112 206 L100 226 L88 206Z"/><path ' + flat(shade(accent, 0.5)) + ' d="M100 197 L106 206 L100 216 L94 206Z"/><path ' + line(1.6) + ' d="M100 176 L100 190"/>';
      g += '<path ' + ink(suit) + ' d="M50 170 Q40 70 100 30 Q160 70 150 170 Q130 150 124 120 Q100 128 76 120 Q70 150 50 170Z"/>';
      g += '<path ' + flat(shadow(suit)) + ' d="M112 40 Q160 70 150 170 Q134 154 128 120 Q132 76 112 40Z"/>';
      g += '<path ' + ink(deep(skin)) + ' d="' + headPath(f) + '"/>';
      g += '<path ' + flat(skin) + ' d="M78 114 Q100 108 122 114 L118 132 Q106 145 100 145 Q94 145 82 132Z"/><path ' + flat(shadow(skin)) + ' d="M110 112 Q122 114 118 132 Q108 144 102 145 Q114 128 110 112Z"/>';
      g += '<path ' + ink(suit) + ' d="M66 110 Q66 50 100 44 Q134 50 134 110 Q120 76 100 74 Q80 76 66 110Z"/>';
      g += '<ellipse ' + flat(accent) + ' cx="86" cy="98" rx="7" ry="3"/><ellipse ' + flat(accent) + ' cx="114" cy="98" rx="7" ry="3"/><ellipse ' + flat(accent, 0.3) + ' cx="86" cy="98" rx="11" ry="6"/><ellipse ' + flat(accent, 0.3) + ' cx="114" cy="98" rx="11" ry="6"/>';
      g += '<path ' + line(1.6, accent) + ' d="M100 80 L96 86 L100 90 L104 86Z"/>';
      for (const [x, y] of [[30, 60], [170, 70], [24, 120], [176, 130], [44, 34], [158, 30]]) g += '<path ' + line(1.6, accent, 0.9) + ' d="M' + x + ' ' + y + ' l4 -6 l4 6 m-8 -2 l8 0"/>';
      for (const [x, y] of [[40, 90], [162, 100], [58, 50], [146, 52], [36, 150]]) g += '<circle cx="' + x + '" cy="' + y + '" r="1.8" fill="' + accent + '" opacity=".8"/>';
      g += mouth(skin, 'smug');
    } else if (style === 'mastermind') {
      const skin = rng.pick(HUMAN);
      const f = FACES[rng.pick([1, 2, 4, 6, 8])];
      const jacket = '#23222b';
      g += '<path ' + ink(jacket) + ' d="M4 240 L9 200 Q16 176 50 169 L81 159 L100 200 L119 159 L150 169 Q184 176 191 200 L196 240Z"/>';
      g += '<path ' + flat(shadow(jacket)) + ' d="M119 160 L150 170 Q184 177 190 200 L194 238 L146 238 Q150 206 124 172Z"/>';
      for (let x = 20; x < 190; x += 12) g += '<path ' + line(0.8, '#55556a', 0.8) + ' d="M' + x + ' 190 L' + (x - 4) + ' 240"/>';
      g += '<path ' + line(2, shade(jacket, 0.4)) + ' d="M14 198 Q20 180 48 172"/>';
      g += '<path ' + ink('#fdfbf6', 2) + ' d="M81 159 L100 200 L119 159 Q100 168 81 159Z"/>';
      g += '<path ' + ink(accent, 2) + ' d="M96 170 L104 170 L108 200 L100 212 L92 200Z"/><path ' + line(1, shade(accent, -0.3)) + ' d="M95 184 L106 180 M94 194 L107 190"/>';
      g += '<path ' + ink(suit, 2) + ' d="M81 159 L66 176 L90 214Z"/><path ' + ink(shadow(suit), 2) + ' d="M119 159 L134 176 L110 214Z"/>';
      g += '<path ' + ink(accent, 1.4) + ' d="M140 196 L152 192 L150 202Z"/><circle ' + ink('#e8c14a', 1.2) + ' cx="72" cy="190" r="3"/>';
      g += neck(skin, false) + ears(f, skin);
      g += '<path ' + ink(skin) + ' d="' + headPath(f) + '"/><path ' + flat(shadow(skin)) + ' d="' + faceShadow(f) + '"/>';
      g += faceDetail(f, skin, 50);
      g += eyes('#3a2a1a', null, false, rng.pick([0, 1, 2])) + brows(hairC, 'smug') + nose(skin, rng.pick([0, 1, 2])) + mouth(skin, 'smug');
      g += '<path ' + ink(hairC, 2) + ' d="M92 134 Q100 150 108 134 Q100 140 92 134Z"/>';
      g += '<circle ' + line(2.4, '#c9a14a') + ' cx="116" cy="95" r="11"/><circle ' + flat('#e8f0ff', 0.35) + ' cx="116" cy="95" r="9.5"/><path ' + line(1.4, '#c9a14a') + ' d="M127 98 Q134 130 128 160"/>';
      g += '<path ' + ink(hairC) + ' d="M' + (100 - f.cw) + ' 80 Q' + (100 - f.cw - 2) + ' 38 100 36 Q' + (100 + f.cw + 4) + ' 38 ' + (100 + f.cw) + ' 80 Q' + (100 + f.cw - 6) + ' 56 100 54 Q80 54 ' + (100 - f.cw) + ' 80Z"/>';
      g += '<path ' + line(2, shade(hairC, 0.4)) + ' d="M78 50 Q96 42 118 46 M80 58 Q98 50 120 54"/><path ' + line(1.2, shadow(hairC)) + ' d="M72 64 Q90 50 124 50"/>';
      if (nScars) g += '<path ' + line(1.8, '#b05060') + ' d="M78 84 L88 108"/>';
    } else {
      const skin = rng.pick(EXOTIC);
      g += '<path ' + ink(skin) + ' d="M-6 240 L0 196 Q10 168 56 160 L80 150 Q100 160 120 150 L144 160 Q190 168 200 196 L206 240Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M120 150 L144 160 Q190 168 200 196 L204 238 L150 238 Q156 200 126 164Z"/>';
      for (let x = 14; x < 190; x += 14) for (let y = 196; y < 240; y += 12) g += '<path ' + line(1.1, shadow(skin), 0.8) + ' d="M' + (x + (y % 24 ? 7 : 0)) + ' ' + y + ' q5 -5 10 0"/>';
      g += '<path ' + ink(suit, 2) + ' d="M50 170 Q100 150 150 170 L140 196 Q100 180 60 196Z"/>';
      g += '<path ' + ink(skin) + ' d="M58 110 Q50 40 100 30 Q150 40 142 110 Q140 150 100 160 Q60 150 58 110Z"/>';
      g += '<path ' + flat(shadow(skin)) + ' d="M118 36 Q150 46 142 110 Q140 150 104 160 Q134 120 118 36Z"/>';
      for (let x = 70; x < 132; x += 10) for (let y = 48; y < 80; y += 10) g += '<path ' + line(1, shadow(skin), 0.7) + ' d="M' + x + ' ' + y + ' q4 -4 8 0"/>';
      g += '<path ' + ink(accent, 2) + ' d="M62 70 L40 40 L76 56Z"/><path ' + ink(shadow(accent), 2) + ' d="M138 70 L160 40 L124 56Z"/>';
      g += '<path ' + ink(accent, 1.6) + ' d="M92 32 L96 18 L100 30 L104 16 L108 32"/>';
      if (rng.chance(0.5)) {
        g += '<ellipse ' + ink('#fdfbf6') + ' cx="100" cy="86" rx="20" ry="15"/><circle cx="100" cy="87" r="8" fill="' + accent + '"/><path ' + flat(LINE) + ' d="M98 80 L102 80 L101 94 L99 94Z"/><circle cx="96" cy="83" r="2" fill="#fff"/>';
        g += '<path ' + line(3) + ' d="M78 76 Q100 62 122 76"/>';
      } else {
        g += '<path ' + ink(accent, 2) + ' d="M72 84 L94 92 L92 100 L74 94Z"/><path ' + ink(accent, 2) + ' d="M128 84 L106 92 L108 100 L126 94Z"/>';
      }
      g += '<path ' + line(1.6) + ' d="M96 106 L94 110 M104 106 L106 110"/>';
      g += '<path ' + ink('#3a1520', 2) + ' d="M74 122 Q100 112 126 122 Q118 142 100 144 Q82 142 74 122Z"/>';
      g += '<path ' + ink('#fdfbf6', 1.4) + ' d="M78 122 L83 132 L88 120 L93 131 L98 118 L103 131 L108 118 L113 131 L118 120 L122 128 Q100 116 78 122Z"/>';
      g += '<path ' + ink('#b8f0c8', 1) + ' d="M112 140 Q114 150 112 154 Q110 150 112 140Z"/>';
      g += '<path ' + line(1.6, shadow(skin)) + ' d="M70 104 Q76 110 72 116 M130 104 Q124 110 128 116"/>';
    }
    // Battle scars from every time the hero beat them.
    if (nScars && (style === 'brute' || style === 'mystic' || style === 'monster')) {
      g += '<path ' + line(1.8, '#b05060') + ' d="M112 70 L122 92"/>';
      if (nScars >= 2) g += '<path ' + line(1.8, '#b05060') + ' d="M80 110 L90 122"/>';
    }
    if (rank >= 2) g += '<path ' + ink('#e8c14a', 1.6) + ' d="M78 40 L84 26 L92 36 L100 22 L108 36 L116 26 L122 40Z"/>';
    return frame('v' + uid++, opts.bg || rng.pick(['#3b2458', '#2a3346', '#3a1e24', '#1f3a33', '#2e2440']), g, opts);
  }

  HC.art = Object.assign(HC.art || {}, { hero, villain, shade, mix, SPECIES, FACES });
})((globalThis.HC = globalThis.HC || {}));
