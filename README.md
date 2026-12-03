# Matatu Kings – download website

The website where people download the **Matatu Kings** Android app. It is a plain, fast, one-page site
(no framework, no build step). Everything the visitor sees is in the `public/` folder.

* Install help, features, FAQ, QR code for desktop visitors, iPhone notice, mobile download bar: all built in.
* Downloads go through a Supabase tracker that counts every download and sends the visitor to the APK (see
  "Put the APK online" below). Other settings (support contacts, legal links) live in **`public/config.json`**.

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

## 2. Put the APK online (every download is counted)

The **Download** button does not link straight to the file. It goes through your Supabase project
(`download` function), which records the download and then sends the visitor to the APK.
You manage the file in Supabase, not in this repo.

**A. APK of 50 MB or less: upload it to Supabase Storage**
1. Supabase dashboard → **Storage** → bucket **`apk`** → **Upload file**.
2. Name it with the version, for example `matatu-kings-1.0.1.apk`. The **newest** `.apk` in the bucket is the one served.
3. Done. The website shows the version (from the file name) and the size automatically.

**B. APK bigger than 50 MB (the free Supabase plan's per-file limit): host it on GitHub, point Supabase at it**
1. In this repo: **Releases → Draft a new release**, tag `v1.0.1`, drag the APK in, **Publish release**.
2. Right-click the APK under **Assets** → **Copy link address**.
3. Supabase → **Table Editor** → **`apk_settings`** → fill **`external_url`** with that link
   (and optionally `version` and `size_mb`) → **Save**. A link in `external_url` takes priority over Storage;
   clear it to go back to Storage.

(When you publish a release, a robot in this repo also measures the APK and writes the version, size and SHA-256 into
`public/config.json`, and prints the link to paste into Supabase. It never changes the button's address while tracking is on.)

## 3. See who downloaded

Supabase → **Table Editor** → **`apk_downloads`** (one row per download), or run in the **SQL editor**:

```sql
-- per day: downloads, unique visitors, unique IPs
select * from apk_download_daily limit 30;

-- the latest real downloads
select created_at, ip, country, coalesce(hint_model, device_model) as phone, android_version, browser, visitor_id
from apk_downloads where outcome = 'redirected' and not is_bot order by id desc limit 50;

-- which phones download most
select coalesce(hint_model, device_model, 'unknown') as phone, count(*) from apk_downloads
where outcome = 'redirected' and not is_bot group by 1 order by 2 desc limit 20;
```
What is recorded: time, IP address, country (when available), browser, phone model and Android version as the browser reports
them, an anonymous visitor ID kept in the visitor's browser, screen size, language, timezone, and the page they came from.
A phone's real hardware ID (IMEI, Android ID) is **not** available to websites, so it cannot be recorded.
`outcome` is `redirected` (served), `no_file` (nothing uploaded yet) or `rate_limited` (more than 60 downloads in an hour from one IP).
Only you (dashboard / SQL) and the function can read these tables; the public cannot.

**Privacy:** an IP address is personal data. The site tells visitors what is recorded (under the Download button and in the FAQ);
make sure your Privacy Policy says the same, and decide how long you keep the data.
To delete IP addresses older than 6 months: `update apk_downloads set ip = null where created_at < now() - interval '180 days';`

## 3. Changing the website

| I want to change… | Edit |
|---|---|
| Which APK is offered | Supabase (Storage upload, or `apk_settings.external_url`), see section 2 |
| Support email / WhatsApp (shows a "Still need help?" FAQ item) | `public/config.json` → `support` |
| Privacy / Terms / Delete-account links | `public/config.json` → `legal` |
| Words, FAQ, headings | `public/index.html` (plain HTML, search for the text) |
| Colours, sizes | the `<style>` block at the top of `public/index.html` |
| Pictures | replace the files in `public/assets/` keeping the same names |

You can edit files right on GitHub (open the file → pencil icon → *Commit changes*) and Cloudflare publishes it.

### config.json reference
```json
{
  "version": "1.0.0",              // fallback, shown under the button (the tracker's live value wins)
  "apkUrl": "https://<project>.supabase.co/functions/v1/download",   // the Supabase tracker
  "trackDownloads": true,          // send visitor details with the download and read version/size from the tracker
  "apkSizeMb": null,               // fallback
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
