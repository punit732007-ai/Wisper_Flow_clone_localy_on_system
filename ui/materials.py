"""Small cached HUD surfaces shared by the live widget and theme gallery."""
import ctypes
from functools import lru_cache
import sys

import numpy as np
from PIL import Image, ImageColor, ImageDraw


GLASS = {"liquid_glass", "glassmorphism"}
BLOCKS = {"brutalism", "neo_brutalism", "bauhaus", "swiss_design", "pixel_art_8bit",
          "industrial", "glitch_core", "acid_graphics"}
NEON = {"vaporwave", "cyberpunk", "synthwave_outrun", "glitch_core", "retro_futurism"}
ORNAMENT = {"art_deco", "art_nouveau", "victorian", "steampunk", "dark_academia", "cottagecore"}


def window_shape(root, cfg, glass, opacity, key_color):
    """Use a rounded native region for translucent glass. Never combine Tk opacity and color keying."""
    if sys.platform != "win32":
        return False
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    hwnd = ctypes.c_void_p(user.GetParent(root.winfo_id()))
    if glass:
        gdi.CreateRoundRectRgn.restype = ctypes.c_void_p
        diameter = 2 * cfg["radius"]
        region = ctypes.c_void_p(gdi.CreateRoundRectRgn(
            1, 1, cfg["width"], cfg["height"], diameter, diameter))
        if region and user.SetWindowRgn(hwnd, region, True):
            root.wm_attributes("-transparentcolor", "")
            root.wm_attributes("-alpha", opacity)
            return True
        if region:
            gdi.DeleteObject(region)
    root.wm_attributes("-alpha", 1.0)
    root.wm_attributes("-transparentcolor", key_color)
    user.SetWindowRgn(hwnd, None, True)
    return False


def surface(key, theme, cfg, state):
    box = tuple(cfg["badge_" + a] for a in ("x1", "y1", "x2", "y2", "r"))
    return _render(key, cfg["width"], cfg["height"], cfg["radius"], box,
                   state["bg"], state["border"], state["dot_color"],
                   theme["accent"], theme["hud_badge_bg"], theme["border"])


def _rgb(color):
    return np.array(ImageColor.getrgb(color), dtype=np.float32)


def _mix(a, b, weight):
    return a + (b - a) * np.asarray(weight)[..., None]


def _lens(width, height, radius, base, accent, liquid):
    """A curved rim with opposing reflections over a tinted recessed center."""
    y, x = np.mgrid[:height, :width].astype("float32")
    u, v = x / width, y / height
    dx = np.abs(x - (width - 1) / 2) - (width / 2 - radius - 1)
    dy = np.abs(y - (height - 1) / 2) - (height / 2 - radius - 1)
    depth = radius - np.hypot(dx.clip(0), dy.clip(0)) - np.minimum(np.maximum(dx, dy), 0)
    wash = .15 + .12 * np.cos(7*u + 3*v) + .12 * (1-v)
    pixels = _mix(_rgb(base), _rgb(accent), wash)
    pixels = _mix(pixels, _rgb("#9a89ff"), .36 * np.exp(-((u-.78)**2 * 18 + v*v*3)))
    light = .09 + .17 * (1-v)**3
    if liquid:
        pixels = _mix(pixels, _rgb("#c8a4ff"), .56*np.exp(-((u-.84)**2*75 + (v-.20)**2*9)))
        pixels = _mix(pixels, _rgb("#69ffe3"), .31*np.exp(-((u-.25)**2*42 + (v-.8)**2*15)))
        edge = np.exp(-((depth-1.2)/.95)**2)
        reflection = np.exp(-((depth-3.4)/2.2)**2)
        light += edge * (.55 + .38*np.cos(9*u + 3*v))
        light += reflection * (.20 + .17*np.cos(13*u-4*v))
        light += .28*np.exp(-((u-.15)**2*65 + (v-.14)**2*110))
        light += .20*np.exp(-((u-.85)**2*60 + (v-.83)**2*80))
        pixels += np.exp(-((depth-5)/2.5)**2)[..., None]*_rgb("#044667")
    else:
        light += .38*np.exp(-((depth-1)/.9)**2)
        light += np.random.default_rng(42).normal(0, .014, u.shape)
    pixels = _mix(pixels, _rgb("#f6ffff"), light.clip(0, 1))
    return Image.fromarray(np.clip(pixels, 0, 255).astype("uint8"))


@lru_cache(maxsize=192)
def _render(key, w, h, r, box, base, edge, status, accent, badge, stroke):
    x1, y1, x2, y2, br = box
    image = Image.new("RGB", (w, h), base)
    r = 2 if key in BLOCKS else r
    if key in GLASS:
        image = _lens(w, h, r, base, status, key == "liquid_glass")
        d = ImageDraw.Draw(image, "RGBA")
        d.rounded_rectangle((x1, y1, x2, y2), br, fill=(5, 23, 50, 128),
                            outline=(217, 254, 255, 148))
        d.line((x1+br, y1+1, x2-br, y1+1), fill=(245, 255, 255, 105))
    else:
        d = ImageDraw.Draw(image, "RGBA")
        ink = ImageColor.getrgb(accent)
        if key in NEON:
            for i in range(1, 8):
                d.rounded_rectangle((i, i, w-i-1, h-i-1), max(0, r-i),
                                    outline=ink+(145//i,))
            for i in range(h//2, h, 4):
                d.line((0, i, w, i), fill=ink+(48,))
            for i in range(-w, 2*w, 19):
                d.line((i, h, (i+w/2)/2, h//2), fill=ink+(55,))
        elif key in ORNAMENT:
            d.rounded_rectangle((4, 4, w-5, h-5), r-3, outline=ink+(145,))
            for x in (w//4, 3*w//4):
                for y in (4, h-5):
                    d.polygon([(x-6,y), (x,y-3), (x+6,y), (x,y+3)], fill=accent)
        elif key in {"pop_art", "pixel_art_8bit", "corporate_memphis", "maximalism"}:
            for y in range(3, h, 6):
                for x in range(3 + y%4, w, 6):
                    d.rectangle((x, y, x+1, y+1), fill=ink+(90,))
        elif key in BLOCKS:
            d.rectangle((2, 2, 8, h-2), fill=accent)
            for x in range(w-54, w, 8):
                d.line((x, 3, x-6, 10), fill=ink+(125,), width=3)
        elif key not in {"flat_design", "minimalist_ui", "minimalism", "complexion_reduction"}:
            for y in range(h):
                d.line((0,y,w,y), fill=ink+(int(46*(1-y/h)**2),))
        d.rounded_rectangle((1, 1, w-2, h-2), r, outline=edge, width=2 if key in BLOCKS else 1)
        if key in BLOCKS:
            d.rectangle((x1+3, y1+3, x2+3, y2+3), fill=accent)
            br = 1
        d.rounded_rectangle((x1, y1, x2, y2), br, fill=badge, outline=stroke)
    mask = Image.new("L", (w, h))
    ImageDraw.Draw(mask).rounded_rectangle((1, 1, w-2, h-2), r, fill=255)
    image.putalpha(mask)
    return image
