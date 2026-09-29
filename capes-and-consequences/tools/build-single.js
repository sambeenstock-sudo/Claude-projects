// Inlines the CSS and scripts into one HTML file that runs anywhere, even
// opened straight from Files on an iPhone. Output: dist/capes-and-consequences.html
// With --fragment it omits the document wrapper (for hosts that add their own).
const fs = require('node:fs');
const path = require('node:path');

const root = path.join(__dirname, '..');
const fragment = process.argv.includes('--fragment');
const outArg = process.argv.find((a) => a.startsWith('--out='));
let html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');

html = html.replace(/<link rel="stylesheet" href="(css\/[^"]+)">/g, (m, href) => '<style>\n' + fs.readFileSync(path.join(root, href), 'utf8') + '</style>');
html = html.replace(/<script src="(js\/[^"]+)"><\/script>/g, (m, src) => '<script>\n' + fs.readFileSync(path.join(root, src), 'utf8').replace(/<\/script/gi, '<\\/script') + '</script>');
// Manifest, icons and the service worker only make sense when hosted as a site.
html = html.replace(/\s*<link rel="(manifest|icon|apple-touch-icon)"[^>]*>/g, '');

if (fragment) {
  const head = html.match(/<head>([\s\S]*?)<\/head>/)[1].replace(/\s*<meta[^>]*>/g, '');
  const body = html.match(/<body[^>]*>([\s\S]*?)<\/body>/)[1];
  html = head.trim() + '\n' + body.trim() + '\n';
}

const out = outArg ? path.resolve(outArg.slice(6)) : path.join(root, 'dist', 'capes-and-consequences.html');
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, html);
console.log('wrote ' + path.relative(process.cwd(), out) + ' (' + Math.round(html.length / 1024) + ' KB)');
