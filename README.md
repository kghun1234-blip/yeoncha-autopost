# 연차달력 자동 포스팅

매일 한국 시간 18:47에 `queue.json`에서 그날 게시물을 찾아 인스타그램 공식 API로 올린다. 21:17에 한 번 더 확인해 빠졌을 때만 올린다.

- `media/날짜/`: 이미지(JPEG)와 릴스(MP4)
- `queue.json`: 게시물 목록. `approved`가 `true`인 것만 올라간다
- `published.json`: 올린 기록
- 검사: `python3 publish.py --check`

Actions 비밀값: `IG_TOKEN`(인스타그램 토큰), `SECRETS_PAT`(토큰을 매주 연장해 저장할 때 쓰는 GitHub 토큰)
