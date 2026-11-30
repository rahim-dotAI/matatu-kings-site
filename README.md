# Matatu Kings – download website

The website where people download the **Matatu Kings** Android app. It is a plain, fast, one-page site
(no framework, no build step). Everything the visitor sees is in the `public/` folder.

* Install help, features, FAQ, QR code for desktop visitors, iPhone notice, mobile download bar: all built in.
* The download button, version, file size and fingerprint come from **`public/config.json`**, and that file is
  updated **automatically** when you publish a release (see "Upload a new APK" below).

---

## 1. One-time setup on Cloudflare (about 5 minutes)

1. Cloudflare dashboard → **Workers & Pages** → **Create application** → **Pages** → **Import an existing Git repository**.
2. Connect GitHub and choose **`matatu-kings-site`** → **Begin setup**.
3. Fill in:

   | Field | Value |
   |---|---|
   | Production branch | `main` |
   | Framework preset | **None** |
   | Build command | *(leave empty)* |
   | Build output directory | **`public`** |

4. **Save and Deploy.** In about a minute the site is live on a `*.pages.dev` address.
5. Open the project → **Custom domains** → **Set up a custom domain** → type your domain (for example
   `matatukings.com` or `play.matatukings.com`) and confirm. The domain is already on Cloudflare, so the DNS
   record is created for you.

From now on, **every change pushed to `main` goes live by itself** within a minute or so.

---

## 2. Upload a new APK (the easy way)

You never have to edit the website to ship a new app version.

1. Open this repo on GitHub → **Releases** → **Draft a new release**.
2. **Choose a tag** → type the version, for example `v1.0.1` → *Create new tag*.
3. Give it a title (for example `Matatu Kings 1.0.1`).
4. Drag your APK file into **Attach binaries by dropping them here** and wait until it finishes uploading.
5. Click **Publish release**.

That is all. A robot (`Update website from release` under the **Actions** tab) then:
* finds the APK you attached,
* measures its size and its SHA-256 fingerprint,
* updates the download link and version in `public/config.json`,

and Cloudflare republishes the site. The download button now serves the new APK. Old releases stay available
on the Releases page.

Good to know
* It works from a phone too: GitHub's website in your phone browser has the same **Releases** page.
* Only one APK per release is used (the first file ending in `.apk`). Any file name is fine.
* Marking a release **Pre-release** (or leaving it as a draft) does **not** change the website. Handy for testing.
* If the robot ever shows a red cross, open it under **Actions**: the message says what to fix
  (usually "no .apk attached"). You can also re-run it: **Actions → Update website from release → Run workflow**.

### Manual alternative
Upload the APK anywhere public, then edit `public/config.json` yourself (`apkUrl`, `version`, `apkSizeMb`).

---

## 3. Changing the website

| I want to change… | Edit |
|---|---|
| Download link, version, size, fingerprint | `public/config.json` (or just publish a release) |
| Support email / WhatsApp (shows a "Still need help?" FAQ item) | `public/config.json` → `support` |
| Privacy / Terms / Delete-account links | `public/config.json` → `legal` |
| Words, FAQ, headings | `public/index.html` (plain HTML, search for the text) |
| Colours, sizes | the `<style>` block at the top of `public/index.html` |
| Pictures | replace the files in `public/assets/` keeping the same names |

You can edit files right on GitHub (open the file → pencil icon → *Commit changes*) and Cloudflare publishes it.

### config.json reference
```json
{
  "version": "1.0.0",              // shown under the button
  "apkUrl": "https://…/matatu-kings.apk",
  "apkSizeMb": 63,                 // shown under the button
  "sha256": "…",                   // optional fingerprint box in the install help
  "support": { "email": "", "whatsapp": "" },
  "legal": { "privacy": "…", "terms": "…", "deleteAccount": "…" }
}
```

### After the domain is final
In `public/index.html`, change `<meta property="og:image" content="assets/og.jpg">` to the full address
(for example `https://matatukings.com/assets/og.jpg`) so WhatsApp and Facebook link previews show the picture.

---

## 4. Checks (optional)

```
python3 tools/test_update_config.py     # the release → website robot (no extra installs)
python3 tools/test_site.py              # the website itself (needs: pip install playwright && playwright install chromium)
python3 tools/build_preview.py          # makes preview.html, the whole site in one file
```
