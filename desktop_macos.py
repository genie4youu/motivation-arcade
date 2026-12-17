"""macOS 에서만 쓰는 부분."""

from contextlib import contextmanager
import fcntl
from pathlib import Path
import tkinter as tk

from AppKit import NSScreen, NSWorkspace
from CoreText import CTFontManagerRegisterFontsForURL, kCTFontManagerScopeProcess
from Foundation import NSURL
from Quartz import CoreGraphics as cg

DATA = Path.home() / "Library" / "Application Support" / "MotivationArcade"
LOG = Path.home() / "Library" / "Logs" / "MotivationArcade" / "error.log"
BACKGROUND = "systemTransparent"
SEE_THROUGH = "-transparent", True
MENU_EVENTS = ("<<ContextMenu>>", "<Control-Button-1>")


def create_root(icon):
    """앱 아이콘은 빌드할 때 들어가므로 icon 은 쓰지 않는다."""
    root = tk.Tk()
    root.withdraw()
    if root.tk.call("tk", "windowingsystem") != "aqua":
        root.destroy()
        raise RuntimeError("python.org 의 macOS용 Python 처럼 Aqua 판 Tk 가 들어 있는 Python 이 필요합니다.")
    return root


def on_quit(root, action):
    """메뉴 막대의 종료와 Cmd+Q 도 저장하고 끄게 한다."""
    root.createcommand("::tk::mac::Quit", action)


def font_family(path):
    """글꼴을 이 프로그램에서만 쓰도록 올린다."""
    registered, _ = CTFontManagerRegisterFontsForURL(
        NSURL.fileURLWithPath_(str(path)), kCTFontManagerScopeProcess, None)
    return "Gaegu" if registered else "Apple SD Gothic Neo"


def work_area():
    """메뉴 막대와 Dock 을 뺀 주 화면. Tk 처럼 왼쪽 위를 원점으로 바꾼다."""
    screen = NSScreen.screens()[0]
    visible, height = screen.visibleFrame(), screen.frame().size.height
    top = height - visible.origin.y - visible.size.height
    return (round(visible.origin.x), round(top),
            round(visible.origin.x + visible.size.width), round(top + visible.size.height))


def foreground():
    """macOS 는 창 대신 맨 앞 앱의 프로세스로 구분한다."""
    app = NSWorkspace.sharedWorkspace().frontmostApplication()
    process = app.processIdentifier() if app else None
    return process, process


def is_fullscreen(process):
    display = cg.CGDisplayBounds(cg.CGMainDisplayID())
    windows = cg.CGWindowListCopyWindowInfo(
        cg.kCGWindowListOptionOnScreenOnly | cg.kCGWindowListExcludeDesktopElements, cg.kCGNullWindowID)
    for window in windows or ():
        bounds = window.get(cg.kCGWindowBounds)
        if window.get(cg.kCGWindowOwnerPID) != process or window.get(cg.kCGWindowLayer) != 0 or bounds is None:
            continue
        if (bounds["X"] <= display.origin.x + 1 and bounds["Y"] <= display.origin.y + 1
                and bounds["X"] + bounds["Width"] >= display.origin.x + display.size.width - 1
                and bounds["Y"] + bounds["Height"] >= display.origin.y + display.size.height - 1):
            return True
    return False


def keep_on_top(window, raise_above=False):
    """-topmost 만으로 다른 앱 위에 머문다."""


@contextmanager
def single_instance():
    """먼저 켜 둔 것이 없으면 True."""
    DATA.mkdir(parents=True, exist_ok=True)
    with (DATA / "app.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True
