# 연차달력 자동 포스팅

평일 한국 시간 오전 8시에 `queue.json`에서 그날 게시물을 찾아 인스타그램 공식 API로 올린다. 주말과 공휴일은 쉰다. GitHub 예약이 몇 시간씩 늦어질 수 있어 새벽 2:43에 시작해 8시까지 기다린다. 뒤의 예약(7:23, 8:13, 9:07)은 빠졌을 때만 올린다.

- `media/날짜/`: 이미지(JPEG)와 릴스(MP4). 게시 날짜를 옮기면 `queue.json`의 `dir`에 원래 폴더를 적는다
- `queue.json`: 게시물 목록. `approved`가 `true`인 것만 올라간다
- `published.json`: 올린 기록 (링크, 올린 시각, 스토리 포함)
- 게시물이 올라가면 바로 스토리에도 올린다. 캐러셀은 폴더의 `story.jpg`(없으면 첫 장), 릴스는 같은 영상. 스토리만 실패하면 다음 예약이 스토리만 다시 올린다
- (2026-12-28부터 중지, `publish.py`의 `AUTO_COMMENT = False`) 마지막으로 팔로우를 권하는 댓글을 단다. 문구는 `publish.py`의 `COMMENTS`에서 종류별로 고르고, 게시물에 `comment`를 적으면 그 문구를 쓴다. 토큰에 instagram_manage_comments 권한이 있어야 한다
- 검사: `python3 publish.py --check`

Actions 비밀값: `IG_TOKEN`(Meta 앱 yeoncha publisher의 통합 로그인 토큰, 만료 없음)

`stats.py`와 `stats.yml`은 매일 아침 팔로워 수와 게시물 성과를 읽어 `stats-cert.pem`으로 암호화한 뒤 `stats` 브랜치에 둔다. 공개된 곳에는 수치가 남지 않는다.
