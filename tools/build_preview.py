# Makes preview.html: the whole site in ONE self-contained file (images and the QR library inlined),
# handy for sharing a quick preview. Run from the repo root: python3 tools/build_preview.py [out.html]
import base64, re, sys, mimetypes, pathlib
root = pathlib.Path('public')
html = (root / 'index.html').read_text()
def data_uri(path):
    p = root / path
    mime = mimetypes.guess_type(p.name)[0] or ('image/webp' if p.suffix == '.webp' else 'application/octet-stream')
    return f'data:{mime};base64,' + base64.b64encode(p.read_bytes()).decode()
qr = (root / 'assets/qrcode.min.js').read_text()
html = html.replace('<script src="assets/qrcode.min.js"></script>', '<script>\n' + qr + '\n</script>')
html = re.sub(r'(src|href)="(assets/[^"]+\.(?:webp|png|jpg|ico))"', lambda m: f'{m.group(1)}="{data_uri(m.group(2))}"', html)
out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'preview.html')
out.write_text(html); print(out, round(len(html) / 1024), 'KB')
