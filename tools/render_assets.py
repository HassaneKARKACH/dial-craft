#!/usr/bin/env python3
"""Dessine les images du cadran Black Matter : le fond et les aiguilles.

    python tools/render_assets.py            écrit les images dans resources/drawables
    python tools/render_assets.py --preview  écrit en plus bin/preview.png, fond et aiguilles assemblés

Tout est calculé, rien n'est retouché à la main : pour changer une forme ou une couleur,
on modifie ce fichier et on le relance. Il faut numpy et Pillow, et les polices du SDK
Connect IQ (installées par le SDK Manager avec l'appareil).

Le fond porte ce qui ne bouge pas : le jonc, les index, la signature, les pictogrammes et
les filets. Les chiffres, l'arc de batterie et la date sont dessinés par la montre.

Les positions sont celles de l'écran de la montre, 416 x 416 points, centre en (208, 208).
Celles que le code du cadran reprend sont rappelées en tête de source/Face.mc : les deux
fichiers doivent rester d'accord.

Les aiguilles pointent vers midi et leur axe est au centre exact de l'image, ce qui évite
au cadran de connaître leurs dimensions pour les faire tourner.
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W = 416  # côté de l'écran
S = 3  # suréchantillonnage du fond
N = W * S
C = W / 2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "resources", "drawables")
FONTS = os.path.join(os.environ.get("APPDATA", ""), "Garmin", "ConnectIQ", "Fonts")

# Repères partagés avec source/Face.mc.
TOP_LEFT = (103, 184)  # pictogramme de la distance
TOP_RIGHT = (314, 184)  # calories
BOTTOM = ((125, 274), (209, 274), (294, 274))  # cardio, stress, température
TOP_RULES = (152, 264, 193, 232)  # les deux filets du haut : x, x, de y à y
BOTTOM_RULES = (166, 253, 276, 314)

WHITE = np.array([1.00, 1.00, 1.00], np.float32)
STEEL = np.array([0.86, 0.88, 0.90], np.float32)
CYAN = np.array([0.22, 0.88, 0.95], np.float32)
AMBER = np.array([0.97, 0.72, 0.20], np.float32)
SALMON = np.array([0.96, 0.49, 0.49], np.float32)
GREEN = np.array([0.55, 0.94, 0.48], np.float32)
RED = np.array([1.00, 0.07, 0.13], np.float32)

Y, X = np.mgrid[0:N, 0:N].astype(np.float32)
X = (X + 0.5) / S
Y = (Y + 0.5) / S
DX = X - C
DY = Y - C
R = np.hypot(DX, DY)
TH = np.arctan2(DX, -DY)  # angle depuis midi, dans le sens des aiguilles


# --- Outils ---

def aa(sdf):
    """Masque lissé d'une forme donnée par sa distance signée (négative à l'intérieur)."""
    return np.clip(0.5 - sdf * S, 0.0, 1.0)


def over(img, color, alpha):
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    img *= 1 - a
    img += np.asarray(color, np.float32) * a


def blur(a, radius, scale):
    """Flou gaussien de `radius` points, en deux passes."""
    sigma = radius * scale
    reach = max(1, int(math.ceil(3 * sigma)))
    kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2).astype(np.float32)
    kernel /= kernel.sum()
    out = np.asarray(a, np.float32)
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (reach, reach)
        wide = np.pad(out, pad, mode="edge")
        size = out.shape[axis]
        acc = np.zeros_like(out)
        for i, k in enumerate(kernel):
            acc += k * (wide[i:i + size] if axis == 0 else wide[:, i:i + size])
        out = acc
    return out


def sd_box(cx, cy, hw, hh, radius, angle=0.0):
    """Rectangle arrondi tourné de `angle` depuis midi. Renvoie aussi sa coordonnée dans l'axe."""
    c, s = math.cos(angle), math.sin(angle)
    px, py = X - cx, Y - cy
    u = px * c + py * s  # en travers
    v = px * s - py * c  # dans l'axe
    qx = np.abs(u) - hw + radius
    qy = np.abs(v) - hh + radius
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius, v


def font(name, size):
    path = os.path.join(FONTS, name)
    if not os.path.isfile(path):
        sys.exit(f"Police introuvable : {path}. Installer l'appareil fr265 avec le SDK Manager.")
    return ImageFont.truetype(path, int(round(size * S)))


def text_mask(label, face, size, cx, cy, tracking=0.0, bold=0.0):
    """Un texte centré en (cx, cy), avec `tracking` points entre les lettres et `bold` points de graisse en plus."""
    f = font(face, size)
    widths = [f.getlength(ch) for ch in label]
    total = sum(widths) + tracking * S * (len(label) - 1)
    im = Image.new("L", (N, N), 0)
    d = ImageDraw.Draw(im)
    x = cx * S - total / 2
    for ch, w in zip(label, widths):
        d.text((x, cy * S), ch, font=f, fill=255, anchor="lm", stroke_width=int(round(bold * S)), stroke_fill=255)
        x += w + tracking * S
    return np.asarray(im, np.float32) / 255


# --- Les pictogrammes : des tracés au trait dans une grille de 24 ---

def cubic(p0, c1, c2, p1, steps=18):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3
        pts.append((a * p0[0] + b * c1[0] + c * c2[0] + d * p1[0], a * p0[1] + b * c1[1] + c * c2[1] + d * p1[1]))
    return pts


def arc(cx, cy, r, start, stop, steps=24):
    """Un arc de cercle, angles en degrés depuis l'axe x, vers le bas quand ils croissent."""
    return [(cx + r * math.cos(math.radians(start + (stop - start) * i / steps)),
             cy + r * math.sin(math.radians(start + (stop - start) * i / steps))) for i in range(steps + 1)]


def turn(paths, degrees):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [[(12 + (x - 12) * c - (y - 12) * s, 12 + (x - 12) * s + (y - 12) * c) for x, y in pts] for pts in paths]


def icon(paths, center, size, width=1.7, dots=()):
    """Trace `paths` (grille de 24) dans un carré de `size` points centré en `center`, trait de `width` points."""
    k = 4
    n = int(round(size * S * k))
    unit = n / 24
    w = width * S * k
    im = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(im)
    for pts in paths:
        scaled = [(x * unit, y * unit) for x, y in pts]
        d.line(scaled, fill=255, width=int(round(w)), joint="curve")
        for x, y in scaled:
            d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=255)
    for x, y, r in dots:
        d.ellipse([(x - r) * unit, (y - r) * unit, (x + r) * unit, (y + r) * unit], fill=255)
    side = int(round(size * S))
    im = im.resize((side, side), Image.LANCZOS)
    full = Image.new("L", (N, N), 0)
    full.paste(im, (int(round(center[0] * S - side / 2)), int(round(center[1] * S - side / 2))))
    return np.asarray(full, np.float32) / 255


def shoe():
    """Une basket vue de profil, pointe à gauche, talon relevé."""
    upper = ([(21.5, 18.0), (21.5, 10.5)]
             + cubic((21.5, 10.5), (21.6, 9.4), (21.6, 8.6), (21.2, 8.0))
             + cubic((21.2, 8.0), (20.2, 9.6), (17.6, 10.4), (15.2, 7.6))
             + [(7.6, 12.6)]
             + cubic((7.6, 12.6), (5.2, 13.0), (2.5, 13.4), (2.5, 16.0))
             + [(2.5, 18.0), (21.5, 18.0)])
    sole = [(2.6, 15.8), (21.5, 15.8)]
    laces = []
    for t in (0.22, 0.50, 0.78):
        x, y = 14.4 + (8.6 - 14.4) * t, 8.2 + (12.0 - 8.2) * t
        laces.append([(x, y), (x + 1.25, y + 1.95)])
    return turn([upper, sole] + laces, -20)


def flame():
    outer = (cubic((12.0, 21.5), (7.6, 21.5), (5.0, 18.6), (5.0, 15.0))
             + cubic((5.0, 15.0), (5.0, 10.5), (10.6, 8.4), (11.4, 2.5))
             + cubic((11.4, 2.5), (13.0, 6.0), (19.0, 9.5), (19.0, 15.0))
             + cubic((19.0, 15.0), (19.0, 18.6), (16.4, 21.5), (12.0, 21.5)))
    inner = (cubic((12.0, 21.5), (10.0, 21.5), (9.0, 19.9), (9.5, 18.2))
             + cubic((9.5, 18.2), (10.1, 16.4), (11.8, 15.6), (12.2, 13.4))
             + cubic((12.2, 13.4), (13.2, 15.2), (15.0, 16.6), (15.0, 18.6))
             + cubic((15.0, 18.6), (15.0, 20.3), (13.8, 21.5), (12.0, 21.5)))
    return [outer, inner]


def heart():
    pts = []
    for i in range(97):
        t = 2 * math.pi * i / 96
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((12 + x * 0.56, 11.2 - y * 0.56))
    return [pts]


def person():
    head = arc(12, 7.2, 3.7, 0, 360, 36)
    bust = arc(9.6, 19.0, 5.0, 180, 270, 12) + arc(14.4, 19.0, 5.0, 270, 360, 12) + [(19.4, 20.8), (4.6, 20.8), (4.6, 19.0)]
    return [head, bust]


def thermometer():
    tube = ([(9.6, 14.1), (9.6, 5.4)] + arc(12, 5.4, 2.4, 180, 360, 12) + [(14.4, 14.1)]
            + arc(12, 17.2, 3.9, -52, 232, 30))
    return [tube, [(12, 9.6), (12, 16.6)]]


# --- Le fond ---

def background():
    img = np.zeros((N, N, 3), np.float32)

    # Le jonc d'acier au bord de l'écran : brossé, bombé, plus clair à gauche et à droite.
    ring = aa(np.abs(R - 205.0) - 2.6)
    lobes = (0.5 + 0.5 * np.cos(2 * (TH - 1.35))) ** 2
    dome = 1 - 0.55 * np.clip(np.abs(R - 205.0) / 2.6, 0, 1) ** 2
    over(img, STEEL * ((0.22 + 0.62 * lobes) * dome)[..., None], ring)

    # Onze index : l'arc de batterie prend la place de celui de midi.
    for k in range(1, 12):
        angle = k * math.pi / 6
        hw = 1.8 if k % 3 == 0 else 1.3
        sdf, v = sd_box(C + 180.3 * math.sin(angle), C - 180.3 * math.cos(angle), hw, 12.3, hw, angle)
        over(img, WHITE * (0.90 + 0.10 * np.clip(v / 12.3, -1, 1))[..., None], aa(sdf))

    # La signature : une flèche, trois lignes, un trait rouge.
    arrow = Image.new("L", (N, N), 0)
    ImageDraw.Draw(arrow).polygon([(x * S, y * S) for x, y in ((208, 66.5), (215.6, 79.2), (208, 75.6), (200.4, 79.2))], fill=255)
    over(img, WHITE, blur(np.asarray(arrow, np.float32) / 255, 0.25, S))
    over(img, WHITE, text_mask("BYTE DATE", "Roboto-Medium.ttf", 16.5, 208, 90, tracking=0.5, bold=0.3))
    over(img, WHITE * 0.96, text_mask("DIALCRAFT", "Roboto-Regular.ttf", 12.5, 208, 109, tracking=3.9))
    over(img, WHITE * 0.90, text_mask("BLACK MATTER", "Roboto-Regular.ttf", 8.8, 208, 128, tracking=2.0))
    over(img, RED, aa(sd_box(208, 141.5, 14, 0.75, 0.75)[0]))

    # Les pictogrammes des cinq mesures et les filets qui les séparent.
    over(img, CYAN, icon(shoe(), TOP_LEFT, 27))
    over(img, AMBER, icon(flame(), TOP_RIGHT, 24))
    over(img, SALMON, icon(heart(), BOTTOM[0], 20))
    over(img, CYAN, icon(person(), BOTTOM[1], 20))
    over(img, GREEN, icon(thermometer(), BOTTOM[2], 22, dots=((12, 17.2, 1.5),)))
    for x1, x2, y1, y2 in (TOP_RULES, BOTTOM_RULES):
        for x in (x1, x2):
            over(img, WHITE * 0.40, aa(np.maximum(np.abs(X - x) - 0.5, np.abs(Y - (y1 + y2) / 2) - (y2 - y1) / 2)))

    img *= aa(R - (C - 0.4))[..., None]
    return img


# --- Les aiguilles ---

K = 6  # suréchantillonnage des aiguilles


class Sprite:
    """Une petite image dont le centre est l'axe de l'aiguille. Les coordonnées partent de cet axe."""

    def __init__(self, half_w, half_h):
        self.w, self.h = 2 * half_w, 2 * half_h
        self.rgb = np.zeros((self.h * K, self.w * K, 3), np.float32)  # couleurs déjà multipliées par l'alpha
        self.alpha = np.zeros((self.h * K, self.w * K), np.float32)
        yy, xx = np.mgrid[0:self.h * K, 0:self.w * K].astype(np.float32)
        self.x = (xx + 0.5) / K - half_w
        self.y = (yy + 0.5) / K - half_h

    def capsule(self, y0, y1, radius):
        """Distance signée à une gélule posée sur l'axe, de y0 à y1 (vers le haut : y négatif)."""
        return np.hypot(self.x, self.y - np.clip(self.y, y0, y1)) - radius

    def edge(self, sdf):
        return np.clip(0.5 - sdf * K, 0.0, 1.0)

    def paint(self, color, alpha):
        a = np.clip(alpha, 0, 1)
        self.rgb = self.rgb * (1 - a[..., None]) + np.asarray(color, np.float32) * a[..., None]
        self.alpha = self.alpha * (1 - a) + a

    def halo(self, solid):
        """Un liseré sombre : l'aiguille reste lisible quand elle passe sur un chiffre."""
        self.alpha = np.maximum(self.alpha, blur(solid, 1.5, K) * 0.6)

    def image(self, scale=1):
        """L'aiguille en image, `scale` fois plus grande que sur la montre."""
        size = (self.w * scale, self.h * scale)
        alpha = np.asarray(Image.fromarray(self.alpha, mode="F").resize(size, Image.LANCZOS), np.float32)
        channels = []
        for i in range(3):
            c = np.asarray(Image.fromarray(np.ascontiguousarray(self.rgb[..., i]), mode="F").resize(size, Image.LANCZOS), np.float32)
            channels.append(np.clip(c / np.maximum(alpha, 1e-4), 0, 1))
        rgba = np.dstack(channels + [np.clip(alpha, 0, 1)])
        return Image.fromarray((rgba * 255 + 0.5).astype(np.uint8), "RGBA")

    def save(self, name):
        self.image().save(os.path.join(OUT, name))


def blade(name, bar, length):
    """Une aiguille évidée : une tige pleine jusqu'à `bar`, puis une gélule au trait jusqu'à `length`."""
    radius, line = 4.85, 1.75
    sprite = Sprite(8, length + 6)
    stem = sprite.capsule(-(bar + 2.5), -5.0, 2.4)
    loop = sprite.capsule(-(length - radius), -(bar + radius), radius)
    outline = sprite.edge(loop) * (1 - sprite.edge(loop + line))
    sprite.halo(np.maximum(sprite.edge(stem), outline))
    sprite.paint(STEEL * (0.70 + 0.40 * np.clip(-sprite.y / bar, 0, 1))[..., None], sprite.edge(stem))
    sprite.paint(WHITE, outline)
    sprite.save(name + ".png")


def second_hand():
    """La trotteuse : un fil rouge et un talon plus épais."""
    sprite = Sprite(6, 192)
    solid = np.maximum(sprite.edge(sprite.capsule(-187.0, 14.0, 1.05)), sprite.edge(sprite.capsule(11.0, 36.0, 2.05)))
    sprite.halo(solid)
    sprite.paint(RED, solid)
    sprite.save("hand_second.png")


def cap():
    """Le canon : un anneau clair autour d'un centre noir, posé sur les trois aiguilles."""
    sprite = Sprite(12, 12)
    d = np.hypot(sprite.x, sprite.y)
    sprite.paint([0, 0, 0], sprite.edge(d - 9.3))
    sprite.paint(WHITE, sprite.edge(d - 9.3) * (1 - sprite.edge(d - 7.6)))
    sprite.save("hand_cap.png")


def hands():
    blade("hand_hour", bar=53, length=98)
    blade("hand_minute", bar=63, length=152)
    second_hand()
    cap()


# --- Assemblage ---

def preview():
    """Le fond et les aiguilles à 10 h 10 min 37 s, pour juger du rendu sans simulateur."""
    scene = Image.open(os.path.join(OUT, "background.png")).convert("RGBA")
    for name, degrees in (("hand_hour", 305.0), ("hand_minute", 63.7), ("hand_second", 222.0), ("hand_cap", 0.0)):
        sprite = Image.open(os.path.join(OUT, name + ".png")).rotate(-degrees, Image.BICUBIC, expand=True)
        scene.alpha_composite(sprite, (int(C - sprite.width / 2), int(C - sprite.height / 2)))
    os.makedirs(os.path.join(ROOT, "bin"), exist_ok=True)
    scene.save(os.path.join(ROOT, "bin", "preview.png"))


def main():
    os.makedirs(OUT, exist_ok=True)
    img = np.clip(background(), 0, 1)
    full = Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB")
    full.resize((W, W), Image.LANCZOS).save(os.path.join(OUT, "background.png"))
    hands()
    if "--preview" in sys.argv:
        preview()


if __name__ == "__main__":
    main()
