# 매일 10문제 자동 생성

Open Trivia DB에서 하루 10문제를 뽑아 `daily_quiz.json`을 만듭니다. API 키는 필요 없습니다.

## 처음 한 번만 하는 설정

1. GitHub에서 새 저장소를 만듭니다. 앱이 파일을 읽어야 하므로 **Public**으로 만드세요. 앱 코드와는 다른 저장소를 쓰세요.
2. 이 `quiz-server` 폴더 **안의 내용**을 저장소 맨 위에 올립니다. `.github` 폴더가 빠지기 쉬우니 꼭 확인하세요. (숨김 폴더라 안 보일 수 있습니다)
3. 저장소의 **Actions** 탭 › **Daily quiz** › **Run workflow**를 누릅니다. 첫 실행은 몇 분에서 10여 분 걸립니다.
4. 끝나면 저장소에 `daily_quiz.json`이 생깁니다. 파일을 열고 **Raw** 버튼을 눌러 나온 주소를 복사합니다.
5. 앱의 `config/ApiConfig.kt`에서 `QUIZ_URL`에 붙여 넣습니다.

```
https://raw.githubusercontent.com/아이디/저장소/main/daily_quiz.json
```

이후에는 매일 한국 시간 12시 23분쯤 자동으로 실행됩니다. 3일 치를 미리 만들어 두므로 하루 이틀 실패해도 앱은 정상 동작합니다.

## 바꿀 수 있는 것

`scripts/build_quiz.py` 위쪽에 모여 있습니다.

| 값 | 뜻 |
|---|---|
| `PLAN` | 하루 구성 (쉬움 5, 보통 4, 어려움 1). 합은 10 |
| `CATEGORIES` | 쓸 분야. 줄을 지우면 그 분야는 빠집니다 |
| `MAX_PER_CATEGORY` | 같은 분야는 하루 몇 문제까지 |
| `DAYS_KEPT` | 지난 퀴즈를 며칠 남길지 |

**이상한 문제를 막으려면** `blocklist.txt`에 문제 문장의 일부를 적습니다. 이미 만들어진 날짜를 다시 뽑으려면 `daily_quiz.json`에서 그 날짜를 지우고 다시 실행하세요.

## 출처 표시

문제는 Open Trivia DB의 CC BY-SA 4.0 자료입니다. 앱의 Streak 탭 아래에 출처가 자동으로 나옵니다. 지우지 마세요.
