#!/usr/bin/env python3
"""Dessine les images de la fiche du Connect IQ Store.

    python tools/render_store.py

écrit dans store/ :

    icone.png           500 x 500, l'icône de la fiche
    en-tete.png         1440 x 720, l'image d'en-tête (« hero image »)
    capture-veille.png  416 x 416, le cadran en veille

Le cadran y est redessiné trois fois plus grand que sur la montre : le fond et les
aiguilles viennent de render_assets.py, et ce fichier rejoue ce que source/Face.mc
dessine par-dessus (arc de batterie, chiffres, date, veille). Si Face.mc change,
ce fichier doit suivre.

Les tailles sont celles que demande Garmin :
https://developer.garmin.com/brand-guidelines/connect-iq
"""

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import render_assets as ra

S = ra.S
N = ra.N
CENTER = 208
STORE = os.path.join(ra.ROOT, "store")

REGULAR = "Roboto-Regular.ttf"
BOLD = "RobotoCondensed-Bold.ttf"


def color(value):
    return np.array([value >> 16 & 255, value >> 8 & 255, value & 255], np.float32) / 255


# Les couleurs de source/Face.mc.
C_WHITE = color(0xFFFFFF)
C_LABEL = color(0xB4B4B4)
C_CYAN = color(0x38E1F2)
C_AMBER = color(0xF7B733)
C_SALMON = color(0xF47C7C)
C_GREEN = color(0x8DF07A)
C_BATTERY = color(0x00EEFF)
C_BATTERY_TRACK = color(0x0A3238)
C_SLEEP = color(0x9A9A9A)

# Ce que montre le cadran sur les images : les valeurs de store/dial-craft-capture.png.
BATTERY = 92
DISTANCE, CALORIES = "8.320", "2.480"
HEART, STRESS, TEMPERATURE = "72", "36", "14°C"
DAY, NUMBER = "MER ", "10"
HOUR, MINUTE, SECOND = 10, 10, 37


# --- Le cadran réveillé ---

def polar(cx, cy, distance, angle):
    """Comme Dial.polar : le point à `distance` de (cx, cy), arrondi au point d'écran."""
    return cx + round(distance * math.sin(angle)), cy - round(distance * math.cos(angle))


def width(label, face, size):
    return ra.font(face, size).getlength(label) / S


def write(img, label, face, size, x, y, tint, anchor="mm"):
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).text((x * S, y * S), label, font=ra.font(face, size), fill=255, anchor=anchor)
    ra.over(img, tint, np.asarray(mask, np.float32) / 255)


def battery_arc(img, opening, tint):
    """Les `opening` premiers degrés de l'arc de batterie, bouts arrondis."""
    start, stop = math.radians(-27), math.radians(-27 + opening)
    band = np.abs(ra.R - 189) - 3
    side = ra.R * (np.abs(ra.TH - (start + stop) / 2) - (stop - start) / 2)
    ra.over(img, tint, ra.aa(np.maximum(band, side)))
    for angle in (start, stop):
        px, py = polar(CENTER, CENTER, 189, angle)
        ra.over(img, tint, ra.aa(np.hypot(ra.X - px, ra.Y - py) - 3))


def battery(img):
    battery_arc(img, 54, C_BATTERY_TRACK)
    battery_arc(img, round(BATTERY / 100 * 54), C_BATTERY)

    # Une petite pile au trait, puis le pourcentage ; les deux centrés ensemble.
    label = f"{BATTERY}%"
    x = CENTER - (17 + 3 + 6 + int(width(label, REGULAR, 19))) // 2
    body = ra.sd_box(x + 8.5, 42.5, 8.5, 5.5, 3)[0]
    ra.over(img, C_BATTERY, ra.aa(body) * (1 - ra.aa(body + 2)))
    ra.over(img, C_BATTERY, ra.aa(ra.sd_box(x + 19, 42.5, 1, 2.5, 0)[0]))
    write(img, label, REGULAR, 19, x + 26, 42, C_BATTERY, "lm")


def measures(img):
    write(img, DISTANCE, REGULAR, 26, 103, 209, C_CYAN)
    write(img, "km", REGULAR, 16, 103, 231, C_LABEL)
    write(img, CALORIES, REGULAR, 26, 314, 209, C_AMBER)
    write(img, "kcal", REGULAR, 16, 314, 231, C_LABEL)
    write(img, HEART, REGULAR, 24, 125, 295, C_SALMON)
    write(img, "bpm", REGULAR, 15, 125, 313, C_LABEL)
    write(img, STRESS, REGULAR, 24, 209, 295, C_CYAN)
    write(img, "stress", REGULAR, 15, 209, 313, C_LABEL)
    write(img, TEMPERATURE, REGULAR, 24, 294, 295, C_GREEN)


def date(img):
    day_width = int(width(DAY, REGULAR, 19))
    x = CENTER - (day_width + int(width(NUMBER, BOLD, 21))) // 2
    write(img, DAY, REGULAR, 19, x, 350, C_WHITE, "lm")
    write(img, NUMBER, BOLD, 21, x + day_width, 350, C_WHITE, "lm")


def hands(scene):
    """Pose les quatre images des aiguilles, trois fois plus grandes, à l'heure choisie."""
    sprites = {}
    save = ra.Sprite.save
    ra.Sprite.save = lambda sprite, name: sprites.__setitem__(name, sprite.image(S))
    try:
        ra.hands()
    finally:
        ra.Sprite.save = save
    angles = (
        ("hand_hour.png", (HOUR % 12 * 60 + MINUTE) / 2),
        ("hand_minute.png", (MINUTE * 60 + SECOND) / 10),
        ("hand_second.png", SECOND * 6),
        ("hand_cap.png", 0),
    )
    for name, degrees in angles:
        sprite = sprites[name].rotate(-degrees, Image.BICUBIC, expand=True)
        scene.alpha_composite(sprite, ((N - sprite.width) // 2, (N - sprite.height) // 2))


def disc(img):
    """L'image ronde du cadran : transparente hors de l'écran."""
    alpha = ra.aa(ra.R - (ra.C - 0.4))
    rgba = np.dstack([np.clip(img, 0, 1), alpha])
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")


def awake():
    img = ra.background()
    battery(img)
    measures(img)
    date(img)
    scene = disc(img)
    hands(scene)
    return scene


# --- Le cadran en veille ---

def stroke(img, a, b):
    """Un trait gris de 2 points de a à b."""
    ax, ay = a
    bx, by = b
    ux, uy = bx - ax, by - ay
    t = np.clip(((ra.X - ax) * ux + (ra.Y - ay) * uy) / max(ux * ux + uy * uy, 1e-6), 0, 1)
    ra.over(img, C_SLEEP, ra.aa(np.hypot(ra.X - ax - t * ux, ra.Y - ay - t * uy) - 1))


def sleep_hand(img, cx, cy, angle, bar, length):
    half = 5
    stroke(img, polar(cx, cy, 9, angle), polar(cx, cy, bar, angle))
    tip = polar(cx, cy, length - half, angle)
    base = polar(cx, cy, bar + half, angle)
    points = [polar(tip[0], tip[1], half, angle + (i - 2) * math.pi / 4) for i in range(5)]
    points += [polar(base[0], base[1], half, angle + (i + 2) * math.pi / 4) for i in range(5)]
    for i, point in enumerate(points):
        stroke(img, point, points[(i + 1) % len(points)])


def asleep():
    """Comme FaceView.drawSleep : douze repères et deux aiguilles au trait, décalés selon la minute."""
    img = np.zeros((N, N, 3), np.float32)
    cx = CENTER + (MINUTE % 3 - 1) * 6
    cy = CENTER + (MINUTE // 3 % 3 - 1) * 6
    for i in range(12):
        angle = i * math.pi / 6
        stroke(img, polar(cx, cy, 170, angle), polar(cx, cy, 192, angle))
    sleep_hand(img, cx, cy, (HOUR % 12 * 60 + MINUTE) * math.pi / 360, 53, 98)
    sleep_hand(img, cx, cy, MINUTE * math.pi / 30, 63, 152)
    ra.over(img, C_SLEEP, ra.aa(np.abs(np.hypot(ra.X - cx, ra.Y - cy) - 8) - 1))
    return disc(img)


# --- Les images de la fiche ---

def flat(scene, side):
    """Le cadran sur fond noir, à `side` points de côté : une capture d'écran."""
    black = Image.new("RGBA", scene.size, (0, 0, 0, 255))
    black.alpha_composite(scene)
    return black.convert("RGB").resize((side, side), Image.LANCZOS)


def icon(scene):
    """Le cadran sur un fond uni : Garmin refuse les fonds noirs ou transparents, et demande 10 points de marge."""
    side, margin = 500, 10
    tile = Image.new("RGBA", (side, side), (20, 62, 72, 255))
    face = scene.resize((side - 2 * margin, side - 2 * margin), Image.LANCZOS)
    tile.alpha_composite(face, (margin, margin))
    return tile.convert("RGB")


def spaced(draw, label, font, cx, y, tracking, fill):
    """Un texte centré en cx, avec `tracking` points entre les lettres."""
    widths = [font.getlength(ch) for ch in label]
    x = cx - (sum(widths) + tracking * (len(label) - 1)) / 2
    for ch, w in zip(label, widths):
        draw.text((x, y), ch, font=font, fill=fill, anchor="lm")
        x += w + tracking


def pictogram(paths, tint, size, dots=()):
    """Un pictogramme du cadran, seul, dans un carré de `size` points."""
    mask = ra.icon(paths, (CENTER, CENTER), size / S, width=1.7 * size / S / 24, dots=dots)
    half = size // 2
    crop = mask[N // 2 - half:N // 2 + half, N // 2 - half:N // 2 + half]
    rgba = np.dstack([np.broadcast_to(tint, crop.shape + (3,)), crop])
    return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")


def hero(scene):
    """L'image d'en-tête : le cadran à gauche, sa signature à droite. Sans phrase, donc sans traduction."""
    k = 2  # suréchantillonnage
    w, h = 1440 * k, 720 * k
    watch_x, watch_y, watch = 400 * k, 360 * k, 610 * k
    title_x = 1020 * k

    # Un fond presque noir, avec une lueur froide derrière la montre.
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    glow = np.exp(-(((xx - watch_x) / (430 * k)) ** 2 + ((yy - watch_y) / (430 * k)) ** 2))
    back = np.array([6, 8, 10], np.float32) + glow[..., None] * np.array([10, 40, 46], np.float32)
    canvas = Image.fromarray(np.clip(back + 0.5, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # L'ombre de la montre, puis la montre.
    shade = Image.new("L", (w, h), 0)
    r = watch // 2 + 6 * k
    ImageDraw.Draw(shade).ellipse([watch_x - r, watch_y - r + 14 * k, watch_x + r, watch_y + r + 14 * k], fill=210)
    canvas.paste((0, 0, 0, 255), (0, 0), shade.filter(ImageFilter.GaussianBlur(22 * k)))
    face = scene.resize((watch, watch), Image.LANCZOS)
    canvas.alpha_composite(face, (watch_x - watch // 2, watch_y - watch // 2))

    # La signature du cadran, en grand.
    draw = ImageDraw.Draw(canvas)
    def font(face_name, size):
        return ra.ImageFont.truetype(os.path.join(ra.FONTS, face_name), size * k)
    top = 208 * k
    draw.polygon([(title_x, top), (title_x + 17 * k, top + 29 * k), (title_x, top + 21 * k), (title_x - 17 * k, top + 29 * k)], fill="white")
    spaced(draw, "DIALCRAFT", font("Roboto-Regular.ttf", 34), title_x, 290 * k, 15 * k, (235, 238, 240))
    spaced(draw, "BLACK MATTER", font("Roboto-Medium.ttf", 70), title_x, 362 * k, 5 * k, "white")
    draw.rounded_rectangle([title_x - 40 * k, 424 * k, title_x + 40 * k, 428 * k], radius=2 * k, fill=(255, 18, 32))

    # Les cinq mesures, chacune dans sa couleur.
    pictograms = (
        (ra.shoe(), C_CYAN, ()),
        (ra.flame(), C_AMBER, ()),
        (ra.heart(), C_SALMON, ()),
        (ra.person(), C_CYAN, ()),
        (ra.thermometer(), C_GREEN, ((12, 17.2, 1.5),)),
    )
    size, gap = 46 * k, 84 * k
    for i, (paths, tint, dots) in enumerate(pictograms):
        picture = pictogram(paths, tint, size, dots)
        canvas.alpha_composite(picture, (int(title_x + (i - 2) * gap - size / 2), 486 * k - size // 2))

    return canvas.convert("RGB").resize((1440, 720), Image.LANCZOS)


def main():
    os.makedirs(STORE, exist_ok=True)
    scene = awake()
    icon(scene).save(os.path.join(STORE, "icone.png"), optimize=True)
    hero(scene).save(os.path.join(STORE, "en-tete.png"), optimize=True)
    flat(asleep(), ra.W).save(os.path.join(STORE, "capture-veille.png"), optimize=True)
    for name in ("icone.png", "en-tete.png", "capture-veille.png"):
        path = os.path.join(STORE, name)
        print(f"{name} : {Image.open(path).size}, {os.path.getsize(path) // 1024} Ko")


if __name__ == "__main__":
    main()
