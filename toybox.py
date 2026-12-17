"""인형뽑기 칸. 인형과 공이 떨어져 서로 밀며 쌓이는 계산만 한다(화면은 모른다).

칸은 구멍 양옆에 하나씩 있다. 단위는 도트이고 y 는 아래로 갈수록 커진다.
모두 멈추면 잠들어서 아무 계산도 하지 않는다.
"""

from dataclasses import dataclass
import math

STEP = 1 / 60
GRAVITY = 620
PASSES = 5              # 한 걸음마다 겹침을 푸는 횟수
FASTEST, BOUNCE = 260, 30
STILL = 0.035           # 한 걸음에 이보다 적게 움직이면 멈춘 것으로 본다
LONGEST = 3.5           # 이만큼(초) 지나면 조금 떨려도 재운다
TOSS = 0.4              # 흔들 때 모두 떠오르는 데 걸리는 시간(초)
DRIFT = 0.25            # 구멍 쪽 위에서 놓쳤을 때 한 번에 제 칸 쪽으로 밀리는 거리


@dataclass(eq=False)
class Thing:
    kind: str           # 인형 이름. 공은 "ball"
    x: float            # 한가운데
    y: float
    half_width: float
    half_height: float
    look: int = 0       # 공의 색
    pen: int = 0        # 들어 있는 칸. 집었다가 놓쳐도 제 칸으로 돌아간다.
    vx: float = 0.0
    vy: float = 0.0
    item: int = 0       # 화면 쪽에서 쓰는 그림 번호

    def __post_init__(self):
        self.is_ball = self.kind == "ball"
        # 인형은 네모난 그림이라 조금 작은 원으로 본다. 그래야 귀와 팔이 자연스럽게 겹친다.
        self.radius = (self.half_width + self.half_height) / 2 * (1 if self.is_ball else 0.9)
        self.side = self.half_width * (1 if self.is_ball else 0.92)
        self.ease = 1.0 if self.is_ball else 0.35   # 밀렸을 때 움직이는 정도. 인형이 더 무겁다.


class ToyBox:
    def __init__(self, pens, floor, wall):
        """pens 는 칸마다 (왼쪽, 오른쪽), wall 은 구멍 쪽 칸막이 높이."""
        self.pens, self.floor, self.rim = pens, floor, floor - wall
        self.things, self.awake, self.owed, self.awake_for = [], False, 0.0, 0.0
        self.tossed, self.paths = 0.0, []   # 흔들기 시작한 뒤 흐른 시간, 떠오르는 길

    def add(self, thing):
        self.things.append(thing)
        self.wake()

    def remove(self, thing):
        self.things.remove(thing)
        self.wake()

    def wake(self):
        self.awake, self.awake_for, self.calm = True, 0.0, 0

    def shake(self, rng):
        """모두 띄워 올려 위아래를 섞는다. 밑에 있던 것일수록 높이 떠서 나중에 떨어진다."""
        self.tossed, self.paths = 0.0, []
        for pen, (left, right) in enumerate(self.pens):
            inside = sorted((thing for thing in self.things if thing.pen == pen), key=lambda thing: thing.y + rng.uniform(-12, 12))
            flip = rng.random() < 0.5
            for index, thing in enumerate(inside):   # 두 줄로 벌려 띄운다. 맨 위에 있던 것이 첫째다.
                side = (index % 2 == 0) == flip
                x = left + thing.side + rng.uniform(0, 4) if side else right - thing.side - rng.uniform(0, 4)
                self.paths.append((thing, thing.x, thing.y, x, self.rim - 6 - index * 13))
        self.wake()

    def rise(self):
        """흔드는 동안의 한 걸음. 처음에 확 튀어 오르고 위에서 느려진다."""
        self.tossed += STEP
        share = 1 - (1 - min(1, self.tossed / TOSS)) ** 2
        for thing, from_x, from_y, to_x, to_y in self.paths:
            thing.x, thing.y = from_x + (to_x - from_x) * share, from_y + (to_y - from_y) * share
            thing.vx = thing.vy = 0.0
        if self.tossed >= TOSS:
            self.paths = []

    def run(self, elapsed):
        """elapsed 초만큼 진행한다. 움직이는 동안 참."""
        if not self.awake:
            return False
        self.owed += elapsed
        while self.owed >= STEP and self.awake:
            self.owed -= STEP
            self.step()
        if not self.awake:
            self.owed = 0.0
        return True

    def settle(self, seconds=8):
        for _ in range(int(seconds / STEP)):
            if not self.awake:
                break
            self.step()

    def step(self):
        if self.paths:
            self.rise()
            return
        before = [(thing.x, thing.y) for thing in self.things]
        for thing in self.things:
            thing.vy += GRAVITY * STEP
            thing.x += thing.vx * STEP
            thing.y += thing.vy * STEP
        groups = [[thing for thing in self.things if thing.pen == pen] for pen in range(len(self.pens))]
        for _ in range(PASSES):
            for group in groups:
                self.push_apart(group)
            for thing in self.things:
                self.keep_inside(thing)
        moved = 0.0
        for thing, (x, y) in zip(self.things, before):
            dx, dy = thing.x - x, thing.y - y
            moved = max(moved, abs(dx), abs(dy))
            thing.vx = max(-FASTEST, min(FASTEST, dx / STEP)) * 0.94
            thing.vy = max(-BOUNCE, min(FASTEST, dy / STEP)) * 0.99
        self.awake_for += STEP
        self.calm = self.calm + 1 if moved < STILL else 0
        if self.calm >= 8 or self.awake_for > LONGEST and moved < 1:
            self.awake = False
            for thing in self.things:
                thing.vx = thing.vy = 0.0

    def keep_inside(self, thing):
        left, right = self.pens[thing.pen]
        thing.y = min(self.floor - thing.half_height, thing.y)
        x = min(right - thing.side, max(left + thing.side, thing.x))
        if thing.y < self.rim:   # 칸막이보다 위에서는 벽에 부딪힌 것처럼 튀지 않고 떨어지면서 옆으로 흐른다.
            x = max(thing.x - DRIFT, min(thing.x + DRIFT, x))
        thing.x = min(self.pens[-1][1] - thing.side, max(self.pens[0][0] + thing.side, x))

    @staticmethod
    def push_apart(things):
        for index, one in enumerate(things):
            for other in things[index + 1:]:
                dx, dy = other.x - one.x, other.y - one.y
                reach = one.radius + other.radius
                if dx > reach or dx < -reach or dy > reach or dy < -reach:
                    continue
                gap = math.hypot(dx, dy)
                if gap >= reach:
                    continue
                if gap < 1e-6:
                    dx, dy, gap = 0.01, -1.0, 1.0
                push = (reach - gap) / gap / (one.ease + other.ease)
                one.x -= dx * push * one.ease
                one.y -= dy * push * one.ease
                other.x += dx * push * other.ease
                other.y += dy * push * other.ease

    def top_at(self, x):
        """그 자리에서 집게가 처음 닿는 것. 없으면 None."""
        under = [thing for thing in self.things if abs(thing.x - x) < thing.radius]
        return min(under, default=None, key=lambda thing: thing.y - math.sqrt(thing.radius ** 2 - (thing.x - x) ** 2))

    def is_buried(self, thing):
        """다른 것이 위에서 누르고 있는가."""
        return any(other is not thing and thing.y - other.y > 0.35 * (thing.radius + other.radius)
                   and math.hypot(other.x - thing.x, other.y - thing.y) < 1.08 * (thing.radius + other.radius)
                   for other in self.things)
