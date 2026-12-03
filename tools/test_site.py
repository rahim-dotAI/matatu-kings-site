# Behaviour tests for the download site (needs: pip install playwright; python3 -m playwright install chromium).
# Run from the repo root: python3 tools/test_site.py
import json, shutil, subprocess, tempfile, time, os, sys
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright

ANDROID = 'Mozilla/5.0 (Linux; Android 13; SM-A135F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36'
IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
tmp = tempfile.mkdtemp()
site = os.path.join(tmp, 'site'); shutil.copytree('public', site)
def write_cfg(c): json.dump(c, open(os.path.join(site, 'config.json'), 'w'))
srv = subprocess.Popen(['python3', '-m', 'http.server', '8766', '--directory', site], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
ok = bad = 0
def check(name, cond, extra=''):
    global ok, bad
    ok += cond; bad += (not cond)
    print(('PASS  ' if cond else 'FAIL  ') + name + (f'  [{extra}]' if extra and not cond else ''))
URL = 'http://localhost:8766/index.html'
try:
  with sync_playwright() as p:
    b = p.chromium.launch()
    def page(ua=None, w=390, h=844, mobile=True):
        ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile, user_agent=ua)
        pg = ctx.new_page(); pg.errs = []
        pg.on('pageerror', lambda e: pg.errs.append(str(e)))
        pg.on('console', lambda m: pg.errs.append(m.text) if m.type == 'error' else None)
        return pg

    # ---- 1. link NOT set yet
    write_cfg({'version': '1.0.0', 'apkUrl': ''})
    pg = page(ANDROID); pg.goto(URL, wait_until='networkidle')
    pg.click('#heroCta [data-download]'); pg.wait_for_timeout(300)
    t = pg.inner_text('#toast')
    check('no apkUrl: clicking Download explains how to set it (does not navigate)', 'apkUrl' in t and pg.url.endswith('index.html'), t)
    check('no apkUrl: page has no script errors', not pg.errs, str(pg.errs))

    # ---- 2. link set (Android phone)
    write_cfg({'version': '2.3.1', 'apkUrl': 'http://localhost:8766/matatu-kings.apk', 'apkSizeMb': 63,
               'sha256': 'ab12cd34', 'support': {'email': 'help@example.com', 'whatsapp': '+256700000000'}})
    open(os.path.join(site, 'matatu-kings.apk'), 'wb').write(b'PK\x03\x04fake apk')
    pg = page(ANDROID); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(400)
    hrefs = pg.eval_on_selector_all('[data-download]', 'els => els.map(e => e.href)')
    check('all 4 download buttons point at the configured APK', len(hrefs) == 4 and all(h == 'http://localhost:8766/matatu-kings.apk' for h in hrefs), str(hrefs))
    check('version and size come from config.json', 'v2.3.1' in pg.inner_text('#heroCta') and '63 MB' in pg.inner_text('#heroCta'), pg.inner_text('#heroCta'))
    with pg.expect_download() as dl: pg.click('#heroCta [data-download]')
    check('clicking Download really downloads the APK', dl.value.suggested_filename == 'matatu-kings.apk', dl.value.suggested_filename)
    pg.wait_for_timeout(300)
    check('a helpful "download started" toast appears', 'Install' in pg.inner_text('#toast') and pg.is_visible('#toast'))
    check('fingerprint box shown when sha256 is set', pg.is_visible('#shaBox') or not pg.get_attribute('#shaBox', 'hidden') is not None)
    check('support box shown with email + WhatsApp link', pg.is_visible('#supportBox') and 'help@example.com' in pg.text_content('#supportBox') and 'wa.me/256700000000' in pg.eval_on_selector('[data-support-wa]', 'e => e.href'))
    check('QR hidden on an Android phone', not pg.is_visible('#qrBox'))
    check('iPhone note hidden on Android', not pg.is_visible('.ios-only'))
    # dock: hidden at top, visible after scrolling past the hero button
    check('mobile download bar hidden at the top', 'show' not in (pg.get_attribute('#dock', 'class') or ''))
    pg.evaluate('window.scrollTo(0, 1500)'); pg.wait_for_timeout(600)
    check('mobile download bar appears after scrolling', 'show' in (pg.get_attribute('#dock', 'class') or ''))
    check('Android: no script errors', not pg.errs, str(pg.errs))
    # no horizontal scroll on a phone
    sw = pg.evaluate('[document.documentElement.scrollWidth, innerWidth]'); check('no sideways scrolling on a phone', sw[0] <= sw[1], str(sw))

    # ---- 3. iPhone
    pg = page(IPHONE); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(300)
    check('iPhone: "Android only" note is shown', pg.is_visible('.ios-only'))
    pg.click('#heroCta [data-download]'); pg.wait_for_timeout(300)
    check('iPhone: download is blocked with a friendly message', 'Android' in pg.inner_text('#toast') and pg.url.endswith('index.html'))

    # ---- 4. desktop
    pg = page(None, 1440, 900, mobile=False); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(400)
    check('desktop: QR code is shown', pg.is_visible('#qrBox') and pg.eval_on_selector('#qr', 'e => !!e.querySelector("svg")'))
    check('desktop: "scan the QR" hint is shown', pg.is_visible('.desk-only'))
    check('desktop: mobile bar not shown', not pg.is_visible('#dock'))
    pg.evaluate('document.querySelector("#qrBox").scrollIntoView()'); pg.wait_for_timeout(300)
    pg.locator('#qrBox').screenshot(path=os.path.join(tmp, 'qr.png'))
    # decode the QR image and compare with the page address
    try:
        import cv2
        img = cv2.imread(os.path.join(tmp, 'qr.png')); big = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST)
        txt, _, _ = cv2.QRCodeDetector().detectAndDecode(big)
        check('desktop: QR code decodes to this page\'s address', txt == URL, txt)
    except ImportError:
        print('SKIP  QR decode (opencv not installed)')
    check('desktop: no script errors', not pg.errs, str(pg.errs))
    pg.keyboard.press('Tab'); check('keyboard: first Tab goes to "Skip to content"', pg.evaluate('document.activeElement.className') == 'skip')

    # ---- 5. download tracking (the Supabase tracker is simulated)
    TRACKER = 'https://tracker.test/functions/v1/download'
    write_cfg({'version': '1.0.0', 'apkUrl': TRACKER, 'trackDownloads': True})
    def tracker(pg, avail=True):
        seen = []
        def handler(route, request):
            if 'info=1' in request.url:
                route.fulfill(status=200, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'},
                              body=json.dumps({'available': avail, 'version': '3.4.5' if avail else None, 'sizeMb': 41 if avail else None}))
            else:
                seen.append(request.url)
                route.fulfill(status=200, headers={'content-type': 'application/octet-stream', 'content-disposition': 'attachment; filename="matatu-kings.apk"'}, body=b'PK\x03\x04fake')
        pg.context.route('https://tracker.test/**', handler)
        return seen
    pg = page(ANDROID); seen = tracker(pg); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(600)
    hero = pg.inner_text('#heroCta')
    check('tracking: version and size are read from the tracker', 'v3.4.5' in hero and '41 MB' in hero, hero)
    check('tracking: the page tells visitors what is recorded', 'IP address' in pg.inner_text('.fine-note') and pg.is_visible('.fine-note a'))
    with pg.expect_download() as dl: pg.click('#heroCta [data-download]')
    qs = parse_qs(urlparse(seen[-1]).query)
    check('tracking: the download request carries an anonymous visitor id', len(qs.get('vid', [''])[0]) >= 32, str(qs))
    check('tracking: ... plus screen size, language and timezone', all(k in qs for k in ('scr', 'lang', 'tz')), str(qs))
    check('tracking: the file still downloads normally', dl.value.suggested_filename == 'matatu-kings.apk')
    vid1 = qs['vid'][0]
    pg.reload(wait_until='networkidle'); pg.wait_for_timeout(500)
    with pg.expect_download() as dl2: pg.click('#heroCta [data-download]')
    check('tracking: the visitor id is the same on the next visit', parse_qs(urlparse(seen[-1]).query)['vid'][0] == vid1)
    check('tracking: no script errors', not pg.errs, str(pg.errs))
    pg = page(ANDROID); seen = tracker(pg, avail=False); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(600)
    pg.click('#heroCta [data-download]'); pg.wait_for_timeout(300)
    check('tracking: nothing uploaded yet -> friendly message, and no request is sent to the tracker', 'not uploaded' in pg.inner_text('#toast') and not seen, str(seen))
    pg = page(ANDROID); tracker(pg); pg.goto(URL + '?dl=unavailable', wait_until='networkidle'); pg.wait_for_timeout(400)
    check('tracking: the tracker can send people back with a message', 'not available' in pg.inner_text('#toast'))
    pg = page(ANDROID); tracker(pg); pg.goto(URL + '?dl=busy', wait_until='networkidle'); pg.wait_for_timeout(400)
    check('tracking: too-many-downloads message', 'downloaded a lot' in pg.inner_text('#toast'))

    # ---- 6. config.json missing entirely -> sensible defaults, no crash
    os.remove(os.path.join(site, 'config.json'))
    pg = page(ANDROID); pg.goto(URL, wait_until='networkidle'); pg.wait_for_timeout(300)
    check('config.json missing: page still works with defaults', 'v1.0.0' in pg.inner_text('#heroCta') and not [e for e in pg.errs if '404' not in e], str(pg.errs))
    b.close()
finally:
    srv.terminate(); shutil.rmtree(tmp, ignore_errors=True)
print(f'\n{ok} passed, {bad} failed'); sys.exit(1 if bad else 0)
