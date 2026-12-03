# Tests tools/update_config.py against a fake GitHub (a small local web server). Run: python3 tools/test_update_config.py
import hashlib, http.server, json, os, shutil, subprocess, sys, tempfile, threading

APK = os.urandom(3 * 1024 * 1024 + 12345)   # about 3 MB of fake APK
SHA = hashlib.sha256(APK).hexdigest()
PORT = 8791
BASE = f"http://localhost:{PORT}"

def release(tag, **kw):
    r = {"tag_name": tag, "draft": False, "prerelease": False,
         "assets": [{"name": "matatu-kings.apk", "browser_download_url": f"{BASE}/dl/matatu-kings.apk"}]}
    r.update(kw); return r

ROUTES = {
    "/repos/o/r/releases/tags/v1.2.3": release("v1.2.3"),
    "/repos/o/r/releases/latest": release("v2.0.0"),
    "/repos/o/r/releases/tags/v3.0.0-beta": release("v3.0.0-beta", prerelease=True),
    "/repos/o/r/releases/tags/v8": release("v8", assets=[{"name": "notes.txt", "browser_download_url": f"{BASE}/dl/notes.txt"}]),
}
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/dl/matatu-kings.apk":
            self.send_response(200); self.send_header("Content-Length", str(len(APK))); self.end_headers(); self.wfile.write(APK); return
        if self.path in ROUTES:
            body = json.dumps(ROUTES[self.path]).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body); return
        self.send_response(404); self.end_headers(); self.wfile.write(b"{}")
srv = http.server.ThreadingHTTPServer(("localhost", PORT), H); threading.Thread(target=srv.serve_forever, daemon=True).start()

ok = bad = 0
def check(name, cond, extra=""):
    global ok, bad
    ok += bool(cond); bad += (not cond); print(("PASS  " if cond else "FAIL  ") + name + (f"  [{extra}]" if extra and not cond else ""))

tmp = tempfile.mkdtemp(); cfgpath = os.path.join(tmp, "config.json")
ORIGINAL = {"version": "1.0.0", "apkUrl": "", "apkSizeMb": None, "sha256": "", "support": {"email": "me@x.com", "whatsapp": ""},
            "legal": {"privacy": "https://p", "terms": "https://t", "deleteAccount": "https://d"}}
def run(tag="", repo="o/r", extra=None):
    json.dump({**ORIGINAL, **(extra or {})}, open(cfgpath, "w"), indent=2)
    env = dict(os.environ, REPO=repo, TAG=tag, CONFIG_PATH=cfgpath, GITHUB_API=BASE, GH_TOKEN="")
    p = subprocess.run([sys.executable, "tools/update_config.py"], env=env, capture_output=True, text=True)
    return p, json.load(open(cfgpath))

p, c = run("v1.2.3")
check("a release with an APK updates the website", p.returncode == 0 and c["apkUrl"] == f"{BASE}/dl/matatu-kings.apk", p.stdout + p.stderr)
check("version is the tag without the leading v", c["version"] == "1.2.3", c["version"])
check("size is measured from the real download", c["apkSizeMb"] == 3, str(c["apkSizeMb"]))
check("SHA-256 fingerprint is correct", c["sha256"] == SHA)
check("an 'updated' date is written", len(c.get("updated", "")) == 10)
check("support contacts and legal links are left alone", c["support"] == ORIGINAL["support"] and c["legal"] == ORIGINAL["legal"])
p, c = run("")
check("no tag given: uses the latest release", p.returncode == 0 and c["version"] == "2.0.0", p.stdout)
p, c = run("v3.0.0-beta")
check("a pre-release does NOT change the website", p.returncode == 0 and c == ORIGINAL, p.stdout)
p, c = run("v8")
check("a release without an APK fails with a clear message", p.returncode == 1 and "no .apk" in p.stdout and c == ORIGINAL, p.stdout)
p, c = run("v404")
check("a missing release is a calm no-op, not a failure", p.returncode == 0 and "No release found" in p.stdout and c == ORIGINAL, p.stdout)

p, c = run("v1.2.3", extra={"trackDownloads": True, "apkUrl": "https://tracker.example/download"})
check("tracking ON: the button keeps the tracker address", p.returncode == 0 and c["apkUrl"] == "https://tracker.example/download", p.stdout)
check("tracking ON: version, size and fingerprint are still updated", c["version"] == "1.2.3" and c["apkSizeMb"] == 3 and c["sha256"] == SHA)
check("tracking ON: the release link is printed for pasting into Supabase", f"{BASE}/dl/matatu-kings.apk" in p.stdout and "external_url" in p.stdout, p.stdout)

# the workflow file is valid YAML and wired to the right things
try:
    import yaml
    wf = yaml.safe_load(open(".github/workflows/release-to-site.yml"))
    on = wf.get(True) or wf.get("on")
    check("workflow runs on a published release and can be run by hand", "release" in on and "workflow_dispatch" in on)
    check("workflow may commit config.json", wf["permissions"]["contents"] == "write")
except ImportError:
    print("SKIP  workflow YAML checks (PyYAML not installed)")
shutil.rmtree(tmp, ignore_errors=True); srv.shutdown()
print(f"\n{ok} passed, {bad} failed"); sys.exit(1 if bad else 0)
