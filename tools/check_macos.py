"""macOS 에서 진짜 마우스와 키보드로 눌러 보고 화면을 찍는다. GitHub Actions 의 Mac 에서 돌린다.

실행: python tools/check_macos.py <저장할 폴더>
"""

import argparse
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tkinter as tk

from AppKit import NSApp, NSRunningApplication
from PIL import Image
from Quartz import CoreGraphics as cg

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from preview import arcade, desktop

RETURN, SPACE, ESCAPE, LEFT, RIGHT = 36, 49, 53, 123, 124
DIGITS = dict(zip("0123456789", (29, 18, 19, 20, 21, 23, 22, 26, 28, 25)))
GREEN = 32, 200, 80
problems = []


def check(name, passed, detail=""):
    print("통과" if passed else "실패", name, detail, flush=True)
    if not passed:
        problems.append(name)


def run(app, seconds, until=None):
    end = time.monotonic() + seconds
    while time.monotonic() < end and not (until and until()):
        app.root.update()
        time.sleep(0.004)


def mouse(kind, x, y, button=cg.kCGMouseButtonLeft):
    cg.CGEventPost(cg.kCGHIDEventTap, cg.CGEventCreateMouseEvent(None, kind, (x, y), button))


def click(app, x, y, right=False):
    down, up = ((cg.kCGEventRightMouseDown, cg.kCGEventRightMouseUp) if right
                else (cg.kCGEventLeftMouseDown, cg.kCGEventLeftMouseUp))
    button = cg.kCGMouseButtonRight if right else cg.kCGMouseButtonLeft
    mouse(cg.kCGEventMouseMoved, x, y)
    run(app, 0.15)
    mouse(down, x, y, button)
    run(app, 0.1)
    mouse(up, x, y, button)
    run(app, 0.3)


def press(code, down, clean=True):
    event = cg.CGEventCreateKeyboardEvent(None, code, down)
    if clean and code not in (LEFT, RIGHT):
        cg.CGEventSetFlags(event, 0)   # 앞서 누른 방향키의 Fn 표시가 남으면 입력창이 글자를 받지 않는다.
    cg.CGEventPost(cg.kCGHIDEventTap, event)


def key(app, code, hold=0.08, clean=True):
    for down in (True, False):
        press(code, down, clean)
        run(app, hold)


def zone(app, name):
    left, top, right, bottom = app.layout["zones"][name]
    return app.base.winfo_rootx() + (left + right) / 2, app.base.winfo_rooty() + (top + bottom) / 2


def popups(app):
    return [child for child in app.root.winfo_children()
            if isinstance(child, tk.Toplevel) and child not in (app.window, app.backdrop)]


def green_at(picture, window, spots):
    """창 안의 자리들이 모두 뒤에 깐 초록으로 비치는지."""
    colors = [picture.getpixel((window.winfo_rootx() + x, window.winfo_rooty() + y)) for x, y in spots]
    return all(abs(part - want) < 40 for color in colors for part, want in zip(color, GREEN)), str(colors)


def check_see_through(app, shoot):
    picture = shoot("1_start")
    outside = [(3, 3), (app.width - 4, 3), (2, 300), (app.width - 3, 300)]
    check("기계와 말풍선 바깥이 비친다", *green_at(picture, app.window, outside))
    app.say(arcade.LINES["wait"], time.monotonic(), 0.6)
    run(app, 0.4)
    wide = shoot("1_wide_bubble")
    check("긴 말풍선이 보인다", not green_at(wide, app.window, [(22, 20)])[0])
    run(app, 1.5)
    check("말풍선이 줄면 앞의 것이 지워진다", *green_at(shoot("1_narrow_bubble"), app.window, [(22, 20), (app.width - 22, 20)]))
    app.set_look("christmas")
    run(app, 0.4)
    hat = shoot("1_christmas")
    app.set_look("purple")
    run(app, 0.4)
    plain = shoot("1_purple_again")
    spots = [(x, y) for y in range(40, 52) for x in range(0, 60) if green_at(picture, app.window, [(x, y)])[0]]
    check("테마 소품이 지워진다", not green_at(hat, app.window, spots)[0] and green_at(plain, app.window, spots)[0], len(spots))


def check_play(app, shoot):
    finder, = NSRunningApplication.runningApplicationsWithBundleIdentifier_("com.apple.finder")
    finder.activateWithOptions_(0)
    run(app, 1)
    print("다른 앱을 쓰는 중:", desktop.foreground()[0] == finder.processIdentifier())
    click(app, *zone(app, "slot"))
    run(app, 2, lambda: app.playing)
    check("다른 앱을 쓰다가 한 번만 눌러도 투입구가 눌린다", app.playing)
    if not app.playing:
        click(app, *zone(app, "slot"))
        run(app, 2, lambda: app.playing)
    check("투입구를 누르면 뽑기가 시작된다", app.playing)
    run(app, 0.5)
    check("창이 키보드를 받는다", NSApp.keyWindow() is not None and app.window.focus_displayof() is not None)
    for name, code, side in (("오른쪽", RIGHT, 1), ("왼쪽", LEFT, -1)):
        before, begin = app.claw_x, time.monotonic()
        press(code, True)
        run(app, 5, lambda: app.steer == side)
        delay = time.monotonic() - begin
        run(app, 0.4)
        press(code, False)
        run(app, 5, lambda: app.steer == 0)
        check(f"{name} 방향키로 움직인다", (app.claw_x - before) * side > 10 and app.steer == 0,
              f"{before:.0f} > {app.claw_x:.0f}, 글쇠가 오기까지 {delay:.2f}초")
    key(app, SPACE)
    check("스페이스로 집는다", app.claw_state != "rest", app.claw_state)
    shoot("2_play")
    run(app, 9, lambda: app.claw_state == "rest" and not app.prize)
    key(app, ESCAPE)
    check("Esc 로 끝난다", not app.playing)


def check_buttons(app, shoot):
    click(app, *zone(app, "shake"))
    check("흔들기", bool(app.toybox.paths) or app.message == arcade.LINES["shake"])
    run(app, 8, lambda: not app.toybox.awake)
    click(app, *zone(app, "refill"))
    check("다시 채우기", app.message in (arcade.LINES["refill"], arcade.LINES["full"]), app.message or "")
    run(app, 8, lambda: not app.toybox.awake and not app.arrivals)
    falls = len(app.falls)
    click(app, *zone(app, "lid"))
    check("뚜껑을 누르면 동전이 떨어진다", len(app.falls) > falls)
    x, y = app.box.winfo_rootx() + 60, app.box.winfo_rooty() + 40
    before = app.x
    mouse(cg.kCGEventMouseMoved, x, y)
    run(app, 0.1)
    mouse(cg.kCGEventLeftMouseDown, x, y)
    run(app, 0.1)
    for step in range(1, 11):
        mouse(cg.kCGEventLeftMouseDragged, x - 20 * step, y - 10 * step)
        run(app, 0.03)
    mouse(cg.kCGEventLeftMouseUp, x - 200, y - 100)
    run(app, 0.3)
    bottom = desktop.work_area()[3]
    check("끌면 좌우로만 움직인다", abs(before - 200 - app.x) <= 2 and app.window.winfo_rooty() + app.height == bottom,
          f"{before} > {app.x}")
    shoot("3_moved")


def check_windows(app, shoot):
    spot = app.box.winfo_rootx() + 60, app.box.winfo_rooty() + 40

    def choose(label):
        """우클릭 메뉴에서 label 을 누른다."""
        click(app, *spot, right=True)
        menu, canvas = popups(app)[-1], popups(app)[-1].winfo_children()[0]
        item, = [item for item in canvas.find_all() if canvas.type(item) == "text" and canvas.itemcget(item, "text") == label]
        x, y = canvas.coords(item)
        click(app, menu.winfo_rootx() + x + 10, menu.winfo_rooty() + y)

    click(app, *spot, right=True)
    check("우클릭하면 메뉴가 열린다", len(popups(app)) == 1)
    shoot("4_menu")
    key(app, ESCAPE)
    check("Esc 로 메뉴가 닫힌다", not popups(app))
    click(app, *spot, right=True)
    click(app, spot[0] - 30, spot[1] - 20)
    check("메뉴 밖을 누르면 메뉴가 닫힌다", not popups(app))
    choose(arcade.UI["hide"])
    check("금액 가리기", app.hide_amount.get() and "%" in app.bubble_text, app.bubble_text)
    choose(arcade.UI["hide"])
    choose(arcade.UI["looks"])
    picture = shoot("5_looks")
    window = app.picker.window
    check("창 모서리가 비친다", *green_at(picture, window, [(1, 1), (1, window.winfo_height() - 2)]))
    app.picker.pick("christmas")
    app.picker.close()
    choose(arcade.UI["shelf"])
    shoot("6_shelf")
    app.shelf.close()

    # 진단: 보통 창의 보통 입력창에 같은 방법으로 쳐 본다.
    plain = tk.Toplevel(app.root)
    plain.geometry("300x80+80+80")
    entry = tk.Entry(plain)
    entry.pack(pady=20)
    run(app, 0.5)
    app.root.bind_all("<Key>", lambda event: print("  키", event.keysym, repr(event.char), hex(event.state), flush=True))
    click(app, entry.winfo_rootx() + 30, entry.winfo_rooty() + 10)
    for clean in (False, True):
        for digit in "5000":
            key(app, DIGITS[digit], 0.05, clean)
        run(app, 0.5)
        print("  Fn 표시를", "지움" if clean else "그대로 둠", repr(entry.get()))
    plain.destroy()
    run(app, 0.5)

    def fill_form():
        for _ in range(6):
            key(app, 51, 0.03)   # 지우기
        for digit in "5000":
            key(app, DIGITS[digit], 0.05)
        run(app, 0.5)
        print("  초점", app.root.focus_get(), "키 창", NSApp.keyWindow() and NSApp.keyWindow().title())
        shoot("7_form")
        key(app, RETURN)
        for window in popups(app):   # 눌러도 안 닫혔으면 여기서 닫아야 다음으로 간다.
            window.destroy()
    app.root.after(1200, fill_form)
    choose(arcade.UI["plan"])
    check("입력창에 친 연봉이 들어간다", app.plan.salary == 50_000_000, str(app.plan.salary))
    run(app, 0.5)
    shoot("8_christmas")


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temporary:
        options = argparse.Namespace(seconds=None, state=Path(temporary) / "state.json", demo=False)
        root = desktop.create_root(arcade.ICON)
        NSApp.activateIgnoringOtherApps_(True)
        left, top, right, bottom = desktop.work_area()
        backdrop = tk.Toplevel(root, background="#%02x%02x%02x" % GREEN)
        backdrop.geometry(f"{right - left}x{bottom - top - 40}+{left}+{top}")
        root.update()
        app = arcade.Arcade(root, options, {"salary": arcade.EXAMPLE_SALARY}, clock=lambda: datetime(2026, 12, 16, 14, 30))

        def shoot(name):
            """화면 전체를 찍어 저장하고, 화면 좌표와 1:1 로 맞춘 그림을 돌려준다."""
            root.update()
            path = out / f"mac_{name}.png"
            subprocess.run(["/usr/sbin/screencapture", "-x", str(path)], check=True)
            return Image.open(path).convert("RGB").resize((root.winfo_screenwidth(), root.winfo_screenheight()))
        app.backdrop = backdrop
        run(app, 6)
        print("Tk", root.tk.call("info", "patchlevel"), "화면", desktop.work_area(), "글꼴", arcade.ui.FAMILY)
        check("개구 글꼴을 쓴다", app.sign.font.actual("family") == "Gaegu", app.sign.font.actual("family"))
        check("다른 앱을 전체 화면으로 착각하지 않는다", not app.fullscreen)
        check_see_through(app, shoot)
        check_play(app, shoot)
        check_buttons(app, shoot)
        check_windows(app, shoot)
        cpu, begin = time.process_time(), time.monotonic()
        root.after(20_000, root.quit)
        root.mainloop()
        print(f"평소: 코어 하나의 {(time.process_time() - cpu) / (time.monotonic() - begin) * 100:.1f}%")
        root.tk.call("::tk::mac::Quit")
        saved = arcade.load_state(options.state)
        check("Cmd+Q 로 꺼도 저장된다", saved.get("look") == "christmas" and saved.get("salary") == 50_000_000)
    raise SystemExit(f"실패: {problems}" if problems else 0)


if __name__ == "__main__":
    main()
