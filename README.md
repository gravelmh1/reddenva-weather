# Red Denva 자동 게시

> **2026-12-20: 매일 아침 날씨 게시는 없앰 (형). Make가 아침에 깨워도 바로 끝나고, 예비 카드 예약(weather-*.yml)도 꺼 둠. 화 = 바뀌는 법과 세금, 수 = 피부 상식.**
>
> **현재 구조 (2026-11-25 기준). 아래 "준비" 이하는 처음 만들 때의 기록이라 일부는 지금과 달라요.**
>
> - **Make는 알람만 해요.** Make 시나리오 2개(무료 플랜 최대 2개)가 정해진 시각에 `post-kr.yml` / `post-us.yml`을 `{"dry_run":"false","ig":"true"}`로 깨워요. 실행당 1크레딧, 월 ~120크레딧.
> - **게시는 전부 GitHub 워크플로가 직접** 해요: Instagram은 `ig_post.py`, Threads는 `threads_post.py`. 같은 날 같은 시각 카드는 `state/`에 기록해서 두 번 안 올려요.
> - **릴스는 새 컨셉(레드덴바 진행, `shorts_cute.py`)만** 올려요(12/23 형). 영상을 못 만들면 예전 카드형 릴스나 그림으로 대신 올리지 않고, 워크플로가 자기를 한 번 다시 깨우고 그래도 안 되면 `daily_check.py`가 다시 깨워요. 재료(`reel_in/`)는 Release `reels`의 `…-in.tgz`에 남아 있어서 같은 숫자로 다시 만들어요.
> - **매일 게시 점검(`daily_check.py`)은 오늘과 어제를 같이 봐요**(12/23). 밤 21시 AI 지식처럼 늦게 빠진 것은 `back_hours`로 그 날짜인 것처럼 다시 올려요. `post-*.yml`은 다른 시리즈를 깨우는 단계를 영상 만들기보다 먼저 돌려요.
> - Make 시각(뉴욕 시각 기준): 미국 09:05·16:00 (=LA 06:05·13:00), 한국 16:05·23:00 (=KST 06:05·13:00), **매일**.
> - 아침이면 날씨, 현지 낮 12~13시대면 요일 카드를 `post_slot.py`가 골라요: 월 책 · 화 좋은 뉴스 · 수 아기 동물 · 목 파생 브리핑 · 금 주말 여행 · 토 동물 상식 · 일 넷플릭스 Top 10.
> - **새 시리즈를 추가할 때는 Make를 건드릴 필요 없어요.** 스크립트를 만들고 `post-*.yml`·`post_slot.py`·`feed.py`·Threads 줄에 추가하면 돼요. Make 시각을 바꾸기 전엔 이 저장소 최근 커밋부터 확인하세요.
> - 토큰(GitHub Secrets): `IG_TOKEN_KR`·`IG_TOKEN_US` = Meta 시스템 사용자 토큰(EAA…, **만료 없음**, 앱 "Red Denva Weather"·비즈니스 포트폴리오 마켓브리프). `THREADS_TOKEN_*` = 60일 토큰, `refresh-threads.yml`이 매주 월요일 자동 연장.
> - GitHub 예약 실행(cron)은 몇 시간씩 늦어서 게시에 쓰지 않아요. `weather-*.yml` cron은 새벽 예비 카드만 만들어요.
> - 서머타임: Make 일정이 뉴욕 시각 기준이라 미국 서머타임 기간(3~11월)엔 한국판이 한 시간 일찍(05:05, 12:00) 나가요. `post_slot.py`가 12시도 주간 시각으로 처리해서 카드는 정상으로 나가요.
> - **댓글 자동 답글:** `comments.yml`이 30분마다 `comments.py`를 돌려 우리 게시물(최근 7일)에 새로 달린 댓글(최근 3일)에 레드덴바 말투로 한 번씩 답해요 (Instagram + Threads, Gemini 무료). 스팸·광고·우리 댓글·답글의 답글은 건너뛰고, 답한 댓글은 `state/comments_replied.txt`에 적어 두 번 안 달아요. 다른 사람 글에는 달지 않아요.
> - 블로그 red-denva-market-brief(Vercel)가 `out/feed-*.json`을 읽어 시리즈 카드를 보여줘요.

매일 아침 06:00에 캐릭터 날씨 카드를 만들어 Instagram과 Threads에 올려요. 사람도 Claude도 필요 없고, GitHub가 알아서 실행해요.

| | 한국판 | 미국판 |
|---|---|---|
| 지역 | 서울 (°C) | Los Angeles (°F) |
| 게시 시각 | 한국 06:00 | LA 06:00 (서머타임 자동 처리) |
| 계정 | reddenva.kr | reddenva.us |
| 채널 | Instagram + Threads | Instagram + Threads |

- 날씨: Open-Meteo (무료, 키 없음)
- 문구와 포즈: `messages.py`의 규칙으로 생성 (LLM 호출 없음)
- 이미지 주소: 이 저장소의 `out/` 폴더 (Instagram/Threads는 공개 주소가 필요해서 **공개(Public) 저장소**여야 해요)
- 같은 이미지와 캡션을 Instagram, Threads에 그대로 올려요

## 준비 (컴퓨터로 1회, 약 30~60분)

### 1. GitHub 저장소
1. github.com에서 새 저장소를 **Public**으로 만들어요 (예: `redenva-weather`).
2. 이 폴더의 파일을 전부 올려요 (`.github` 폴더 포함).

### 2. Meta 개발자 앱 (Instagram + Threads)
Meta 화면은 자주 바뀌어서, 막히면 화면을 캡처해서 Claude에게 보여주세요.
1. developers.facebook.com 에서 앱을 만들고 **Instagram API (Instagram 로그인)** 와 **Threads API** 사용 사례를 추가해요.
2. 계정 4개(Instagram 한국/미국, Threads 한국/미국)를 테스터로 추가하고 수락해요. 게시 권한은 `instagram_business_content_publish`, `threads_content_publish`예요.
3. 각 계정마다 **장기 액세스 토큰**과 **사용자 ID**를 발급해요 (총 토큰 4개, ID 4개).

### 3. GitHub Secrets 입력
저장소 Settings → Secrets and variables → Actions → New repository secret 에서 아래 8개를 넣어요. **값은 형이 직접 입력하세요.**

`IG_USER_ID_KR`, `IG_TOKEN_KR`, `THREADS_USER_ID_KR`, `THREADS_TOKEN_KR`
`IG_USER_ID_US`, `IG_TOKEN_US`, `THREADS_USER_ID_US`, `THREADS_TOKEN_US`

(선택) `OPEN_METEO_API_KEY` — 아래 "주의" 참고.

### 4. 테스트
1. Actions 탭 → `weather-kr` → Run workflow → **테스트만 하기**가 체크된 채로 실행해요.
2. 실행이 끝나면 Artifacts의 `card-kr`에서 카드 이미지를 받아 확인해요. (게시는 안 돼요)
3. 괜찮으면 Run workflow에서 체크를 **해제**하고 한 번 실행해요. **이때는 진짜로 게시돼요.**
4. 미국판(`weather-us`)도 똑같이 해요.

## 주의
- **토큰 만료:** 장기 토큰은 약 60일이에요. 만료되면 실행이 실패하고 GitHub가 메일로 알려줘요. 그때 토큰을 다시 발급해서 Secret만 바꾸면 돼요. (자동 갱신은 아직 안 넣었어요.)
- **Open-Meteo 이용 조건:** 무료 API는 비상업 용도예요. 이 계정을 사업과 연결해 쓰신다면 Open-Meteo의 상업용 요금제를 확인하고, 키를 `OPEN_METEO_API_KEY`에 넣으면 자동으로 그 서버를 써요.
- **시각:** GitHub 예약 실행은 몇 분 늦게 시작될 수 있어요. 그래서 05:45에 시작해서 카드를 만들어 두고 06:00에 맞춰 게시해요. 아주 많이 늦으면 늦게 올라가요.
- **중복 방지:** 채널별로 오늘 게시했는지 `state/` 폴더에 기록해요. 다시 실행해도 같은 날 두 번 올리지 않아요.
- **저장소 휴면:** GitHub는 활동이 없는 저장소의 예약 실행을 멈출 수 있어요. 이 프로그램이 매일 기록을 커밋하므로 보통은 괜찮지만, Actions 탭에서 가끔 확인하세요.
- **아직 못 해본 것:** 실제 Meta 토큰으로 게시하는 부분은 형 계정이 있어야 해서 테스트하지 못했어요. 첫 실제 게시는 꼭 지켜봐 주세요.

## 로컬에서 미리보기
```
pip install -r requirements.txt
python run.py --region kr --mock rain --dry-run     # 가짜 예보로 카드만 만들기
```
시나리오: `kr_mild`, `rain`, `cold`, `us_warm`, `hot`

## 핀터레스트 세로 핀 (12/29)
- `pin_card.py` → `pins/{dessert,dish,city}-{key}.jpg` (1000x1500, 미국판만). `fresh-refill.yml`이 새 메뉴·도시가 생기면 없는 것만 만든다.
- 사진은 `data/pin_photos.json`에 고른 Pixabay 번호, 없으면 태그로 자동 선택, 맞는 게 없으면 안 만듦.
- 핀으로 올리는 건 블로그 저장소의 `dist/pins*.xml` 피드 (핀터레스트가 읽어 감).
