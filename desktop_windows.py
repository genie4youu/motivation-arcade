"""Windows 에서만 쓰는 부분."""

from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
import tkinter as tk

DATA = Path(os.environ["LOCALAPPDATA"]) / "MotivationArcade"
LOG = DATA / "error.log"
BACKGROUND = "#ff00fe"       # 이 색으로 칠한 곳은 투명해지고 클릭도 뒤로 지나간다.
SEE_THROUGH = "-transparentcolor", BACKGROUND
MENU_EVENTS = ("<Button-3>",)
RESIZE_CURSOR = "size_ne_sw"   # 크기 바꾸기의 노란 모서리에 올렸을 때
GWL_STYLE, GWL_EXSTYLE = -16, -20
WS_CAPTION, WS_EX_TOPMOST = 0x00C00000, 0x00000008
DWMWA_EXTENDED_FRAME_BOUNDS = 9
GA_ROOT = 2
HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_NOOWNERZORDER = 0x1, 0x2, 0x10, 0x200
SPI_GETWORKAREA = 0x30
FR_PRIVATE = 0x10            # 이 프로그램에서만 쓰는 글꼴로 올린다.
ERROR_ALREADY_EXISTS = 183


class Rect(ctypes.Structure):
    _fields_ = [(name, ctypes.c_long) for name in ("left", "top", "right", "bottom")]


def create_root(icon):
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    root.iconbitmap(default=str(icon))
    return root


def remove_frame(window):
    window.overrideredirect(True)


def redraw(window):
    """창의 모양이 바뀐 뒤 부른다. Windows 에서는 예전 그림이 저절로 지워진다."""


def on_quit(root, action):
    """Windows 에는 앱 메뉴의 종료가 따로 없다."""


def font_family(path):
    return "Gaegu" if ctypes.windll.gdi32.AddFontResourceExW(str(path), FR_PRIVATE, None) else "맑은 고딕"


def work_area():
    rect = Rect()
    ctypes.windll.user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(rect), 0)
    return rect.left, rect.top, rect.right, rect.bottom


def foreground():
    """지금 쓰는 창과 그 창을 띄운 프로세스."""
    api = ctypes.windll.user32
    api.GetForegroundWindow.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(api.GetForegroundWindow())
    process = ctypes.c_ulong()
    if handle.value:
        api.GetWindowThreadProcessId(handle, ctypes.byref(process))
    return handle.value, process.value


def is_fullscreen(window):
    api = ctypes.windll.user32
    handle = ctypes.c_void_p(window)
    name = ctypes.create_unicode_buffer(64)
    api.GetClassNameW(handle, name, len(name))
    if name.value in {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}:
        return False
    style = api.GetWindowLongW(handle, GWL_STYLE)
    if (style & WS_CAPTION) == WS_CAPTION and api.IsZoomed(handle):
        return False
    # GetWindowRect 는 보이지 않는 크기 조절 테두리까지 재므로 보이는 테두리부터 본다.
    rect = Rect()
    result = ctypes.windll.dwmapi.DwmGetWindowAttribute(
        handle, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect))
    if result != 0 and not api.GetWindowRect(handle, ctypes.byref(rect)):
        return False
    return (rect.left <= 0 and rect.top <= 0 and rect.right >= api.GetSystemMetrics(0)
            and rect.bottom >= api.GetSystemMetrics(1))


def keep_on_top(window, raise_above=False):
    api = ctypes.windll.user32
    api.GetAncestor.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(api.GetAncestor(ctypes.c_void_p(window.winfo_id()), GA_ROOT))
    if handle.value and (raise_above or not api.GetWindowLongW(handle, GWL_EXSTYLE) & WS_EX_TOPMOST):
        api.SetWindowPos(handle, HWND_TOPMOST, 0, 0, 0, 0,
                         SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOOWNERZORDER)


@contextmanager
def single_instance():
    """먼저 켜 둔 것이 없으면 True."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    mutex = kernel.CreateMutexW(None, False, "Local\\MotivationArcade")
    error = ctypes.get_last_error()
    if not mutex:
        raise ctypes.WinError(error)
    try:
        yield error != ERROR_ALREADY_EXISTS
    finally:
        kernel.CloseHandle(ctypes.c_void_p(mutex))
