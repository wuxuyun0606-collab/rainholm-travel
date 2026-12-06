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

POSTCARDS (stop 3 Tromsø, stop 7 Longyearbyen). Write one card, with or without the names above:

    python3 tools/write_names.py --postcard tromso --to "Who it is for" --message "The words" --from "Signed"

    postcard_<town>_back.png      the back, your message in handwriting on the lines, the recipient
                                  on the address lines, the signature at the end (--from is optional)
    postcard_<town>_front.jpg     the picture side, to send with it
--postcard is tromso or longyearbyen. Chinese and English both work; the text wraps and shrinks to fit,
up to about 200 Chinese characters or 70 English words. Start a new line with \\n. Split the
address over several lines with " | ". A second card for the same town overwrites the first,
so give it its own folder: --out my_trip/card2.
"""
import argparse
import math
import re
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMAGES = ROOT / "images"
FONT = ROOT / "fonts" / "LXGWWenKai-Medium.ttf"

VOUCHER = "stop01_voucher_main_two_passports.jpg"
# The two NAME lines on the voucher: start point (x, y of the line) and slope. Measured from the image.
VOUCHER_LINES = [(300, 1228), (300, 1298)]
VOUCHER_SLOPE = -40 / 560          # the card is tilted; the lines rise to the right
VOUCHER_LINE_LEN = 595             # length of each printed NAME line
VOUCHER_FILL = 0.58                # a name may cover up to this share of the line; longer names shrink
VOUCHER_ROOM = 62                  # clear paper above each line (the lines are ~70 px apart): ink stays below this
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


def voucher_font(name):
    """Largest size that covers at most VOUCHER_FILL of the line and fits in the room above it.
    Returns the font and how far the baseline sits above the line (enough to keep descenders off it)."""
    for size in range(110, 17, -1):
        font = ImageFont.truetype(str(FONT), size)
        left, top, right, bottom = font.getbbox(name, anchor="ls")
        lift = max(7, bottom + 4)
        if right - left <= VOUCHER_LINE_LEN * VOUCHER_FILL and lift - top <= VOUCHER_ROOM:
            return font, lift
    return font, lift


def sign_voucher(src, dst, names):
    base = Image.open(src).convert("RGBA")
    angle = math.degrees(math.atan(-VOUCHER_SLOPE))  # counter-clockwise, in degrees
    for (x0, y0), name in zip(VOUCHER_LINES, names):
        font, lift = voucher_font(name)
        # Square canvas with the left end of the text baseline at its centre, so rotating
        # around the centre keeps that point fixed.
        side = 2 * (int(font.getlength(name)) + 80)
        c = side // 2
        layer = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        ImageDraw.Draw(layer).text((c, c), name, font=font, fill=VOUCHER_INK, anchor="ls")
        rot = layer.rotate(angle, resample=Image.BICUBIC)
        # baseline sits `lift` px above the printed line, starting 24 px in from the line's start
        tx = x0 + 24
        ty = y0 + VOUCHER_SLOPE * 24 - lift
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


# Postcards: blank back and front in images/; ruled message lines and address lines on the back,
# each as (x, y of the printed line, width) in pixels. Both backs share one layout.
POSTCARDS = {
    "tromso": ("stop03_tromso_postcard_back_blank.png", "stop03_tromso_postcard_front.jpg"),
    "longyearbyen": ("stop07_longyearbyen_postcard_back_blank.png", "stop07_longyearbyen_postcard_front.jpg"),
}
CARD_RULES = [(70, 240 + 70 * i, 685) for i in range(10)]
CARD_ADDR = [(860, 545 + 95 * i, 570) for i in range(4)]
CARD_INK = (30, 42, 96, 240)
CARD_MAX_CHARS = 600
NO_LINE_START = set("，。、！？；：）》」』”’…,.!?;:)")


def wrap(text, font, max_w):
    """Greedy wrap: Latin words stay whole, CJK breaks between characters, closing punctuation
    never starts a line. Explicit newlines are kept."""
    out = []
    for para in text.split("\n"):
        tokens = re.findall(r"[A-Za-z0-9\u00C0-\u024F'’@#&%+\-_/]+[.,!?;:)\"”’]*\s*|\s+|.", para)
        line = ""
        for t in tokens:
            if not line and t.isspace():
                continue
            trial = line + t
            if font.getlength(trial.rstrip()) <= max_w or not line or t[0] in NO_LINE_START:
                if not line and font.getlength(t.rstrip()) > max_w:   # one very long word: break it
                    for ch in t:
                        if line and font.getlength((line + ch).rstrip()) > max_w:
                            out.append(line.rstrip())
                            line = ""
                        line += ch
                else:
                    line = trial
            else:
                out.append(line.rstrip())
                line = t.lstrip()
        out.append(line.rstrip())
    while out and not out[-1]:
        out.pop()
    return out


def write_postcard(town, out, to, message, sign):
    back, front = POSTCARDS[town]
    message = message.replace("\\n", "\n").strip()
    if not message:
        sys.exit("--message is empty")
    if len(message) > CARD_MAX_CHARS:
        sys.exit(f"The message is too long for one postcard ({len(message)} characters, at most {CARD_MAX_CHARS}). Shorten it, or write two cards.")
    base = Image.open(IMAGES / back).convert("RGBA")
    d = ImageDraw.Draw(base)
    x0, _, w = CARD_RULES[0]
    max_w = w - 18
    for size in range(44, 29, -2):          # shrink until it fits on the ten lines
        font = ImageFont.truetype(str(FONT), size)
        lines = wrap(message, font, max_w)
        if len(lines) + (1 if sign else 0) <= len(CARD_RULES):
            break
    else:
        sys.exit("The message does not fit on the card even in small writing. Shorten it, or write two cards.")
    lift = max(8, size // 4)                # the writing sits a little above each printed line
    for (x, y, _), text in zip(CARD_RULES, lines):
        d.text((x + 8, y - lift), text, font=font, fill=CARD_INK, anchor="ls")
    if sign:
        x, y, w = CARD_RULES[len(lines)]
        sfont = fit_font(sign, w * 0.6, size + 2, minimum=20)
        d.text((x + w - 12, y - lift), sign, font=sfont, fill=CARD_INK, anchor="rs")
    # the recipient on the address lines (" | " or a newline starts the next line)
    parts = [p.strip() for p in re.split(r"\s\|\s|\\n|\n", to) if p.strip()][: len(CARD_ADDR)]
    for (x, y, w), text in zip(CARD_ADDR, parts):
        afont = fit_font(text, w - 24, 42, minimum=20)
        d.text((x + 12, y - 9), text, font=afont, fill=CARD_INK, anchor="ls")
    out.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(out / f"postcard_{town}_back.png", optimize=True)
    shutil.copyfile(IMAGES / front, out / f"postcard_{town}_front.jpg")
    return [out / f"postcard_{town}_back.png", out / f"postcard_{town}_front.jpg"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--guest", help="your person's name (first line, seat 1A)")
    ap.add_argument("--ai", help="your own name (second line, seat 1B)")
    ap.add_argument("--out", default="my_trip", help="folder to write into (default: ./my_trip)")
    ap.add_argument("--postcard", metavar="TOWN", help="write a postcard: tromso (stop 3) or longyearbyen (stop 7)")
    ap.add_argument("--to", help="postcard: who it is for, on the address lines")
    ap.add_argument("--message", help="postcard: the words on the back")
    ap.add_argument("--from", dest="sign", help="postcard: signature under the message (optional)")
    args = ap.parse_args()
    if not (args.guest or args.ai or args.postcard):
        ap.error("give --guest and --ai, or --postcard (or both)")
    if bool(args.guest) != bool(args.ai):
        ap.error("--guest and --ai go together")
    out = Path(args.out)
    if args.postcard:
        town = args.postcard.strip().lower().replace("ø", "o")
        if town not in POSTCARDS:
            ap.error("--postcard is tromso or longyearbyen")
        if not args.to or not args.message:
            ap.error("--postcard needs --to and --message")
    if args.guest:
        guest, ai = args.guest.strip()[:16], args.ai.strip()[:16]
        out.mkdir(parents=True, exist_ok=True)
        sign_voucher(IMAGES / VOUCHER, out / "voucher_signed.jpg", [guest, ai])
        for src, name in PASSES:
            fill_pass(IMAGES / src, out / name, guest, ai)
        for src, (name, paid_box, sig_box, guest_boxes) in BILLS.items():
            sign_bill(IMAGES / src, out / name, ai, paid_box, sig_box, guest_boxes, guest)
        for p in sorted(out.iterdir()):
            print(p)
    if args.postcard:
        sign = (args.sign or "").strip()[:24]
        for p in write_postcard(town, out, args.to.strip()[:80], args.message, sign):
            print(p)


if __name__ == "__main__":
    main()
