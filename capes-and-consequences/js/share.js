// Renders a Final Issue to a 1080x1350 PNG for the iOS share sheet.
(function (HC) {
  'use strict';

  const W = 1080;
  const H = 1350;
  const INK = '#16120f';

  function loadSvg(svg) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => reject(new Error('Portrait failed to load'));
      img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg);
    });
  }

  function wrap(ctx, text, x, y, maxW, lineH, maxLines) {
    const words = String(text).split(/\s+/);
    let line = '';
    let lines = 0;
    for (let i = 0; i < words.length; i++) {
      const test = line ? line + ' ' + words[i] : words[i];
      if (ctx.measureText(test).width > maxW && line) {
        if (maxLines && lines === maxLines - 1) {
          let cut = line;
          while (ctx.measureText(cut + '…').width > maxW && cut.length) cut = cut.slice(0, -1);
          ctx.fillText(cut + '…', x, y);
          return y + lineH;
        }
        ctx.fillText(line, x, y);
        line = words[i];
        y += lineH;
        lines++;
      } else line = test;
    }
    if (line) {
      ctx.fillText(line, x, y);
      y += lineH;
    }
    return y;
  }

  function dots(ctx, color, step, r) {
    ctx.fillStyle = color;
    for (let y = 0; y < H; y += step) for (let x = (y / step) % 2 ? step / 2 : 0; x < W; x += step) {
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  async function render(doc, rec) {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const c = document.createElement('canvas');
    c.width = W;
    c.height = H;
    const ctx = c.getContext('2d');
    const plaque = doc.format === 'plaque';
    const tabloid = doc.format === 'tabloid';
    ctx.fillStyle = plaque ? '#b8923d' : tabloid ? '#fffdf7' : '#efe3c6';
    ctx.fillRect(0, 0, W, H);
    dots(ctx, plaque ? 'rgba(255,240,190,.35)' : 'rgba(22,18,15,.07)', 14, 2);
    ctx.lineWidth = 14;
    ctx.strokeStyle = INK;
    ctx.strokeRect(7, 7, W - 14, H - 14);

    let y = 60;
    // masthead
    if (tabloid) {
      ctx.fillStyle = '#e4222b';
      ctx.fillRect(14, 14, W - 28, 130);
      ctx.fillStyle = '#fffdf7';
      ctx.font = '96px Bangers, Impact, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText('THE INQUIRER', W / 2, 115);
      y = 200;
    } else {
      ctx.fillStyle = plaque ? '#2a1d08' : INK;
      ctx.textAlign = 'center';
      ctx.font = plaque ? '800 34px "Barlow Condensed", sans-serif' : '72px UnifrakturMaguntia, "Old English Text MT", Georgia, serif';
      ctx.fillText(plaque ? doc.subhead.toUpperCase() : doc.paper, W / 2, 110);
      ctx.fillRect(60, 135, W - 120, 5);
      ctx.fillRect(60, 145, W - 120, 2);
      if (!plaque) {
        ctx.font = '600 26px "Barlow Condensed", sans-serif';
        ctx.textAlign = 'left';
        ctx.fillText('LATE EDITION', 60, 182);
        ctx.textAlign = 'center';
        ctx.fillText(doc.dateline.toUpperCase(), W / 2, 182);
        ctx.textAlign = 'right';
        ctx.fillText(doc.price, W - 60, 182);
      }
      y = 250;
    }

    // headline
    ctx.textAlign = 'center';
    ctx.fillStyle = plaque ? '#fff3cf' : INK;
    ctx.font = (plaque ? '120px' : '82px') + ' Bangers, Impact, sans-serif';
    if (plaque) {
      ctx.lineWidth = 8;
      ctx.strokeStyle = '#2a1d08';
      ctx.strokeText(doc.headline, W / 2, y + 20);
      ctx.fillText(doc.headline, W / 2, y + 20);
      y += 60;
    } else {
      y = wrap(ctx, doc.headline, W / 2, y, W - 140, 80, 3);
    }
    if (!plaque) {
      ctx.font = 'italic 30px Georgia, serif';
      y = wrap(ctx, doc.subhead, W / 2, y + 6, W - 180, 38, 2);
    }

    // portrait
    const svg = HC.art.hero(rec.costume, { initial: rec.heroName, bg: '#8fe0f0' });
    const img = await loadSvg(svg);
    const pw = 330;
    const ph = 396;
    const px = 60;
    const py = y + 20;
    const tmp = document.createElement('canvas');
    tmp.width = pw;
    tmp.height = ph;
    const tctx = tmp.getContext('2d');
    tctx.drawImage(img, 0, 0, pw, ph);
    if (!plaque) {
      const data = tctx.getImageData(0, 0, pw, ph);
      const d = data.data;
      for (let i = 0; i < d.length; i += 4) {
        const g = Math.min(255, (d[i] * 0.3 + d[i + 1] * 0.59 + d[i + 2] * 0.11) * 1.05);
        d[i] = d[i + 1] = d[i + 2] = g;
      }
      tctx.putImageData(data, 0, 0);
    }
    ctx.drawImage(tmp, px, py);
    ctx.lineWidth = 8;
    ctx.strokeStyle = INK;
    ctx.strokeRect(px, py, pw, ph);

    // body text beside and under the portrait
    ctx.textAlign = 'left';
    ctx.fillStyle = plaque ? '#2a1d08' : INK;
    ctx.font = '30px Georgia, serif';
    const colX = px + pw + 34;
    const colW = W - colX - 60;
    let ty = wrap(ctx, doc.paragraphs[0], colX, py + 28, colW, 40, 10);
    let by = Math.max(ty, py + ph + 50);
    for (const p of doc.paragraphs.slice(1, 3)) {
      if (by > H - 360) break;
      by = wrap(ctx, p, 60, by, W - 120, 40, 5) + 12;
    }
    if (doc.quote && by < H - 300) {
      ctx.font = 'italic 32px Georgia, serif';
      ctx.fillRect(60, by - 28, 8, 90);
      by = wrap(ctx, '“' + doc.quote.text + '”', 90, by, W - 160, 42, 2);
      ctx.font = '600 24px "Barlow Condensed", sans-serif';
      ctx.fillText('— ' + doc.quote.by.toUpperCase(), 90, by + 4);
    }

    // ledger
    const ly = H - 190;
    ctx.fillRect(60, ly - 20, W - 120, 5);
    ctx.textAlign = 'center';
    doc.ledger.forEach((l, i) => {
      const cx = 60 + ((W - 120) / 3) * (i + 0.5);
      ctx.font = '800 72px "Barlow Condensed", sans-serif';
      ctx.fillText(String(l.v), cx, ly + 60);
      ctx.font = '600 24px "Barlow Condensed", sans-serif';
      ctx.fillText(l.k.toUpperCase(), cx, ly + 96);
    });

    // grade stamp
    ctx.save();
    ctx.translate(px + pw - 20, py + 20);
    ctx.rotate(0.2);
    ctx.fillStyle = '#e4222b';
    ctx.beginPath();
    ctx.arc(0, 0, 78, 0, Math.PI * 2);
    ctx.fill();
    ctx.lineWidth = 8;
    ctx.stroke();
    ctx.fillStyle = '#fffdf7';
    ctx.font = '100px Bangers, Impact, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(doc.grade, 0, 36);
    ctx.restore();

    // footer
    ctx.fillStyle = plaque ? '#2a1d08' : INK;
    ctx.font = '800 24px "Barlow Condensed", sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('CAPES & CONSEQUENCES · A HERO CAREER ROGUELIKE', W / 2, H - 38);

    return new Promise((resolve, reject) => c.toBlob((b) => (b ? resolve(b) : reject(new Error('Image export failed'))), 'image/png'));
  }

  HC.share = { render };
})((globalThis.HC = globalThis.HC || {}));
