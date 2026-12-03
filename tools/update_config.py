#!/usr/bin/env python3
"""Updates public/config.json from a GitHub release, so publishing an APK updates the website by itself.

Reads the release (the one named in TAG, or the latest), finds the .apk attached to it, downloads it once to
measure its size and SHA-256 fingerprint, and writes version / apkUrl / apkSizeMb / sha256 / updated into config.json.
When config.json has "trackDownloads": true, apkUrl is left alone (the button must keep going through the tracker);
the release link is printed so it can be pasted into Supabase.
Everything else in config.json (support contacts, legal links) is left untouched.

Environment: REPO (owner/name), TAG (optional), GH_TOKEN (optional), CONFIG_PATH (default public/config.json),
GITHUB_API (default https://api.github.com; only changed by the tests).
Exit codes: 0 = updated or nothing to do, 1 = the release has no .apk attached.
"""
import datetime
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("GITHUB_API", "https://api.github.com").rstrip("/")
REPO = os.environ.get("REPO", "")
TAG = os.environ.get("TAG", "").strip()
TOKEN = os.environ.get("GH_TOKEN", "")
CONFIG = os.environ.get("CONFIG_PATH", "public/config.json")


def get(url, auth=True):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "matatu-kings-site"}
    if auth and TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=300)


def main() -> int:
    if not REPO:
        print("REPO is not set")
        return 1
    url = f"{API}/repos/{REPO}/releases/tags/{TAG}" if TAG else f"{API}/repos/{REPO}/releases/latest"
    try:
        release = json.load(get(url))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            print("::notice::No release found yet, nothing to update. Publish a release with the APK attached.")
            return 0
        raise
    if release.get("draft") or release.get("prerelease"):
        print(f"::notice::Release {release.get('tag_name')} is a draft or pre-release, so the website was not changed.")
        return 0

    apks = [a for a in release.get("assets", []) if a.get("name", "").lower().endswith(".apk")]
    if not apks:
        print(f"::error::Release {release.get('tag_name')} has no .apk file attached. "
              "Edit the release, drag the APK into 'Attach binaries', and save.")
        return 1
    apk = apks[0]

    # The repository is public, so the public download link works without a token.
    sha, size = hashlib.sha256(), 0
    with get(apk["browser_download_url"], auth=False) as resp:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            sha.update(chunk)
            size += len(chunk)
    if size == 0:
        print("::error::The attached APK is empty.")
        return 1

    with open(CONFIG, encoding="utf-8") as f:
        cfg = json.load(f)
    cfg["version"] = str(release["tag_name"]).lstrip("vV")
    tracking = bool(cfg.get("trackDownloads"))
    if not tracking:
        cfg["apkUrl"] = apk["browser_download_url"]
    cfg["apkSizeMb"] = max(1, round(size / 1048576))
    cfg["sha256"] = sha.hexdigest()
    cfg["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    if tracking:
        print("::notice::Download tracking is ON, so the website button keeps using the tracker. To serve this release, "
              "paste this link into Supabase (table apk_settings, column external_url): " + apk["browser_download_url"])
    else:
        print(f"::notice::Website now offers {apk['name']} ({cfg['apkSizeMb']} MB, version {cfg['version']}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
