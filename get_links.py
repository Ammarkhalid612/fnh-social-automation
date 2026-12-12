#!/usr/bin/env python3
"""Read-only: fetch public permalinks for an IG media id and/or FB photo id. No posting."""
import os, json, urllib.parse, urllib.request
GRAPH = "https://graph.facebook.com/v21.0"

def http(url, fields):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(fields), method="GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))

token = os.environ["META_TOKEN"]
page  = os.environ["PAGE_ID"]
ig_media = os.environ.get("IG_MEDIA_ID", "").strip()
fb_photo = os.environ.get("FB_PHOTO_ID", "").strip()

if ig_media:
    try:
        r = http("%s/%s" % (GRAPH, ig_media), {"fields": "permalink", "access_token": token})
        print("IG_LINK:", r.get("permalink"))
    except Exception as e:
        print("IG error:", e)

if fb_photo:
    try:
        pt = http("%s/%s" % (GRAPH, page), {"fields": "access_token", "access_token": token})["access_token"]
        r = http("%s/%s" % (GRAPH, fb_photo), {"fields": "link", "access_token": pt})
        link = r.get("link")
        if link and link.startswith("/"):
            link = "https://www.facebook.com" + link
        print("FB_LINK:", link)
        # also surface the owning page post id for a fallback URL
        try:
            r2 = http("%s/%s" % (GRAPH, fb_photo), {"fields": "page_story_id", "access_token": pt})
            if r2.get("page_story_id"):
                print("FB_POST:", "https://www.facebook.com/" + r2["page_story_id"].replace("_", "/posts/"))
        except Exception:
            pass
    except Exception as e:
        print("FB error:", e)
