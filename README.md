# F&H Print — daily social automation

Posts one reel + caption per day to **Instagram (@fnhprint)** and **Facebook (F&H Print Inc.)**, automatically, in the cloud. No computer needs to be on.

## How it works
- **Reels** live in `reels/` and are served to Meta via the **jsDelivr CDN** (jsDelivr does not re-transcode, so videos stay Instagram-ready).
- **`december_2026_calendar.csv`** has one row per day: date, reel file, caption + hashtags.
- **`post_today.py`** finds today's row, creates the Instagram Reel (video_url → container → publish) and posts the same video to the Facebook Page.
- **`.github/workflows/daily-post.yml`** runs it every day at **11:30 AM New York time** (16:30 UTC) via GitHub Actions.

## Secrets (Settings → Secrets and variables → Actions)
- `META_TOKEN` — permanent Meta System User token
- `IG_ID` — Instagram business account id
- `PAGE_ID` — Facebook Page id

## Manual run / test
Actions tab → **Daily social post** → **Run workflow**. Optional inputs:
- `post_date` = `YYYY-MM-DD` to post a specific day
- `dry_run` = `1` to only build the reel (no public post)

## Notes
- Captions are UTF-8 (emojis safe).
- To keep scheduled runs active long-term, push a small change every ~2 months (GitHub pauses cron on repos with no recent activity).
