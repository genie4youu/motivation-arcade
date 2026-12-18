"""근로의욕 발생기 — 오늘 번 돈이 동전으로 쌓이는 바탕화면 인형뽑기. 소리는 없다."""

import argparse
from datetime import datetime
import json
import math
import os
from pathlib import Path
import random
import time
import tkinter as tk
import traceback

import arcade_core as core
import desktop
from desktop import work_area
import pixel_ui as ui
from pixel_ui import FRAMES, P, SIZES, TextLine, atlas_frames
from toybox import Thing, ToyBox

BASE = Path(__file__).resolve().parent
STATE = desktop.DATA / "state.json"
ICON = BASE / "art" / "arcade.ico"
EXAMPLE_SALARY = 40_000_000
NAME, TOYS, LOOKS, LINES, UI = core.NAME, core.TOYS, core.LOOKS, core.LINES, core.UI
# 창 너비, 말풍선 높이, 꼬리 반폭(말풍선 도트 수). 창은 가장 긴 말풍선이 들어가는 너비이고 기계는 그 안에 선다.
WIDTH_DOTS, BUBBLE_DOTS, TAIL_DOTS = 144, 20, 5


def window_size(size):
    """그 크기(%)일 때 (기계 너비, 창 너비, 창 높이)를 px 로. 창은 말풍선 줄과 기계를 합친 것이다."""
    width, height = ui.read_layout(size)["size"]
    dot = P * size / 100
    return width, max(round(WIDTH_DOTS * dot), width), height + round(BUBBLE_DOTS * dot)


def use_size(size):
    """기계 크기(%)를 고른다. 아래 길이와 속도는 모두 U(기계 도트 하나의 화면 px)의 배수이고, 말풍선도 같은 비율로
    커진다. Arcade 를 만들기 전에 부른다."""
    global SIZE, SIZE_FRAMES, LAYOUT, U, DOT, WIDTH, BUBBLE_BOX, TAIL, GRAVITY, DROP_FROM, CLAW_REST
    SIZE, SIZE_FRAMES, LAYOUT = size, ui.size_frames(size), ui.read_layout(size)
    U, DOT = LAYOUT["unit"], P * size / 100     # DOT 은 말풍선 도트 하나의 px
    WIDTH, BUBBLE_BOX, TAIL = round(WIDTH_DOTS * DOT), round(BUBBLE_DOTS * DOT), TAIL_DOTS * DOT
    GRAVITY, DROP_FROM, CLAW_REST = 700 * U, -13 * U, 3 * U


use_size(100)
# 금, 은, 플래티넘, 로즈골드, 사파이어, 자수정, 루비, 오팔이 나오는 비율
COIN_WEIGHTS = (30, 20, 14, 12, 7, 7, 6, 4)
COIN_COLORS = len(COIN_WEIGHTS)
LYING = (0, 1)               # 쌓인 동전 그림
SPIN = (2, 3, 4, 3)          # 떨어지는 동안의 동전 그림 순서
SHINE, FIRST_SHINE = 3, 5    # 빛이 지나가는 그림 수와 시작 번호. 누운 그림마다 이어서 있다.
COIN_LOOKS = FIRST_SHINE + len(LYING) * SHINE
TOP_SLOTS = 10               # 새 동전이 덮을 수 있는 맨 위 자리 수
CATCH_UP_SECONDS = 2.4
MAX_LOOSE = 40               # 뚜껑을 빠르게 눌러도 동시에 떨어지는 동전은 여기까지
PEN_TOYS, PEN_BALLS = 5, 6   # 구멍 양옆의 칸마다 들어가는 수
TOKEN_SECONDS = 0.6           # 동전이 투입구까지 날아가는 시간


def load_state(path):
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return state if isinstance(state, dict) else {}


def save_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temporary, path)


def plan_from(state):
    try:
        return core.Plan(int(state["salary"]), int(state.get("start", core.START)))
    except (KeyError, TypeError, ValueError):
        return None


class PlanForm(ui.PixelPanel):
    """연봉과 출근 시각을 받는 창. 취소하면 result 가 None 이다."""

    def __init__(self, root, state):
        super().__init__(root, UI["form"], 216, 140)
        plan, self.result = plan_from(state), None
        salary, minute = "", plan.start_minute if plan else core.START
        if plan:
            manwon, rest = divmod(plan.salary, 10_000)
            salary = str(manwon if not rest and manwon < 100_000 else plan.salary)
        start = f"{minute // 60:02}:{minute % 60:02}"
        self.text(UI["salary"], 12, 40)
        self.text(UI["manwon"], 142, 40)
        self.text(UI["start"], 12, 64)
        self.text(UI["hours"], 142, 64)
        self.salary = ui.PixelField(self, 44, 30, 92, "0123456789,", salary)
        self.start = ui.PixelField(self, 44, 54, 92, "0123456789:", start)
        self.note = self.text(UI["tax"], 12, 86, ui.NOTE)
        self.warning = self.text("", 12, 86, ui.ROSE)
        self.text(UI["local"], 12, 102, ui.NOTE)
        self.button(UI["apply" if plan else "on"], 152, 112, 52, self.accept)
        self.window.bind("<Return>", lambda _: self.accept())

    def accept(self):
        try:
            problem = "bad_salary"
            salary = core.parse_salary(self.salary.value.get())
            problem = "bad_start"
            start = core.parse_start(self.start.value.get())
        except ValueError:
            self.note.set("")
            self.warning.set(UI[problem])
            return
        self.result = {"salary": salary, "start": start}
        self.close()


def ask_plan(root, state):
    form = PlanForm(root, state)
    form.show()
    form.salary.focus()
    root.wait_window(form.window)
    return form.result


class Shelf(ui.PixelPanel):
    """지금까지 뽑은 인형. 한 쪽에 한 묶음씩 보여 주고, 아직 못 뽑은 것은 그림자만 보인다."""

    COLUMNS, CELL_WIDTH, CELL_HEIGHT, TOP = 4, 76, 62, 62
    GRADE_LOOKS = ((ui.WHITE, ui.NOTE), ("#e6f2ff", "#3c86d8"), ("#fff1bd", "#d98a00"))   # 등급마다 칸과 글자의 색

    def __init__(self, root, collection, page=0):
        super().__init__(root, UI["shelf"], self.COLUMNS * self.CELL_WIDTH + 12, 3 * self.CELL_HEIGHT + self.TOP + 6)
        self.collection = collection
        counts = list(collection.values())
        self.text(UI["found"].format(total=f"{sum(counts):,}", kinds=sum(map(bool, counts)), all=len(TOYS)),
                  self.width / P / 2, 30, align="center")
        for key, step in (("Left", -1), ("Right", 1)):
            self.window.bind(f"<KeyPress-{key}>", lambda _event, step=step: self.turn(step))
        self.turn(page)

    page = 0

    def turn(self, step):
        self.page = (self.page + step) % len(core.GROUPS)
        self.start_page()
        (name, group), width = list(core.GROUPS.items())[self.page], self.width / P
        found = sum(bool(self.collection[kind]) for kind in group)
        self.text(UI["group"].format(name=name, kinds=found, all=len(group)), width / 2, 50, ui.OUTLINE, "center")
        self.button("<", 46, 41, 24, lambda: self.turn(-1), ui.LILAC, 18)
        self.button(">", width - 70, 41, 24, lambda: self.turn(1), ui.LILAC, 18)
        cell = LAYOUT["shelf_cell"]
        self.pictures = atlas_frames(self.window, f"shelf/{self.page}", cell, cell, len(group), 2 * len(group))
        for index, (kind, name) in enumerate(group.items()):
            row, col = divmod(index, self.COLUMNS)
            x, y = 6 + col * self.CELL_WIDTH, self.TOP + row * self.CELL_HEIGHT
            count, grade = self.collection[kind], core.GRADE_OF[kind]
            color, ink = self.GRADE_LOOKS[grade]
            ui.framed_box(self.canvas, (x + 1) * P, (y + 1) * P, (x + self.CELL_WIDTH - 1) * P,
                          (y + self.CELL_HEIGHT - 1) * P, color if count or grade else ui.PALE)
            middle = x + self.CELL_WIDTH / 2
            self.canvas.create_image(middle * P, (y + 45) * P, image=self.pictures[index + len(group) * (not count)],
                                     anchor="s")
            if grade:
                self.text(core.GRADES[grade], x + 5, y + 10, ink)
            if count:
                self.text(UI["count"].format(count=count), x + self.CELL_WIDTH - 5, y + 10, ui.ROSE, "right")
            self.text(name if count else UI["unknown"], middle, y + 53, ui.INK if count else ui.NOTE, "center")


class LookPicker(ui.PixelPanel):
    """기계 색과 테마를 작은 그림으로 보고 고른다. 누르면 바로 바뀌고, 창은 닫을 때까지 남아 있다."""

    COLUMNS, CELL_WIDTH, CELL_HEIGHT = 8, 58, 122

    def __init__(self, root, current, choose):
        rows = -(-len(LOOKS) // self.COLUMNS)
        super().__init__(root, UI["looks"], self.COLUMNS * self.CELL_WIDTH + 12, rows * self.CELL_HEIGHT + 32)
        self.choose = choose
        self.pictures = {look: tk.PhotoImage(master=root, file=str(FRAMES / "looks" / look / "thumb.png")) for look in LOOKS}
        self.draw(current)

    def draw(self, current):
        self.start_page()
        for index, (look, name) in enumerate(LOOKS.items()):
            row, col = divmod(index, self.COLUMNS)
            x, y = 6 + col * self.CELL_WIDTH, 26 + row * self.CELL_HEIGHT
            tag = f"look_{look}"
            ui.framed_box(self.canvas, (x + 1) * P, (y + 1) * P, (x + self.CELL_WIDTH - 1) * P,
                          (y + self.CELL_HEIGHT - 1) * P, ui.YELLOW if look == current else ui.WHITE, tag)
            middle = x + self.CELL_WIDTH / 2
            self.canvas.create_image(middle * P, (y + 4) * P, image=self.pictures[look], anchor="n", tags=tag)
            self.canvas.addtag_withtag(tag, self.text(name, middle, y + self.CELL_HEIGHT - 9, align="center").item)
            self.clickable(tag, lambda look=look: self.pick(look))

    def pick(self, look):
        self.choose(look)
        self.draw(look)


class SizeMode:
    """크기 바꾸기. 기계 둘레에 점선 테두리와 오른쪽 위의 노란 모서리를 띄운다. 모서리를 끌면 테두리만 크기 단계에 맞춰
    커지고 작아지고, 손을 놓으면 그 크기로 기계를 새로 만든다. 바닥과 가운데 자리, 가로 세로 비율은 그대로다.
    모서리를 두 번 누르면 100% 로 돌아가고, Esc 를 누르거나 다른 곳을 누르면 끝난다.
    끄는 동안에는 테두리만 다시 그린다(크기 단계가 바뀔 때만). 기계를 그때마다 새로 그리면 화면이 끊긴다."""

    GAP, LINE, DASH, CORNER = 4, 3, 6, 30   # 테두리와 기계 사이, 테두리 굵기, 점선 한 칸, 노란 모서리 한 변(px)
    ARROW = ((2, 7), (3, 6), (4, 5), (5, 4), (6, 3), (7, 2), (5, 2), (6, 2), (7, 3), (7, 4), (2, 5), (2, 6), (3, 7),
             (4, 7))   # 노란 모서리 안의 양쪽 화살표. 모서리를 10x10 도트로 보고 (가로, 세로)

    def __init__(self, app):
        self.app, self.press = app, None
        left, top, right, bottom = work_area()
        self.bottom = bottom
        self.frames = {}   # 크기 → 그 크기일 때 기계와 말풍선 줄이 차지하는 화면 자리(왼쪽, 위, 오른쪽)
        for size in SIZES:
            machine_width, window_width, height = window_size(size)
            if size == SIZE or (height <= bottom - top and window_width <= right - left):
                half = machine_width // 2
                middle = max(left + half, min(right - machine_width + half, app.x))   # place_window 와 같은 자리
                self.frames[size] = middle - half, bottom - height, middle - half + machine_width
        margin = self.GAP + self.LINE + self.CORNER
        self.left = max(left, min(frame[0] for frame in self.frames.values()) - margin)
        self.top = max(top, min(frame[1] for frame in self.frames.values()) - margin)
        self.width = min(right, max(frame[2] for frame in self.frames.values()) + margin) - self.left
        self.height = bottom - self.top
        self.window = window = desktop.overlay(app.root, UI["size"])
        window.geometry(f"{self.width}x{self.height}+{self.left}+{self.top}")
        self.canvas = tk.Canvas(window, width=self.width, height=self.height, background=desktop.BACKGROUND,
                                highlightthickness=0, borderwidth=0)
        self.canvas.place(x=0, y=0)
        self.label = TextLine(self.canvas, 0, 0)
        self.canvas.bind("<ButtonPress-1>", self.grab)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.drop)
        self.canvas.bind("<Double-Button-1>", self.reset)
        self.canvas.bind("<Motion>", lambda event: self.canvas.configure(
            cursor=desktop.RESIZE_CURSOR if self.on_corner(event) else ""))
        window.bind("<Escape>", lambda _event: self.close())
        window.bind("<FocusOut>", lambda _event: self.close())
        self.size = SIZE
        self.draw()
        window.deiconify()
        window.lift()
        window.focus_force()

    def corner(self, size):
        """그 크기일 때 노란 모서리의 한가운데(이 창 안의 px)."""
        left, top, right = self.frames[size]
        edge = self.GAP + self.LINE / 2
        return right + edge - self.left, top - edge - self.top

    def on_corner(self, event):
        x, y = self.corner(self.size)
        return abs(event.x - x) <= self.CORNER and abs(event.y - y) <= self.CORNER

    def draw(self):
        canvas, line, dash = self.canvas, self.LINE, self.DASH
        canvas.delete("shape")
        left, top, right = self.frames[self.size]
        x0, y0 = left - self.GAP - line - self.left, top - self.GAP - line - self.top
        x1, y1 = right + self.GAP + line - self.left, self.height
        # 보라와 크림색이 번갈아 나오는 점선. 어떤 바탕화면 위에서도 보인다.
        for start, end, across, horizontal in ((x0, x1, y0, True), (x0, x1, y1 - line, True),
                                               (y0, y1, x0, False), (y0, y1, x1 - line, False)):
            for number, at in enumerate(range(round(start), round(end), dash)):
                color = ui.OUTLINE if number % 2 == 0 else ui.CREAM
                box = (at, across, min(at + dash, end), across + line)
                canvas.create_rectangle(*(box if horizontal else (box[1], box[0], box[3], box[2])), fill=color,
                                        width=0, tags="shape")
        x, y = self.corner(self.size)
        half, dot = self.CORNER / 2, self.CORNER / 10
        ui.framed_box(canvas, x - half, y - half, x + half, y + half, ui.YELLOW)
        for col, row in self.ARROW:
            canvas.create_rectangle(x - half + col * dot, y - half + row * dot, x - half + (col + 1) * dot,
                                    y - half + (row + 1) * dot, fill=ui.OUTLINE, width=0, tags="shape")
        text = f"{self.size}%"
        width, middle_x, middle_y = self.label.width(text), (x0 + x1) / 2, (y0 + y1) / 2
        ui.framed_box(canvas, middle_x - width / 2 - 8 * P, middle_y - 8 * P, middle_x + width / 2 + 8 * P,
                      middle_y + 8 * P, ui.CREAM)
        self.label.x, self.label.y = middle_x, middle_y
        self.label.set(text)
        canvas.tag_raise(self.label.item)
        desktop.redraw(self.window)

    def grab(self, event):
        if not self.on_corner(event):
            # 노란 모서리 말고 다른 곳을 누르면 끝낸다. Windows 에서는 비친 곳을 누르면 뒤의 창으로 지나가지만
            # macOS 에서는 비친 곳도 이 창이 받는다.
            self.close()
            return
        x, y = self.corner(self.size)
        self.press = x - event.x, y - event.y   # 누른 자리와 모서리 한가운데의 차이

    def drag(self, event):
        """끌고 있는 자리에 모서리가 가장 가까운 크기를 고른다. 화면 끝에서 기계가 비켜 서는 것도 함께 따진다."""
        if self.press is None:
            return
        x, y = event.x + self.press[0], event.y + self.press[1]
        size = min(self.frames, key=lambda size: math.dist((x, y), self.corner(size)))
        if size != self.size:
            self.size = size
            self.draw()

    def drop(self, _event):
        if self.press is not None:
            self.press = None
            if self.size != SIZE:
                self.app.root.after_idle(self.apply)

    def reset(self, event):
        if self.on_corner(event) and 100 in self.frames and SIZE != 100:
            self.size, self.press = 100, None
            self.draw()
            self.app.root.after_idle(self.apply)

    def apply(self):
        """고른 크기로 기계를 새로 만들고, 이어서 크기를 또 바꿀 수 있게 테두리를 다시 띄운다."""
        if self.app.size_mode is not self:
            return
        size, app = self.size, self.app
        self.close()
        app.resize_to(size).start_resize(hint=False)

    def close(self):
        if self.app.size_mode is self:
            self.app.size_mode = None
        if self.window.winfo_exists():
            self.window.unbind("<FocusOut>")
            self.window.destroy()


class Arcade:
    """settled 면 동전을 쏟아붓지 않고 쌓인 모습으로 시작한다(크기를 바꿔 새로 만들 때)."""

    def __init__(self, root, options, state, clock=datetime.now, settled=False):
        self.root, self.options, self.state, self.clock = root, options, state, clock
        self.form = self.shelf = self.picker = None
        self.shelf_page = 0
        self.plan = plan_from(state)
        root.report_callback_exception = self.report_error
        self.layout = layout = LAYOUT
        self.machine_width, machine_height = layout["size"]
        self.width, self.height = max(WIDTH, self.machine_width), machine_height + BUBBLE_BOX
        self.hide_amount = tk.BooleanVar(root, bool(state.get("hide_amount")))
        self.quiet = tk.BooleanVar(root, bool(state.get("quiet")))
        self.collection = {kind: int(state.get("collection", {}).get(kind, 0)) for kind in TOYS}

        self.window = desktop.overlay(root, NAME)
        desktop.on_quit(root, self.quit)
        self.load_images()
        self.build_machine()
        self.build_chamber()
        self.look = self.middle = None   # middle 은 창 안에서 기계 한가운데의 가로 자리
        self.set_look(state.get("look") if state.get("look") in LOOKS else next(iter(LOOKS)))

        self.coins = 0            # 떨어진(떨어지는 중 포함) 동전 수
        self.slot_items, self.slot_looks = [], []   # 자리마다 캔버스 그림과 (색, 누운 모습)
        self.row_counts = {}
        self.falls = []
        self.growing, self.pouring = 0.0, False
        self.sparkles, self.glints = [], []
        self.arrivals = []        # (들어올 시각, 인형 이름 또는 "ball", 칸)
        self.claw_x, self.claw_y = self.home, CLAW_REST
        self.claw_state, self.claw_until = "rest", 0.0
        self.target = self.held = self.prize = self.slip = None   # 닿은 것, 집은 것, 구멍으로 떨어지는 것, 놓칠 때
        self.steer = 0
        self.arrows = []          # 누르고 있는 방향키(나중에 누른 것이 끝)
        self.token = None         # 투입구로 날아가는 동전이 출발한 시각
        self.outlet_until = 0.0
        self.message, self.message_until = None, 0.0
        self.bubble_text, self.bubble_shape, self.display_text = "", None, None
        self.party_until = 0.0
        self.was_full = None
        self.press = None
        self.dragging = False
        self.fullscreen = False
        self.last_foreground = None
        self.next_fullscreen = self.next_area = self.next_text = 0.0
        self.start = self.last = time.monotonic()
        self.fill_toybox()
        if settled:
            self.coins = core.coins_due(self.plan.progress(clock()))
            for _ in range(core.slots_filled(self.coins)):
                self.fill_slot(animate=False)
        self.draw_claw()
        self.place = None         # 창의 크기와 자리
        self.place_window(state["foot"][0] if "foot" in state else state.get("x"))
        self.refresh_text(self.start)
        self.window.deiconify()
        self.timer = root.after(60, self.tick)

    # ---- 화면 만들기 -------------------------------------------------

    def load_images(self):
        def image(name):
            return tk.PhotoImage(master=self.root, file=str(SIZE_FRAMES / f"{name}.png"))
        cell = self.layout["coin_cell"]
        frames = atlas_frames(self.root, "coins", cell, cell, COIN_COLORS, COIN_COLORS * COIN_LOOKS, SIZE_FRAMES)
        self.coin_frames = [[frames[turn * COIN_COLORS + color] for turn in range(COIN_LOOKS)]
                            for color in range(COIN_COLORS)]
        self.heap_image, self.crest_image = image("heap"), image("heap_crest")
        self.parts = {name: image(name) for name in
                      ("claw_open", "claw_closed", "stick_center", "stick_left", "stick_right",
                       "button_up", "button_down", "shake_up", "shake_down", "refill_up", "refill_down",
                       "token_0", "token_1", "token_2")}
        self.toy_images = {}      # 통에 나온 인형만 그때그때 읽는다.
        self.ball_images = [image(f"ball_{look}") for look in range(self.layout["balls"])]
        self.sparkle_images = [image(f"sparkle_{size}") for size in range(3)]

    def toy_image(self, kind):
        if kind not in self.toy_images:
            self.toy_images[kind] = tk.PhotoImage(master=self.root, file=str(SIZE_FRAMES / "toys" / f"{kind}.png"))
        return self.toy_images[kind]

    def set_look(self, look):
        """기계 색이나 테마를 바꾼다. 동전과 인형은 그대로 둔다."""
        if look == self.look:
            return
        self.look, self.colors = look, self.layout["looks"][look]
        self.skin = {name: tk.PhotoImage(master=self.root, file=str(SIZE_FRAMES / "looks" / look / f"{name}.png"))
                     for name in ("machine", "chamber", "slot_off", "slot_on", "chute_back", "chute_front")}
        # macOS 의 Tk 는 이미 칠해진 곳에만 그림을 그린다. 기계와 같은 모양으로 밑칠을 해 둔다.
        self.base.delete("backing")
        for box in json.loads((SIZE_FRAMES / "looks" / look / "backing.json").read_text(encoding="utf-8")):
            self.base.create_rectangle(*box, fill=self.colors["line"], width=0, tags="backing")
        self.base.tag_lower("backing")
        self.base.itemconfigure(self.machine_item, image=self.skin["machine"])
        self.base.itemconfigure(self.slot_item, image=self.skin["slot_on" if self.playing else "slot_off"])
        for name in ("chamber", "chute_back", "chute_front"):
            self.box.itemconfigure(f"skin_{name}", image=self.skin[name])
        self.sign.paint(self.colors["word"])
        self.display.configure(background=self.colors["screen"])
        self.display_line.paint(self.colors["lamp"])
        self.draw_tail()
        self.bubble_shape = None
        if self.middle is not None:
            self.draw_bubble()

    def build_machine(self):
        self.base = tk.Canvas(self.window, width=self.machine_width, height=self.height - BUBBLE_BOX,
                              background=desktop.BACKGROUND, highlightthickness=0, borderwidth=0)
        self.base.place(x=0, y=BUBBLE_BOX)
        self.machine_item = self.base.create_image(0, 0, anchor="nw")
        left, top, right, bottom = self.layout["sign"]
        self.sign = TextLine(self.base, (left + right) / 2, (top + bottom) / 2 - U, ui.OUTLINE, bottom - top - 2 * U)
        self.sign.set(NAME)
        self.stick_item = self.base.create_image(*self.layout["stick"], image=self.parts["stick_center"], anchor="s")
        self.button_item = self.base.create_image(*self.layout["button"], image=self.parts["button_up"], anchor="s")
        self.side_buttons = {name: self.base.create_image(*self.layout[name], image=self.parts[f"{name}_up"], anchor="s")
                             for name in ("shake", "refill")}
        left, top, right, bottom = self.layout["slot"]
        self.slot_item = self.base.create_image(left, top, anchor="nw")
        self.token_item = self.base.create_image(0, 0)
        left, top, right, bottom = self.layout["outlet"]
        self.outlet_item = self.base.create_image((left + right) / 2, bottom - 2 * U, anchor="s")
        self.base.bind("<ButtonPress-1>", self.base_press)
        self.base.bind("<B1-Motion>", self.base_motion)
        self.base.bind("<ButtonRelease-1>", self.base_release)
        self.base.bind("<Motion>", self.base_hover)
        self.base.bind("<Leave>", lambda _event: setattr(self, "hovered", None))

        # 전광판과 유리통은 기계에 붙여 두어 기계가 창 안에서 비켜 서면 같이 움직인다.
        left, top, right, bottom = self.layout["display"]
        self.display = tk.Canvas(self.window, width=right - left, height=bottom - top,
                                 highlightthickness=0, borderwidth=0)
        self.display.place(in_=self.base, x=left, y=top)
        self.display_line = TextLine(self.display, (right - left) / 2, (bottom - top) / 2, ui.YELLOW, bottom - top)

        self.bubble = tk.Canvas(self.window, width=self.width, height=BUBBLE_BOX,
                                background=desktop.BACKGROUND, highlightthickness=0, borderwidth=0)
        self.bubble.place(x=0, y=0)
        self.bubble_line = TextLine(self.bubble, 0, BUBBLE_BOX / 2, size=ui.TEXT * SIZE / 100)

        for canvas in (self.base, self.display, self.bubble):
            desktop.bind_menu(canvas, self.menu)
        for canvas in (self.display, self.bubble):
            self.bind_drag(canvas)
        for key, side in (("Left", -1), ("Right", 1)):
            self.window.bind(f"<KeyPress-{key}>", lambda _event, side=side: self.arrow(side, True))
            self.window.bind(f"<KeyRelease-{key}>", lambda _event, side=side: self.arrow(side, False))
        self.window.bind("<space>", lambda _event: self.playing and self.drop_claw())
        self.window.bind("<Escape>", lambda _event: self.stop_play())
        self.window.bind("<FocusOut>", lambda _event: self.stop_play())

    def build_chamber(self):
        left, top, right, bottom = self.layout["chamber"]
        self.cw, self.ch = right - left, bottom - top
        # 통은 따로 둔 캔버스라서 떨어지는 동전이 뚜껑 밑에서 나오고 옆으로 새지 않는다.
        self.box = tk.Canvas(self.window, width=self.cw, height=self.ch, background="#b9dcef",
                             highlightthickness=0, borderwidth=0)
        self.box.place(in_=self.base, x=left, y=top)
        self.box.create_image(0, 0, anchor="nw", tags="skin_chamber")
        self.heap = tk.PhotoImage(master=self.root, width=self.cw, height=self.heap_image.height())
        self.heap_height = 0
        self.box.create_image(0, self.ch, image=self.heap, anchor="sw")
        # 겹치는 순서: 동전 < front < 구멍 < 인형 < balls < 공 < chute(구멍 앞턱) < 집은 것 < 집게
        self.box.create_line(0, 0, 0, 0, state="hidden", tags="front")
        self.home = self.cw / 2   # 집게의 처음 자리. 가운데 구멍 바로 위다.
        self.box.create_image(self.home, self.ch, anchor="s", tags="skin_chute_back")
        self.box.create_line(0, 0, 0, 0, state="hidden", tags="balls")
        self.box.create_image(self.home, self.ch, anchor="s", tags=("chute", "skin_chute_front"))
        self.cable_item = self.box.create_rectangle(0, 0, 0, 0, fill="#e3e0ec", outline="#8274a3", width=1)
        self.claw_item = self.box.create_image(0, 0, image=self.parts["claw_open"], anchor="n")
        desktop.bind_menu(self.box, self.menu)
        self.bind_drag(self.box)
        fill_height = round(self.ch * self.layout["fill_share"])
        coin_width, coin_height = self.layout["coin_size"]
        self.slots = core.pile_slots(self.cw, fill_height, coin_width, coin_height)
        self.fill_height = fill_height
        width, hole = self.cw / U, self.layout["chute"] / 2
        self.toybox = ToyBox(((0, width / 2 - hole), (width / 2 + hole, width)), self.ch / U, self.layout["wall"])
        self.claw_half = self.parts["claw_open"].width() / 2

    def bind_drag(self, canvas):
        canvas.bind("<ButtonPress-1>", self.start_drag)
        canvas.bind("<B1-Motion>", self.drag)
        canvas.bind("<ButtonRelease-1>", self.end_drag)

    # ---- 창 옮기기와 조작 --------------------------------------------

    def place_window(self, x=None):
        """기계를 작업 표시줄 바로 위에 세우고 한가운데를 x 에 맞춘다. 화면 양 끝에서는 말풍선이 잘리지 않게
        창은 두고 기계만 비켜 선다."""
        left, top, right, bottom = work_area()
        half = self.machine_width // 2
        x = right - half - 24 if x is None else x
        self.x = max(left + half, min(right - self.machine_width + half, x))
        window_x = max(left, min(right - self.width, self.x - self.width // 2))
        place = f"{self.width}x{self.height}+{window_x}+{bottom - self.height}"
        if place != self.place:
            self.place = place
            self.window.geometry(place)
        if self.x - window_x != self.middle:
            self.middle = self.x - window_x
            self.base.place(x=self.middle - half)
            self.draw_bubble()

    def start_drag(self, event):
        self.window.focus_force()
        self.press = event.x_root, self.x
        self.dragging = False

    def drag(self, event):
        if self.press is None:
            return
        origin, start = self.press
        if self.dragging or abs(event.x_root - origin) > 8:
            self.dragging = True
            self.place_window(start + event.x_root - origin)

    def end_drag(self, _event=None):
        moved, self.press, self.dragging = self.dragging, None, False
        if moved:
            self.save()
        return moved

    def zone(self, x, y):
        for name in ("lid", "stick", "button", "shake", "refill", "slot", "outlet"):
            left, top, right, bottom = self.layout["zones"][name]
            if left <= x < right and top <= y < bottom:
                return name
        return None

    def base_press(self, event):
        zone = self.zone(event.x, event.y)
        self.window.focus_force()
        if zone == "slot":
            self.insert_coin()
        elif zone in self.side_buttons:
            self.base.itemconfigure(self.side_buttons[zone], image=self.parts[f"{zone}_down"])
            self.shake() if zone == "shake" else self.refill()
        elif zone in ("stick", "button") and not self.playing:
            self.say(LINES["coin"], time.monotonic())
        elif zone == "stick":
            self.base_steering = True
            self.steer_to(event.x)
        elif zone == "button":
            self.show_button("button_down")
            self.drop_claw()
        elif zone == "outlet" and self.outlet_until:
            self.clear_outlet()
        else:
            self.start_drag(event)

    base_steering = playing = False   # 손잡이를 잡고 있는지, 뽑는 중인지
    hovered = None                    # 마우스가 올라가 있는 자리

    def base_motion(self, event):
        if self.base_steering:
            self.steer_to(event.x)
        else:
            self.drag(event)

    def base_release(self, event):
        self.show_button("button_up")
        for name, item in self.side_buttons.items():
            self.base.itemconfigure(item, image=self.parts[f"{name}_up"])
        if self.base_steering:
            self.base_steering = False
            self.set_steer(0)
        elif self.press is not None and not self.end_drag() and self.zone(event.x, event.y) == "lid":
            self.bonus_coin()

    def base_hover(self, event):
        zone = self.zone(event.x, event.y)
        if zone == self.hovered:
            return
        self.hovered = zone
        self.base.configure(cursor="hand2" if zone and zone != "outlet" else "")
        now = time.monotonic()
        if zone in core.HINTS and not self.playing and (not self.message or self.message in core.HINTS.values()):
            self.say(core.HINTS[zone], now, 1.5)

    def steer_to(self, x):
        offset = x - self.layout["stick"][0]
        self.set_steer(0 if abs(offset) < 2.5 * U else math.copysign(1, offset))

    def set_steer(self, steer):
        if steer != self.steer:
            self.steer = steer
            name = "stick_left" if steer < 0 else "stick_right" if steer > 0 else "stick_center"
            self.base.itemconfigure(self.stick_item, image=self.parts[name])
            self.wake()

    def show_button(self, name):
        self.base.itemconfigure(self.button_item, image=self.parts[name])

    def insert_coin(self):
        if not self.playing and self.token is None:
            self.token, self.message = time.monotonic(), None
            self.refresh_text(self.token)
            self.wake()

    def update_token(self, now):
        """동전이 아래에서 떠올라 옆으로 돌아서며 투입구로 들어간다. 다 들어가면 뽑기가 시작된다."""
        if self.token is None:
            return False
        share = (now - self.token) / TOKEN_SECONDS
        if share >= 1:
            self.hide_token()
            self.start_play()
            return True
        left, top, right, bottom = self.layout["slot"]
        rest = (1 - share) ** 2
        self.base.coords(self.token_item, (left + right) / 2 + 16 * U * rest,
                         (top + bottom) / 2 + 40 * U * rest - 10 * U * math.sin(math.pi * share))
        self.base.itemconfigure(self.token_item, image=self.parts[f"token_{0 if share < 0.5 else 1 if share < 0.75 else 2}"])
        return True

    def hide_token(self):
        self.token = None
        self.base.itemconfigure(self.token_item, image="")

    def start_play(self):
        """뽑기 시작. 이때부터 손잡이 · 버튼 · 방향키 · 스페이스를 받고, Esc 를 누르거나 다른 창으로 가면 끝난다."""
        self.playing = True
        self.base.itemconfigure(self.slot_item, image=self.skin["slot_on"])
        self.say(LINES["play"], time.monotonic(), 4)

    def stop_play(self):
        self.hide_token()
        if self.playing:
            self.playing, self.arrows, self.message = False, [], None
            self.base_steering = False
            self.base.itemconfigure(self.slot_item, image=self.skin["slot_off"])
            self.set_steer(0)
            if self.claw_state == "rest" and self.claw_x != self.home:
                self.claw_state = "home"
                self.wake()
            self.refresh_text(time.monotonic())

    def arrow(self, side, pressed):
        if self.playing:
            self.arrows = [other for other in self.arrows if other != side] + [side] * pressed
            self.set_steer(self.arrows[-1] if self.arrows else 0)

    # ---- 동전 ---------------------------------------------------------

    def level(self):
        return len(self.slot_items) / len(self.slots) * self.fill_height

    def coin_image(self, color, look):
        return self.coin_frames[color][look]

    def pick_color(self):
        return random.choices(range(COIN_COLORS), COIN_WEIGHTS)[0]

    def lower_into_row(self, item, row):
        """앞줄(아래쪽) 동전 바로 뒤로 보낸다."""
        while row > 0:
            row -= 1
            if self.row_counts.get(row):
                self.box.tag_lower(item, f"row{row}")
                return
        self.box.tag_lower(item, "front")

    def fill_slot(self, animate):
        """다음 자리에 동전 하나를 놓는다."""
        index = len(self.slot_items)
        slot = self.slots[index]
        look = self.pick_color(), random.choice(LYING)
        y = self.ch - slot.y
        item = self.box.create_image(slot.x, DROP_FROM if animate else y, image=self.coin_image(*look),
                                     tags=(f"row{slot.row}",))
        self.lower_into_row(item, slot.row)
        self.row_counts[slot.row] = self.row_counts.get(slot.row, 0) + 1
        self.slot_items.append(item)
        self.slot_looks.append(look)
        if animate:
            self.start_fall(item, look, slot.x, y, "pile")

    def cover_slot(self, animate):
        """맨 위 동전 하나를 새 동전으로 덮는다."""
        busy = {fall["item"] for fall in self.falls}
        first = max(0, len(self.slot_items) - TOP_SLOTS)
        choices = [index for index in range(first, len(self.slot_items)) if self.slot_items[index] not in busy]
        look = self.pick_color(), random.choice(LYING)
        if not choices:
            return
        index = random.choice(choices)
        slot, old = self.slots[index], self.slot_items[index]
        self.slot_looks[index] = look
        if not animate:
            self.box.itemconfigure(old, image=self.coin_image(*look))
            return
        item = self.box.create_image(slot.x, DROP_FROM, image=self.coin_image(look[0], SPIN[0]), tags=(f"row{slot.row}",))
        self.box.tag_raise(item, old)
        self.slot_items[index] = item
        self.start_fall(item, look, slot.x, self.ch - slot.y, "pile", covers=old)

    def start_fall(self, item, look, x, target, kind, covers=None):
        self.falls.append({"item": item, "look": look, "x": x, "y": DROP_FROM, "vx": 0.0,
                           "vy": random.uniform(13, 53) * U,
                           "target": target, "kind": kind, "covers": covers, "bounces": 0,
                           "turn": random.uniform(0, 4)})

    def loose_coin(self):
        """쌓이지 않는 동전. 튕긴 뒤 반짝이며 사라진다."""
        if sum(fall["kind"] == "loose" for fall in self.falls) >= MAX_LOOSE:
            return
        color = self.pick_color()
        x = random.uniform(9 * U, self.cw - 9 * U)
        item = self.box.create_image(x, DROP_FROM, image=self.coin_image(color, SPIN[0]))
        self.box.tag_lower(item, "front")
        target = self.ch - max(6 * U, self.level() - random.uniform(0, 10) * U)
        self.start_fall(item, (color, 0), x, target, "loose")
        self.falls[-1]["vx"] = random.uniform(-23, 23) * U

    def bonus_coin(self):
        self.loose_coin()
        self.wake()

    def update_falls(self, elapsed):
        remaining = []
        for fall in self.falls:
            fall["vy"] += GRAVITY * elapsed
            fall["y"] += fall["vy"] * elapsed
            fall["x"] = max(7 * U, min(self.cw - 7 * U, fall["x"] + fall["vx"] * elapsed))
            fall["turn"] += elapsed * 14
            if fall["y"] >= fall["target"] and fall["vy"] > 0:
                fall["y"] = fall["target"]
                limit = 1 if fall["kind"] == "pile" else 2
                if fall["bounces"] >= limit:
                    self.land(fall)
                    continue
                fall["bounces"] += 1
                fall["vy"] *= -0.22 if fall["kind"] == "pile" else -0.42
            self.box.coords(fall["item"], fall["x"], fall["y"])
            self.box.itemconfigure(fall["item"],
                                   image=self.coin_image(fall["look"][0], SPIN[int(fall["turn"]) % 4]))
            remaining.append(fall)
        self.falls = remaining

    def land(self, fall):
        if fall["kind"] == "loose":
            self.box.delete(fall["item"])
            self.add_sparkle(fall["x"], fall["y"] - 2 * U)
            return
        self.box.coords(fall["item"], fall["x"], fall["target"])
        self.box.itemconfigure(fall["item"], image=self.coin_image(*fall["look"]))
        if fall["covers"]:
            self.box.delete(fall["covers"])
        if not self.quiet.get():
            self.add_sparkle(fall["x"] + random.uniform(-3, 3) * U, fall["target"] - 3 * U)

    def clear_pile(self):
        for fall in self.falls:
            self.box.delete(fall["item"])
            if fall["covers"]:
                self.box.delete(fall["covers"])
        for item in self.slot_items:
            self.box.delete(item)
        self.slot_looks = []
        self.falls, self.slot_items, self.row_counts, self.coins, self.growing = [], [], {}, 0, 0.0
        self.pouring = False

    def update_coins(self, progress, elapsed):
        due = core.coins_due(progress)
        if due < self.coins:
            self.clear_pile()
        behind = core.slots_filled(due) - len(self.slot_items)
        self.pouring = behind > 3 or (self.pouring and behind > 0)
        if self.pouring:
            # 늦게 켰거나 숨어 있었으면 그동안 번 만큼 쏟아붓는다.
            if self.quiet.get():
                count = behind
            else:
                speed = max(40, core.slots_filled(due) / CATCH_UP_SECONDS)
                self.growing += speed * elapsed
                count = min(behind, int(self.growing))
                self.growing -= int(self.growing)
                if random.random() < 0.7:
                    self.loose_coin()
            for _ in range(count):
                self.fill_slot(animate=False)
            self.coins = due
            return True
        self.growing = 0.0
        animate = not self.quiet.get()
        if due - self.coins > 30:
            self.coins = due - 1
        while self.coins < due:
            self.coins += 1
            if core.slots_filled(self.coins) > len(self.slot_items):
                self.fill_slot(animate)
            else:
                self.cover_slot(animate)
        return False

    def update_heap(self):
        """틈 사이로 보이는 뒤쪽 동전 더미를 앞줄보다 한 닢 낮게 맞춘다."""
        height = max(0, round(self.level() - self.layout["coin_size"][1] - 4 * U))
        if height == self.heap_height:
            return
        self.heap_height = height
        self.heap.blank()
        if height:
            top = self.heap_image.height() - height
            self.heap.tk.call(self.heap, "copy", self.heap_image, "-from", 0, top, self.cw, top + height,
                              "-to", 0, self.heap.height() - height)
            self.heap.tk.call(self.heap, "copy", self.crest_image, "-to", 0, self.heap.height() - height - round(6 * U))

    # ---- 반짝이 ----------------------------------------------------------

    def add_sparkle(self, x, y):
        item = self.box.create_image(x, y, image=self.sparkle_images[0])
        self.sparkles.append((item, time.monotonic()))

    def update_sparkles(self, now):
        remaining = []
        for item, born in self.sparkles:
            step = int((now - born) / 0.13)
            if step >= 5:
                self.box.delete(item)
                continue
            self.box.itemconfigure(item, image=self.sparkle_images[(0, 1, 2, 1, 0)[step]])
            remaining.append((item, born))
        self.sparkles = remaining
        if not self.quiet.get() and self.slot_items and not self.glints and random.random() < 0.12:
            self.start_glints(now)

    def start_glints(self, now):
        """가까이 모인 동전 몇 닢에 왼쪽부터 차례로 빛을 흘린다. 흩어 놓으면 통 전체를 다시 그리게 된다."""
        center = random.choice(self.slots[:len(self.slot_items)])
        near = [index for index, slot in enumerate(self.slots[:len(self.slot_items)])
                if abs(slot.x - center.x) < 24 * U and abs(slot.y - center.y) < 7 * U]
        for index in near[:6]:
            delay = (self.slots[index].x - center.x + 24 * U) / (110 * U)
            self.glints.append((index, self.slot_items[index], now + delay))
        if random.random() < 0.6:
            self.add_sparkle(center.x - 4 * U, self.ch - center.y - 3 * U)

    def update_glints(self, now):
        """쌓인 동전 위로 빛이 지나간다."""
        remaining = []
        for index, item, born in self.glints:
            if index >= len(self.slot_items) or self.slot_items[index] != item:
                continue  # 그새 다른 동전이 덮었다.
            if now < born:
                remaining.append((index, item, born))
                continue
            color, lying = self.slot_looks[index]
            step = int((now - born) / 0.11)
            if step < SHINE:
                remaining.append((index, item, born))
                lying = FIRST_SHINE + lying * SHINE + step
            self.box.itemconfigure(item, image=self.coin_image(color, lying))
        self.glints = remaining

    # ---- 인형과 집게 ----------------------------------------------------

    def image_of(self, thing):
        return self.ball_images[thing.look] if thing.is_ball else self.toy_image(thing.kind)

    def add_thing(self, kind, pen, y=-20.0):
        """인형이나 공 하나를 칸 위에서 떨어뜨린다."""
        look = random.randrange(len(self.ball_images)) if kind == "ball" else 0
        picture = self.ball_images[look] if kind == "ball" else self.toy_image(kind)
        half_width, half_height = picture.width() / U / 2, picture.height() / U / 2
        left, right = self.toybox.pens[pen]
        x = random.uniform(left + half_width, right - half_width)
        thing = Thing(kind, x, y, half_width, half_height, look, pen)
        thing.item = self.box.create_image(0, 0, image=picture)
        self.put_away(thing)
        return thing

    def put_away(self, thing):
        """인형뽑기 칸에 넣는다(새로 왔거나 집게가 놓쳤을 때)."""
        self.toybox.add(thing)
        self.box.tag_lower(thing.item, "chute" if thing.is_ball else "balls")
        self.draw_thing(thing)

    def draw_thing(self, thing):
        self.box.coords(thing.item, round(thing.x * U), round(thing.y * U))

    def contents(self):
        """통에 있는 것의 (이름, 칸). 들어오는 중인 것과 집게에 들린 것도 센다."""
        things = self.toybox.things + [self.held] * bool(self.held)
        return [(thing.kind, thing.pen) for thing in things] + [arrival[1:] for arrival in self.arrivals]

    def missing(self, pen):
        """그 칸에 모자란 인형과 공을 섞어서 돌려준다."""
        everything = self.contents()
        inside = [kind for kind, place in everything if place == pen]
        balls = inside.count("ball")
        kinds = core.pick_toys(PEN_TOYS - (len(inside) - balls), [kind for kind, _ in everything], self.collection)
        kinds += ["ball"] * (PEN_BALLS - balls)
        random.shuffle(kinds)
        return kinds

    def fill_toybox(self):
        """켤 때는 이미 쌓여 있는 모습으로 시작한다."""
        for pen in range(len(self.toybox.pens)):
            for index, kind in enumerate(self.missing(pen)):
                self.add_thing(kind, pen, 100 - index * 22)
        self.toybox.settle()
        for thing in self.toybox.things:
            self.draw_thing(thing)

    def update_toys(self, now, elapsed):
        while self.arrivals and now >= self.arrivals[0][0]:
            self.add_thing(*self.arrivals.pop(0)[1:])
        moving = self.toybox.run(elapsed)
        if moving:
            for thing in self.toybox.things:
                self.draw_thing(thing)
        if self.prize:
            moving = True
            self.prize.vy += GRAVITY / U * elapsed
            self.prize.y += self.prize.vy * elapsed
            self.prize.x += (self.home / U - self.prize.x) * min(1, 9 * elapsed)   # 칸막이 사이로 들어가게 모은다.
            self.draw_thing(self.prize)
            if self.prize.y * U > self.ch + self.image_of(self.prize).height():
                self.win(now)
        return moving or bool(self.arrivals)

    def shake(self):
        """기계를 흔들어 인형과 공을 섞는다. 동전 없이 언제든 되지만 집게가 움직이거나 새 인형이 들어오는 중에는 기다린다."""
        now = time.monotonic()
        if self.claw_state != "rest" or self.arrivals or self.prize or self.toybox.paths:
            self.say(LINES["wait"], now)
            return
        self.toybox.shake(random)
        self.say(LINES["shake"], now, 1.6)
        self.wake()

    def refill(self):
        """두 칸에 모자란 인형과 공을 위에서 떨어뜨린다. 남아 있던 것은 그대로 둔다."""
        now = time.monotonic()
        if self.arrivals or self.toybox.paths:
            self.say(LINES["wait"], now)
            return
        for pen in range(len(self.toybox.pens)):
            # 한 칸씩 이어서 고른다. 먼저 고른 것도 들어올 것으로 세어야 두 칸에 같은 인형이 안 들어간다.
            self.arrivals += [(now + 0.1 + 0.16 * index, kind, pen) for index, kind in enumerate(self.missing(pen))]
        self.arrivals.sort()
        self.say(LINES["refill" if self.arrivals else "full"], now)
        self.wake()

    def drop_claw(self):
        if self.claw_state == "rest":
            self.claw_state = "down"
            self.show_button("button_down")
            self.wake()

    def update_claw(self, now, elapsed):
        if self.claw_state == "rest":
            if not self.steer:
                return False
            self.claw_x = max(self.claw_half, min(self.cw - self.claw_half, self.claw_x + self.steer * 87 * U * elapsed))
        elif self.claw_state == "down":
            # 그 자리에서 맨 위에 있는 것에 걸린다. 아무것도 없으면 바닥까지 간다.
            self.target = self.toybox.top_at(self.claw_x / U)
            depth = min(self.ch - 3 * U, self.target.y * U if self.target else self.ch)
            bottom = depth - self.parts["claw_open"].height()
            self.claw_y = min(bottom, self.claw_y + 153 * U * elapsed)
            if self.claw_y >= bottom:
                self.claw_state, self.claw_until = "close", now + 0.3
                self.show_button("button_up")
                self.box.itemconfigure(self.claw_item, image=self.parts["claw_closed"])
        elif self.claw_state == "close":
            if now >= self.claw_until:
                self.claw_state = "up"
                self.grab(now)
        elif self.claw_state == "up":
            self.claw_y = max(CLAW_REST, self.claw_y - 100 * U * elapsed)
            self.check_slip("up", (self.grab_y - self.claw_y) / (self.grab_y - CLAW_REST), now)
            if self.claw_y <= CLAW_REST:
                self.claw_state = "home"
        else:
            # 집었든 놓쳤든 처음 자리(구멍 위)로 돌아간다. 빈손이면 빨리 간다.
            step, left = (62 if self.held else 130) * U * elapsed, self.home - self.claw_x
            self.claw_x = self.home if abs(left) <= step else self.claw_x + math.copysign(step, left)
            self.check_slip("carry", abs(self.grab_x - self.claw_x) / max(1, abs(self.grab_x - self.home)), now)
            if self.claw_x == self.home:
                if self.held:
                    self.prize, self.held = self.held, None
                    self.prize.vy = 0.0
                    self.box.tag_lower(self.prize.item, "chute")
                self.claw_state = "rest"
        if self.held:
            self.held.x, self.held.y = self.claw_x / U + self.grab_shift, self.claw_y / U + self.grab_gap
            self.draw_thing(self.held)
        elif self.claw_state not in ("down", "close"):
            self.box.itemconfigure(self.claw_item, image=self.parts["claw_open"])
        self.draw_claw()
        return True

    def grab(self, now):
        thing, self.target = self.target, None
        self.grab_x, self.grab_y = self.claw_x, self.claw_y
        lift = 0.0
        if thing in self.toybox.things:
            offset = thing.x - self.claw_x / U
            lift = core.grip(offset, thing.radius, self.toybox.is_buried(thing), thing.is_ball)
            lift *= 1 if thing.is_ball else core.GRADE_HOLD[core.GRADE_OF[thing.kind]]
        if not lift:
            self.say(LINES["miss"], now)
            return
        self.slip = core.fate(lift, abs(self.claw_x - self.home) / (self.home - self.claw_half))
        self.held, self.grab_shift, self.grab_gap = thing, offset, thing.y - self.claw_y / U
        self.toybox.remove(thing)
        self.box.tag_lower(thing.item, self.cable_item)

    def check_slip(self, stage, share, now):
        """정해진 때가 되면 놓친다. 놓친 것은 그 자리에 떨어져 남는다."""
        if self.held and self.slip and self.slip[0] == stage and share >= self.slip[1]:
            thing, self.held = self.held, None
            thing.vx = thing.vy = 0.0
            self.put_away(thing)
            self.say(LINES["slip"], now)

    def win(self, now):
        """구멍으로 빠져나왔다. 공은 꽝이다. 빈자리는 저절로 채우지 않고 다시 채우기 버튼을 기다린다."""
        thing, self.prize = self.prize, None
        self.box.delete(thing.item)
        self.base.itemconfigure(self.outlet_item, image=self.image_of(thing))
        self.outlet_until = now + 6
        if thing.is_ball:
            self.say(LINES["ball"], now)
            return
        self.collection[thing.kind] += 1
        for _ in range(4):
            self.add_sparkle(self.home + random.uniform(-12, 12) * U, self.ch - random.uniform(14, 50) * U)
        line = "win" if self.collection[thing.kind] > 1 else "win_new"
        if core.GRADE_OF[thing.kind] == 2:
            line = "win_legend"
        self.say(LINES[line].format(toy=TOYS[thing.kind]), now)
        self.save()

    def clear_outlet(self):
        self.outlet_until = 0.0
        self.base.itemconfigure(self.outlet_item, image="")

    def draw_claw(self):
        x, y = round(self.claw_x), round(self.claw_y)
        self.box.coords(self.cable_item, x - U, -6, x + U, y + U)
        self.box.coords(self.claw_item, x, y)

    # ---- 글자 -----------------------------------------------------------

    def say(self, text, now, duration=2.6):
        self.message, self.message_until = text, now + duration
        self.refresh_text(now)

    def refresh_text(self, now):
        moment = self.clock()
        progress = self.plan.progress(moment)
        percent = f"{math.floor(progress * 1000) / 10:.1f}"
        hidden = "_hidden" if self.hide_amount.get() else ""
        if self.message and now < self.message_until:
            text = self.message
        elif moment.weekday() >= 5:
            text = LINES["weekend"]
        elif progress <= 0:
            text = LINES["before"]
        else:
            line = LINES[("done" if progress >= 1 else "earning") + hidden]
            text = line.format(amount=f"{self.plan.earned(moment):,}", percent=percent)
        if text != self.bubble_text:
            self.bubble_text = text
            self.draw_bubble()
        display = LINES["display"].format(percent=percent, coins=f"{core.coins_due(progress):,}")
        if all(kind == "ball" for kind, _ in self.contents()):
            display = LINES["empty_display"]
        elif self.playing:
            display = LINES["play_display"]
        if display != self.display_text:
            self.display_text = display
            self.display_line.set(display)

    def draw_bubble(self):
        # 숫자가 바뀔 때마다 말풍선이 떨리지 않게 8도트 단위로만 넓힌다.
        width = min(self.width, math.ceil((self.bubble_line.width(self.bubble_text) + 14 * DOT) / (8 * DOT)) * 8 * DOT)
        left = max(0, min(self.width - width, self.middle - width // 2))
        if (left, width, self.middle) != self.bubble_shape:
            self.bubble_shape = left, width, self.middle
            self.bubble.delete("shape")
            ui.framed_box(self.bubble, left, 0, left + width, BUBBLE_BOX, ui.CREAM, line=self.colors["line"], dot=DOT)
            self.bubble.create_rectangle(self.middle - TAIL + DOT, BUBBLE_BOX - DOT, self.middle + TAIL - DOT,
                                         BUBBLE_BOX, fill=ui.CREAM, width=0, tags="shape")
            self.bubble.tag_lower("shape")
            desktop.redraw(self.window)
        self.bubble_line.x = left + width / 2
        self.bubble_line.set(self.bubble_text)

    def draw_tail(self):
        """말풍선 꼬리. 기계 그림 맨 위의 빈 자리에 그려서 늘 기계 한가운데를 가리킨다."""
        self.base.delete("tail")
        middle = self.machine_width // 2
        for row in range(1, TAIL_DOTS):
            for half, color in ((TAIL - row * DOT, self.colors["line"]), (TAIL - (row + 1) * DOT, ui.CREAM)):
                self.base.create_rectangle(middle - half, (row - 1) * DOT, middle + half, row * DOT, fill=color,
                                           width=0, tags="tail")

    # ---- 메뉴 -----------------------------------------------------------

    def menu(self, event):
        ui.PixelMenu(self.root, NAME, (
            (UI["hide"], lambda: self.toggle(self.hide_amount), self.hide_amount.get()),
            (UI["quiet"], lambda: self.toggle(self.quiet), self.quiet.get()),
            None,
            (UI["shelf"], self.show_collection, None),
            (UI["looks"], self.show_looks, None),
            (UI["size"], self.start_resize, None),
            (UI["plan"], self.change_plan, None),
            None,
            (UI["quit"], self.quit, None),
        ), event.x_root, event.y_root)

    def toggle(self, option):
        option.set(not option.get())
        self.options_changed()

    def options_changed(self):
        self.save()
        self.refresh_text(time.monotonic())

    def change_plan(self):
        if self.form is not None:
            return
        self.form = True
        changed = ask_plan(self.root, self.state)
        self.form = None
        if changed:
            self.state.update(changed)
            self.plan = plan_from(self.state)
            self.save()
            self.was_full = None
            self.refresh_text(time.monotonic())

    def show_collection(self):
        if self.shelf is not None:
            self.shelf_page = self.shelf.page
            self.shelf.close()
        self.shelf = Shelf(self.root, self.collection, self.shelf_page)
        self.shelf.show()

    def show_looks(self):
        if self.picker is not None:
            self.picker.close()
        self.picker = LookPicker(self.root, self.look, self.change_look)
        self.picker.show()

    def change_look(self, look):
        self.set_look(look)
        self.save()

    size_mode = None   # 크기 바꾸기 테두리(SizeMode)

    def start_resize(self, hint=True):
        if self.form is not None or self.size_mode is not None:
            return
        self.stop_play()
        self.size_mode = SizeMode(self)
        if hint:
            self.say(LINES["size"], time.monotonic(), 4)

    def resize_to(self, size):
        """고른 크기로 기계를 새로 만든다. 돈 · 진열장 · 테마 · 자리는 그대로이고, 통 속 인형은 껐다 켠 것처럼 새로 섞인다.
        새로 만든 Arcade 를 돌려준다."""
        use_size(size)
        self.save()   # 크기를 고른 뒤에 저장해야 새 크기가 남는다.
        for panel in (self.shelf, self.picker):   # 테마 고르기 창은 이 기계에 바꾸라고 하므로 같이 닫는다.
            if panel is not None:
                panel.close()
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.window.unbind("<FocusOut>")
        self.window.destroy()
        return Arcade(self.root, self.options, self.state, self.clock, settled=True)

    # ---- 돌리기 ----------------------------------------------------------

    def save(self):
        for old in ("foot", "start_minute"):   # 예전 판이 쓰던 이름
            self.state.pop(old, None)
        self.state.update(hide_amount=self.hide_amount.get(), quiet=self.quiet.get(), x=self.x, look=self.look, size=SIZE,
                          collection={kind: count for kind, count in self.collection.items() if count})
        if not self.options.demo:
            save_state(self.options.state, self.state)

    def quit(self):
        self.save()
        self.close()

    def close(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.root.destroy()

    def report_error(self, *error):
        desktop.log_error("".join(traceback.format_exception(*error)))
        self.root.destroy()
        raise SystemExit(1)

    def check_fullscreen(self, now):
        self.next_fullscreen = now + 0.8
        foreground, process = desktop.foreground()
        other_app = bool(foreground) and process != os.getpid()
        fullscreen = other_app and desktop.is_fullscreen(foreground)
        changed = fullscreen != self.fullscreen
        foreground_changed = foreground != self.last_foreground
        self.fullscreen, self.last_foreground = fullscreen, foreground
        if changed:
            if fullscreen:
                self.window.withdraw()
            else:
                self.window.deiconify()
        if other_app and not fullscreen:
            desktop.keep_on_top(self.window, raise_above=changed or foreground_changed)

    def wake(self):
        """쉬는 간격을 기다리지 않고 바로 다음 장면을 그린다."""
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.last = time.monotonic()
            self.timer = self.root.after(1, self.tick)

    timer = None

    def tick(self):
        self.timer = None
        now = time.monotonic()
        elapsed, self.last = min(0.1, now - self.last), now
        if self.options.seconds is not None and now - self.start >= self.options.seconds:
            self.quit()
            return
        if now >= self.next_fullscreen:
            self.check_fullscreen(now)
        if self.fullscreen:
            self.timer = self.root.after(400, self.tick)
            return
        if now >= self.next_area and self.press is None:
            self.next_area = now + 15
            self.place_window(self.x)   # 작업 표시줄이나 해상도가 바뀌었으면 안으로 들인다.
        progress = self.plan.progress(self.clock())
        catching_up = self.update_coins(progress, elapsed)
        self.celebrate(progress, now, catching_up)
        self.update_falls(elapsed)
        moving = self.update_toys(now, elapsed)
        moving = self.update_claw(now, elapsed) or moving
        moving = self.update_token(now) or moving
        self.update_glints(now)
        self.update_sparkles(now)
        self.update_heap()
        if self.outlet_until and now >= self.outlet_until:
            self.clear_outlet()
        if now >= self.next_text or (self.message and now >= self.message_until):
            self.next_text = now + 1
            if self.message and now >= self.message_until:
                self.message = None
            self.refresh_text(now)
        busy = catching_up or moving or self.falls or self.steer
        self.timer = self.root.after(33 if busy else 125, self.tick)

    def celebrate(self, progress, now, catching_up):
        full = progress >= 1
        if full and self.was_full is False:
            self.party_until = now + 6
            self.say(LINES["party"], now, 6)
        if not catching_up:
            self.was_full = full
        if now < self.party_until and full and not self.quiet.get() and random.random() < 0.35:
            self.loose_coin()


def main():
    parser = argparse.ArgumentParser(description="오늘 번 돈이 동전으로 쌓이는 바탕화면 인형뽑기")
    parser.add_argument("--demo", action="store_true", help="예시 연봉 4,000만원으로 켜기. 아무것도 저장하지 않는다")
    parser.add_argument("--seconds", type=float, help="지정한 시간 뒤 종료")
    parser.add_argument("--state", type=Path, default=STATE, help="저장 파일")
    options = parser.parse_args()
    try:
        with desktop.single_instance() as first:
            if first:
                run(options)
    except Exception:
        desktop.log_error(traceback.format_exc())
        raise


def run(options):
    root = desktop.create_root(ICON)
    state = {"salary": EXAMPLE_SALARY} if options.demo else load_state(options.state)
    if plan_from(state) is None:
        answer = ask_plan(root, state)
        if answer is None:
            root.destroy()
            return
        state.update(answer)
        save_state(options.state, state)
    use_size(state.get("size") if state.get("size") in SIZES else 100)
    Arcade(root, options, state)
    root.mainloop()


if __name__ == "__main__":
    main()
