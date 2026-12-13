# One-time setup (about 30–60 minutes)

The posting runs in **GitHub Actions**. Your account keys are stored as **encrypted GitHub secrets**:
repo → *Settings → Secrets and variables → Actions → New repository secret*.
Never put keys in files in this repo (it's public) or paste them into a chat.

| Secret | What it is |
|---|---|
| `GROQ_API_KEY` | only needed if you run the editor outside Claude (console.groq.com → API Keys) |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` | YouTube |
| `IG_USER_ID`, `IG_ACCESS_TOKEN` | Instagram |
| `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN` | TikTok |

Any platform with missing secrets is simply skipped, so you can set them up one at a time.

---

## 1. YouTube (easiest)
1. Go to <https://console.cloud.google.com> → create a project.
2. *APIs & Services → Library* → enable **YouTube Data API v3**.
3. *OAuth consent screen* → External → fill in the app name and your email → add yourself as a test user.
   Then click **Publish app** (set to "In production"). Otherwise your login expires every 7 days.
   You don't need Google verification for personal use; just click through the "unverified app" warning when you log in.
4. *Credentials → Create credentials → OAuth client ID* → type **Desktop app**.
   Save the client ID and secret as `YT_CLIENT_ID` and `YT_CLIENT_SECRET`.
5. On your computer (with Python and `pip install requests`):
   ```bash
   YT_CLIENT_ID=... YT_CLIENT_SECRET=... python -m autopost.auth youtube
   ```
   Approve, paste back the `http://localhost/?code=...` address (the page itself will fail to load, that's expected),
   and save the printed token as `YT_REFRESH_TOKEN`.

> New API projects get 10,000 quota units/day, and one upload costs about 1,600, so you can post about 6 videos/day.

## 2. Instagram Reels
Requirements: an Instagram **Business or Creator** account, linked to a **Facebook Page**.
1. <https://developers.facebook.com> → *My Apps → Create app* → type **Business**.
2. Add the **Instagram** product (Graph API, *Facebook Login for Business*). Permissions needed:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`.
3. Best token (doesn't expire): <https://business.facebook.com> → *Settings → Users → System users* → add one (Admin)
   → *Assign assets*: your Page + Instagram account + the app → **Generate token** with the permissions above
   → save it as `IG_ACCESS_TOKEN`.
4. Find your Instagram user ID in the Graph API Explorer: `GET /me/accounts?fields=instagram_business_account`
   → the `instagram_business_account.id` value is your `IG_USER_ID`.

## 3. TikTok
1. <https://developers.tiktok.com> → *Manage apps → Connect an app*.
2. Add the products **Login Kit** and **Content Posting API** (turn on *Direct Post*).
   Scopes: `user.info.basic`, `video.upload`, `video.publish`.
3. In Login Kit, add a **Redirect URI**: any https page you control (e.g. your website).
4. Save the client key and secret as `TIKTOK_CLIENT_KEY` and `TIKTOK_CLIENT_SECRET`, then on your computer:
   ```bash
   TIKTOK_CLIENT_KEY=... TIKTOK_CLIENT_SECRET=... TIKTOK_REDIRECT_URI=https://your-site/callback \
     python -m autopost.auth tiktok
   ```
   Save the printed token as `TIKTOK_REFRESH_TOKEN` (it lasts about 1 year; re-run this step when it expires).
5. **Important:** until TikTok **audits** your app (submit it for review in the developer portal),
   API posts can only be **private (only me)**. The script falls back to private automatically.
   If you'd rather finish posts in the TikTok app until then, set `tiktok.mode: draft` in `config.yaml`;
   videos then show up in your TikTok inbox, ready to post.

---

## How a video flows
1. You upload a clip (to Claude, or `python -m autopost.edit` yourself).
2. The editor makes `out/<clip>/<clip> - Shorts Edit.mp4` + `post.json` (titles/captions).
3. `python -m autopost.queue out/<clip>/` uploads both to a temporary release called `autopost-queue`
   and starts the **autopost** workflow, which posts everywhere and then deletes the queued files.
   Results show on the workflow run's summary page (Actions tab).

> Because this repo is public, a queued video can be downloaded by anyone who finds it, during the
> few minutes before it's posted. If that matters to you, make the repo private
> (Settings → General → Danger zone). Actions on private repos include 2,000 free minutes/month.
