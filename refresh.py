"""인스타그램 토큰(60일)을 매주 새로 늘린다. 값이 바뀌면 GitHub 비밀값도 바꾼다."""
import os, subprocess, sys, urllib.error, urllib.parse, urllib.request, json

old = os.environ["IG_TOKEN"]
url = os.environ.get("IG_REFRESH_URL", "https://graph.instagram.com/refresh_access_token")
q = urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": old})
try:
    with urllib.request.urlopen(f"{url}?{q}", timeout=60) as r:
        d = json.load(r)
except urllib.error.HTTPError as e:
    sys.exit(f"토큰 연장 실패 {e.code}: {e.read().decode(errors='replace')}")
new = d["access_token"]
print("남은 기간(일):", d["expires_in"] // 86400)
if new != old:
    print(f"::add-mask::{new}")
    if not os.environ.get("GH_TOKEN"):
        sys.exit("토큰 값이 바뀌었는데 SECRETS_PAT 비밀값이 없어 저장하지 못했어요")
    subprocess.run(["gh", "secret", "set", "IG_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"]],
                   input=new, text=True, check=True)
