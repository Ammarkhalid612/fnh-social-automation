#!/usr/bin/env python3
"""
F&H Print - one-off IMAGE poster (runs in GitHub Actions).
Posts a single image (hosted in this repo, served via jsDelivr) + caption
to Instagram (feed) and Facebook (Page photo).

Secrets / env expected:
  META_TOKEN  - permanent System User token
  IG_ID       - Instagram business account id
  PAGE_ID     - Facebook Page id
  GH_REPO     - "owner/repo" for building the jsDelivr URL
Inputs via env:
  IMAGE_FILE  - filename under graphics/ (e.g. FNH_Sunday_GangSheet.png)
  CAPTION     - the post caption text
Optional:
  GH_REF      - branch/tag/commit for jsDelivr (default "master"); workflow passes the commit SHA
  DRY_RUN     - "1" = build the IG container only, do NOT publish (no public post)
"""
import os, sys, time, json, urllib.parse, urllib.request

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

def ig_image_container(ig, image_url, caption, token, attempts=3):
    """Create an Instagram image container and wait until FINISHED.
    Images are quick, but IG can still return a transient processing ERROR,
    so we rebuild a fresh container up to `attempts` times."""
    last = None
    for attempt in range(1, attempts + 1):
        print("\n[IG] creating image container (attempt %d/%d)..." % (attempt, attempts))
        c = http("POST", "%s/%s/media" % (GRAPH, ig),
                 {"image_url": image_url, "caption": caption, "access_token": token})
        cid = c["id"]
        print("[IG] container:", cid)
        status = None
        for i in range(15):  # ~75s max; images finish fast
            s = http("GET", "%s/%s" % (GRAPH, cid),
                     {"fields": "status_code,status", "access_token": token})
            status = s.get("status_code")
            print("[IG] status:", status)
            if status == "FINISHED":
                return cid
            if status == "ERROR":
                last = s.get("status")
                print("[IG] processing ERROR:", last)
                break
            time.sleep(5)
        else:
            last = "not ready in time (last status: %s)" % status
            print("[IG]", last)
        if attempt < attempts:
            wait = 20 * attempt
            print("[IG] transient failure - retrying in %ds..." % wait)
            time.sleep(wait)
    raise RuntimeError("IG image failed after %d attempts: %s" % (attempts, last))

def main():
    token = os.environ["META_TOKEN"]
    ig    = os.environ["IG_ID"]
    page  = os.environ["PAGE_ID"]
    repo  = os.environ["GH_REPO"]
    ref   = os.environ.get("GH_REF") or "master"
    image_file = os.environ["IMAGE_FILE"].replace("\\", "/").split("/")[-1]
    caption = os.environ.get("CAPTION") or ""
    dry = os.environ.get("DRY_RUN") == "1"

    image_url = "https://cdn.jsdelivr.net/gh/%s@%s/graphics/%s" % (repo, ref, urllib.parse.quote(image_file))
    print("Image URL:", image_url)
    print("Caption (first 80):", caption[:80])

    # ---------- INSTAGRAM (feed image) ----------
    cid = ig_image_container(ig, image_url, caption, token)
    if dry:
        print("[IG] DRY_RUN - not publishing. Container OK:", cid)
    else:
        p = http("POST", "%s/%s/media_publish" % (GRAPH, ig),
                 {"creation_id": cid, "access_token": token})
        print("[IG] PUBLISHED:", p["id"])

    # ---------- FACEBOOK (Page photo) ----------
    print("\n[FB] getting page token...")
    pt = http("GET", "%s/%s" % (GRAPH, page),
              {"fields": "access_token", "access_token": token})["access_token"]
    if dry:
        print("[FB] DRY_RUN - skipping FB post.")
    else:
        fb = http("POST", "%s/%s/photos" % (GRAPH, page),
                  {"url": image_url, "caption": caption, "access_token": pt})
        print("[FB] POSTED photo id:", fb.get("id") or fb.get("post_id"))

    print("\nDONE")
    return 0

if __name__ == "__main__":
    sys.exit(main())
