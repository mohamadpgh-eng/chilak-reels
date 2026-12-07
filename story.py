"""Post the finished reel as an Instagram STORY, about once a day (free tiers: bundle.social 20/mo, Upload-Post 10/mo).
env: ID, URL (public mp4), BUNDLE_KEY, BUNDLE_TEAM, UPLOADPOST_KEY, UPLOADPOST_USER, STORY_HOURS (Tehran hours, default "12,13,14")
"""
import datetime, json, os, urllib.error, urllib.request

ID, URL = os.environ.get("ID", ""), os.environ.get("URL", "")
hours = [int(h) for h in (os.environ.get("STORY_HOURS") or "12,13,14").split(",") if h.strip()]
now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(hours=3, minutes=30)   # Tehran time
if now.hour not in hours:
    print("story: not a story slot (Tehran hour %d)" % now.hour); raise SystemExit(0)


def call(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=dict(headers, **{
        "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "Mozilla/5.0 (chilak-reels)"}))
    try:
        return json.loads(urllib.request.urlopen(req, timeout=180).read() or b"{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError("%s %s" % (e.code, e.read()[:300]))


def bundle():
    key, team = os.environ.get("BUNDLE_KEY", "").strip(), os.environ.get("BUNDLE_TEAM", "").strip()
    if not key or not team: return False
    h = {"x-api-key": key}
    up = call("https://api.bundle.social/api/v1/upload/from-url", {"teamId": team, "url": URL}, h)
    post = call("https://api.bundle.social/api/v1/post/", {
        "teamId": team, "title": "story " + ID, "status": "SCHEDULED",
        "postDate": (datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) + datetime.timedelta(minutes=2)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "socialAccountTypes": ["INSTAGRAM"],
        "data": {"INSTAGRAM": {"type": "STORY", "uploadIds": [up["id"]]}}}, h)
    print("story via bundle.social:", post.get("id"), post.get("status"))
    return True


def uploadpost():
    key, user = os.environ.get("UPLOADPOST_KEY", "").strip(), os.environ.get("UPLOADPOST_USER", "").strip()
    if not key or not user: return False
    import subprocess
    subprocess.run(["curl", "-sfL", "-o", "/tmp/story.mp4", URL], check=True)
    r = subprocess.run(["curl", "-s", "-X", "POST", "https://api.upload-post.com/api/upload",
                        "-H", "Authorization: Apikey " + key, "-F", "video=@/tmp/story.mp4",
                        "--form-string", "user=" + user, "--form-string", "platform[]=instagram",
                        "--form-string", "media_type=STORIES", "--form-string", "title=" + ID],
                       capture_output=True, text=True, timeout=600)
    print("story via upload-post:", r.stdout[:300])
    return '"success":true' in r.stdout.replace(" ", "")


for name, fn in (("bundle", bundle), ("upload-post", uploadpost)):
    try:
        if fn(): break
    except Exception as e:
        print("story", name, "failed:", e)
