"""art/pixel 의 원본 그림을 잘라 frames/ 의 도트 그림과 layout.json 을 만든다.

실행: uv run --no-project --with pillow --with numpy python tools/make_frames.py
기계 · 동전 · 인형 그림과 layout.json 은 고를 수 있는 크기(SIZES)마다 frames/size/<%>/ 에 한 벌씩 만든다. 진열장과
테마 고르기 그림은 크기와 상관없어서 frames/ 에 한 벌만 둔다.
100% 크기를 바꾸려면 UNIT 을, 고를 수 있는 크기를 바꾸려면 SIZES 를, 기계 색과 테마를 바꾸려면 looks.py 를, 밝기를
바꾸려면 LIGHTEN 을, 동전 색을 바꾸려면 COINS 를 고치고 다시 실행한다. SIZES 에서 뺀 크기의 폴더는 손으로 지운다.
"""

import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT))

import arcade_core as core
from looks import LOOKS

ART = PROJECT / "art" / "pixel"
OUT = PROJECT / "frames"
UNIT = 4 / 3             # 100% 일 때 도트 하나의 화면 px. 기계 · 동전 · 인형이 모두 같은 도트를 쓴다.
SIZES = tuple(range(60, 171, 10))   # 우클릭 → 크기 바꾸기에서 고르는 크기(%). 도트 크기는 UNIT 에 이 비율을 곱한다.
SHELF_UNIT = 2           # 진열장에서 크게 보여 줄 때의 도트 크기
LIGHTEN = 0.20           # 채도는 두고 밝기만 이만큼 흰색 쪽으로 올린다. 회색을 섞으면 탁해진다.
COIN_CELL = 18
FILL_SHARE = 0.97        # 하루 치가 다 찼을 때 동전이 차지하는 통 높이
COIN_FADE = 0.42         # 동전은 배경이라 연하게 한다. 밝기만 올려야 탁해지지 않는다.
CHUTE, WALL = 39, 100     # 가운데 구멍의 너비(양옆 칸막이 포함)와 칸막이 높이
HEAD = 9                 # 기계 위로 남기는 도트. 말풍선 꼬리와 테마 소품이 올라간다.
STRETCH = {78: 14, 158: 13}   # 원본의 이 세로줄을 그만큼 더 찍어 기계를 넓힌다. 좌우로 같은 색뿐인 줄이다.
CONTROLS = (0.2, 0.49, 0.69, 0.88)   # 조작판에서 손잡이, 집기 · 흔들기 · 다시 채우기 버튼이 놓이는 가로 비율
THUMB_UNIT = 0.5         # 고르는 창에 나오는 작은 기계의 도트 크기
HEAP = ("c9720e", "dd8a12", "e99a1a", "f2aa26", "fbbe45")  # 뒤쪽 동전 더미의 색표
# 원본의 분홍을 먼저 이 보라로 정리한 뒤, 부위마다 looks.py 의 색으로 바꿔 칠한다.
BODY = np.array([(222, 200, 255), (175, 132, 254), (142, 92, 241), (112, 62, 216), (48, 16, 106)])
SCREEN = (44, 24, 104)    # 전광판
SOURCE = {
    "body": BODY.tolist(), "glass": [(159, 218, 253), (114, 188, 241), (90, 165, 227)],
    "panel": [(217, 252, 233), (166, 243, 209), (117, 220, 180)],
    "inner": [(191, 117, 221), (108, 49, 124), (90, 37, 102)], "sign": [(254, 247, 230)], "screen": [SCREEN],
}
# 유리통 벽에 흩뿌리는 무늬. 숫자는 색 차례, 여러 개면 번갈아 쓴다.
SPECKS = {
    "snow": (("0",), (".0.", "000", ".0."), ("00", "00")), "star": (("0",), (".0.", "000", ".0."), ("0",)),
    "petal": (("00.", ".00"), (".0", "00"), ("00",)), "bubble": ((".00.", "0..0", "0..0", ".00."), (".0.", "0.0", ".0.")),
    "rain": (("0", "0", "0", "0", "0"), ("0", "0", "0")), "dot": ((".0.", "000", ".0."),),
    "sprinkle": (("000",), ("0", "0", "0"), ("00.", ".00")), "puff": ((".000..", "000000"), ("..00..", "000000")),
}
# machine_front.png(256x384 도트)를 STRETCH 만큼 넓힌 뒤의 자리: 왼쪽, 위, 오른쪽, 아래
BOXES = {
    "lid": (42, 2, 240, 34), "sign": (56, 8, 226, 27), "chamber": (62, 37, 221, 259),
    "display": (61, 263, 222, 279), "panel": (55, 283, 228, 301), "outlet": (118, 324, 165, 359),
    "slot": (187, 317, 211, 344),
}
PROP_SPOTS = {"left": (44, 15), "right": (238, 15), "body": (84, 341)}   # 테마 소품이 붙는 자리(한가운데)
# 동전 색표: 0 테두리, 1 옆면, 2 그늘, 3 앞면, 4 밝은 테. 5 는 모두 흰색이다.
COINS = {
    "금": ("8f4a06", "e08a00", "ffae00", "ffd42e", "fff4a3"),
    "은": ("4c5278", "8791ba", "a3afd6", "d2dcf5", "f8fbff"),
    "플래티넘": ("2f6f92", "5fbbdd", "86d3ec", "b9f1ff", "f0ffff"),
    "로즈골드": ("97304c", "ee6a84", "f98a9c", "ffb5bb", "ffe9e6"),
    "사파이어": ("173598", "1767ee", "3990ff", "58bcff", "c6f0ff"),
    "자수정": ("4b2093", "873ce6", "a765fa", "c990ff", "f1deff"),
    "루비": ("8c0c36", "e3164a", "f93d66", "ff6e8b", "ffd3d9"),
    "오팔": ("8a4ea6", "ff86cb", "7fd0ff", "ffd3f1", "e4fffb"),
}
BALLS = (
    ("a8326e", "e0559a", "ff7fb8", "ffa9d0", "ffe0ef"), ("a06a08", "f0ac18", "ffcf3f", "ffe47a", "fff8d0"),
    ("1f7a68", "35bd9c", "62dcba", "a0f0d6", "e8fff6"), ("2a62a8", "4796e6", "71bbff", "a9dbff", "eaf7ff"),
    ("5a34a8", "8f62e0", "b48cff", "d3baff", "f4ecff"), ("a8481c", "f07a3c", "ff9f62", "ffc396", "ffeede"),
)
BALL_SIZE = 15
# 누운 동전 두 가지. 겹쳐 쌓여도 한 닢씩 읽히도록 무늬 없이 테 · 옆면 · 사선 광택만 둔다.
LYING_COINS = (
    ("....00000000....",
     "..004444444400..",
     ".04433333333440.",
     "0443355333333440",
     "0433553333332340",
     "0443333333322440",
     "0144333333224410",
     "0155444444441210",
     ".01551111112110.",
     "..005111111200..",
     "....00000000...."),
    ("....00000000....",
     "..004444444400..",
     ".04433333333440.",
     "0443333553333440",
     "0433335533332340",
     "0443355333322440",
     "0144333333224410",
     "0115544444442110",
     ".01155111121110.",
     "..001511111100..",
     "....00000000...."),
)
# 빈 면에 얹는 글씨: 글자, 세로 비율, 색, 크기, 가로 비율. 크기가 0 이면 아래 STAMPS 의 도트 글자를 찍는다.
WRITTEN = {
    "letter": ("사표", 0.5, (126, 22, 84, 255), 15, 0.5), "button": ("퇴근", 0.37, (255, 250, 232, 255), 15, 0.5),
    "paycheck": ("월급", 0.62, (120, 60, 10, 255), 12, 0.5), "leave": ("연차", 0.5, (16, 96, 84, 255), 12, 0.5),
    "monday": ("월", 0.75, (110, 10, 70, 255), 0, 0.5), "yep": ("넵", 0.44, (74, 42, 134, 255), 19, 0.5),
    "final": ("최종", 0.28, (200, 10, 50, 255), 0, 0.46), "friday": ("금", 0.6, (210, 30, 80, 255), 0, 0.42),
    "mondaypill": ("월요", 0.65, (110, 10, 70, 255), 0, 0.395), "emptybook": ("0원", 0.64, (70, 96, 160, 255), 0, 0.5),
    "talisman": ("퇴\n치", 0.5, (200, 30, 40, 255), 12, 0.5),
}
STAMPS = {   # 글꼴로 쓰면 뭉개지는 작은 글자
    "월": (".###...#", "#...#..#", ".###...#", "#####.##", "..#....#", "........", ".#######", ".......#", ".#######",
          ".#......", ".#######"),
    "요": ("..###..", ".#...#.", ".#...#.", "..###..", ".......", ".#...#.", ".#...#.", ".#...#.", "#######"),
    "금": (".#######.", ".......#.", ".......#.", "#########", ".........", ".#######.", ".#.....#.", ".#.....#.", ".#######."),
    "최": ("..#...#", "#####.#", "..#...#", ".#.#..#", "#...#.#", "..#...#", "..#...#", "#####.#"),
    "종": ("#######", "...#...", "..#.#..", "##...##", "...#...", "#######", "..###..", ".#...#.", "..###.."),
    "0": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "원": (".###...#", "#...#..#", ".###...#", "#####.##", "..#....#", ".#......", ".#......", ".#######"),
}
SHADE = (205, 190, 232, 255)   # 진열장에서 아직 못 뽑은 인형의 그림자
SIZED = {}   # 크기마다 다시 찍는 그림: 이름 → (도트 그림, 크게 찍은 뒤 잘라 낼 자리, 따로 키우는 한 칸). write_sizes 가 쓴다.


def cut_green(image):
    """초록 배경을 투명하게 하고 가장자리에 묻은 초록을 뺀다."""
    pixels = np.asarray(image.convert("RGB")).astype(int)
    red, green, blue = pixels[..., 0], pixels[..., 1], pixels[..., 2]
    other = np.maximum(red, blue)
    solid = ~((green > 110) & (green - other > 70))
    green = np.where(green - other > 48, other + 48, green)
    return Image.fromarray(np.dstack((red, green, blue, solid * 255)).astype(np.uint8), "RGBA")


def cut_flat(image):
    """바탕이 섞임 없는 #00FF00 한 색일 때. 잎처럼 원래 초록인 색은 건드리지 않는다."""
    pixels = np.asarray(image.convert("RGB")).astype(int)
    solid = np.abs(pixels - (0, 255, 0)).sum(axis=2) > 60
    return Image.fromarray(np.dstack((pixels, solid * 255)).astype(np.uint8), "RGBA")


def sprites(name, grid, columns, rows, cut=cut_green):
    """격자에 딱 맞게 그려진 시트에서 칸마다 도트를 하나씩 읽는다."""
    sheet = Image.open(ART / f"{name}.png").convert("RGB")
    sheet = cut(Image.fromarray(np.asarray(sheet)[grid // 2::grid, grid // 2::grid]))
    for row in range(rows):
        for col in range(columns):
            cell = sheet.crop((col * sheet.width // columns, row * sheet.height // rows,
                               (col + 1) * sheet.width // columns, (row + 1) * sheet.height // rows))
            cell = drop_halo(cell)
            yield cell.crop(cell.getchannel("A").getbbox())


def drop_halo(sprite):
    """테두리 바깥에 남은 어두운 청록 도트(배경 초록이 섞인 자국)를 지운다."""
    pixels = np.asarray(sprite).copy()
    solid = np.pad(pixels[..., 3] > 0, 1)
    edge = ~(solid[:-2, 1:-1] & solid[2:, 1:-1] & solid[1:-1, :-2] & solid[1:-1, 2:])
    red, green, blue = (pixels[..., channel].astype(int) for channel in range(3))
    pixels[edge & (green > red + 15) & (red + green + blue < 340), 3] = 0
    return Image.fromarray(pixels, "RGBA")


def to_dots(sprite, width, height, colors, merge):
    """도트 하나에 해당하는 칸마다 가장 많이 나온 색을 골라 흐려지지 않게 줄인다."""
    solid = np.asarray(sprite.getchannel("A")) > 127
    rgb = np.asarray(sprite.convert("RGB")).copy()
    rgb[~solid] = rgb[solid][0]
    table = Image.fromarray(rgb).quantize(colors, method=Image.Quantize.MAXCOVERAGE, dither=Image.Dither.NONE)
    index = np.asarray(table)
    # 원본의 미세한 색 얼룩은 가까운 색 가운데 가장 많이 쓰인 색으로 합친다.
    counts = np.bincount(index[solid], minlength=colors)
    means = [rgb[solid & (index == color)].mean(axis=0) if counts[color] else None for color in range(colors)]
    palette, kept = np.zeros((colors, 3)), []
    for color in np.argsort(-counts):
        if counts[color]:
            near = [other for other in kept if np.linalg.norm(means[color] - means[other]) < merge]
            if not near:
                kept.append(color)
            palette[color] = means[near[0] if near else color]
    step_x, step_y = sprite.width // width, sprite.height // height
    dots = np.zeros((height, width, 4), np.uint8)
    for y in range(height):
        for x in range(width):
            area = slice(y * step_y, (y + 1) * step_y), slice(x * step_x, (x + 1) * step_x)
            inside = solid[area]
            if inside.mean() >= 0.5:
                dots[y, x] = (*palette[np.bincount(index[area][inside]).argmax()], 255)
    return Image.fromarray(dots, "RGBA")


def lighten(dots, amount=LIGHTEN):
    """색상과 채도를 지키며 밝기만 올린다(HLS). 아주 어두운 테두리는 채도를 조금 낮춘다."""
    pixels = np.asarray(dots).astype(float)
    rgb = pixels[..., :3] / 255
    high, low = rgb.max(axis=2), rgb.min(axis=2)
    light = (high + low) / 2
    spread = np.maximum(1 - np.abs(2 * light - 1), 1e-6)
    saturation = (high - low) / spread * (0.72 + 0.28 * np.clip(light * 1.6, 0, 1))
    brighter = 1 - (1 - light) * (1 - amount)
    chroma = saturation * (1 - np.abs(2 * brighter - 1))
    middle = ((high + low) / 2)[..., None]
    shape = np.where((high - low)[..., None] > 1e-6, (rgb - middle) / np.maximum(high - low, 1e-6)[..., None], 0)
    pixels[..., :3] = np.clip(brighter[..., None] + shape * chroma[..., None], 0, 1) * 255
    return Image.fromarray(pixels.round().astype(np.uint8), "RGBA")


def enlarge(dots, unit=UNIT):
    """도트를 크게 찍은 뒤 원하는 크기로 고르게 줄인다. 도트 크기가 정수가 아니어도 굵기가 들쭉날쭉하지 않다."""
    fine = dots.resize((dots.width * 6, dots.height * 6), Image.Resampling.NEAREST)
    pixels = np.asarray(fine.resize((round(dots.width * unit), round(dots.height * unit)), Image.Resampling.BOX)).copy()
    pixels[..., 3] = np.where(pixels[..., 3] > 127, 255, 0)  # 반투명이 남으면 그리기가 느려지고 배경색이 비친다.
    return Image.fromarray(pixels, "RGBA")


def save(dots, name, soften=True, unit=None, crop=None, cell=None):
    """unit 을 주면 그 도트 크기로 frames/ 에 한 장만 저장한다. 안 주면 크기마다 frames/size/<%>/ 에 한 장씩 저장한다.
    crop 은 크게 찍은 뒤 잘라 낼 자리(도트), cell 은 칸마다 따로 키울 때의 한 칸(도트)이다."""
    dots = lighten(dots) if soften else dots
    if unit is None:
        SIZED[name] = dots.copy(), crop, cell   # 저장한 뒤에 그 그림을 고쳐 쓰는 곳이 있어서 떼어 둔다.
    else:
        store(enlarge(dots, unit), OUT / f"{name}.png")


def store(picture, path):
    assert not (np.asarray(picture) == (255, 0, 254, 255)).all(axis=2).any(), f"{path}: 창에서 투명해지는 색이 들어 있다"
    path.parent.mkdir(parents=True, exist_ok=True)
    picture.save(path, optimize=True)


def unit_at(size):
    return UNIT if size == 100 else UNIT * size / 100


def by_cell(dots, cell, unit):
    """칸마다 따로 키워 붙인다. 한 칸이 정수 px 가 아닌 크기에서도 뒤쪽 칸이 밀리지 않는다."""
    side = round(cell * unit)
    picture = Image.new("RGBA", (dots.width // cell * side, dots.height // cell * side))
    for row in range(dots.height // cell):
        for col in range(dots.width // cell):
            part = dots.crop((col * cell, row * cell, (col + 1) * cell, (row + 1) * cell))
            picture.paste(enlarge(part, side / cell), (col * side, row * side))
    return picture


def write_sizes(layout_at):
    """크기마다 그림과 layout.json 을 frames/size/<%>/ 에 쓴다."""
    for size in SIZES:
        unit, folder = unit_at(size), OUT / "size" / str(size)
        for name, (dots, crop, cell) in SIZED.items():
            picture = by_cell(dots, cell, unit) if cell else enlarge(dots, unit)
            if crop:
                picture = picture.crop([round(value * unit) for value in crop])
            store(picture, folder / f"{name}.png")
            if name.endswith("/machine"):   # macOS 에서 기계 그림 밑에 까는 밑칠(arcade.pyw 의 set_look)
                (folder / name).with_name("backing.json").write_text(
                    json.dumps(solid_boxes(picture)), encoding="utf-8", newline="\n")
        layout = layout_at(unit)
        heap_width = Image.open(folder / "heap.png").width
        left, _, right, _ = layout["chamber"]
        assert heap_width >= right - left, f"{size}%: 동전 더미가 통보다 좁다"
        (folder / "layout.json").write_text(json.dumps(layout, indent=1), encoding="utf-8", newline="\n")


def solid_boxes(picture):
    """불투명한 부분을 사각형 [왼쪽, 위, 오른쪽, 아래] 여러 개로 나눈다."""
    solid = np.asarray(picture.getchannel("A")) > 0
    boxes, begun = [], {}
    for y, row in enumerate([*solid, np.zeros(picture.width, bool)]):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], row, [0])))).tolist()
        spans = set(zip(edges[::2], edges[1::2]))
        boxes += [[left, begun.pop((left, right)), right, y] for left, right in sorted(set(begun) - spans)]
        begun |= {span: y for span in spans - set(begun)}
    redrawn = Image.new("1", picture.size)
    for left, top, right, bottom in boxes:
        redrawn.paste(1, (left, top, right, bottom))
    assert (np.asarray(redrawn) == solid).all()
    return boxes


def rgba(code):
    return (*bytes.fromhex(code), 255)


def widen(dots):
    times = np.ones(dots.width, int)
    for column, extra in STRETCH.items():
        times[column] += extra
    return Image.fromarray(np.repeat(np.asarray(dots), times, axis=1), "RGBA")


def recolor(dots):
    """분홍과 자줏빛 테두리를 BODY 의 보라로 바꾼다."""
    pixels = np.asarray(dots).copy()
    red, green, blue = (pixels[..., channel].astype(int) for channel in range(3))
    solid = pixels[..., 3] > 0
    pinks = np.array([(253, 198, 226), (253, 146, 197), (244, 99, 174), (229, 66, 149)])
    pink = solid & (red > 200) & (blue - green > 25)
    pixels[pink, :3] = BODY[((pixels[pink][:, None, :3].astype(int) - pinks) ** 2).sum(axis=-1).argmin(axis=-1)]
    pixels[solid & (red <= 200) & (red - green > 40) & (red > blue), :3] = BODY[4]
    return Image.fromarray(pixels, "RGBA")


def clean_machine(dots):
    """몸통 색을 바꾸고, 바깥 테두리 색을 통일하고, 간판과 전광판을 글자가 들어갈 만큼 위아래로 넓힌다."""
    pixels = np.asarray(recolor(dots)).copy()
    pixels[:BOXES["lid"][1]] = 0
    solid = np.pad(pixels[..., 3] > 0, 1)
    edge = solid[1:-1, 1:-1] & ~(solid[:-2, 1:-1] & solid[2:, 1:-1] & solid[1:-1, :-2] & solid[1:-1, 2:])
    pixels[edge, :3] = BODY[4]
    left, right, middle, grow = BOXES["sign"][0] - 3, BOXES["sign"][2] + 4, 18, 3
    upper, lower = pixels[9:middle, left:right].copy(), pixels[middle:25, left:right].copy()
    pixels[9 - grow:middle - grow, left:right], pixels[middle + grow:25 + grow, left:right] = upper, lower
    pixels[middle - grow:middle + grow, left:right] = upper[-1]
    left, top, right, bottom = BOXES["display"]
    pixels[top - 1:bottom + 1, left - 1:right + 1] = (*BODY[4], 255)
    pixels[top:bottom, left:right] = (*SCREEN, 255)
    dots.paste(Image.fromarray(pixels, "RGBA"))


def add_glare(dots, box):
    """유리에 비친 사선 두 줄. 왼쪽 위 구석에만 얇게 넣는다."""
    left, top = box[:2]
    for y in range(top, top + 46):
        for x in range(left, left + 46):
            if 30 <= x - left + y - top < 37 or 40 <= x - left + y - top < 43:
                red, green, blue, alpha = dots.getpixel((x, y))
                dots.putpixel((x, y), (*(round(value * 0.6 + 255 * 0.4) for value in (red, green, blue)), alpha))


def add_specks(dots, box, kind, colors):
    """유리통 뒷벽에 작은 무늬를 고르게 흩뿌린다. 동전이 차오르면 아래부터 가려진다."""
    rng = np.random.default_rng(11)
    colors, left, top = [rgba(code) for code in colors.split()], box[0] + 13, box[1] + 18
    columns, rows = 6, 9
    step_x, step_y = (box[2] - box[0] - 26) / columns, (box[3] - box[1] - 30) / rows
    for number in range(columns * rows):
        row, col = divmod(number, columns)
        shape = SPECKS[kind][int(rng.integers(len(SPECKS[kind])))]
        color = colors[int(rng.integers(len(colors)))]
        x = round(left + (col + 0.5 * (row % 2) + rng.uniform(0.05, 0.5)) * step_x)
        y = round(top + (row + rng.uniform(0.1, 0.8)) * step_y)
        for dy, line in enumerate(shape):
            for dx, dot in enumerate(line):
                if dot != "." and x + dx < box[2] - 12:
                    dots.putpixel((x + dx, y + dy), color)


def read_props():
    """테마 소품: 테마 → 자리 → 도트 그림."""
    props = {}
    plan = json.loads((ART / "themes" / "plan.json").read_text(encoding="utf-8"))
    for sheet, items in plan.items():
        for (name, *_), prop in zip(items, sprites(f"themes/{sheet}", 8, 4, 3, cut_flat), strict=True):
            theme, spot = name.rsplit("_", 1)
            props.setdefault(theme, {})[spot] = lighten(prop)
    return props


def add_props(dots, props):
    for spot, prop in props.items():
        x, y = PROP_SPOTS[spot]
        x = min(BOXES["lid"][2] - prop.width, max(BOXES["lid"][0], x - prop.width // 2))
        dots.alpha_composite(prop, (x, max(BOXES["lid"][1], y - prop.height // 2)))


def build_machines():
    """기계 그림을 부위별로 나눈 뒤 looks.py 의 색으로 칠해 한 벌씩 저장한다."""
    dots = widen(to_dots(cut_green(Image.open(ART / "machine_front.png")), 256, 384, 96, 24))
    clean_machine(dots)
    pixels = np.asarray(dots).astype(int)
    source = np.array([color for tones in SOURCE.values() for color in tones])
    tones = ((pixels[:, :, None, :3] - source) ** 2).sum(axis=-1).argmin(axis=-1)
    solid = pixels[..., 3:] > 0
    _, top, _, bottom = dots.getchannel("A").getbbox()
    left, right, top = BOXES["lid"][0], BOXES["lid"][2], top - HEAD
    boxes = {name: [value - edge for value, edge in zip(box, (left, top, left, top))] for name, box in BOXES.items()}
    props = read_props()
    for name, look in LOOKS.items():
        paints = np.array([rgba(code)[:3] for part in SOURCE for code in look[part]])
        picture = Image.fromarray(np.dstack((paints[tones] * solid, solid * 255)).astype(np.uint8), "RGBA")
        if look["specks"]:
            add_specks(picture, BOXES["chamber"], *look["specks"])
        add_glare(picture, BOXES["chamber"])
        framed = Image.new("RGBA", (picture.width, picture.height + HEAD))   # 소품이 지붕 위로 나올 자리
        framed.paste(picture, (0, HEAD))
        add_props(framed, {spot: prop for spot, prop in props.get(name, {}).items()})
        machine = framed.crop((left, top + HEAD, right, bottom + HEAD))
        folder = f"looks/{name}"
        save(machine, f"{folder}/machine", soften=False)
        save(machine, f"{folder}/chamber", soften=False, crop=boxes["chamber"])
        slot = build_slot(folder, look)
        chute = build_chute(folder, look)
        build_thumb(folder, machine, boxes, slot, chute)
    panel = boxes["panel"]
    width, height = right - left, bottom - top
    stick_x, button_x, shake_x, refill_x = (round(panel[0] + (panel[2] - panel[0]) * share) for share in CONTROLS)
    floor = panel[3] - 1

    def layout_at(unit):
        """그 도트 크기일 때 기계 위 자리(px)."""
        def grow(*values):
            return [round(value * unit) for value in values]
        return {
            "unit": unit,
            "size": grow(width, height),
            **{name: grow(*boxes[name]) for name in ("sign", "chamber", "display", "outlet", "slot")},
            "looks": {name: {"screen": "#" + look["screen"][0], **{part: "#" + look[part] for part in ("lamp", "word", "line")}}
                      for name, look in LOOKS.items()},
            "stick": grow(stick_x, floor), "button": grow(button_x, floor - 2), "shake": grow(shake_x, floor - 2),
            "refill": grow(refill_x, floor - 2),
            "zones": {
                "lid": grow(*boxes["lid"]), "outlet": grow(*boxes["outlet"]),
                "slot": grow(*(value + edge for value, edge in zip(boxes["slot"], (-4, -4, 4, 4)))),
                "stick": grow(panel[0], floor - 21, (stick_x + button_x) // 2, floor + 4),
                "button": grow((stick_x + button_x) // 2, floor - 21, (button_x + shake_x) // 2, floor + 4),
                "shake": grow((button_x + shake_x) // 2, floor - 21, (shake_x + refill_x) // 2, floor + 4),
                "refill": grow((shake_x + refill_x) // 2, floor - 21, panel[2], floor + 4),
            },
        }
    return layout_at


def build_thumb(folder, machine, boxes, slot, chute):
    """고르는 창에 나오는 작은 기계."""
    picture = machine.copy()
    left, top, right, bottom = boxes["chamber"]
    claw, _, stick, _, button, _ = (lighten(part) for part in sprites("parts_small", 10, 3, 2))
    picture.alpha_composite(chute, ((left + right - chute.width) // 2, bottom - chute.height))
    picture.alpha_composite(claw, ((left + right - claw.width) // 2, top + 3))
    picture.alpha_composite(slot, tuple(boxes["slot"][:2]))
    for share, part, lift in zip(CONTROLS, (stick, button, shake_button(button), refill_button(button)), (1, 3, 3, 3)):
        panel = boxes["panel"]
        picture.alpha_composite(part, (round(panel[0] + (panel[2] - panel[0]) * share) - part.width // 2,
                                       panel[3] - lift - part.height))
    save(picture, f"{folder}/thumb", soften=False, unit=THUMB_UNIT)


def spinning_coin(half_width):
    """떨어지며 도는 동전. 폭만 다른 세로 타원이다."""
    size, width = 14, half_width * 2
    rows, cols = np.mgrid[:size, :width]
    across, down = (cols + 0.5 - half_width) / half_width, (rows + 0.5 - size / 2) / (size / 2)
    inside = across ** 2 + down ** 2 <= 1.04
    solid = np.pad(inside, 1)
    rim = inside & ~(solid[:-2, 1:-1] & solid[2:, 1:-1] & solid[1:-1, :-2] & solid[1:-1, 2:])
    levels = np.where(inside, 3, -1)
    if half_width > 2:
        ring = (across ** 2 + down ** 2 > 0.55) & inside
        levels[ring] = 4
        levels[ring & (across + down > 0.7)] = 1
        levels[inside & ~ring & (across + down > 0.45)] = 2
        levels[inside & ~ring & (np.abs(cols + rows - (half_width + 5 - 3)) < 1)] = 5
    else:
        levels[inside & (rows < 6)] = 4
        levels[inside & (rows == 3)] = 5
        levels[inside & (rows > 9)] = 1
    levels[rim] = 0
    return levels


def paint_coin(levels, name):
    codes = COINS.get(name, name)
    colors = [tuple(int(code[at:at + 2], 16) for at in (0, 2, 4)) for code in codes] + [(255, 255, 255)]
    dots = Image.new("RGBA", levels.shape[::-1])
    for (row, col), level in np.ndenumerate(levels):
        if level < 0:
            continue
        color = colors[level]
        if name == "오팔" and level == 3 and (col + row) % 8 > 4:
            color = (190, 236, 255)  # 분홍과 하늘이 번갈아 비친다.
        dots.putpixel((col, row), (*color, 255))
    return dots


def build_coins():
    lying = [np.array([[-1 if dot == "." else int(dot) for dot in line] for line in coin]) for coin in LYING_COINS]
    frames = lying + [spinning_coin(half_width) for half_width in (7, 5, 2)]
    shine = []
    for levels in lying:
        rows, cols = np.mgrid[:levels.shape[0], :levels.shape[1]]
        for share in (0.28, 0.58, 0.88):
            distance = np.abs(cols + 0.8 * rows - share * (levels.shape[1] + 0.8 * levels.shape[0]) + 1)
            lit = levels.copy()
            lit[(levels > 0) & (distance < 3.0)] = 4
            lit[(levels > 0) & (distance < 1.8)] = 5
            shine.append(lit)
    atlas = Image.new("RGBA", (COIN_CELL * len(COINS), COIN_CELL * (len(frames) + len(shine))))
    for row, levels in enumerate(frames + shine):
        for col, name in enumerate(COINS):
            dots = paint_coin(levels, name)
            atlas.paste(dots, (col * COIN_CELL + (COIN_CELL - dots.width) // 2,
                               row * COIN_CELL + (COIN_CELL - dots.height) // 2))
    save(lighten(atlas, COIN_FADE), "coins", soften=False, cell=COIN_CELL)
    height, width = frames[0].shape
    return lambda unit: {"coin_cell": round(COIN_CELL * unit), "coin_size": [width * unit, height * unit]}


def build_heap():
    """앞줄 동전의 틈으로 보이는 뒤쪽 더미. 그늘진 금빛 한 가지라서 앞줄이 또렷하게 떠 보인다."""
    left, top, right, bottom = BOXES["chamber"]
    width, height = right - left, round((bottom - top) * FILL_SHARE)
    # 잘라 낼 때는 통보다 3 도트 넓게 자른다. 크기에 따라 반올림 때문에 통의 px 너비보다 좁아질 수 있다.
    # 넘치는 쪽은 화면에 그리지 않는다. 3 도트는 100% 에서 4 px 로 떨어져서 앞쪽은 넓히기 전과 같다.
    wide = width + 3
    lying = np.array([[-1 if dot == "." else min(4, int(dot)) for dot in line] for line in LYING_COINS[0]])
    coin = paint_coin(lying, HEAP)
    rng = np.random.default_rng(5)

    def line(picture, y, start, jitter):
        for x in range(start, width + 16, 12):
            picture.alpha_composite(coin, (x + int(rng.integers(0, 4)), y + int(rng.integers(0, jitter + 1))))
    heap = Image.new("RGBA", (width + 36, height + 24), coin.getpixel((4, 0)))
    for row, y in enumerate(range(0, height + 8, 6)):
        line(heap, y, row * 5 % 12, 4)
    save(lighten(heap.crop((14, 8, 14 + wide, 8 + height)), COIN_FADE), "heap", soften=False)
    crest = Image.new("RGBA", (width + 36, 13))  # 더미 맨 윗줄. 자른 자국을 덮는다.
    line(crest, 0, 0, 2)
    save(lighten(crest.crop((14, 0, 14 + wide, 13)), COIN_FADE), "heap_crest", soften=False)


def build_balls():
    """인형 사이에 섞이는 공. 왼쪽 위에서 빛을 받는다."""
    rows, cols = np.mgrid[:BALL_SIZE, :BALL_SIZE]
    across, down = ((axis + 0.5) / BALL_SIZE * 2 - 1 for axis in (cols, rows))
    inside = across ** 2 + down ** 2 <= 1.02
    solid = np.pad(inside, 1)
    rim = inside & ~(solid[:-2, 1:-1] & solid[2:, 1:-1] & solid[1:-1, :-2] & solid[1:-1, 2:])
    light = np.hypot(across + 0.35, down + 0.4)
    levels = np.select([rim, light < 0.22, light < 0.5, light < 0.95, light < 1.2], [0, 5, 4, 3, 2], 1)
    levels[~inside] = -1
    for index, colors in enumerate(BALLS):
        save(paint_coin(levels, colors), f"ball_{index}", soften=False)


def build_chute(folder, look):
    """가운데 구멍. 뒤쪽 어두운 입구와, 떨어지는 인형을 가리는 앞턱 · 양옆 투명 칸막이로 나눈다."""
    first, last, height = 4, CHUTE - 5, WALL
    edge, body, shine = (rgba(look["body"][at]) for at in (4, 1, 0))
    back, front = (Image.new("RGBA", (CHUTE, height)) for _ in range(2))
    pen = ImageDraw.Draw(back)
    pen.rectangle((first, height - 15, last, height - 1), fill=rgba(look["inner"][1]))
    pen.rectangle((first + 2, height - 13, last - 2, height - 1), fill=edge)
    pen = ImageDraw.Draw(front)
    pen.rectangle((first, height - 8, last, height - 1), fill=edge)
    pen.rectangle((first, height - 7, last, height - 1), fill=body)
    pen.rectangle((first, height - 7, last, height - 6), fill=shine)
    for x in (0, CHUTE - 4):
        pen.rectangle((x, 0, x + 3, height - 1), fill=(88, 120, 196, 255))
        pen.rectangle((x + 1, 1, x + 2, height - 1), fill=(206, 236, 255, 255))
        pen.line((x + 1, 1, x + 1, height - 1), fill=(255, 255, 255, 255))
    save(back, f"{folder}/chute_back", soften=False)
    save(front, f"{folder}/chute_front", soften=False)
    back.alpha_composite(front)
    return back


def build_slot(folder, look):
    """동전 투입구(꺼짐 · 켜짐)."""
    left, top, right, bottom = BOXES["slot"]
    width, height = right - left, bottom - top
    edge, shade, face = (rgba(look["body"][at]) for at in (4, 2, 0))
    face = tuple((value + 255) // 2 for value in face)
    for name, ring, light in (("on", (255, 214, 64, 255), (255, 250, 190, 255)), ("off", (240, 178, 40, 255), edge)):
        dots = Image.new("RGBA", (width, height))
        pen = ImageDraw.Draw(dots)
        for grow, color in ((0, edge), (1, shade), (2, face)):
            pen.rectangle((grow + 1, grow, width - 2 - grow, height - 1 - grow), fill=color)
            pen.rectangle((grow, grow + 1, width - 1 - grow, height - 2 - grow), fill=color)
        pen.line((3, 2, width - 4, 2), fill=(255, 255, 255, 255))
        pen.line((2, 3, 2, height - 4), fill=(255, 255, 255, 255))
        middle = width // 2
        pen.rectangle((middle - 5, 5, middle + 4, height - 6), fill=edge)
        pen.rectangle((middle - 4, 6, middle + 3, height - 7), fill=ring)
        pen.rectangle((middle - 1, 8, middle, height - 9), fill=light)
        save(dots, f"{folder}/slot_{name}", soften=False)
    return dots


def build_token():
    """투입구로 날아 들어가는 금화."""
    for index, half_width in enumerate((7, 5, 2)):
        save(paint_coin(spinning_coin(half_width), "금"), f"token_{index}", soften=False)


def repaint_button(button, change):
    """노란 버튼의 윗부분만 다른 색으로 바꾼다. (그림, 윗부분 한가운데)"""
    pixels = np.asarray(button).copy()
    red, green, blue = (pixels[..., channel].astype(int) for channel in range(3))
    yellow = (red - blue > 40) & (green - blue > 20)
    pixels[yellow, :3] = np.dstack(change(red, green, blue))[yellow]
    rows, cols = np.nonzero(yellow)
    return Image.fromarray(pixels, "RGBA"), (round((cols.min() + cols.max()) / 2), round((rows.min() + rows.max()) / 2) - 1)


def refill_button(button):
    """다시 채우기 버튼. 빨간색이고 위에 더하기 표시가 있다."""
    picture, (x, y) = repaint_button(button, lambda red, green, blue: (red, green * 0.42 + 8, green * 0.42 + 24))
    for dx, dy in ((0, -1), (0, 0), (0, 1), (-2, 0), (-1, 0), (1, 0), (2, 0)):
        picture.putpixel((x + dx, y + dy), (255, 255, 255, 255))
    return picture


def shake_button(button):
    """흔들기 버튼. 노란 버튼을 하늘색으로 바꾸고 양옆에 덜컹거리는 표시를 붙인다."""
    framed = Image.new("RGBA", (button.width + 10, button.height))
    framed.paste(repaint_button(button, lambda red, green, blue: (blue, green, red))[0], (5, 0))
    for x, bend in ((2, -1), (framed.width - 3, 1)):
        for dy, dx in enumerate((0, 1, 1, 0)):
            framed.putpixel((x + dx * bend, button.height // 2 - 4 + dy), (82, 39, 161, 255))
    return framed


def build_parts():
    claw_open, claw_closed, stick, stick_left, button_up, button_down = sprites("parts_small", 10, 3, 2)
    save(claw_open, "claw_open")
    save(claw_closed, "claw_closed")
    # 기운 손잡이도 받침이 가운데에 오도록 좌우 여백을 맞춘다.
    base = np.flatnonzero(np.asarray(stick_left.getchannel("A"))[-4:].any(axis=0))
    center = round((base[0] + base[-1]) / 2)
    half = max(center, stick_left.width - center)
    framed = Image.new("RGBA", (half * 2, stick_left.height))
    framed.paste(stick_left, (half - center, 0))
    save(stick, "stick_center")
    save(framed, "stick_left")
    save(framed.transpose(Image.Transpose.FLIP_LEFT_RIGHT), "stick_right")
    save(button_up, "button_up")
    save(button_down, "button_down")
    save(shake_button(button_up), "shake_up")
    save(shake_button(button_down), "shake_down")
    save(refill_button(button_up), "refill_up")
    save(refill_button(button_down), "refill_down")


def read_toys():
    """인형 이름 → 도트 그림. 처음 12종은 toys_small.png, 나머지는 toys 폴더의 시트에 있다."""
    toys = dict(zip(core.FIRST_TOYS, sprites("toys_small", 8, 4, 3), strict=True))
    plan = json.loads((ART / "toys" / "plan.json").read_text(encoding="utf-8"))
    for sheet, items in plan.items():
        toys.update(zip((name for name, *_ in items), sprites(f"toys/{sheet}", 8, 4, 3, cut_flat), strict=True))
    ImageDraw.Draw(toys["letter"]).rectangle((3, 6, toys["letter"].width - 4, toys["letter"].height - 5),
                                             fill=(255, 244, 214, 255))
    for name, note in WRITTEN.items():
        write(toys[name], *note)
    return toys


def build_toys():
    """통에 들어가는 그림은 하나씩, 진열장 그림은 묶음마다 한 장(윗줄 그림, 아랫줄 그림자)으로 저장한다."""
    toys = read_toys()
    assert set(toys) == set(core.TOYS), set(toys) ^ set(core.TOYS)
    for name, toy in toys.items():
        save(toy, f"toys/{name}")
    cell = max(max(toy.size) for toy in toys.values())
    for number, group in enumerate(core.GROUPS.values()):
        sheet = Image.new("RGBA", (cell * len(group), cell * 2))
        for col, name in enumerate(group):
            toy = lighten(toys[name])
            shade = Image.new("RGBA", toy.size)
            shade.paste(SHADE, mask=toy.getchannel("A"))
            for row, picture in enumerate((toy, shade)):
                sheet.paste(picture, (col * cell + (cell - toy.width) // 2, (row + 1) * cell - toy.height))
        save(sheet, f"shelf/{number}", soften=False, unit=SHELF_UNIT)
    return {"shelf_cell": cell * SHELF_UNIT}


def write(dots, text, height, color, size, across):
    """그림의 가로 across, 세로 height 비율 자리를 한가운데로 손글씨를 적는다."""
    if not size:
        glyphs = [STAMPS[letter] for letter in text]
        x = round(dots.width * across - (sum(len(glyph[0]) + 1 for glyph in glyphs) - 1) / 2)
        for glyph in glyphs:
            y = round(dots.height * height - len(glyph) / 2)
            for down, line in enumerate(glyph):
                for right, dot in enumerate(line):
                    if dot == "#":
                        dots.putpixel((x + right, y + down), color)
            x += len(glyph[0]) + 1
        return
    font = ImageFont.truetype(str(PROJECT / "fonts" / "Gaegu-Bold.ttf"), size)
    pen = ImageDraw.Draw(dots)
    left, top, right, bottom = pen.multiline_textbbox((0, 0), text, font=font, spacing=-1)
    pen.multiline_text((round(dots.width * across - (left + right) / 2), round(dots.height * height - (top + bottom) / 2)),
                       text, font=font, fill=color, spacing=-1)


def build_sparkles():
    for step, reach in enumerate((2, 4, 6)):
        size = reach * 2 + 1
        dots = Image.new("RGBA", (size, size))
        for offset in range(-reach, reach + 1):
            color = (255, 255, 255, 255) if abs(offset) < reach else (255, 240, 150, 255)
            dots.putpixel((reach + offset, reach), color)
            dots.putpixel((reach, reach + offset), color)
        for dx in (-1, 1):
            for dy in (-1, 1):
                dots.putpixel((reach + dx, reach + dy), (255, 248, 190, 255))
        save(dots, f"sparkle_{step}", soften=False)


def build_icon():
    icon, = sprites("icon_master", 16, 1, 1)
    square = Image.new("RGBA", (64, 64))
    square.paste(lighten(recolor(icon)), ((64 - icon.width) // 2, (64 - icon.height) // 2))
    square.resize((256, 256), Image.Resampling.NEAREST).save(
        PROJECT / "art" / "arcade.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    assert list(LOOKS) == list(core.LOOKS), "looks.py 와 arcade_core.py 의 테마 목록이 다르다"
    machine_at, coins_at = build_machines(), build_coins()
    fixed = build_toys() | {"chute": CHUTE, "wall": WALL, "fill_share": FILL_SHARE, "balls": len(BALLS)}
    build_balls()
    build_token()
    build_heap()
    build_parts()
    build_sparkles()
    build_icon()
    write_sizes(lambda unit: machine_at(unit) | coins_at(unit) | fixed)
    for size in SIZES:
        layout = json.loads((OUT / "size" / str(size) / "layout.json").read_text(encoding="utf-8"))
        print(f"{size}%: 기계 {layout['size']}, 통 {layout['chamber']}, 동전 칸 {layout['coin_cell']}")
