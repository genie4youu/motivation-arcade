"""근로의욕 발생기의 계산 부분. 화면(tkinter)과 그림은 여기서 다루지 않는다."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
import random

WORK_HOURS = 9           # 휴게 시간을 넣어 하루 9시간만 찬다. 야근은 0원.
WORK_SECONDS = WORK_HOURS * 3600
START = 8 * 60 + 30      # 기본 출근 시각(분)
LATEST_START = (24 - WORK_HOURS) * 60   # 자정을 넘지 않는 가장 늦은 출근 시각(분)
COIN_SECONDS = 5
COIN_TOTAL = WORK_SECONDS // COIN_SECONDS  # 하루 6,480개

# 6,480개를 모두 그리지 않는다. 처음 40개는 바닥을 깔고, 그 뒤로는 새 동전이
# 맨 위 동전을 덮다가 30개마다 한 자리씩 높아진다.
FLOOR_COINS = 40
COINS_PER_SLOT = 30
SLOT_COUNT = FLOOR_COINS + (COIN_TOTAL - FLOOR_COINS) // COINS_PER_SLOT


# 화면에 나오는 말은 모두 여기 둔다. 개구 글꼴에 없는 글자(· … ← →)는 쓰지 않는다.
NAME = "근로의욕 발생기"
# 인형 144종. 묶음마다 앞의 7종은 흔함, 다음 4종은 귀함, 마지막 하나는 전설이다.
GROUPS = {
    "동물": {
        "bear": "곰돌이", "bunny": "토끼", "puppy": "강아지", "kitten": "고양이", "hamster": "햄스터", "squirrel": "다람쥐",
        "raccoon": "너구리", "fox": "여우", "hedgehog": "고슴도치", "panda": "판다", "koala": "코알라", "alpaca": "알파카",
    },
    "물과 하늘": {
        "duck": "오리", "penguin": "펭귄", "seal": "물개", "octopus": "문어", "turtle": "거북이", "frog": "개구리",
        "chick": "병아리", "otter": "해달", "jellyfish": "해파리", "owl": "부엉이", "parrot": "앵무새", "whale": "고래",
    },
    "상상 친구": {
        "dino": "아기 공룡", "ghost": "유령", "slime": "슬라임", "snowman": "눈사람", "cloud": "구름이", "cactus": "선인장",
        "mushroom": "버섯돌이", "robot": "로봇", "alien": "외계인", "fairy": "요정", "dragon": "아기 용", "unicorn": "유니콘",
    },
    "디저트": {
        "pudding": "푸딩", "donut": "도넛", "icecream": "아이스크림", "waffle": "와플", "cookie": "쿠키", "jelly": "젤리",
        "croissant": "크루아상", "cake": "딸기 케이크", "macaron": "마카롱", "fishbread": "붕어빵", "rollcake": "롤케이크",
        "bingsu": "빙수",
    },
    "밥과 간식": {
        "gimbap": "김밥", "riceball": "주먹밥", "ramen": "라면", "dumpling": "만두", "hotdog": "핫도그",
        "sweetpotato": "군고구마", "friedegg": "계란프라이", "tteokbokki": "떡볶이", "pizza": "피자", "burger": "햄버거",
        "sushi": "초밥", "chicken": "치킨",
    },
    "음료와 과일": {
        "coffee": "아이스커피", "bananamilk": "바나나우유", "lemonade": "레모네이드", "strawberry": "딸기", "watermelon": "수박",
        "tangerine": "귤", "avocado": "아보카도", "strawberrymilk": "딸기우유", "cocoa": "코코아", "peach": "복숭아",
        "cherry": "체리", "bubbletea": "버블티",
    },
    "직장인": {
        "minutes": "회의록", "badge": "사원증", "monitor": "모니터", "keyboard": "키보드", "noovertime": "야근 금지",
        "sneakers": "칼퇴 운동화", "stamp": "결재 도장", "letter": "사표", "paycheck": "월급봉투", "card": "법인카드",
        "leave": "연차 쿠폰", "button": "퇴근 버튼",
    },
    "부자": {
        "cat": "복고양이", "pig": "돼지저금통", "goldbar": "금괴", "chest": "보물 상자", "cash": "돈다발", "lottery": "복권",
        "moneytree": "돈나무", "diamond": "다이아몬드", "crown": "왕관", "goldkey": "황금 열쇠", "sportscar": "스포츠카",
        "house": "내 집",
    },
    "놀이": {
        "balloon": "풍선", "yoyo": "요요", "bubbles": "비눗방울", "skateboard": "스케이트보드", "soccerball": "축구공",
        "cube": "큐브", "paperplane": "종이비행기", "console": "게임기", "guitar": "기타", "camera": "카메라", "tent": "텐트",
        "musicbox": "오르골",
    },
    "하늘과 계절": {
        "star": "별", "moon": "초승달", "sun": "해님", "snowflake": "눈송이", "sunflower": "해바라기", "maple": "단풍잎",
        "pumpkin": "호박 등불", "blossom": "벚꽃", "tree": "크리스마스트리", "rocket": "로켓", "earth": "지구", "rainbow": "무지개",
    },
    "웃픈 하루": {
        "monday": "월요일 괴물", "subway": "지옥철", "turtleneck": "거북목", "yep": "넵", "mailbox": "쌓인 메일함",
        "final": "진짜 최종", "roulette": "점심 룰렛", "coffeedrip": "커피 수액", "latte": "라떼는 말이야",
        "nightghost": "야근 귀신", "burnout": "번아웃 성냥", "friday": "금요일 천사",
    },
    "직장인 생존템": {
        "mondaypill": "월요병 약", "emptybook": "텅장", "cardbomb": "카드값 폭탄", "chartdown": "떡락 그래프",
        "burrito": "이불 부리또", "alarm": "5분만 더", "snackthief": "탕비실 도둑", "sword": "칼퇴 검",
        "talisman": "회식 퇴치 부적", "scale": "워라밸 저울", "quitbox": "퇴사 박스", "lupin": "월급 루팡",
    },
}
TOYS = {kind: name for group in GROUPS.values() for kind, name in group.items()}
GRADES = ("흔함", "귀함", "전설")
GRADE_OF = {kind: (index >= 7) + (index >= 11) for group in GROUPS.values() for index, kind in enumerate(group)}
GRADE_WEIGHT = (1, 0.5, 0.25)   # 통에 나오는 비중
GRADE_HOLD = (1, 0.8, 0.6)      # 집는 힘에 곱한다
NEW_SHARE = 0.5                 # 새로 채우는 인형의 절반은 아직 못 뽑은 것에서 고른다
# 처음부터 있던 12종. art/pixel/toys_small.png 에 그려진 차례.
FIRST_TOYS = ("bear", "duck", "dino", "star", "pudding", "bunny", "cat", "pig", "coffee", "letter", "button", "robot")
# 기계 색과 테마. 색표는 tools/looks.py 에 있다.
LOOKS = {
    "purple": "보라", "pink": "분홍", "sky": "하늘", "mint": "민트",
    "christmas": "크리스마스", "seollal": "설날", "cyber": "사이버펑크", "antique": "앤티크",
    "vintage": "빈티지", "blossom": "벚꽃", "ocean": "바다", "halloween": "할로윈",
    "space": "우주", "forest": "숲속", "candy": "캔디", "cloud": "구름",
}
LINES = {
    "weekend": "오늘은 쉬는 날", "before": "출근하면 벌기 시작!",
    "earning": "{amount}원 버는 중", "earning_hidden": "오늘 치 {percent}% 버는 중",
    "done": "오늘 {amount}원 벌었다!", "done_hidden": "오늘 치 다 벌었다!",
    "party": "금일 의욕 생산 완료!", "miss": "헛손질...", "slip": "앗, 놓쳤다...", "ball": "꽝! 공이 나왔다",
    "win": "{toy} 뽑았다!", "win_new": "NEW! {toy}", "win_legend": "전설이다! {toy}", "display": "{percent}%  {coins}개",
    "coin": "동전을 넣어 주세요!", "play": "방향키랑 스페이스로 뽑기!", "play_display": "방향키 + 스페이스",
    "shake": "덜컹덜컹!", "wait": "잠깐, 아직 움직이는 중!", "refill": "새 인형 들어갑니다!", "full": "이미 가득 찼어요!",
    "empty_display": "빨간 버튼으로 채우기", "size": "노란 모서리를 끌어 보세요",
}
# 조작판 버튼에 마우스를 올렸을 때 나오는 이름
HINTS = {
    "button": "집기 버튼", "shake": "흔들기 버튼", "refill": "다시 채우기 버튼", "slot": "동전 넣는 곳",
}

UI = {
    "form": "근로의욕 채우기", "salary": "연봉", "manwon": "만원", "start": "출근", "hours": f"부터 {WORK_HOURS}시간",
    "tax": "세금은 계산하지 않아요", "local": "이 컴퓨터에만 저장해요", "on": "켜기", "apply": "적용",
    "bad_salary": "연봉을 적어 주세요", "bad_start": f"출근은 0:00 - {24 - WORK_HOURS}:00 사이로",
    "hide": "금액 가리기", "quiet": "얌전 모드", "shelf": "인형 진열장", "looks": "기계 색, 테마 고르기", "size": "크기 바꾸기",
    "plan": "연봉, 출근 시각 바꾸기",
    "quit": "종료", "found": "지금까지 {total}개, {kinds}/{all}종", "group": "{name} {kinds}/{all}", "count": "x{count}",
    "unknown": "?",
}


def weekdays_in_year(year):
    day, count = date(year, 1, 1), 0
    while day.year == year:
        count += day.weekday() < 5
        day += timedelta(days=1)
    return count


@dataclass(frozen=True)
class Plan:
    salary: int              # 원 단위 연봉. 세금은 계산하지 않는다.
    start_minute: int = START

    def __post_init__(self):
        if self.salary <= 0:
            raise ValueError("연봉은 0보다 커야 한다")
        if not 0 <= self.start_minute <= LATEST_START:
            raise ValueError("퇴근이 자정을 넘는 출근 시각이다")

    def daily_pay(self, year):
        return self.salary / weekdays_in_year(year)

    def progress(self, now):
        """오늘 몫이 찬 비율(0~1). 주말은 0, 출근 9시간 뒤부터는 계속 1."""
        if now.weekday() >= 5:
            return 0.0
        begin = datetime(now.year, now.month, now.day) + timedelta(minutes=self.start_minute)
        return min(1.0, max(0.0, (now - begin).total_seconds() / WORK_SECONDS))

    def earned(self, now):
        return int(self.daily_pay(now.year) * self.progress(now))


def coins_due(progress):
    """지금까지 떨어졌어야 할 동전 수."""
    return int(progress * COIN_TOTAL + 1e-6)


def slots_filled(coins):
    """동전이 그만큼 떨어졌을 때 통에 보이는 자리 수."""
    if coins <= FLOOR_COINS:
        return coins
    return FLOOR_COINS + (coins - FLOOR_COINS) // COINS_PER_SLOT


@dataclass(frozen=True)
class Slot:
    x: float
    y: float    # 통 바닥이 0, 위로 갈수록 커진다
    row: int    # 큰 값일수록 뒤쪽(먼저 그린다)


def pile_slots(width, height, coin_width, coin_height, count=SLOT_COUNT, seed=8):
    """동전이 앉을 자리를 차는 순서대로 돌려준다. 아래 줄부터 차고 줄 안의 순서는 섞인다."""
    rng = random.Random(seed)
    edge = coin_width * 0.2  # 벽 쪽 동전은 유리 뒤로 조금 잘려 보이게 해 틈을 없앤다.
    span = width - 2 * edge
    rows = max(1, round(count * coin_width * 0.88 / span))
    pitch = (height - coin_height) / max(1, rows - 1)
    slots = []
    for row in range(rows):
        amount = count // rows + (row < count % rows)
        step = span / amount
        line = []
        for index in range(amount):
            x = edge + step * (index + (0.25 if row % 2 else 0.75)) + rng.uniform(-0.35, 0.35) * step
            y = coin_height / 2 + pitch * (row + rng.uniform(-0.5, 0.5))
            line.append(Slot(min(width - edge, max(edge, x)),
                             min(height - coin_height / 2, max(coin_height * 0.35, y)), row))
        rng.shuffle(line)
        slots += line
    return slots


SHAKE = 0.45   # 통 끝에서 끝까지 옮기는 동안 놓칠 확률


def grip(offset, radius, buried=False, ball=False):
    """집어서 꼭대기까지 들어 올릴 확률. 집게 중심이 얼마나 벗어났는지와 파묻혔는지로 정한다."""
    share = abs(offset) / radius
    if share > 0.8:
        return 0.0
    centered = share <= 0.35
    if ball:
        return 0.9 if centered else 0.6
    return (0.65 if centered else 0.28) * (0.5 if buried else 1)


def pick_toys(count, present, collection, rng=random):
    """통에 새로 넣을 인형. 귀한 것은 드물게, 못 뽑은 것은 자주 고르고 이미 들어 있는 것은 뺀다."""
    chosen = []
    for _ in range(count):
        pool = [kind for kind in TOYS if kind not in present and kind not in chosen]
        missing = [kind for kind in pool if not collection.get(kind)]
        if missing and rng.random() < NEW_SHARE:
            pool = missing
        chosen += rng.choices(pool, [GRADE_WEIGHT[GRADE_OF[kind]] for kind in pool])
    return chosen


def fate(lift, distance, rng=random):
    """집은 것이 어떻게 되는가. 끝까지 가면 None, 놓치면 (놓치는 단계, 그 단계에서 간 비율).

    distance 는 구멍까지의 거리(0~1). 구멍에 가까울수록 잘 안 놓친다.
    """
    if rng.random() >= lift:
        return "up", rng.uniform(0.25, 0.9)
    if rng.random() < SHAKE * distance:
        return "carry", rng.uniform(0.15, 0.9)
    return None


def parse_salary(text):
    """'4000', '4,000만', '40000000원'을 모두 원 단위로 읽는다. 10만 미만의 수는 만원 단위로 본다."""
    cleaned = text.replace(",", "").replace(" ", "").removesuffix("원")
    in_manwon = cleaned.endswith("만")
    digits = cleaned.removesuffix("만")
    if not (digits.isascii() and digits.isdigit()) or int(digits) == 0:
        raise ValueError("연봉을 숫자로 적어 주세요")
    value = int(digits)
    return value * 10_000 if in_manwon or value < 100_000 else value


def parse_start(text):
    hour, _, minute = text.strip().partition(":")
    minute = minute or "0"
    if not (hour.isascii() and hour.isdigit() and minute.isascii() and minute.isdigit()):
        raise ValueError("출근 시각을 8:30처럼 적어 주세요")
    total = int(hour) * 60 + int(minute)
    if int(minute) > 59 or total > LATEST_START:
        raise ValueError("출근 시각이 너무 늦어요")
    return total
