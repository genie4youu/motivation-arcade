"""운영체제마다 다른 부분을 감춘다. desktop_windows 와 desktop_macos 는 같은 이름의 함수를 갖고 있다."""

import sys
import tkinter as tk

if sys.platform == "win32":
    from desktop_windows import *
elif sys.platform == "darwin":
    from desktop_macos import *
else:
    raise SystemExit("이 앱은 Windows 또는 macOS에서 실행할 수 있어요.")


def overlay(root, title):
    """테두리 없이 맨 위에 떠 있고, BACKGROUND 로 칠한 곳은 비쳐 보이는 창. 감춘 채로 돌려준다."""
    window = tk.Toplevel(root)
    window.withdraw()
    window.title(title)
    window.overrideredirect(True)
    window.attributes("-topmost", True)
    window.attributes(*SEE_THROUGH)
    window.configure(bg=BACKGROUND)
    return window


def bind_menu(widget, action):
    for event in MENU_EVENTS:
        widget.bind(event, action)


def log_error(details):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        log.write(details)
