"""Open Trivia DB에서 하루 10문제를 뽑아 daily_quiz.json 을 만든다. (외부 라이브러리 없음)

daily_quiz.json     앱이 읽는 파일. 지난 60일 + 오늘 + 앞으로 3일 치
used_questions.json 이미 낸 문제 기록 (중복 방지)
blocklist.txt       내보내지 않을 문제. 문제 문장의 일부를 한 줄에 하나씩 적는다
"""
import datetime as dt
import hashlib
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# ── 조절할 수 있는 값 ──
DAYS_AHEAD = 3            # 며칠 치를 미리 만들지 (나라마다 날짜가 바뀌는 시각이 달라서 필요)
DAYS_KEPT = 60            # Archive 탭용으로 남겨 둘 지난 날 수
PLAN = [("easy", 5), ("medium", 4), ("hard", 1)]   # 하루 구성. 합이 10이어야 한다
MAX_PER_CATEGORY = 2      # 같은 분야는 하루 2문제까지
MAX_QUESTION_LEN = 150
MAX_ANSWER_LEN = 45
WAIT_SEC = 6              # Open Trivia DB 제한: 같은 IP는 5초에 1번
MAX_CALLS = 120

# 쓸 분야: Open Trivia DB 이름 → (번호, 앱에 보일 이름). 빼고 싶으면 줄을 지운다
CATEGORIES = {
    "General Knowledge": (9, "General knowledge"),
    "Entertainment: Books": (10, "Books"),
    "Entertainment: Film": (11, "Film"),
    "Entertainment: Music": (12, "Music"),
    "Science & Nature": (17, "Science"),
    "Mythology": (20, "Mythology"),
    "Sports": (21, "Sports"),
    "Geography": (22, "Geography"),
    "History": (23, "History"),
    "Art": (25, "Art"),
    "Animals": (27, "Animals"),
}

API = os.environ.get("QUIZ_API", "https://opentdb.com/api.php")
ROOT = Path(os.environ.get("QUIZ_ROOT", Path(__file__).resolve().parent.parent))
QUIZ_FILE = ROOT / "daily_quiz.json"
USED_FILE = ROOT / "used_questions.json"
BLOCK_FILE = ROOT / "blocklist.txt"


def qid(text):
    return hashlib.sha1(text.strip().lower().encode()).hexdigest()[:12]


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)


class Api:
    def __init__(self):
        self.calls = 0

    def fetch(self, category, difficulty):
        """문제를 받는다. 남은 문제가 50개보다 적은 분야는 수를 줄여 다시 시도한다"""
        for amount in (50, 20, 8):
            for attempt in range(3):
                if self.calls >= MAX_CALLS:
                    raise SystemExit("API 호출 한도를 넘었습니다. 잠시 뒤 다시 실행하세요.")
                if self.calls:
                    time.sleep(WAIT_SEC * (attempt + 1))
                self.calls += 1
                query = urllib.parse.urlencode({
                    "amount": amount, "category": category, "difficulty": difficulty,
                    "type": "multiple", "encode": "url3986",
                })
                try:
                    with urllib.request.urlopen(f"{API}?{query}", timeout=30) as res:
                        data = json.load(res)
                except (urllib.error.URLError, TimeoutError, ValueError) as e:
                    print(f"  다시 시도: {e}")
                    continue
                code = data.get("response_code")
                if code == 0:
                    return [clean(r) for r in data["results"]]
                if code == 1:      # 그만큼 없음 → 더 적게 요청
                    break
                print(f"  response_code {code}, 다시 시도")
        return []


def clean(raw):
    text = lambda s: " ".join(urllib.parse.unquote(s).split())
    return {
        "category": text(raw["category"]),
        "difficulty": text(raw["difficulty"]),
        "question": text(raw["question"]),
        "right": text(raw["correct_answer"]),
        "wrong": [text(a) for a in raw["incorrect_answers"]],
    }


def usable(q, used, blocked):
    answers = [q["right"], *q["wrong"]]
    return (
        q["category"] in CATEGORIES
        and qid(q["question"]) not in used
        and len(q["question"]) <= MAX_QUESTION_LEN
        and len(answers) == 4
        and len({a.lower() for a in answers}) == 4
        and all(0 < len(a) <= MAX_ANSWER_LEN for a in answers)
        and not any(b in q["question"].lower() for b in blocked)
    )


def build_day(api, pools, used, blocked):
    """하루 10문제를 고른다. pools 는 받아 두고 아직 안 쓴 문제"""
    counts, picked = {}, []
    for difficulty, need in PLAN:
        names = list(CATEGORIES)
        random.shuffle(names)
        got = 0
        for limit in (1, MAX_PER_CATEGORY):        # 먼저 분야를 골고루, 모자라면 2문제까지
            for name in names:
                if got == need:
                    break
                if counts.get(name, 0) >= limit:
                    continue
                key = (name, difficulty)
                if key not in pools:
                    pools[key] = api.fetch(CATEGORIES[name][0], difficulty)
                pools[key] = [q for q in pools[key] if usable(q, used, blocked)]
                if not pools[key]:
                    continue
                q = pools[key].pop(random.randrange(len(pools[key])))
                used.add(qid(q["question"]))
                counts[name] = counts.get(name, 0) + 1
                picked.append(q)
                got += 1
        if got < need:
            return None
    return [to_app(q) for q in picked]


def to_app(q):
    answers = [q["right"], *q["wrong"]]
    random.shuffle(answers)
    return {
        "category": CATEGORIES[q["category"]][1],
        "difficulty": q["difficulty"],
        "question": q["question"],
        "answers": answers,
        "correct": answers.index(q["right"]),
    }


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    days = read_json(QUIZ_FILE, {}).get("days", {})
    used_list = read_json(USED_FILE, [])
    used = set(used_list)
    blocked = []
    if BLOCK_FILE.exists():
        lines = BLOCK_FILE.read_text(encoding="utf-8").splitlines()
        blocked = [s.strip().lower() for s in lines if s.strip() and not s.startswith("#")]

    # 처음 실행하면 지난 7일도 채워서 Archive 탭이 비어 보이지 않게 한다
    start = 0 if days else -7
    api, pools = Api(), {}
    for offset in range(start, DAYS_AHEAD + 1):
        key = (today + dt.timedelta(days=offset)).isoformat()
        if key in days:
            continue
        before = set(used)
        quiz = build_day(api, pools, used, blocked)
        if quiz is None and used_list:
            # 새 문제가 떨어졌으면 가장 오래된 기록 절반을 지우고 다시 쓴다
            print("새 문제가 부족해 오래된 기록을 비웁니다")
            used_list = used_list[len(used_list) // 2:]
            used = set(used_list) | {qid(q["question"]) for d in days.values() for q in d}
            pools.clear()
            before = set(used)
            quiz = build_day(api, pools, used, blocked)
        if quiz is None:
            sys.exit(f"{key}: 10문제를 채우지 못했습니다. 잠시 뒤 다시 실행하세요.")
        used_list += sorted(used - before)
        days[key] = quiz
        write_json(USED_FILE, used_list)
        oldest = (today - dt.timedelta(days=DAYS_KEPT)).isoformat()
        days = {k: v for k, v in sorted(days.items()) if k >= oldest}
        write_json(QUIZ_FILE, {
            "source": "Open Trivia DB (https://opentdb.com)",
            "license": "CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)",
            "changes": "Questions selected and answer order shuffled",
            "days": days,
        })
        print(f"{key}: 완료")
    print(f"총 {len(days)}일 치, API 호출 {api.calls}번")


if __name__ == "__main__":
    main()
