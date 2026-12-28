"""오늘(한국 시간) 날짜의 게시물을 인스타그램 공식 API로 올린다. 표준 라이브러리만 쓴다.

  python publish.py --check   대기열과 파일만 검사 (인터넷 연결 없음)
  python publish.py           오늘 게시물 올리기
  python publish.py --dry-run 연결과 파일 처리까지 확인하고 공개하지 않기
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
ACCOUNT = "yeoncha.calendar"
POLL = float(os.environ.get("POLL_SECONDS", "20"))


PUBLISH_AT = (8, 0)  # 한국 시간
# 2027년 평일 공휴일과 대체공휴일. 해가 바뀌거나 임시공휴일이 생기면 더한다
HOLIDAYS = set("""2026-12-25 2027-01-01 2027-02-08 2027-02-09 2027-03-01 2027-05-03 2027-05-05
2027-05-13 2027-07-19 2027-08-16 2027-09-14 2027-09-15 2027-09-16 2027-10-04 2027-10-11 2027-12-27""".split())


# 자동 댓글 스위치. 2026-12-28 KKH 요청으로 중지(인스타 계정 잠김, 스팸 의심 예방). KKH가 요청할 때만 True로 바꾼다.
# 다시 켜면 댓글이 없는 지난 글에도 한꺼번에 달리니 주의
AUTO_COMMENT = False

# 게시물에 comment가 없으면 종류에 맞는 문구를 댓글로 단다
COMMENTS = {
    "연차 조합": "연차 하루로 길게 쉬는 날, 계속 찾아서 올려요. 팔로우하고 먼저 받아 보세요 📅",
    "연휴 미리보기": "다가오는 연휴, 잊기 전에 미리 알려 드려요. 팔로우해 두세요 📅",
    "내 시간 계산": "직장인의 시간, 숫자로 바꿔 드려요. 팔로우하면 평일 아침 8시에 만나요 ⏰",
    "연차 상식": "헷갈리는 연차, 하나씩 쉽게 정리해요. 팔로우해 두고 필요할 때 꺼내 보세요 📌",
    "직장인 공감": "평일 아침 8시, 출근길에 하나씩 올려요. 팔로우하고 같이 출근해요 🙌",
}


def folder(post):
    """파일이 든 media 폴더 이름. 날짜를 옮긴 게시물은 dir에 원래 폴더를 적는다."""
    return post.get("dir", post["date"])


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
        if d in HOLIDAYS or datetime.fromisoformat(d).weekday() > 4:
            bad.append(f"{d}: 주말이나 공휴일이에요")
        n = len(p["files"])
        if p["type"] == "carousel" and not 2 <= n <= 10:
            bad.append(f"{d}: 캐러셀은 2~10장이에요 (지금 {n}장)")
        if p["type"] in ("reel", "image") and n != 1:
            bad.append(f"{d}: 파일이 하나여야 해요")
        if p["type"] not in ("carousel", "reel", "image"):
            bad.append(f"{d}: 모르는 종류 {p['type']}")
        if not p.get("comment") and p["kind"] not in COMMENTS:
            bad.append(f"{d}: 댓글 문구가 없는 종류예요 {p['kind']}")
        if len(p["caption"]) > 2200 or len(re.findall(r"#\w", p["caption"])) > 30:
            bad.append(f"{d}: 본문은 2,200자, 해시태그는 30개까지예요")
        for f in p["files"] + ([p["cover"]] if p.get("cover") else []):
            path = ROOT / "media" / folder(p) / f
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


def prepare(uid, post):
    """파일을 인스타그램에 넘기고 처리가 끝날 때까지 기다린다. 아직 공개되지 않는다."""
    base = f"{os.environ['MEDIA_BASE']}/media/{folder(post)}/"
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
    return cid


def prepare_story(uid, post):
    """게시물을 스토리로 넘긴다. API는 게시물 공유나 캐러셀 스토리를 받지 않아 그림이나 영상 하나로 올린다."""
    base = f"{os.environ['MEDIA_BASE']}/media/{folder(post)}/"
    if post["type"] == "reel":
        args = dict(video_url=base + post["files"][0])
    else:
        own = (ROOT / "media" / folder(post) / "story.jpg").is_file()
        args = dict(image_url=base + ("story.jpg" if own else post["files"][0]))
    cid = call("POST", f"{uid}/media", media_type="STORIES", **args)["id"]
    wait(cid)
    return cid


def korean_time(stamp):
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S%z").astimezone(KST).strftime("%Y-%m-%d %H:%M")


def record(done):
    (ROOT / "published.json").write_text(json.dumps(done, ensure_ascii=False, indent=2) + "\n", "utf-8")


def main():
    posts = load("queue.json")["posts"]
    check(posts)
    if "--check" in sys.argv:
        print(f"게시물 {len(posts)}개 이상 없음")
        return
    today = os.environ.get("POST_DATE") or datetime.now(KST).date().isoformat()
    done = load("published.json")
    dry = "--dry-run" in sys.argv
    post = next((p for p in posts if p["date"] == today), None)
    if not dry:
        if ({"story", "comment"} if AUTO_COMMENT else {"story"}) <= done.get(today, {}).keys():
            print(today, "이미 올렸어요")
            return
        if not post:
            print(today, "예정된 게시물이 없어요")
            return
        if not post.get("approved"):
            print(today, "아직 확인 전이라 올리지 않아요:", post["title"])
            return
    if not os.environ.get("IG_TOKEN"):
        sys.exit("IG_TOKEN 비밀값이 없어요")
    # 통합 로그인 토큰의 me는 인스타그램 계정이 아니라서, 연결된 계정 목록에서 찾는다
    linked = call("GET", "me/assigned_instagram_accounts", fields="id,username")["data"]
    uid = next((a["id"] for a in linked if a["username"] == ACCOUNT), None)
    if not uid:
        sys.exit(f"토큰에 {ACCOUNT} 계정이 연결되어 있지 않아요")
    print("연결된 계정:", ACCOUNT)
    if dry:
        # 앞으로 올릴 캐러셀과 릴스를 하나씩 넘겨 보고 공개는 하지 않는다 (24시간 뒤 사라짐)
        for kind in ("carousel", "reel"):
            p = next((p for p in posts if p["type"] == kind and p["date"] >= today and p.get("approved")), None)
            if p:
                prepare(uid, p)
                prepare_story(uid, p)
                print("파일 처리 확인:", p["date"], p["title"])
        return

    if today not in done:
        # 올린 뒤 기록에 실패한 날에도 두 번 올리지 않는다
        recent = call("GET", f"{uid}/media", fields="id,caption", limit=10)["data"]
        mid = next((m["id"] for m in recent if (m.get("caption") or "").strip() == post["caption"].strip()), None)
        found = bool(mid)
        if not mid:
            cid = prepare(uid, post)
            now = datetime.now(KST)
            early = (now.replace(hour=PUBLISH_AT[0], minute=PUBLISH_AT[1], second=0) - now).total_seconds()
            if early > 0 and not os.environ.get("POST_DATE"):
                print(f"파일 준비 끝, {early:.0f}초 뒤에 올려요", flush=True)
                time.sleep(early)
            mid = call("POST", f"{uid}/media_publish", creation_id=cid)["id"]
        done[today] = {"id": mid, "title": post["title"]}
        record(done)
        print("올렸어요:", post["title"], flush=True)
        if found:
            began = call("GET", mid, fields="timestamp")["timestamp"]
            # 기록만 빠졌던 날이면 스토리도 이미 올라갔을 수 있다
            after = [x["id"] for x in call("GET", f"{uid}/stories", fields="id,timestamp")["data"]
                     if x["timestamp"] >= began]
            if after:
                done[today]["story"] = after[0]
                record(done)
    if "link" not in done[today]:
        info = call("GET", done[today]["id"], fields="permalink,timestamp")
        done[today].update(link=info["permalink"], time=korean_time(info["timestamp"]))
        record(done)
    if "story" not in done[today]:
        cid = prepare_story(uid, post)
        done[today]["story"] = call("POST", f"{uid}/media_publish", creation_id=cid)["id"]
        record(done)
        print("스토리에도 올렸어요:", post["title"], flush=True)
    if not AUTO_COMMENT:
        return
    # 댓글이 빠진 지난 글도 함께 채운다
    for one in done.values():
        if "comment" in one:
            continue
        mine = next((p for p in posts if p["title"] == one["title"]), one)
        text = mine.get("comment") or COMMENTS[mine["kind"]]
        old = call("GET", f"{one['id']}/comments", fields="id,text", limit=50)["data"]
        one["comment"] = (next((c["id"] for c in old if c.get("text") == text), None)
                          or call("POST", f"{one['id']}/comments", message=text)["id"])
        record(done)
        print("댓글을 달았어요:", one["title"], "|", text)


if __name__ == "__main__":
    main()
