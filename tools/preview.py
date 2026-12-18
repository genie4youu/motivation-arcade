"""여러 상황을 눌러 보며 확인하고 PNG 로 찍는다. Windows 에서는 창을 화면 밖에 띄운다. 저장 파일은 건드리지 않는다.

실행: python tools/preview.py <저장할 폴더>
"""

import argparse
import ctypes
from datetime import datetime
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import tkinter as tk

from PIL import Image

PROJECT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT))
loader = SourceFileLoader("arcade", str(PROJECT / "arcade.pyw"))
arcade = module_from_spec(spec_from_loader("arcade", loader))
loader.exec_module(arcade)
desktop = arcade.desktop


def snap(app, path):
    """가려져 있거나 화면 밖에 있어도 창 내용을 그대로 찍는다."""
    (snap_macos if sys.platform == "darwin" else snap_windows)(app.window, path)


def snap_macos(window, path):
    from AppKit import NSApp
    window.update()
    place = window.winfo_rootx(), window.winfo_width(), window.winfo_height()
    number, = [shown.windowNumber() for shown in NSApp.windows() if shown.isVisible()
               and (shown.frame().origin.x, shown.frame().size.width, shown.frame().size.height) == place]
    subprocess.run(["/usr/sbin/screencapture", "-x", "-o", f"-l{number}", str(path)], check=True)
    assert path.stat().st_size, "창을 찍지 못했다"


def snap_windows(window, path):
    from ctypes import wintypes

    class BitmapInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG),
                    ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("rest", wintypes.DWORD * 6)]

    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    for call in (user.GetDC, gdi.CreateCompatibleDC, gdi.CreateCompatibleBitmap, gdi.SelectObject, user.GetAncestor):
        call.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(user.GetAncestor(ctypes.c_void_p(window.winfo_id()), desktop.GA_ROOT))
    width, height = window.winfo_width(), window.winfo_height()
    screen = ctypes.c_void_p(user.GetDC(None))
    memory = ctypes.c_void_p(gdi.CreateCompatibleDC(screen))
    bitmap = ctypes.c_void_p(gdi.CreateCompatibleBitmap(screen, width, height))
    gdi.SelectObject(memory, bitmap)
    user.RedrawWindow(handle, None, None, 0x185)  # 화면 밖이라 안 그려진 바탕까지 그리게 한다.
    user.PrintWindow(handle, memory, 2)
    info = BitmapInfo(ctypes.sizeof(BitmapInfo), width, -height, 1, 32)
    data = ctypes.create_string_buffer(width * height * 4)
    gdi.GetDIBits(memory, bitmap, 0, height, data, ctypes.byref(info), 0)
    gdi.DeleteObject(bitmap)
    gdi.DeleteDC(memory)
    user.ReleaseDC(None, screen)
    Image.frombuffer("RGB", (width, height), data, "raw", "BGRX", 0, 1).save(path)


class Stage:
    def __init__(self, out, state_path):
        self.out = out
        self.options = argparse.Namespace(seconds=None, state=state_path, demo=False)

    def open(self, moment, **state):
        random.seed(3)
        self.moment = moment
        root = desktop.create_root(arcade.ICON)
        if sys.platform == "win32":
            go_off_screen()
        tk.Misc.focus_force = lambda widget: None  # 쓰던 창의 키보드 입력을 뺏지 않는다.
        arcade.Arcade.check_fullscreen = lambda app, now: setattr(app, "next_fullscreen", now + 99)
        saved = {"salary": arcade.EXAMPLE_SALARY} | state
        self.app = arcade.Arcade(root, self.options, saved, clock=lambda: self.moment)
        return self.app

    def run(self, seconds, until=None):
        end = time.monotonic() + seconds
        while time.monotonic() < end and not (until and until()):
            self.app.root.update()
            time.sleep(0.004)

    def shoot(self, name):
        self.app.root.update()
        snap(self.app, self.out / f"{name}.png")

    def close(self):
        self.app.close()


def check_claw(stage, app):
    """집은 것이 성공 · 들다가 놓침 · 옮기다 놓침 · 공 · 헛손질일 때 각각 맞게 끝나는지 본다."""
    core, box = arcade.core, app.toybox
    real_grip, real_fate = core.grip, core.fate

    def attempt(wanted, fate, name):
        stage.run(8, lambda: not box.awake and not app.arrivals and app.claw_state == "rest" and not app.prize)
        assert not box.awake and len(box.things) <= 2 * (arcade.PEN_TOYS + arcade.PEN_BALLS)
        tops = {}
        for _ in range(8):
            for x in range(int(app.claw_half / arcade.U), int((app.cw - app.claw_half) / arcade.U) + 1):
                thing = box.top_at(x)
                if thing and wanted(thing):
                    tops.setdefault(thing, []).append(x)
            if tops:
                break
            app.shake()   # 집으려는 것이 모두 깔려 있으면 흔들어서 꺼낸다.
            stage.run(8, lambda: not box.awake)
        thing = max(tops, key=lambda thing: len(tops[thing]))
        app.claw_x = min(tops[thing], key=lambda x: abs(x - thing.x)) * arcade.U
        core.grip, core.fate = (lambda *rest: 1.0), (lambda *rest: fate)
        app.drop_claw()
        stage.run(6, lambda: app.claw_state == "up")
        assert app.held is thing, ("맨 위에 있는 것을 집지 않았다", thing, app.held)
        stage.run(0.5 if fate is None or fate[0] == "carry" else 0.1)
        stage.shoot(name)
        stage.run(6, lambda: app.claw_state == "rest" and not app.prize)
        core.grip, core.fate = real_grip, real_fate
        stage.run(0.15)
        stage.shoot(f"{name}_after")
        return thing

    def is_toy(thing):
        return not thing.is_ball

    def on(pen):
        return lambda thing: not thing.is_ball and thing.pen == pen
    total = sum(app.collection.values())
    toy = attempt(on(0), None, "4_grabbed")
    assert app.collection[toy.kind] == 1 and sum(app.collection.values()) == total + 1, "뽑은 인형을 세지 않았다"
    assert toy not in box.things and app.outlet_until and app.claw_x == app.home
    assert not app.arrivals, "아직 인형이 남았는데 새로 채웠다"
    toy = attempt(on(1), None, "4_grabbed_right")
    assert toy not in box.things and sum(app.collection.values()) == total + 2, "오른쪽 칸에서 뽑은 인형을 세지 않았다"

    def toys(pen):
        return [thing for thing in box.things if on(pen)(thing)]
    # 다 뽑아도 저절로 채우지 않는다. 다시 채우기를 누르면 남은 것은 두고 모자란 만큼만 들어온다.
    for thing in toys(0)[1:] + toys(1)[1:]:
        app.box.delete(thing.item)
        box.remove(thing)
    attempt(on(1), None, "4_last")
    stage.run(2)
    assert (len(toys(0)), len(toys(1))) == (1, 0) and not app.arrivals, "저절로 채워졌다"
    left = attempt(on(0), None, "4_empty")
    assert not toys(0) and app.display_text == arcade.LINES["empty_display"], "빈 통이라고 알려 주지 않는다"
    total += 2
    for expected in ("refill", "wait"):
        app.refill()
        assert app.message == arcade.LINES[expected], (expected, app.message)
    stage.run(0.9)
    stage.shoot("4_refilling")
    stage.run(9, lambda: not app.arrivals and not box.awake)
    assert (len(toys(0)), len(toys(1))) == (arcade.PEN_TOYS,) * 2, ("다시 채우기", len(toys(0)), len(toys(1)))
    assert len({thing.kind for thing in toys(0) + toys(1)}) == 2 * arcade.PEN_TOYS, "같은 인형이 둘 들어왔다"
    assert sum(thing.is_ball for thing in box.things) == 2 * arcade.PEN_BALLS
    app.refill()
    assert app.message == arcade.LINES["full"] and not app.arrivals, "가득 찼는데 또 채웠다"
    stage.shoot("4_refilled")

    toy = attempt(is_toy, ("up", 0.6), "5_slipped")
    assert toy in box.things and sum(app.collection.values()) == total + 2, "놓친 인형이 사라졌다"
    for pen in (0, 1):
        toy = attempt(on(pen), ("carry", 0.8), f"5_dropped_on_the_way_{pen}")
        assert toy in box.things and app.claw_x == app.home, "놓친 뒤 집게가 처음 자리로 돌아오지 않았다"
        stage.run(8, lambda: not box.awake)
        left, right = box.pens[pen]
        assert left < toy.x - toy.side + 0.1 and toy.x + toy.side - 0.1 < right, ("놓친 인형이 제 칸에 없다", pen, toy.x)

    balls = sum(thing.is_ball for thing in box.things)
    attempt(lambda thing: thing.is_ball, None, "5_ball")
    assert sum(thing.is_ball for thing in box.things) == balls - 1 and not app.arrivals, "공을 치웠는데 바로 다시 찼다"
    assert sum(app.collection.values()) == total + 2 and app.message == arcade.LINES["ball"], "공을 도감에 넣었다"
    app.claw_x = app.home
    app.drop_claw()
    stage.run(8, lambda: app.claw_state == "rest")
    assert app.message == arcade.LINES["miss"], "구멍 위에서 무언가를 집었다"


def check_controls(stage, app):
    """진짜 마우스 이벤트로 뚜껑 · 손잡이 · 버튼을 눌러 본다."""
    def mouse(kind, x, y):
        app.base.event_generate(kind, x=round(x), y=round(y))
        app.root.update()

    def middle(zone):
        left, top, right, bottom = app.layout["zones"][zone]
        return (left + right) / 2, (top + bottom) / 2

    coins, slots = app.coins, len(app.slot_items)
    for _ in range(10):
        mouse("<ButtonPress-1>", *middle("lid"))
        mouse("<ButtonRelease-1>", *middle("lid"))
    assert sum(fall["kind"] == "loose" for fall in app.falls) == 10, "뚜껑 클릭 수만큼 떨어지지 않았다"
    stage.run(3, lambda: not app.falls)
    assert (app.coins, len(app.slot_items)) == (coins, slots), "뚜껑 동전이 쌓였다"

    def click(zone):
        mouse("<ButtonPress-1>", *middle(zone))
        mouse("<ButtonRelease-1>", *middle(zone))

    # 흔들기는 동전 없이도 된다. 흔들어도 들어 있는 것은 그대로이고, 집게가 움직일 때는 기다린다.
    stage.run(8, lambda: not app.toybox.awake and not app.arrivals)
    things = {thing: (thing.pen, thing.y) for thing in app.toybox.things}
    click("shake")
    assert app.message == arcade.LINES["shake"] and app.toybox.paths, "흔들리지 않는다"
    stage.run(0.3)
    stage.shoot("18_shake_up")
    click("shake")
    assert app.message == arcade.LINES["wait"], "흔드는 중에 또 흔들렸다"
    stage.run(8, lambda: not app.toybox.awake)
    stage.shoot("18_shake_after")
    assert {thing: thing.pen for thing in app.toybox.things} == {thing: pen for thing, (pen, _) in things.items()}
    assert any(abs(thing.y - y) > 40 for thing, (_, y) in things.items()), "흔들어도 순서가 그대로다"
    app.claw_state = "down"
    click("shake")
    assert not app.toybox.paths and app.message == arcade.LINES["wait"], "집게가 내려가는 중에 흔들렸다"
    stage.run(8, lambda: app.claw_state == "rest" and not app.prize and not app.toybox.awake)

    # 버튼에 마우스를 올리면 이름이 나오고, 다시 채우기는 진짜 마우스로도 눌린다.
    for zone, hint in arcade.core.HINTS.items():
        app.message = None
        mouse("<Motion>", *middle(zone))
        assert app.message == hint, ("버튼 이름", zone, app.message)
    click("refill")
    assert app.message in (arcade.LINES["refill"], arcade.LINES["full"]), app.message
    stage.run(9, lambda: not app.arrivals and not app.toybox.awake)

    # 동전을 넣기 전에는 집게가 움직이지 않는다.
    before, (x, y) = app.claw_x, (app.layout["stick"][0], middle("stick")[1])
    assert before == app.home, "집게가 처음 자리에서 시작하지 않는다"
    app.arrow(1, True)
    mouse("<ButtonPress-1>", x + 10 * arcade.U, y)
    stage.run(0.3)
    mouse("<ButtonRelease-1>", x + 10 * arcade.U, y)
    click("button")
    assert (app.claw_x, app.claw_state, app.steer) == (before, "rest", 0), "동전 없이 움직인다"
    assert app.message == arcade.LINES["coin"], "동전을 넣으라고 알려 주지 않는다"
    stage.shoot("13_no_coin")

    real_seconds, arcade.TOKEN_SECONDS = arcade.TOKEN_SECONDS, 4   # 사진을 찍는 사이에 다 들어가지 않게 천천히 날린다.
    click("slot")
    for number, seconds in enumerate((0.8, 1.3, 1)):
        stage.run(seconds)
        assert not app.playing and app.bubble_text != arcade.LINES["coin"], "동전이 들어가기도 전에 시작했다"
        stage.shoot(f"14_token_{number}")
    stage.run(5, lambda: app.playing)
    arcade.TOKEN_SECONDS = real_seconds
    assert app.playing and app.token is None and app.display_text == arcade.LINES["play_display"]
    stage.shoot("15_play")

    def moves(name, start, stop):
        for side in (1, -1):
            before = app.claw_x
            start(side)
            stage.run(0.5)
            stop(side)
            assert (app.claw_x - before) * side > 25 * arcade.U and app.steer == 0, (name, side, before, app.claw_x)
    moves("손잡이", lambda side: mouse("<ButtonPress-1>", x + side * 10 * arcade.U, y),
          lambda side: mouse("<ButtonRelease-1>", x + side * 10 * arcade.U, y))
    moves("방향키", lambda side: app.arrow(side, True), lambda side: app.arrow(side, False))
    app.arrow(-1, True), app.arrow(1, True)
    assert app.steer == 1, "나중에 누른 방향키가 이기지 않는다"
    app.arrow(1, False)
    assert app.steer == -1, "남은 방향키로 돌아오지 않는다"
    app.arrow(-1, False)

    app.claw_x = app.cw * 0.8
    core, grip = arcade.core, arcade.core.grip
    core.grip = lambda *rest: 0.0   # 헛손질
    click("button")
    assert app.claw_state == "down", "버튼을 눌러도 집게가 안 내려온다"
    stage.run(8, lambda: app.claw_state == "rest")
    core.grip = grip
    assert app.claw_x == app.home and app.playing, "헛손질 뒤 처음 자리에서 이어 하지 못한다"

    app.arrow(1, True)
    stage.run(0.4)
    app.stop_play()
    stage.run(3, lambda: app.claw_state == "rest")
    assert not app.playing and app.steer == 0 and app.claw_x == app.home
    assert app.display_text != arcade.LINES["play_display"]
    click("slot")
    stage.run(0.1)
    app.stop_play()   # 동전이 날아가는 중에 다른 창으로 간 경우
    stage.run(0.8)
    assert not app.playing and app.token is None, "취소한 동전이 뽑기를 시작했다"


def check_places(app):
    """좌우로 끌면 따라오고 위로 끌어도 바닥을 떠나지 않는다. 화면 끝에서도 기계와 말풍선이 화면 안에 있다."""
    left, _, right, bottom = arcade.work_area()
    half = app.machine_width // 2

    def drag(dx, dy):
        for kind, x, y in (("<ButtonPress-1>", 0, 0), ("<B1-Motion>", dx, dy), ("<ButtonRelease-1>", dx, dy)):
            app.box.event_generate(kind, x=20, y=20, rootx=x, rooty=y)
        app.root.update()

    for start, move, expected in (((left + right) // 2, 300, (left + right) // 2 + 300), (left + 400, -900, left + half),
                                  (right - 400, 900, right - app.machine_width + half)):
        app.place_window(start)
        drag(move, -700)
        machine = app.base.winfo_rootx()
        assert app.x == expected and machine + half == expected, ("기계 자리", app.x, machine + half, expected)
        assert app.window.winfo_rooty() + app.height == bottom, "바닥에서 떨어졌다"
        assert left <= app.window.winfo_rootx() and app.window.winfo_rootx() + app.width <= right, "말풍선이 화면 밖"
        assert app.box.winfo_rootx() == machine + app.layout["chamber"][0], "유리통이 기계를 안 따라온다"
        assert arcade.load_state(app.options.state)["x"] == expected, "옮긴 자리를 저장하지 않았다"


def check_text_fits(app):
    toys = [arcade.LINES[line].format(toy=name) for kind, name in arcade.TOYS.items()
            for line in ("win", "win_new") + ("win_legend",) * (arcade.core.GRADE_OF[kind] == 2)]
    lines = [arcade.LINES[key].format(amount="999,999", percent="100.0")
             for key in arcade.LINES if key not in {"win", "win_new", "win_legend", "display", "play_display", "empty_display"}]
    for line in toys + lines + list(arcade.core.HINTS.values()):
        assert app.bubble_line.width(line) + 8 * arcade.DOT <= app.width, ("말풍선보다 긴 말", arcade.SIZE, line)
    for display in (arcade.LINES["display"].format(percent="100.0", coins="6,480"), arcade.LINES["play_display"],
                    arcade.LINES["empty_display"]):
        assert app.display_line.width(display) <= int(app.display["width"]), ("전광판보다 긴 말", arcade.SIZE, display)
    sign = app.layout["sign"]
    assert app.sign.width(arcade.NAME) <= sign[2] - sign[0], ("간판보다 긴 이름", arcade.SIZE)


def check_windows(stage, app):
    """메뉴 · 진열장 · 입력창을 찍고, 입력창의 잘못된 값 · 맞는 값 · 취소를 확인한다."""
    menu = []
    original = arcade.ui.PixelMenu.__init__
    arcade.ui.PixelMenu.__init__ = lambda self, *rest: (menu.append(self), original(self, *rest))[1]
    app.box.event_generate(desktop.MENU_EVENTS[0], x=20, y=20)
    arcade.ui.PixelMenu.__init__ = original
    app.root.update()
    snap(menu[0], stage.out / "12_menu.png")
    menu[0].close()

    app.collection.update({kind: count for kind, count in zip(arcade.TOYS, (3, 0, 1, 12, 0, 104, 1, 2, 0, 1, 0, 1))})
    app.collection.update(dict.fromkeys([*arcade.core.GROUPS["웃픈 하루"], *arcade.core.GROUPS["직장인 생존템"]], 1))
    app.collection.update(letter=12, noovertime=1, card=2, button=1, paycheck=3, leave=1, lottery=1)
    app.show_collection()
    for page in range(len(arcade.core.GROUPS)):
        app.root.update()
        items = len(app.shelf.canvas.find_all())
        snap(app.shelf, stage.out / f"10_collection_{page}.png")
        app.shelf.turn(1)
    assert app.shelf.page == 0 and len(app.shelf.canvas.find_all()) < items + 40, "쪽을 넘길 때 앞 쪽이 안 지워진다"
    for kind, name in arcade.TOYS.items():
        line = arcade.TextLine(app.shelf.canvas, 0, 0)
        assert line.width(name) <= (app.shelf.CELL_WIDTH - 6) * arcade.P, ("칸보다 긴 이름", name)
    app.shelf.turn(-1)
    app.show_collection()
    assert app.shelf.page == len(arcade.core.GROUPS) - 1, "보던 쪽을 기억하지 못한다"
    app.shelf.close()

    def form(salary, start, name=None):
        panel = arcade.PlanForm(app.root, {})
        panel.show()
        panel.salary.value.set(salary)
        panel.start.value.set(start)
        panel.accept()
        app.root.update()
        if name:
            snap(panel, stage.out / f"{name}.png")
        return panel
    for salary, start in (("", "09:00"), ("0", "09:00"), ("3600", ""), ("3600", "15:01")):
        panel = form(salary, start, "11_form_warning")
        assert panel.result is None and panel.window.winfo_exists(), ("잘못된 값을 받아들였다", salary, start)
        panel.close()
    assert form("3600", "08:30").result == {"salary": 36_000_000, "start": 510}
    panel = arcade.PlanForm(app.root, {"salary": 40_000_000})
    assert panel.start.value.get() == "08:30"
    panel.show()
    for _ in "0000000000000":
        panel.salary.entry.insert("end", "1")
    panel.salary.entry.insert("end", "가")
    assert panel.salary.value.get() == "40001111111", ("입력 칸 제한", panel.salary.value.get())
    panel.close()
    assert panel.result is None
    app.root.after(50, lambda: [child.destroy() for child in app.root.winfo_children()
                                if isinstance(child, tk.Toplevel) and child.title() == arcade.UI["form"]])
    app.change_plan()
    assert app.plan.salary == 40_000_000 and app.form is None, "취소했는데 연봉이 바뀌었다"


def check_looks(stage, app):
    """테마를 하나씩 눌러 바꾼다. 동전과 인형은 그대로이고, 고른 것은 저장된다."""
    before = len(app.slot_items), list(app.toybox.things), app.coins
    app.show_looks()
    app.root.update()
    snap(app.picker, stage.out / "16_looks.png")
    for look in reversed(arcade.LOOKS):
        app.picker.pick(look)
        stage.run(0.1)
        assert app.look == look and app.display["background"] == app.layout["looks"][look]["screen"]
        assert arcade.load_state(app.options.state)["look"] == look, "고른 테마를 저장하지 않았다"
        stage.shoot(f"17_{look}")
    app.picker.close()
    assert (len(app.slot_items), list(app.toybox.things), app.coins) == before, "테마를 바꾸니 통 안이 달라졌다"


def check_sizes(stage):
    """크기마다 글자가 들어가는지 보고, 크기 바꾸기에서 노란 모서리를 끌어 크기를 바꿔 본다."""
    made = []
    original = arcade.Arcade.__init__
    arcade.Arcade.__init__ = lambda self, *rest, **named: (made.append(self), original(self, *rest, **named))[1]
    afternoon = datetime(2026, 12, 16, 15, 0)
    try:
        for size in arcade.SIZES:
            arcade.use_size(size)
            app = stage.open(afternoon)
            check_text_fits(app)
            assert (app.machine_width, app.width, app.height) == arcade.window_size(size), ("창 크기", size)
            if size in (60, 100, 170):
                stage.run(4.5)
                stage.shoot(f"19_size_{size}")
            stage.close()

        arcade.use_size(100)
        app = stage.open(afternoon, look="mint")
        stage.run(4.5)
        left, _, right, _ = arcade.work_area()
        app.place_window((left + right) // 2)   # 화면 끝이 아니면 커져도 가운데 자리가 그대로다.
        app.collection["cat"] = 3
        app.show_looks()
        made.clear()
        app.start_resize()
        mode = app.size_mode
        assert mode and app.message == arcade.LINES["size"], "크기 바꾸기가 열리지 않는다"
        stage.run(0.2)
        snap(mode, stage.out / "20_size_mode.png")

        def mouse(kind, x, y):
            mode.canvas.event_generate(kind, x=round(x), y=round(y))
            app.root.update()
        x, y = mode.corner(100)
        target = mode.corner(150)
        mouse("<ButtonPress-1>", x + 3, y - 2)
        mouse("<B1-Motion>", target[0] + 3, target[1] - 2)
        assert mode.size == 150 and arcade.SIZE == 100, "끄는 동안 테두리만 바뀌어야 한다"
        snap(mode, stage.out / "21_size_dragging.png")
        mouse("<ButtonRelease-1>", target[0] + 3, target[1] - 2)
        stage.run(1, lambda: made)
        new = stage.app = made[-1]
        progress = new.plan.progress(new.clock())
        assert len(new.slot_items) == arcade.core.slots_filled(arcade.core.coins_due(progress)), "동전을 다시 쏟아붓는다"
        assert arcade.SIZE == 150 and (new.machine_width, new.width, new.height) == arcade.window_size(150)
        assert arcade.load_state(new.options.state)["size"] == 150, "고른 크기를 저장하지 않았다"
        assert new.look == "mint" and new.collection["cat"] == 3 and new.x == app.x, "크기를 바꾸니 다른 것이 달라졌다"
        assert not app.window.winfo_exists() and not mode.window.winfo_exists(), "옛 기계가 남아 있다"
        assert not app.picker.window.winfo_exists(), "테마 고르기 창이 옛 기계에 붙은 채 남았다"
        left, _, right, bottom = arcade.work_area()
        assert new.window.winfo_rooty() + new.height == bottom, "바닥에서 떨어졌다"
        assert new.base.winfo_rootx() + new.machine_width // 2 == new.x, "가운데 자리가 옮겨졌다"
        stage.run(1)
        assert new.size_mode, "바꾼 뒤에 테두리가 다시 뜨지 않는다"
        snap(new.size_mode, stage.out / "22_size_150_mode.png")
        stage.shoot("23_size_150")

        # 모서리를 두 번 누르면 100% 로 돌아간다.
        mode, made[:] = new.size_mode, []
        x, y = mode.corner(150)
        for kind in ("<ButtonPress-1>", "<ButtonRelease-1>", "<ButtonPress-1>"):   # 두 번째 누름에서 바로 바뀐다.
            mouse(kind, x, y)
        stage.run(1, lambda: made)
        new = stage.app = made[-1]
        assert arcade.SIZE == 100 and arcade.load_state(new.options.state)["size"] == 100, "두 번 눌러도 100% 가 아니다"

        # 다른 곳으로 가면 끝난다.
        mode = new.size_mode
        mode.window.event_generate("<FocusOut>")
        new.root.update()
        assert new.size_mode is None and not mode.window.winfo_exists(), "다른 곳을 눌러도 안 끝난다"

        # 노란 모서리 말고 테두리 창의 다른 곳을 눌러도 끝난다. macOS 에서는 비친 곳도 이 창이 받는다.
        new.start_resize(hint=False)
        mode = new.size_mode
        stage.run(0.8)   # 앞의 두 번 누르기와 이어서 세 번 누르기로 읽히지 않게 기다린다.
        mouse("<ButtonPress-1>", 5, mode.height - 100)
        assert new.size_mode is None and not mode.window.winfo_exists(), "테두리 창의 빈 곳을 눌러도 안 끝난다"

        # 화면이 낮으면 그 안에 들어가는 크기까지만 고를 수 있다. 화면 끝에서는 테두리도 기계처럼 비켜 선다.
        arcade.work_area = arcade.ui.work_area = lambda: (-8000, 0, -5000, 700)
        new.start_resize(hint=False)
        mode = new.size_mode
        fits = [size for size in arcade.SIZES if arcade.window_size(size)[2] <= 700]
        assert sorted(mode.frames) == fits, ("화면에 맞는 크기", sorted(mode.frames), fits)
        x, y = mode.corner(100)
        stage.run(0.8)   # 바로 앞의 두 번 누르기와 이어서 세 번 누르기로 읽히지 않게 기다린다.
        mouse("<ButtonPress-1>", x, y)
        assert mode.press is not None, "노란 모서리를 잡지 못했다"
        mouse("<B1-Motion>", x + 900, y - 2000)
        assert mode.size == max(fits), mode.size
        mouse("<ButtonRelease-1>", x + 900, y - 2000)
        stage.run(1, lambda: made[-1] is not new)
        new = stage.app = made[-1]
        new.size_mode.close()
        go_off_screen()
        new.place_window(-8000)
        new.start_resize(hint=False)
        mode = new.size_mode
        assert mode.left == -8000
        for size, (left_edge, _, _) in mode.frames.items():
            # 지금보다 큰 크기는 화면 끝에 붙고, 작은 크기는 지금 가운데 자리를 지킨다.
            assert left_edge == -8000 if size >= arcade.SIZE else left_edge > -8000, ("왼쪽 끝 테두리", size, left_edge)
        snap(mode, stage.out / "24_size_mode_left_edge.png")
        mode.close()

        new.form = True   # 연봉 입력창이 떠 있을 때는 열지 않는다.
        new.start_resize()
        assert new.size_mode is None, "입력창이 떠 있는데 크기 바꾸기가 열렸다"
        new.form = None
    finally:
        arcade.Arcade.__init__ = original
        arcade.use_size(100)
        go_off_screen()


def go_off_screen():
    """보이는 화면 왼쪽 밖을 화면인 것처럼 알려 준다."""
    arcade.work_area = arcade.ui.work_area = lambda: (-8000, 0, -5000, 1500)


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        stage = Stage(out, Path(temporary) / "state.json")

        app = stage.open(datetime(2026, 12, 16, 8, 33), start_minute=540)
        assert app.plan.start_minute == 510, "예전 출근 시각이 남아 있다"
        stage.run(2.5)
        stage.shoot("1_morning")
        stage.close()

        app = stage.open(datetime(2026, 12, 16, 14, 30))
        stage.run(0.9)
        stage.shoot("2_pouring")
        stage.run(4)
        for _ in range(6):
            app.bonus_coin()
            stage.run(0.12)
        stage.shoot("3_afternoon_lid_clicks")
        stage.run(2.5)
        slots = len(app.slot_items)
        assert slots == arcade.core.slots_filled(app.coins), (slots, app.coins)
        assert not app.falls, "뚜껑을 눌러 떨어진 동전이 남아 있다"

        check_claw(stage, app)
        check_text_fits(app)
        check_controls(stage, app)
        check_places(app)
        check_looks(stage, app)
        check_windows(stage, app)
        app.hide_amount.set(True)
        app.message = None
        app.options_changed()
        stage.shoot("6_amount_hidden")
        stage.close()

        app = stage.open(datetime(2026, 12, 16, 17, 29, 58), look="christmas")
        assert app.look == "christmas"
        stage.run(4)
        stage.moment = datetime(2026, 12, 16, 17, 30, 1)
        stage.run(1.6)
        stage.shoot("7_full_party")
        assert len(app.slot_items) == arcade.core.SLOT_COUNT
        stage.run(6.5)
        stage.moment = datetime(2026, 12, 16, 20, 0)
        stage.run(1.5)
        stage.shoot("8_overtime")
        stage.moment = datetime(2026, 12, 17, 0, 0, 5)
        stage.run(1.5)
        assert not app.slot_items and app.coins == 0, "다음 날 통이 비지 않았다"
        stage.moment = datetime(2026, 12, 19, 14)
        stage.run(1.5)
        stage.shoot("9_weekend")
        stage.close()

        check_sizes(stage)
        stage.close()
    print("장면 확인 완료")


if __name__ == "__main__":
    main()
