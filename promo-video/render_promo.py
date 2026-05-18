from __future__ import annotations

import math
import os
import random
import subprocess
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "screenshots"
OUT_DIR = ROOT / "promo-video" / "output"
OUT_DIR.mkdir(parents=True, exist_ok=True)

WIDTH = 720
HEIGHT = 1280
FPS = 30
DURATION = 25
TOTAL_FRAMES = FPS * DURATION

BG = (6, 8, 12)
TEXT = (255, 248, 232)
MUTED = (172, 172, 182)
GOLD = (243, 199, 96)
GOLD_DARK = (117, 82, 23)
TEAL = (143, 208, 182)
BLUE = (145, 185, 238)
VIOLET = (181, 138, 217)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path("C:/Windows/Fonts") / name,
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/arial.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


FONT_BLACK = font("arialbd.ttf", 58)
FONT_HEAD = font("arialbd.ttf", 48)
FONT_MED = font("arialbd.ttf", 34)
FONT_BODY = font("arial.ttf", 27)
FONT_SMALL = font("arialbd.ttf", 21)


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_in_out(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def load_screen(filename: str) -> Image.Image:
    return Image.open(ASSETS / filename).convert("RGB")


def load_local_image(path: Path) -> Image.Image:
    return Image.open(path).convert("RGB")


SCREENS = {
    "dashboard": load_screen("img1.jpeg"),
    "cost": load_screen("img5.jpeg"),
    "projects": load_screen("img4.jpeg"),
    "safety": load_screen("img3.jpeg"),
}

BG_IMAGES = {
    "city": load_local_image(OUT_DIR / "img12.jpg"),
    "desk": load_local_image(OUT_DIR / "img11.jpeg"),
}


def make_gradient() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    pix = img.load()
    for y in range(HEIGHT):
        for x in range(WIDTH):
            dx1 = (x - WIDTH * 0.78) / WIDTH
            dy1 = (y - HEIGHT * 0.18) / HEIGHT
            g1 = max(0, 1 - math.sqrt(dx1 * dx1 + dy1 * dy1) * 2.7)
            dx2 = (x - WIDTH * 0.1) / WIDTH
            dy2 = (y - HEIGHT * 0.82) / HEIGHT
            g2 = max(0, 1 - math.sqrt(dx2 * dx2 + dy2 * dy2) * 2.4)
            r = int(BG[0] + g1 * 36 + g2 * 4)
            gg = int(BG[1] + g1 * 26 + g2 * 30)
            b = int(BG[2] + g1 * 6 + g2 * 22)
            pix[x, y] = (r, gg, b)
    return img


BASE_BG = make_gradient()


def glow(draw_img: Image.Image, center: tuple[int, int], radius: int, color: tuple[int, int, int], alpha: int) -> None:
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = center
    for i in range(8, 0, -1):
        r = radius * i / 8
        a = int(alpha * (i / 8) ** 2 / 3)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(*color, a))
    draw_img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(34)))


def translucent_overlay(base: Image.Image, color: tuple[int, int, int, int]) -> None:
    overlay = Image.new("RGBA", (WIDTH, HEIGHT), color)
    base.alpha_composite(overlay)


def find_perspective_coeffs(
    src_quad: Iterable[tuple[float, float]],
    dst_quad: Iterable[tuple[float, float]],
) -> list[float]:
    # Solve the PIL perspective transform so a flat screenshot can sit on an angled surface.
    matrix = []
    vector = []
    for (x_src, y_src), (x_dst, y_dst) in zip(src_quad, dst_quad):
        matrix.append([x_dst, y_dst, 1, 0, 0, 0, -x_src * x_dst, -x_src * y_dst])
        matrix.append([0, 0, 0, x_dst, y_dst, 1, -y_src * x_dst, -y_src * y_dst])
        vector.append(x_src)
        vector.append(y_src)

    n = 8
    a = [row[:] for row in matrix]
    b = vector[:]
    for i in range(n):
        pivot = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[pivot] = a[pivot], a[i]
        b[i], b[pivot] = b[pivot], b[i]
        divisor = a[i][i]
        if abs(divisor) < 1e-9:
            raise ValueError("Perspective matrix is singular")
        for j in range(i, n):
            a[i][j] /= divisor
        b[i] /= divisor
        for r in range(n):
            if r == i:
                continue
            factor = a[r][i]
            for c in range(i, n):
                a[r][c] -= factor * a[i][c]
            b[r] -= factor * b[i]
    return b


def cover_background(source: Image.Image, zoom: float = 1.0, offset_x: float = 0.5, offset_y: float = 0.5) -> Image.Image:
    src_w, src_h = source.size
    scale = max(WIDTH / src_w, HEIGHT / src_h) * zoom
    resized = source.resize((int(src_w * scale), int(src_h * scale)), Image.Resampling.LANCZOS)
    max_x = max(0, resized.width - WIDTH)
    max_y = max(0, resized.height - HEIGHT)
    crop_x = int(max_x * max(0.0, min(1.0, offset_x)))
    crop_y = int(max_y * max(0.0, min(1.0, offset_y)))
    return resized.crop((crop_x, crop_y, crop_x + WIDTH, crop_y + HEIGHT))


def draw_surface_screen(
    base: Image.Image,
    screen: Image.Image,
    quad: list[tuple[int, int]],
    opacity: int = 240,
) -> None:
    min_x = min(x for x, _ in quad)
    max_x = max(x for x, _ in quad)
    min_y = min(y for _, y in quad)
    max_y = max(y for _, y in quad)
    target_w = max_x - min_x
    target_h = max_y - min_y

    shot = screen.convert("RGBA").resize((target_w, target_h), Image.Resampling.LANCZOS)
    alpha = Image.new("L", (target_w, target_h), opacity)
    shot.putalpha(alpha)

    shifted_quad = [(x - min_x, y - min_y) for x, y in quad]
    src_quad = [(0, 0), (target_w, 0), (target_w, target_h), (0, target_h)]
    coeffs = find_perspective_coeffs(src_quad, shifted_quad)

    transformed = shot.transform(
        (target_w, target_h),
        Image.Transform.PERSPECTIVE,
        coeffs,
        resample=Image.Resampling.BICUBIC,
    )
    mask = Image.new("L", (target_w, target_h), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(shifted_quad, fill=opacity)
    transformed.putalpha(mask)
    base.alpha_composite(transformed, (min_x, min_y))


def text_center(draw: ImageDraw.ImageDraw, y: int, txt: str, fnt: ImageFont.FreeTypeFont, fill=TEXT) -> None:
    box = draw.textbbox((0, 0), txt, font=fnt)
    x = (WIDTH - (box[2] - box[0])) / 2
    draw.text((x + 2, y + 3), txt, font=fnt, fill=(0, 0, 0, 170))
    draw.text((x, y), txt, font=fnt, fill=fill)


def draw_phone(base: Image.Image, screen: Image.Image, cx: int, cy: int, height: int, angle: float = 0, scale_x: float = 1.0) -> None:
    phone_w = int(height * 0.45 * scale_x)
    phone_h = height
    radius = max(26, phone_w // 12)

    phone = Image.new("RGBA", (phone_w + 44, phone_h + 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(phone)
    shadow = Image.new("RGBA", phone.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle((20, 20, phone_w + 20, phone_h + 20), radius=radius, fill=(0, 0, 0, 210))
    phone.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)))

    d.rounded_rectangle((18, 14, phone_w + 26, phone_h + 30), radius=radius + 8, fill=(6, 8, 12), outline=(72, 72, 78), width=3)
    d.rounded_rectangle((28, 26, phone_w + 16, phone_h + 18), radius=radius, fill=(9, 11, 16), outline=(245, 201, 96, 70), width=2)

    inner = (36, 34, phone_w + 8, phone_h + 10)
    inner_w = inner[2] - inner[0]
    inner_h = inner[3] - inner[1]
    shot = screen.resize((inner_w, inner_h), Image.Resampling.LANCZOS).convert("RGBA")
    mask = Image.new("L", (inner_w, inner_h), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((0, 0, inner_w, inner_h), radius=radius - 4, fill=255)
    shot.putalpha(mask)
    phone.alpha_composite(shot, inner[:2])
    d.rounded_rectangle(inner, radius=radius - 4, outline=(255, 255, 255, 28), width=1)
    d.rounded_rectangle((phone_w * 0.32, 26, phone_w * 0.68 + 44, 48), radius=12, fill=(5, 7, 10))

    glare = Image.new("RGBA", phone.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glare)
    gd.polygon([(40, 40), (phone_w + 20, 10), (phone_w + 2, 112), (22, 144)], fill=(255, 255, 255, 20))
    phone.alpha_composite(glare)

    if abs(angle) > 0.01:
        phone = phone.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)

    base.alpha_composite(phone, (int(cx - phone.width / 2), int(cy - phone.height / 2)))


def draw_neon_lines(base: Image.Image, t: float, intensity: float = 1.0) -> None:
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    random.seed(42)
    for i in range(46):
        phase = (t * 1.3 + i * 0.037) % 1
        y = int(lerp(-90, HEIGHT + 90, phase))
        x = int((i * 97 + math.sin(t * 8 + i) * 180) % WIDTH)
        length = 130 + (i % 5) * 44
        color = GOLD if i % 3 == 0 else TEAL if i % 3 == 1 else BLUE
        a = int(130 * intensity * (0.35 + 0.65 * math.sin(phase * math.pi)))
        d.line((x - length, y - 40, x + length, y + 40), fill=(*color, a), width=2 + i % 3)
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.45)))


def draw_desk_background(base: Image.Image, t: float) -> None:
    bg = cover_background(
        BG_IMAGES["desk"],
        zoom=1.08 + math.sin(t * 0.35) * 0.015,
        offset_x=0.52,
        offset_y=0.34 + math.sin(t * 0.22) * 0.03,
    ).convert("RGBA")
    bg = bg.filter(ImageFilter.GaussianBlur(0.45))
    base.alpha_composite(bg)

    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    translucent_overlay(layer, (0, 0, 0, 88))
    d.polygon([(0, 0), (WIDTH, 0), (WIDTH, 250), (0, 390)], fill=(6, 8, 12, 86))
    d.polygon([(0, 890), (WIDTH, 1010), (WIDTH, HEIGHT), (0, HEIGHT)], fill=(6, 8, 12, 104))
    glow(layer, (WIDTH - 120, 170), 280, GOLD, 54)
    glow(layer, (110, HEIGHT - 180), 360, TEAL, 48)
    base.alpha_composite(layer)


def draw_city_background(base: Image.Image, t: float) -> None:
    bg = cover_background(
        BG_IMAGES["city"],
        zoom=1.0 + math.sin(t * 0.2) * 0.01,
        offset_x=0.61 + math.sin(t * 0.14) * 0.01,
        offset_y=0.50,
    ).convert("RGBA")
    bg = bg.filter(ImageFilter.GaussianBlur(0.35))
    base.alpha_composite(bg)

    phone_quad = [
        (48, 919),
        (471, 848),
        (687, 1048),
        (268, 1137),
    ]
    draw_surface_screen(base, SCREENS["dashboard"], phone_quad, opacity=232)

    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    translucent_overlay(layer, (4, 7, 12, 62))
    d.rectangle((0, int(HEIGHT * 0.72), WIDTH, HEIGHT), fill=(5, 8, 14, 72))
    glow(layer, (WIDTH - 90, 156), 320, GOLD, 84)
    glow(layer, (110, HEIGHT - 180), 320, TEAL, 34)
    for i in range(18):
        y = int(HEIGHT * 0.76 + i * 21)
        d.line((WIDTH * 0.10 - i * 8, y, WIDTH * 0.92 + i * 8, y), fill=(255, 255, 255, max(0, 20 - i)), width=1)
    d.line((0, int(HEIGHT * 0.72), WIDTH, int(HEIGHT * 0.72)), fill=(*GOLD, 52), width=2)
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.35)))


def draw_revenue_graph(base: Image.Image, x: int, y: int, w: int, h: int, progress: float) -> None:
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    points = [(0.02, 0.70), (0.16, 0.70), (0.28, 0.74), (0.40, 0.86), (0.52, 0.55), (0.64, 0.48), (0.76, 0.36), (0.88, 0.68), (0.98, 0.54)]
    pts = [(x + px * w, y + py * h) for px, py in points]
    max_segments = (len(pts) - 1) * progress
    for i in range(len(pts) - 1):
        if i > max_segments:
            break
        local = min(1, max_segments - i)
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        x2 = lerp(x1, x2, local)
        y2 = lerp(y1, y2, local)
        d.line((x1, y1, x2, y2), fill=(*TEAL, 230), width=6)
        d.ellipse((x2 - 6, y2 - 6, x2 + 6, y2 + 6), fill=(*TEAL, 255))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.3)))


def draw_ring(base: Image.Image, cx: int, cy: int, r: int, progress: float) -> None:
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    segments = [
        (VIOLET, -80, 150),
        (BLUE, 158, 62),
        (GOLD, 226, 34),
        (TEAL, 266, 54),
    ]
    for depth in range(16, 0, -2):
        for color, start, extent in segments:
            d.arc((cx - r, cy - r - depth, cx + r, cy + r - depth), start, start + extent * progress, fill=(*color, 80), width=26)
    for color, start, extent in segments:
        d.arc((cx - r, cy - r, cx + r, cy + r), start, start + extent * progress, fill=(*color, 245), width=28)
    d.text((cx - 48, cy - 34), "14%", font=FONT_MED, fill=TEXT)
    d.text((cx - 48, cy + 8), "profit", font=FONT_SMALL, fill=TEAL)
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.2)))


def draw_shield(base: Image.Image, cx: int, cy: int, scale: float, alpha: int) -> None:
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = 95 * scale
    pts = [(cx, cy - s), (cx + s * 0.75, cy - s * 0.55), (cx + s * 0.62, cy + s * 0.35), (cx, cy + s), (cx - s * 0.62, cy + s * 0.35), (cx - s * 0.75, cy - s * 0.55)]
    d.polygon(pts, outline=(*BLUE, alpha), fill=(20, 36, 52, int(alpha * 0.23)))
    d.line((cx - s * 0.34, cy + s * 0.02, cx - s * 0.08, cy + s * 0.29, cx + s * 0.39, cy - s * 0.27), fill=(*TEAL, alpha), width=max(3, int(8 * scale)))
    base.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.3)))


def draw_play_button(base: Image.Image, x: int, y: int) -> None:
    d = ImageDraw.Draw(base)
    d.rounded_rectangle((x, y, x + 310, y + 66), radius=33, fill=(34, 27, 16), outline=GOLD, width=2)
    d.polygon([(x + 28, y + 18), (x + 28, y + 48), (x + 54, y + 33)], fill=TEAL)
    d.text((x + 74, y + 20), "Get it on Google Play", font=FONT_SMALL, fill=TEXT)


def draw_frame(i: int) -> Image.Image:
    t = i / FPS
    frame = BASE_BG.convert("RGBA")
    if t < 5:
        draw_desk_background(frame, t)
    else:
        draw_city_background(frame, t)
    glow(frame, (WIDTH - 80, 150), 300, GOLD, 70)
    glow(frame, (95, HEIGHT - 210), 310, TEAL, 62)
    draw = ImageDraw.Draw(frame)

    if t < 5:
        p = t / 5
        draw_neon_lines(frame, p, intensity=1.2)
        if 0.65 < t < 3.0:
            jitter = int(math.sin(t * 42) * 5)
            text_center(draw, 245 + jitter, "BUSINESS CHAOS?", FONT_BLACK, GOLD)
        if t >= 3.0:
            caption_p = ease_in_out((t - 3.0) / 2.0)
            title_fill = (*GOLD, int(210 + caption_p * 45))
            body_fill = (*TEXT, int(185 + caption_p * 55))
            text_center(draw, 228, "Profit Tracker", FONT_HEAD, title_fill)
            text_center(draw, 286, "Track your expenses and income", FONT_BODY, body_fill)
            text_center(draw, 324, "across your working projects.", FONT_BODY, body_fill)
        else:
            text_center(draw, 1128, "Running a business shouldn't feel like guessing.", FONT_BODY, (*MUTED, 225))

    elif t < 12:
        p = ease_out_cubic((t - 5) / 7)
        draw_neon_lines(frame, p, intensity=max(0.15, 1 - p))
        cx = int(lerp(WIDTH + 120, WIDTH // 2, p))
        cy = int(lerp(750, 690, p))
        h = int(lerp(590, 790, p))
        draw_phone(frame, SCREENS["dashboard"], cx, cy, h, angle=lerp(-18, -3, p))
        draw_revenue_graph(frame, 235, 780, 280, 100, p)
        text_center(draw, 118, "CLARITY IN ONE TAP.", FONT_HEAD, GOLD)
        value = 294.3 * p
        text_center(draw, 995, f"₪{value:0.1f}K", FONT_BLACK, TEXT)
        text_center(draw, 1100, "Your financial pulse, right in your pocket.", FONT_BODY, MUTED)

    elif t < 18:
        p = ease_in_out((t - 12) / 6)
        transition = ease_in_out(min(1.0, (t - 12) / 1.2))
        if transition < 1.0:
            draw_phone(
                frame,
                SCREENS["dashboard"],
                int(lerp(WIDTH // 2, 200, transition)),
                int(lerp(690, 650, transition)),
                int(lerp(790, 540, transition)),
                angle=lerp(-3, -12, transition),
            )
        draw_phone(
            frame,
            SCREENS["cost"],
            int(lerp(WIDTH - 10, 250, transition)),
            int(lerp(760, 690, transition)),
            int(lerp(540, 760, transition)),
            angle=lerp(12, -7, transition),
        )
        draw_ring(frame, 535, 595, 102, max(0.04, p))
        text_center(draw, 112, "KNOW YOUR MARGINS.", FONT_HEAD, GOLD)
        draw.text((482, 760), "Labor", font=FONT_SMALL, fill=VIOLET)
        draw.text((482, 804), "Overhead", font=FONT_SMALL, fill=BLUE)
        draw.text((482, 848), "Profit", font=FONT_SMALL, fill=TEAL)
        text_center(draw, 1132, "Split labor, overhead, fixed costs, and profit instantly.", FONT_BODY, MUTED)

    elif t < 22:
        p = ease_in_out((t - 18) / 4)
        transition = ease_in_out(min(1.0, (t - 18) / 1.35))
        if transition < 1.0:
            draw_phone(
                frame,
                SCREENS["projects"],
                int(lerp(WIDTH // 2, 210, transition)),
                int(lerp(705, 660, transition)),
                int(lerp(760, 520, transition)),
                angle=lerp(12, -14, transition),
            )
        draw_phone(
            frame,
            SCREENS["safety"],
            int(lerp(WIDTH - 20, WIDTH // 2, transition)),
            int(lerp(760, 705, transition)),
            int(lerp(520, 760, transition)),
            angle=lerp(12, -10, transition),
        )
        draw_shield(frame, 548, 555, 0.75 + p * 0.28, int(220 * (1 - abs(p - 0.5))))
        text_center(draw, 96, "100% LOCAL.", FONT_MED, GOLD)
        text_center(draw, 140, "0% CLOUD FEES.", FONT_MED, GOLD)
        text_center(draw, 1120, "No internet needed. No monthly subscriptions.", FONT_BODY, MUTED)
        text_center(draw, 1160, "Your data stays yours.", FONT_BODY, MUTED)

    else:
        p = ease_out_cubic((t - 22) / 3)
        transition = ease_in_out(min(1.0, (t - 22) / 1.0))
        if transition < 1.0:
            draw_phone(
                frame,
                SCREENS["safety"],
                int(lerp(WIDTH // 2, WIDTH - 140, transition)),
                int(lerp(705, 650, transition)),
                int(lerp(760, 500, transition)),
                angle=lerp(-10, 12, transition),
            )
        draw_phone(
            frame,
            SCREENS["dashboard"],
            int(lerp(WIDTH - 20, WIDTH // 2, transition)),
            int(lerp(760, 645, transition)),
            int(lerp(500, 720, transition)),
            angle=lerp(10, 0, transition),
        )
        glow(frame, (WIDTH // 2, 610), int(280 + p * 80), GOLD, int(90 + p * 60))
        text_center(draw, 118, "TAKE CONTROL.", FONT_BLACK, GOLD)
        draw_play_button(frame, 205, 1116)
        text_center(draw, 1068, "Download now and own your numbers.", FONT_BODY, MUTED)

    vignette = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vignette)
    vd.rectangle((0, 0, WIDTH, 92), fill=(0, 0, 0, 120))
    vd.rectangle((0, HEIGHT - 120, WIDTH, HEIGHT), fill=(0, 0, 0, 132))
    frame.alpha_composite(vignette)
    return frame.convert("RGB")


def ffmpeg_path() -> str:
    names = [
        ROOT / "node_modules" / "ffmpeg-static" / "ffmpeg.exe",
        ROOT / "node_modules" / "ffmpeg-static" / "ffmpeg",
    ]
    for name in names:
        if name.exists():
            return str(name)
    return "ffmpeg"


def render() -> None:
    output = OUT_DIR / "profit-tracker-financial-pulse.mp4"
    cmd = [
        ffmpeg_path(),
        "-y",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{WIDTH}x{HEIGHT}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-an",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(output),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(TOTAL_FRAMES):
        if i % FPS == 0:
            print(f"Rendering {i // FPS:02d}s / {DURATION}s")
        frame = draw_frame(i)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    code = proc.wait()
    if code != 0:
        raise RuntimeError(f"ffmpeg exited with code {code}")
    print(f"Rendered {output}")


if __name__ == "__main__":
    render()
