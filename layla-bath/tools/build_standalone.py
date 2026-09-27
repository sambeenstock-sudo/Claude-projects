"""Bundle layla-bath/index.html and its assets into one self-contained HTML file.

The images are embedded as data: URIs, so the result works when opened straight from disk
(no web server needed) or when uploaded anywhere that serves a single HTML file.

Usage: python3 build_standalone.py  ->  writes ../layla-sink-spa.html
"""
import base64
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TYPES = {'.jpg': 'image/jpeg', '.webp': 'image/webp', '.png': 'image/png'}


def main():
    with open(os.path.join(ROOT, 'index.html'), encoding='utf-8') as f:
        html = f.read()
    for name in ('plate.jpg', 'cat.webp', 'aux.png', 'shadow.png'):
        with open(os.path.join(ROOT, 'assets', name), 'rb') as f:
            data = base64.b64encode(f.read()).decode('ascii')
        uri = 'data:%s;base64,%s' % (TYPES[os.path.splitext(name)[1]], data)
        ref = "'assets/%s'" % name
        assert ref in html, ref
        html = html.replace(ref, "'%s'" % uri)
    page = '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n' \
           '<meta name="viewport" content="width=device-width, initial-scale=1">\n' + html.replace('<main', '</head>\n<body>\n<main', 1) + '\n</body>\n</html>\n'
    out = os.path.join(ROOT, 'layla-sink-spa.html')
    with open(out, 'w', encoding='utf-8') as f:
        f.write(page)
    print('wrote', out, os.path.getsize(out) // 1024, 'KB')


if __name__ == '__main__':
    main()
