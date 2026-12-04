#!/usr/bin/env python3
"""
F&H Print - daily social poster (runs in GitHub Actions, no PC needed).
Posts today's reel + caption to Instagram and Facebook.
Reels are hosted on this repo and served via jsDelivr CDN (no re-transcode).

Secrets / env expected:
  META_TOKEN  - permanent System User token
  IG_ID       - Instagram business account id
  PAGE_ID     - Facebook Page id
  GH_REPO     - "owner/repo" for building jsDelivr URLs (e.g. Ammarkhalid612/fnh-social-automation)
Optional:
  GH_REF      - branch/tag/commit for jsDelivr (default "master"); workflow passes the commit SHA
  POST_DATE   - YYYY-MM-DD override (for manual test); default = today in America/New_York
  DRY_RUN     - "1" to only build the container and NOT publish (no public post)
"""
import os, sys, csv, time, json, datetime, urllib.parse, urllib.request

GRAPH = "https://graph.facebook.com/v21.0"

def eprint(*a): print(*a, file=sys.stderr, flush=True)

def http(method, url, fields):
    data = urllib.parse.urlencode(fields).encode("utf-8")
    if method == "GET":
        req = urllib.request.Request(url + "?" + data.decode(), method="GET")
    else:
        req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError("HTTP %s: %s" % (e.code, body))

def today_et():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    except Exception:
        # December = EST (UTC-5)
        return (datetime.datetime.utcnow() - datetime.timedelta(hours=5)).strftime("%Y-%m-%d")

def already_posted_today(page, token, the_date):
    """True if the FB Page already has a video posted on the_date (America/New_York).
    Prevents a duplicate when both the scheduled run and a manual run fire the same day."""
    try:
        r = http("GET", "%s/%s/videos" % (GRAPH, page),
                 {"fields": "created_time", "limit": "1", "access_token": token})
        data = r.get("data") or []
        if not data:
            return False
        ct = data[0].get("created_time")  # e.g. 2026-12-04T21:01:06+0000
        dt = datetime.datetime.strptime(ct, "%Y-%m-%dT%H:%M:%S%z")
        try:
            from zoneinfo import ZoneInfo
            et = dt.astimezone(ZoneInfo("America/New_York"))
        except Exception:
            et = dt.astimezone(datetime.timezone(datetime.timedelta(hours=-5)))
        return et.strftime("%Y-%m-%d") == the_date
    except Exception as e:
        eprint("[GUARD] check failed (will post anyway):", e)
        return False

def main():
    token = os.environ["META_TOKEN"]
    ig    = os.environ["IG_ID"]
    page  = os.environ["PAGE_ID"]
    repo  = os.environ["GH_REPO"]
    ref   = os.environ.get("GH_REF") or "master"
    the_date = os.environ.get("POST_DATE") or today_et()
    dry = os.environ.get("DRY_RUN") == "1"

    # find today's row
    row = None
    with open("december_2026_calendar.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["date"] == the_date:
                row = r; break
    if not row:
        eprint("No calendar row for %s - nothing to post today." % the_date)
        return 0

    basename = row["media_file"].replace("\\", "/").split("/")[-1]
    video_url = "https://cdn.jsdelivr.net/gh/%s@%s/reels/%s" % (repo, ref, urllib.parse.quote(basename))
    caption = row["instagram_facebook_caption"]
    print("Date:", the_date)
    print("Reel:", row["reel_title"])
    print("Video URL:", video_url)

    # ---------- DUPLICATE GUARD ----------
    # Skip if a reel was already posted today (e.g. scheduled run + manual run on the same day).
    # Set FORCE_POST=1 to override and post anyway.
    force = os.environ.get("FORCE_POST") == "1"
    if not dry and not force and already_posted_today(page, token, the_date):
        print("[GUARD] A reel was already posted today (%s ET). Skipping to avoid a duplicate." % the_date)
        return 0

    # ---------- INSTAGRAM (Reel) ----------
    print("\n[IG] creating reel container...")
    c = http("POST", "%s/%s/media" % (GRAPH, ig),
             {"media_type": "REELS", "video_url": video_url, "caption": caption, "access_token": token})
    cid = c["id"]
    print("[IG] container:", cid)
    status = None
    for i in range(40):  # ~ up to 6-7 min
        time.sleep(10)
        s = http("GET", "%s/%s" % (GRAPH, cid),
                 {"fields": "status_code,status", "access_token": token})
        status = s.get("status_code")
        print("[IG] status:", status)
        if status == "FINISHED":
            break
        if status == "ERROR":
            raise RuntimeError("IG processing error: %s" % s.get("status"))
    if status != "FINISHED":
        raise RuntimeError("IG reel not ready in time (last: %s)" % status)
    if dry:
        print("[IG] DRY_RUN - not publishing. Container OK:", cid)
    else:
        p = http("POST", "%s/%s/media_publish" % (GRAPH, ig),
                 {"creation_id": cid, "access_token": token})
        print("[IG] PUBLISHED:", p["id"])

    # ---------- FACEBOOK (Page video) ----------
    print("\n[FB] getting page token...")
    pt = http("GET", "%s/%s" % (GRAPH, page),
              {"fields": "access_token", "access_token": token})["access_token"]
    if dry:
        print("[FB] DRY_RUN - skipping FB post.")
    else:
        fb = http("POST", "%s/%s/videos" % (GRAPH, page),
                  {"file_url": video_url, "description": caption, "access_token": pt})
        print("[FB] POSTED video id:", fb.get("id"))

    print("\nDONE for", the_date)
    return 0

if __name__ == "__main__":
    sys.exit(main())
