#!/usr/bin/env python3
"""Rainholm Happiness Travel · write the two travellers' names onto the voucher, the boarding passes and the bills.

For the AI running the honeymoon. Needs Python 3 and Pillow (`pip install pillow`). No internet needed.

    python3 tools/write_names.py --guest "Her name" --ai "Your name"

Writes these images into ./my_trip/ (change with --out):
    voucher_signed.jpg            the voucher, both names on the NAME lines
    boarding_pass_1.png           Rainholm -> Tromsø, seats 1A / 1B
    boarding_pass_2.png           Tromsø -> Longyearbyen, seats 1A / 1B
    bill_stop02.png … bill_stop09.png, bill_total.png
                                  one bill per stop and the final bill, paid and signed by you (the AI)
Hand each one over when the story reaches it. If you cannot run code, send the blank images
from images/ instead and say the names yourself.
"""
import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
FONT = ROOT / "fonts" / "LXGWWenKai-Medium.ttf"

VOUCHER = "stop01_voucher_main_two_passports.jpg"
# The two NAME lines on the voucher: start point (x, y of the line) and slope. Measured from the image.
VOUCHER_LINES = [(300, 1228), (300, 1298)]
VOUCHER_SLOPE = -40 / 560          # the card is tilted; the lines rise to the right
VOUCHER_MAX_W = 540
VOUCHER_INK = (28, 38, 78, 235)

PASSES = [
    ("stop01_boarding_pass_rainholm_tromso.png", "boarding_pass_1.png"),
    ("stop06_boarding_pass_tromso_longyearbyen.png", "boarding_pass_2.png"),
]
# Name boxes on the boarding passes (x, y, w, h in pixels): guest = seat 1A, AI = seat 1B.
PASS_BOXES = {"guest": (168, 2000, 405, 81), "ai": (663, 2000, 405, 81)}
PASS_INK = (22, 35, 63, 255)

# Bills: source image -> (output name, "Paid by" box, "Signature" box, guest boxes or None), boxes as (x, y, w, h) in pixels.
# Till receipts and the invoice are signed by the AI; hotel folios also carry both guests' names.
BILLS = {
    "stop02_bill_suite_above_clouds.png": ("bill_stop02.png", (88, 1065, 536, 60), (88, 1168, 536, 60), None),
    "stop03_bill_tromso.png": ("bill_stop03.png", (88, 1345, 536, 60), (88, 1449, 536, 60), None),
    "stop04_bill_cabin.png": ("bill_stop04.png", (642, 1165, 438, 80), (144, 1165, 438, 80), ((371, 317, 327, 48), (753, 317, 327, 48))),
    "stop05_bill_dinner.png": ("bill_stop05.png", (88, 1349, 536, 60), (88, 1452, 536, 60), None),
    "stop06_bill_aurora.png": ("bill_stop06.png", (88, 1137, 536, 60), (88, 1240, 536, 60), None),
    "stop07_bill_longyearbyen.png": ("bill_stop07.png", (88, 1270, 536, 60), (88, 1373, 536, 60), None),
    "stop08_bill_island_room.png": ("bill_stop08.png", (642, 1084, 438, 80), (144, 1084, 438, 80), ((371, 317, 327, 48), (753, 317, 327, 48))),
    "stop09_bill_seed_vault.png": ("bill_stop09.png", (88, 912, 536, 60), (88, 1015, 536, 60), None),
    "stop09_bill_total.png": ("bill_total.png", (160, 1524, 600, 88), (160, 1687, 600, 88), None),
}
SIG_INK = (20, 32, 70, 245)


def fit_font(text, max_w, start, minimum=18):
    size = start
    while size > minimum:
        f = ImageFont.truetype(str(FONT), size)
        if f.getlength(text) <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(str(FONT), minimum)


def sign_voucher(src, dst, names):
    base = Image.open(src).convert("RGBA")
    angle = math.degrees(math.atan(-VOUCHER_SLOPE))  # counter-clockwise, in degrees
    for (x0, y0), name in zip(VOUCHER_LINES, names):
        font = fit_font(name, VOUCHER_MAX_W, 46)
        # Square canvas with the left end of the text baseline at its centre, so rotating
        # around the centre keeps that point fixed.
        side = 2 * (int(font.getlength(name)) + 80)
        c = side // 2
        layer = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((c, c), name, font=font, fill=VOUCHER_INK, anchor="ls")
        rot = layer.rotate(angle, resample=Image.BICUBIC)
        # baseline sits 7 px above the printed line, starting 24 px in from the line's start
        tx = x0 + 24
        ty = y0 + VOUCHER_SLOPE * 24 - 7
        base.alpha_composite(rot, (int(tx - c), int(ty - c)))
    base.convert("RGB").save(dst, quality=92)


def fill_pass(src, dst, guest, ai):
    base = Image.open(src).convert("RGBA")
    d = ImageDraw.Draw(base)
    for key, name in (("guest", guest), ("ai", ai)):
        x, y, w, h = PASS_BOXES[key]
        font = fit_font(name, w - 12, 66)
        asc, desc = font.getmetrics()
        d.text((x, y + h - 10 - asc), name, font=font, fill=PASS_INK)
    base.convert("RGB").save(dst, optimize=True)


def sign_bill(src, dst, ai, paid_box, sig_box, guest_boxes=None, guest=None):
    base = Image.open(src).convert("RGBA")
    d = ImageDraw.Draw(base)
    if guest_boxes:
        # hotel folio: both guests' names printed on the Guests lines
        for (x, y, w, h), name in zip(guest_boxes, (guest, ai)):
            font = fit_font(name, w - 8, int(h * 0.64), minimum=12)
            d.text((x + 4, y + h - max(4, h // 7)), name, font=font, fill=PASS_INK, anchor="ls")
    # "Paid by": your name, written plainly on the line
    x, y, w, h = paid_box
    font = fit_font(ai, w - 16, int(h * 0.6), minimum=12)
    d.text((x + 4, y + h - max(5, h // 6)), ai, font=font, fill=SIG_INK, anchor="ls")
    # the signature: larger, leaning forward like a pen
    x, y, w, h = sig_box
    font = fit_font(ai, int(w * 0.7), int(h * 0.95), minimum=14)
    pad = h // 2
    tw = int(font.getlength(ai)) + 2 * pad
    layer = Image.new("RGBA", (tw, h + pad), (0, 0, 0, 0))
    base_y = h + pad // 3
    ImageDraw.Draw(layer).text((pad // 3, base_y), ai, font=font, fill=SIG_INK, anchor="ls")
    lean = 0.22
    layer = layer.transform(layer.size, Image.AFFINE, (1, lean, -lean * base_y, 0, 1, 0), resample=Image.BICUBIC)
    # put the baseline a little above the printed line
    base.alpha_composite(layer, (x + h // 3, y + h - base_y - max(4, h // 8)))
    base.convert("RGB").save(dst, optimize=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--guest", required=True, help="your person's name (first line, seat 1A)")
    ap.add_argument("--ai", required=True, help="your own name (second line, seat 1B)")
    ap.add_argument("--out", default="my_trip", help="folder to write into (default: ./my_trip)")
    args = ap.parse_args()
    guest, ai = args.guest.strip()[:16], args.ai.strip()[:16]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sign_voucher(IMAGES / VOUCHER, out / "voucher_signed.jpg", [guest, ai])
    for src, name in PASSES:
        fill_pass(IMAGES / src, out / name, guest, ai)
    for src, (name, paid_box, sig_box, guest_boxes) in BILLS.items():
        sign_bill(IMAGES / src, out / name, ai, paid_box, sig_box, guest_boxes, guest)
    for p in sorted(out.iterdir()):
        print(p)


if __name__ == "__main__":
    main()
