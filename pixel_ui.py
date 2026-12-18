"""손글씨 글자와 도트 창(입력창 · 진열장 · 우클릭 메뉴)을 그리는 도구."""

import json
from pathlib import Path
import re
import tkinter as tk
from tkinter import font as tkfont

import desktop
from desktop import work_area

BASE = Path(__file__).resolve().parent
FRAMES = BASE / "frames"     # 크기와 상관없는 그림(진열장 · 테마 고르기). 기계 그림은 크기마다 size/<%>/ 에 있다.
SIZES = sorted(int(folder.name) for folder in (FRAMES / "size").iterdir() if folder.name.isdigit())   # 고를 수 있는 크기(%)
P = 2                        # 창의 도트 하나. 글자를 읽어야 해서 기계 크기와 따로 둔다. 말풍선은 기계와 같이 커진다.
TEXT = 24                    # 글자 크기(px)
CREAM, WHITE, YELLOW = "#fffaf2", "#ffffff", "#ffe07a"
OUTLINE, LILAC, PALE = "#6a3fb5", "#d3b8ff", "#efe6ff"
INK, NOTE, ROSE = "#4b2a86", "#a188c6", "#e83076"
FAMILY = desktop.font_family(BASE / "fonts" / "Gaegu-Bold.ttf")


def size_frames(size):
    """그 크기(%)의 기계 · 동전 · 인형 그림이 있는 폴더."""
    return FRAMES / "size" / str(size)


def read_layout(size):
    return json.loads((size_frames(size) / "layout.json").read_text(encoding="utf-8"))


def atlas_frames(master, name, width, height, columns, count, folder=FRAMES):
    atlas = tk.PhotoImage(master=master, file=str(folder / f"{name}.png"))
    frames = []
    for index in range(count):
        row, col = divmod(index, columns)
        x, y = col * width, row * height
        frame = tk.PhotoImage(master=master, width=width, height=height)
        frame.tk.call(frame, "copy", atlas, "-from", x, y, x + width, y + height)
        frames.append(frame)
    return frames


def step_box(canvas, x0, y0, x1, y1, color, tags="shape", dot=P):
    """모서리가 계단처럼 깎인 상자. dot 은 도트 하나의 px 이다."""
    for cut_x, cut_y in ((2 * dot, 0), (dot, dot), (0, 2 * dot)):
        canvas.create_rectangle(x0 + cut_x, y0 + cut_y, x1 - cut_x, y1 - cut_y, fill=color, width=0, tags=tags)


def framed_box(canvas, x0, y0, x1, y1, color, tags="shape", line=OUTLINE, dot=P):
    step_box(canvas, x0, y0, x1, y1, line, tags, dot)
    step_box(canvas, x0 + dot, y0 + dot, x1 - dot, y1 - dot, color, tags, dot)


def place_panel(window, width, height, x=None, y=None):
    left, top, right, bottom = work_area()
    x = (left + right - width) // 2 if x is None else x
    y = (top + bottom - height) // 2 if y is None else y
    x, y = max(left, min(right - width, x)), max(top, min(bottom - height, y))
    window.geometry(f"{width}x{height}+{x}+{y}")


class TextLine:
    """손글씨 한 줄. 숫자마다 폭이 달라서, 값이 바뀔 때 흔들리지 않게 모든 숫자를 0 의 폭으로 보고 놓는다."""

    def __init__(self, canvas, x, y, color=INK, size=TEXT, align="center"):
        self.canvas, self.x, self.y = canvas, x, y
        self.centered = align == "center"
        look = FAMILY, -round(size), "bold"
        self.font = tkfont.Font(root=canvas, font=look)
        self.item = canvas.create_text(x, y, anchor="e" if align == "right" else "w", font=look, fill=color)

    def paint(self, color):
        self.canvas.itemconfigure(self.item, fill=color)

    def width(self, text):
        return self.font.measure(re.sub(r"\d", "0", text))

    def set(self, text):
        self.canvas.itemconfigure(self.item, text=text)
        if self.centered:
            self.canvas.coords(self.item, round(self.x - self.width(text) / 2), self.y)


class PixelWindow:
    """테두리 없는 도트 창. 자리와 크기는 도트 수(P 의 배수)로 받는다."""

    def __init__(self, root, title, width, height):
        self.width, self.height = width * P, height * P
        self.window = window = desktop.overlay(root, title)
        self.canvas = tk.Canvas(window, width=self.width, height=self.height, background=desktop.BACKGROUND,
                                highlightthickness=0, borderwidth=0)
        self.canvas.place(x=0, y=0)
        framed_box(self.canvas, 0, 0, self.width, self.height, CREAM)
        window.bind("<Escape>", lambda _: self.close())

    def text(self, text, x, y, color=INK, align="left"):
        line = TextLine(self.canvas, x * P, y * P, color, align=align)
        line.set(text)
        return line

    def button(self, text, x, y, width, command, color=YELLOW, height=20):
        tag = f"button{x}_{y}"
        framed_box(self.canvas, x * P, y * P, (x + width) * P, (y + height) * P, color, tag)
        self.canvas.addtag_withtag(tag, self.text(text, x + width / 2, y + height / 2, align="center").item)
        self.clickable(tag, command)

    def clickable(self, tag, command):
        self.canvas.tag_bind(tag, "<ButtonRelease-1>", lambda _: command())
        self.canvas.tag_bind(tag, "<Enter>", lambda _: self.canvas.configure(cursor="hand2"))
        self.canvas.tag_bind(tag, "<Leave>", lambda _: self.canvas.configure(cursor=""))

    def show(self, x=None, y=None):
        place_panel(self.window, self.width, self.height, x, y)
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def close(self):
        if self.window.winfo_exists():
            self.window.destroy()


class PixelPanel(PixelWindow):
    """제목 줄을 끌어 옮기고 X 로 닫는 창."""

    BAR, fixed = 20, None

    def __init__(self, root, title, width, height):
        super().__init__(root, title, width, height)
        framed_box(self.canvas, 0, 0, self.width, self.BAR * P, LILAC, "bar")
        self.canvas.addtag_withtag("bar", self.text(title, 8, self.BAR / 2).item)
        self.canvas.tag_bind("bar", "<ButtonPress-1>", self.grab)
        self.canvas.tag_bind("bar", "<B1-Motion>", self.move)
        self.button("X", width - 19, 2, 16, self.close, WHITE, 16)

    def start_page(self):
        """여기부터 그리는 것은 다음 start_page 때 지워진다."""
        if self.fixed is None:
            self.fixed = set(self.canvas.find_all())
        self.canvas.delete(*set(self.canvas.find_all()) - self.fixed or ("none",))
        self.canvas.configure(cursor="")

    def grab(self, event):
        self.origin = event.x_root - self.window.winfo_x(), event.y_root - self.window.winfo_y()

    def move(self, event):
        self.window.geometry(f"+{event.x_root - self.origin[0]}+{event.y_root - self.origin[1]}")


class PixelField:
    """도트 상자 모양의 입력 칸. 타자는 창 밖에 숨긴 Entry 가 받는다."""

    def __init__(self, panel, x, y, width, allowed, value):
        self.panel, self.canvas = panel, panel.canvas
        self.value = tk.StringVar(panel.window, value)
        check = panel.window.register(lambda text: len(text) <= 11 and all(char in allowed for char in text))
        self.entry = tk.Entry(panel.window, textvariable=self.value, validate="key", validatecommand=(check, "%P"))
        self.entry.place(x=-900, y=0)
        tag = f"field{x}_{y}"
        framed_box(self.canvas, x * P, y * P, (x + width) * P, (y + 20) * P, WHITE, tag)
        self.line = TextLine(self.canvas, (x + width - 8) * P, (y + 10) * P, align="right")
        self.caret = self.canvas.create_rectangle((x + width - 7) * P, (y + 4) * P, (x + width - 6) * P, (y + 16) * P,
                                                  fill=OUTLINE, width=0, state="hidden")
        self.canvas.tag_bind(tag, "<ButtonPress-1>", lambda _: self.focus())
        self.entry.bind("<FocusIn>", self.focused)
        self.entry.bind("<<TraverseIn>>", lambda _: "break")  # Tab 으로 왔을 때 안 보이는 전체 선택을 막는다.
        self.entry.bind("<FocusOut>", lambda _: self.canvas.itemconfigure(self.caret, state="hidden"))
        self.value.trace_add("write", lambda *_: self.line.set(self.value.get()))
        self.line.set(value)

    def focus(self):
        self.entry.focus_force()

    def focused(self, _event):
        self.entry.icursor("end")
        self.canvas.itemconfigure(self.caret, state="normal")


class PixelMenu(PixelWindow):
    """우클릭 메뉴. 줄마다 (글자, 실행할 일, 켜짐 여부 또는 None). 줄이 None 이면 구분선."""

    ROW, LINE = 18, 7

    def __init__(self, root, title, rows, x, y):
        font = tkfont.Font(root=root, font=(FAMILY, -TEXT, "bold"))
        widest = max(font.measure(text) for text in [title] + [row[0] for row in rows if row])
        height = 2 * 4 + self.ROW + sum(self.ROW if row else self.LINE for row in rows)
        super().__init__(root, title, -(-widest // P) + 32, height)
        self.text(title, 8, 4 + self.ROW / 2, NOTE)
        top = 4 + self.ROW
        for number, row in enumerate(rows):
            if row is None:
                self.canvas.create_rectangle(6 * P, (top + 3) * P, self.width - 6 * P, (top + 4) * P, fill=LILAC, width=0)
                top += self.LINE
                continue
            self.add_row(f"row{number}", top, *row)
            top += self.ROW
        self.window.bind("<FocusOut>", lambda _: self.close())
        self.show(x, y)

    def add_row(self, tag, top, label, command, checked):
        back = self.canvas.create_rectangle(3 * P, top * P, self.width - 3 * P, (top + self.ROW) * P,
                                            fill=CREAM, width=0, tags=tag)
        if checked is not None:
            framed_box(self.canvas, 7 * P, (top + 4) * P, 17 * P, (top + 14) * P, YELLOW if checked else WHITE, tag)
            if checked:
                for dx, dy in ((2, 5), (3, 6), (4, 7), (5, 6), (6, 5), (7, 4)):
                    self.canvas.create_rectangle((7 + dx) * P, (top + 3 + dy) * P, (8 + dx) * P, (top + 5 + dy) * P,
                                                 fill=OUTLINE, width=0, tags=tag)
        self.canvas.addtag_withtag(tag, self.text(label, 22, top + self.ROW / 2).item)
        self.canvas.tag_bind(tag, "<Enter>", lambda _: self.canvas.itemconfigure(back, fill=PALE))
        self.canvas.tag_bind(tag, "<Leave>", lambda _: self.canvas.itemconfigure(back, fill=CREAM))
        self.canvas.tag_bind(tag, "<ButtonRelease-1>", lambda _: self.choose(command))

    def choose(self, command):
        self.close()
        command()
