"""macOS 에서만 쓰는 부분."""

from contextlib import contextmanager
import ctypes
import fcntl
from pathlib import Path
import tkinter as tk

from AppKit import NSApplication, NSScreen, NSWorkspace
from CoreText import CTFontManagerRegisterFontsForURL, kCTFontManagerScopeProcess
from Foundation import NSURL
import objc
from Quartz import CoreGraphics as cg

DATA = Path.home() / "Library" / "Application Support" / "MotivationArcade"
LOG = Path.home() / "Library" / "Logs" / "MotivationArcade" / "error.log"
BACKGROUND = "systemTransparent"
SEE_THROUGH = "-transparent", True
MENU_EVENTS = ("<<ContextMenu>>", "<Control-Button-1>")
core_graphics = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
for call in (core_graphics.CGContextRetain, core_graphics.CGContextRelease):
    call.argtypes, call.restype = [ctypes.c_void_p], ctypes.c_void_p


class TKContentView(objc.Category(objc.lookUpClass("TKContentView"))):
    """Tk 창의 내용을 그리는 부분. Tk 9.0 은 투명 값이 없는 그림판을 만들어서 비쳐야 할 곳이 검게 나온다.
    같은 일을 하되 투명 값이 있는 그림판을 만들도록 바꾼다."""

    def resetTkLayerBitmapContext(self):
        scale, size = self.layer().contentsScale(), self.frame().size
        display = self.window().screen().deviceDescription()["NSScreenNumber"] if self.window().screen() else 0
        context = cg.CGBitmapContextCreate(
            None, int(scale * size.width), int(scale * size.height), 8, 0, cg.CGDisplayCopyColorSpace(display),
            cg.kCGBitmapByteOrder32Big | cg.kCGImageAlphaPremultipliedLast)
        cg.CGContextScaleCTM(context, scale, scale)
        # 그림판의 주인은 Tk 다. Tk 가 나중에 놓아줄 몫을 잡아 두고 예전 것은 놓아준다.
        old = self.tkLayerBitmapContext()
        core_graphics.CGContextRetain(objc.pyobjc_id(context))
        self.setTkLayerBitmapContext_(context)
        if old is not None:
            core_graphics.CGContextRelease(objc.pyobjc_id(old))


def create_root(icon):
    """앱 아이콘은 빌드할 때 들어가므로 icon 은 쓰지 않는다."""
    root = tk.Tk()
    root.withdraw()
    if root.tk.call("tk", "windowingsystem") != "aqua":
        root.destroy()
        raise RuntimeError("python.org 의 macOS용 Python 처럼 Aqua 판 Tk 가 들어 있는 Python 이 필요합니다.")
    return root


def remove_frame(window):
    """overrideredirect 창은 macOS 에서 키보드를 받지 못한다. 제목 줄만 없앤 보통 창으로 만든다."""
    window.attributes("-stylemask", "")


def redraw(window):
    """창의 모양이 바뀐 뒤 부른다. 투명한 바탕은 예전 그림을 덮지 못해서 모두 지우고 다시 그려야 한다."""
    for shown in NSApplication.sharedApplication().windows():
        if shown.respondsToSelector_("tkWindow") and shown.tkWindow() == window.winfo_id():
            # 지금 하던 일이 끝난 뒤 Tk 의 차례에 그리게 미룬다.
            shown.contentView().performSelectorOnMainThread_withObject_waitUntilDone_(
                "viewDidChangeBackingProperties", None, False)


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
