"""오늘(한국 시간) 날짜의 게시물을 인스타그램 공식 API로 올린다. 표준 라이브러리만 쓴다.

  python publish.py --check   대기열과 파일만 검사 (인터넷 연결 없음)
  python publish.py           오늘 게시물 올리기
  python publish.py --dry-run 계정 연결까지만 확인하고 올리지 않기
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
API = os.environ.get("IG_API", "https://graph.instagram.com/v26.0")
POLL = float(os.environ.get("POLL_SECONDS", "20"))


def load(name):
    return json.loads((ROOT / name).read_text("utf-8"))


def call(method, path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    data = urllib.parse.urlencode(params)
    url = f"{API}/{path}"
    req = (urllib.request.Request(url, data.encode(), method="POST") if method == "POST"
           else urllib.request.Request(f"{url}?{data}"))
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # 주소에 토큰이 들어 있으므로 응답 본문만 남긴다
        sys.exit(f"인스타그램 오류 {e.code} ({path}): {e.read().decode(errors='replace')}")


def check(posts):
    bad, seen = [], set()
    for p in posts:
        d = p["date"]
        if d in seen:
            bad.append(f"{d}: 날짜가 겹쳐요")
        seen.add(d)
        n = len(p["files"])
        if p["type"] == "carousel" and not 2 <= n <= 10:
            bad.append(f"{d}: 캐러셀은 2~10장이에요 (지금 {n}장)")
        if p["type"] in ("reel", "image") and n != 1:
            bad.append(f"{d}: 파일이 하나여야 해요")
        if p["type"] not in ("carousel", "reel", "image"):
            bad.append(f"{d}: 모르는 종류 {p['type']}")
        if len(p["caption"]) > 2200 or len(re.findall(r"#\w", p["caption"])) > 30:
            bad.append(f"{d}: 본문은 2,200자, 해시태그는 30개까지예요")
        for f in p["files"] + ([p["cover"]] if p.get("cover") else []):
            path = ROOT / "media" / d / f
            if not path.is_file():
                bad.append(f"{d}: 파일이 없어요 {f}")
            elif f.endswith(".mp4") != (p["type"] == "reel" and f != p.get("cover")):
                bad.append(f"{d}: 파일 형식이 맞지 않아요 {f}")
            elif not f.endswith(".mp4") and path.read_bytes()[:3] != b"\xff\xd8\xff":
                bad.append(f"{d}: 이미지는 JPEG만 돼요 {f}")
    if bad:
        sys.exit("\n".join(bad))


def wait(cid):
    for _ in range(30):
        s = call("GET", cid, fields="status_code,status")
        if s["status_code"] == "FINISHED":
            return
        if s["status_code"] in ("ERROR", "EXPIRED"):
            sys.exit(f"인스타그램이 파일을 처리하지 못했어요: {s}")
        time.sleep(POLL)
    sys.exit("인스타그램 처리가 끝나지 않았어요")


def main():
    posts = load("queue.json")["posts"]
    check(posts)
    if "--check" in sys.argv:
        print(f"게시물 {len(posts)}개 이상 없음")
        return
    today = os.environ.get("POST_DATE") or datetime.now(KST).date().isoformat()
    done = load("published.json")
    me = call("GET", "me", fields="user_id,username")
    print("연결된 계정:", me["username"])
    post = next((p for p in posts if p["date"] == today), None)
    if today in done:
        print(today, "이미 올렸어요")
        return
    if not post:
        print(today, "예정된 게시물이 없어요")
        return
    if not post.get("approved"):
        print(today, "아직 확인 전이라 올리지 않아요:", post["title"])
        return
    if "--dry-run" in sys.argv:
        print("올릴 게시물:", post["title"])
        return

    uid = me["user_id"]
    # 올린 뒤 기록에 실패한 날에도 두 번 올리지 않는다
    recent = call("GET", f"{uid}/media", fields="id,caption,permalink", limit=10)["data"]
    result = next((m for m in recent if (m.get("caption") or "").strip() == post["caption"].strip()), None)
    if not result:
        base = f"{os.environ['MEDIA_BASE']}/media/{today}/"
        if post["type"] == "carousel":
            kids = [call("POST", f"{uid}/media", image_url=base + f, is_carousel_item="true")["id"]
                    for f in post["files"]]
            for k in kids:
                wait(k)
            args = dict(media_type="CAROUSEL", children=",".join(kids))
        elif post["type"] == "reel":
            args = dict(media_type="REELS", video_url=base + post["files"][0], share_to_feed="true")
            if post.get("cover"):
                args["cover_url"] = base + post["cover"]
        else:
            args = dict(image_url=base + post["files"][0])
        cid = call("POST", f"{uid}/media", caption=post["caption"], **args)["id"]
        wait(cid)
        mid = call("POST", f"{uid}/media_publish", creation_id=cid)["id"]
        result = {"id": mid}
    done[today] = {"id": result["id"], "title": post["title"]}
    (ROOT / "published.json").write_text(json.dumps(done, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("올렸어요:", post["title"])


if __name__ == "__main__":
    main()
