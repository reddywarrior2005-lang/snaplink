# SnapLink — no-registration monetized URL shortener

A simple public Flask + SQLite URL shortener. Anyone can create links without an account. Includes custom aliases, an advertising interstitial, public raw-visit statistics and recent links.

## Run locally

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux/Termux:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`.

## Configure ads

1. Apply to an ad network and confirm its current publisher terms allow your URL-shortener/interstitial model.
2. Create an approved ad placement.
3. Set the provider's official ad snippet as the server-side `AD_HTML` environment variable.
4. Set `AD_SECONDS` to a reasonable countdown value (default 5).
5. Test using the provider's preview mode.

No ad account, approval or ad code is included. Do not click your own ads, use bot traffic, disguise traffic sources or encourage invalid clicks. Ad providers may prohibit certain forced-redirect or low-quality traffic models. Actual revenue is decided by the ad network; the dashboard's optional CPM number is only an illustrative estimate.

## Deploy on Render

1. Upload this project to a GitHub repository.
2. Create a Render Web Service and connect the repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add a persistent disk mounted at `/var/data`.
6. Set environment variables:
   - `SECRET_KEY`: long random secret
   - `BASE_URL`: deployed HTTPS URL or custom domain
   - `COOKIE_SECURE`: `1`
   - `DATABASE_PATH`: `/var/data/snaplink.db`
   - `AD_HTML`: approved ad snippet (optional)
   - `AD_SECONDS`: `5`
   - `ESTIMATED_CPM`: `0` unless you want an illustrative estimate
7. Deploy and test link creation, redirects and stats.

## Important security note

No-login mode means anyone can create links and view the public stats page. This is intentionally simple but is not suitable for unrestricted commercial launch without additional protections. Add rate limiting, CSRF protection, abuse reporting/moderation, phishing and malware screening, URL/domain blocklists, privacy/terms pages, monitoring, backups and database management. Public stats disclose link destinations, so consider making stats private or limiting what they reveal. Use a managed database for higher traffic.
