"""팔로워 수와 게시물별 성과를 읽어 stats.json으로 남긴다. 표준 라이브러리만 쓴다.

저장소와 실행 기록이 공개라서 수치는 화면에 찍지 않는다. 파일은 stats.yml이 암호화해서 올린다.
"""
import json, os, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
USERNAME = "yeoncha.calendar"
METRICS = "views,reach,saved,shares,total_interactions"


class ApiError(Exception):
    pass


def get(path, **params):
    params["access_token"] = os.environ["IG_TOKEN"]
    try:
        with urllib.request.urlopen(f"{API}/{path}?{urllib.parse.urlencode(params)}", timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # 주소에 토큰이 들어 있으므로 응답 본문만 남긴다
        raise ApiError(f"{e.code}: {e.read().decode(errors='replace')[:300]}") from None


def value(metric):
    return metric["values"][0]["value"] if metric.get("values") else metric.get("total_value", {}).get("value")


def main():
    if not os.environ.get("IG_TOKEN"):
        print("IG_TOKEN 비밀값이 아직 없어 건너뛰어요")
        return
    try:
        # /me는 시스템 사용자라서, 연결된 인스타 계정 중 연차달력을 찾아 그 id로 읽는다
        accounts = get("me/assigned_instagram_accounts", fields="id,username")["data"]
        uid = next((a["id"] for a in accounts if a["username"] == USERNAME), None)
        if not uid:
            sys.exit(f"토큰에 {USERNAME} 계정이 연결돼 있지 않아요")
        me = get(uid, fields="username,followers_count,media_count")
        media, after = [], {}
        while len(media) < 500:
            page = get(f"{uid}/media", limit=50, **after,
                       fields="id,caption,media_type,timestamp,permalink,like_count,comments_count")
            media += page["data"]
            if not page.get("paging", {}).get("next"):
                break
            after = {"after": page["paging"]["cursors"]["after"]}
    except ApiError as e:
        sys.exit(f"인스타그램 오류 {e}")

    failed = 0
    for m in media:
        try:
            m.update({x["name"]: value(x) for x in get(f"{m['id']}/insights", metric=METRICS)["data"]})
        except ApiError as e:
            m["error"] = str(e)
            failed += 1
    out = {"at": datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds"),
           "username": me["username"], "followers": me.get("followers_count"), "posts": media}
    with open("stats.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("수집 끝" + (f", 성과를 못 읽은 게시물 {failed}개" if failed else ""))


if __name__ == "__main__":
    main()
