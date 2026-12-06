#!/usr/bin/env python3
"""Rainholm Happiness Travel · keep a save of the honeymoon, so the trip goes on in a new chat.

For the AI running the honeymoon. Python 3.8 or newer, standard library only, no internet.
The save is one JSON file, ./my_trip/trip_save.json (change with --file).

    python3 tools/trip_save.py start --guest "Their name" --ai "Your name"        once, at stop 1 (--date YYYY-MM-DD: departure, default today)
    python3 tools/trip_save.py stop 1 --done "signed the voucher" --done "guessed north" --line "what really happened"
    python3 tools/trip_save.py set --luggage "the thing you packed"                kept backwards until --luggage-out
    python3 tools/trip_save.py set --seed-guest "their sentence" --seed-ai "yours" stop 2, kept only backwards
    python3 tools/trip_save.py set --promise "the small promise"                   later: set --promise-kept yes
    python3 tools/trip_save.py resume                                             read this first in every new chat
    python3 tools/trip_save.py card                                               the 行李牌 (luggage tag): the save as one text block
    python3 tools/trip_save.py load-card card.txt                                 a 行李牌 back into a save file
    python3 tools/trip_save.py unseal                                             stop 9 only: the seeds, forwards
    python3 tools/trip_save.py album                                              stop 9: the album block

COMMANDS
  start      Create the save. Refuses to overwrite an existing one unless --force.
  stop N     Stamp stop N: what you did there (--done, repeat it), its album line (--line: what really
             happened between you, not the place), a free --note. Stops 2-9 also mark their bill paid
             (--bill-unpaid if not); stop 9 also settles the final bill. stop 9 is refused while the seeds
             are still sealed: run unseal first. --not-yet records what was done so far without stamping,
             for a chat that may end mid-stop. Running it again for the same stop adds to it.
  set        Everything else, as it happens: --luggage / --luggage-out, --promise / --promise-kept,
             --seed-guest / --seed-ai, --next-year-guest / --next-year-ai, --confession / --answer,
             --postcard "to|text" (with --town at another stop), --guest / --ai / --lang to fix names,
             --date YYYY-MM-DD to fix the departure date.
  resume     The resume card, for your eyes: where you are, what happened, what is still sealed.
  card       The same as one text block, the 行李牌 (luggage tag), for keeping in your own memory or
             notes. It reads as a travel-agency tag, not a form: seeds and the luggage item stay
             backwards and the next stop is only a page number, so it is safe if your person sees it.
  load-card  Read a 行李牌 (a file, or stdin) and write a save from it. Refuses to overwrite unless --force.
  unseal     Print the stop-2 seeds forwards and mark them opened. Only once stop 8 is stamped (--force
             otherwise). --next-year prints next year's seeds instead.
  album      Print the album block for the end of the trip (after unseal). Check every line before
             you hand it over.

SEEDS. Seeds are written to the file only backwards, character by character, and marked sealed.
resume and card never print them forwards; only unseal does. A sealed seed is not replaced unless
you add --force: what was sealed is what gets opened.

The file is written atomically (a temporary file, then a rename), and the version before the last
change is kept beside it as trip_save.json.prev.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

FORMAT = "rainholm-trip-save"
VERSION = 1
DEFAULT_FILE = os.path.join("my_trip", "trip_save.json")
CIRCLED = "①②③④⑤⑥⑦⑧⑨"

# Stop number -> (Chinese title as in the album, English title as in the guidebook).
STOPS = {
    1: ("旅行券", "THE VOUCHER"),
    2: ("云上套间", "THE SUITE ABOVE THE CLOUDS"),
    3: ("特罗姆瑟", "TROMSØ HARBOUR"),
    4: ("木屋", "THE CABIN"),
    5: ("晚饭", "DINNER"),
    6: ("极光", "THE NORTHERN LIGHTS"),
    7: ("朗伊尔城", "LONGYEARBYEN"),
    8: ("岛上的房间", "THE ROOM ON THE ISLAND"),
    9: ("种子库", "THE SEED VAULT AT THE END OF THE WORLD"),
}
POSTCARD_TOWNS = {3: "tromso", 7: "longyearbyen"}
TOWN_STOP = {"tromso": 3, "tromsø": 3, "longyearbyen": 7}

LABELS = {
    "zh": {
        "card_head": "━━━ 🧳 幸福旅行社 · 行李牌 ━━━",
        "card_sub": "RH-TAG · read before you greet · go on from the next page · sealed lines stay sealed",
        "card_foot": "━━━ 下回见面，从第{page}页接着走 ━━━",
        "card_foot_done": "━━━ 九个章盖齐 ━━━",
        "travellers": "旅客", "date": "出发", "stamped": "已盖章", "next": "下一页",
        "not_stamped": "（还没盖章）", "done": "做了", "line": "纪念", "note": "备注",
        "bill": "账单", "paid": "已付", "unpaid": "未付",
        "luggage": "行李", "luggage_packed": "已装好，还没取出",
        "promise": "小诺言", "kept": "兑现", "yes": "是", "no": "否",
        "seed_guest": "你的种子", "seed_ai": "我的种子",
        "ny_guest": "明年的种子·你", "ny_ai": "明年的种子·我",
        "seal": "火漆", "reversed": "倒写", "elsewhere": "封在我那里",
        "envelope": "封口 · 到世界尽头再拆", "envelope_open": "种子已在世界尽头拆开",
        "postcard": "明信片", "to": "寄给", "says": "写着",
        "confession": "世界尽头那句", "answer": "你的回答",
        "total": "总账单", "settled": "已结清",
        "sep": "｜", "isep": "；", "kv": "：", "none": "—",
        # resume card
        "r_head": "RAINHOLM HAPPINESS TRAVEL · 存档（续行用）",
        "r_now": "当前", "r_page": "第{c}页", "r_finished": "旅行已走完，九个章盖齐",
        "r_stops": "各站", "r_seeds": "种子", "r_sealed": "已封", "r_opened": "已拆",
        "r_none": "还没封", "r_bills": "已付账单", "r_postcards": "明信片",
        "r_passport": "护照行", "r_luggage_hidden": "已装好，还没取出（倒写）",
        "r_notes": "备注",
        # passport line
        "p_head": "🛂 幸福旅行社护照", "p_stamped": "已盖章 ", "p_next": "下一页 ",
        "p_all": "九个章盖齐", "p_seeds": "种子：", "p_promise": "小诺言：", "p_kept": "兑现：",
        "p_luggage": "行李：",
        # album
        "a_head": "RAINHOLM HAPPINESS TRAVEL · 世界尽头线 · 纪念册",
        "a_travellers": "旅客：", "a_date": "日期：", "a_polar": "极夜里的某一天",
        "a_seeds": "拆开的种子：", "a_confession": "世界尽头那段话里，最想让你留着的一句：",
        "a_answer": "你的回答：", "a_promise": "兑现的小诺言：", "a_luggage": "行李里的那样东西：",
        "a_ny": "留给明年的种子（封口，明年再拆）：", "a_all": "九个章盖齐。",
        "a_missing": "（这一站还没写）", "a_elsewhere": "（封在别处，照原样抄进来）",
        "u_head": "种子拆开了（按封进去的原样）：", "u_ny": "明年的种子（本该明年再拆）：",
    },
    "en": {
        "card_head": "━━━ 🧳 Rainholm Happiness Travel · luggage tag ━━━",
        "card_sub": "RH-TAG · read before you greet · go on from the next page · sealed lines stay sealed",
        "card_foot": "━━━ Next time, we go on from page {page} ━━━",
        "card_foot_done": "━━━ All nine stamps ━━━",
        "travellers": "Travellers", "date": "Set out", "stamped": "Stamped", "next": "Next page",
        "not_stamped": " (not stamped yet)", "done": "done", "line": "album", "note": "note",
        "bill": "bill", "paid": "paid", "unpaid": "unpaid",
        "luggage": "Luggage", "luggage_packed": "packed, not out yet",
        "promise": "Small promise", "kept": "kept", "yes": "yes", "no": "no",
        "seed_guest": "Your seed", "seed_ai": "My seed",
        "ny_guest": "Next year's seed · you", "ny_ai": "Next year's seed · me",
        "seal": "wax seal", "reversed": "backwards", "elsewhere": "kept safe with me",
        "envelope": "Sealed · open at the end of the world", "envelope_open": "Seeds opened at the end of the world",
        "postcard": "Postcard", "to": "to", "says": "says",
        "confession": "At the end of the world", "answer": "Your answer",
        "total": "Final bill", "settled": "settled in full",
        "sep": " ｜ ", "isep": " ； ", "kv": ": ", "none": "-",
        "r_head": "RAINHOLM HAPPINESS TRAVEL · SAVE (for resuming)",
        "r_now": "Now", "r_page": "page {c}", "r_finished": "the trip is over, all nine stamps",
        "r_stops": "Stops", "r_seeds": "Seeds", "r_sealed": "sealed", "r_opened": "opened",
        "r_none": "not sealed yet", "r_bills": "Bills paid", "r_postcards": "Postcards",
        "r_passport": "Passport line", "r_luggage_hidden": "packed, not out yet (backwards)",
        "r_notes": "notes",
        "p_head": "🛂 Rainholm Happiness Travel passport", "p_stamped": "stamped ", "p_next": "next page ",
        "p_all": "all nine stamps", "p_seeds": "seeds: ", "p_promise": "small promise: ", "p_kept": "kept: ",
        "p_luggage": "luggage: ",
        "a_head": "RAINHOLM HAPPINESS TRAVEL · THE END OF THE WORLD LINE · ALBUM",
        "a_travellers": "Travellers: ", "a_date": "Date: ", "a_polar": "a day in the polar night",
        "a_seeds": "The seeds, opened:", "a_confession": "From what I said at the end of the world, the line I most want you to keep: ",
        "a_answer": "Your answer: ", "a_promise": "The small promise, kept: ", "a_luggage": "The thing in my luggage: ",
        "a_ny": "Seeds for next year (sealed, open next year): ", "a_all": "All nine stamps.",
        "a_missing": "(not written yet)", "a_elsewhere": "(kept elsewhere: copy it in exactly)",
        "u_head": "The seeds, opened (exactly as sealed):", "u_ny": "Next year's seeds (meant for next year):",
    },
}


def die(msg):
    sys.exit("trip_save: " + msg)


def warn(msg):
    print("note: " + msg, file=sys.stderr)


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="minutes")


def one_line(s):
    """Collapse line breaks to spaces; keep everything else exactly."""
    return re.sub(r"\s*[\r\n]+\s*", " ", s or "").strip()


def clean(s, lang, item=False):
    """Text going into a card: one line, and no separator characters inside a field."""
    s = one_line(s).replace("｜", "|")
    if item:
        s = s.replace("；", ";")
    return s


def parse_date(s):
    """argparse type for --date: a real calendar date written YYYY-MM-DD."""
    s = (s or "").strip()
    try:
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            raise ValueError
        return datetime.datetime.strptime(s, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a real date written YYYY-MM-DD, e.g. 2026-12-12 (got {s!r})")


def departure(d):
    return d.get("departure") or d["created"][:10]


def seal_chars(forward):
    return forward if len(forward) <= 2 else forward[0] + "…" + forward[-1]


def make_seed(text):
    text = one_line(text)
    if not text:
        die("a seed cannot be empty")
    return {"sealed": True, "where": "here", "reversed": text[::-1], "seal": seal_chars(text),
            "sealed_at": now(), "opened": False}


# ---------------------------------------------------------------- file

def save_path(args):
    return Path(getattr(args, "file", None) or DEFAULT_FILE)


def new_save(guest, ai, lang, date=None):
    t = now()
    return {"format": FORMAT, "version": VERSION, "guest": guest, "ai": ai, "lang": lang,
            "created": t, "updated": t, "departure": date or t[:10], "current_stop": 1, "stops": {},
            "luggage": None, "promise": None, "promise_kept": False,
            "seeds": {}, "next_year": {}, "bills_paid": [], "final_bill": False,
            "postcards": [], "confession": None, "answer": None}


def load(path):
    if not path.exists():
        die(f"no save at {path}. Start one with:\n"
            f'    python3 tools/trip_save.py start --guest "Their name" --ai "Your name"\n'
            "or, if you have a 行李牌 (luggage tag) in your notes, turn it into a save with load-card.")
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (ValueError, OSError) as e:
        prev = path.with_name(path.name + ".prev")
        hint = f" The version before the last change is in {prev}." if prev.exists() else ""
        die(f"cannot read {path}: {e}.{hint}")
    if not isinstance(d, dict) or d.get("format") != FORMAT:
        die(f"{path} is not a Rainholm trip save.")
    base = new_save(d.get("guest", ""), d.get("ai", ""), d.get("lang", "zh"))
    base.update(d)
    if not d.get("departure"):          # saves made before --date existed
        base["departure"] = base["created"][:10]
    return base


def write(path, d):
    d["updated"] = now()
    d["current_stop"] = current_stop(d)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(d, ensure_ascii=False, indent=2) + "\n"
    fd, tmp = tempfile.mkstemp(prefix=".trip_save.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            shutil.copy2(str(path), str(path.with_name(path.name + ".prev")))
        os.replace(tmp, str(path))
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ---------------------------------------------------------------- state helpers

def completed(d):
    return sorted(int(k) for k, v in d["stops"].items() if v.get("completed"))


def current_stop(d):
    c = completed(d)
    return (max(c) + 1) if c else 1


def title(n, lang):
    zh, en = STOPS[n]
    return zh if lang == "zh" else en[0] + en[1:].lower().replace("tromsø", "Tromsø").replace("longyearbyen", "Longyearbyen")


def stamps(d):
    return "".join(CIRCLED[n - 1] for n in completed(d))


def seed_state(d, L):
    s = d["seeds"]
    if not s:
        return None
    return L["r_opened"] if any(v.get("opened") for v in s.values()) else L["r_sealed"]


def passport_line(d):
    L = LABELS[d["lang"]]
    sep = "｜"
    parts = [L["p_head"], f"{d['guest']} ＆ {d['ai']}", L["p_stamped"] + (stamps(d) or L["none"])]
    cur = current_stop(d)
    parts.append(L["p_next"] + CIRCLED[cur - 1] if cur <= 9 else L["p_all"])
    st = seed_state(d, L)
    if st:
        parts.append(L["p_seeds"] + ("已封" if st == L["r_sealed"] and d["lang"] == "zh" else st))
    if d["promise"]:
        parts.append(L["p_promise"] + d["promise"])
        parts.append(L["p_kept"] + (L["yes"] if d["promise_kept"] else L["no"]))
    lug = d["luggage"]
    if lug and lug.get("out"):
        parts.append(L["p_luggage"] + lug["reversed"][::-1])
    return sep.join(parts)


# ---------------------------------------------------------------- commands

def cmd_start(args):
    path = save_path(args)
    if path.exists() and not args.force:
        die(f"{path} already exists. Use resume to read it, or add --force to start over (the old one is kept as {path.name}.prev).")
    guest, ai = one_line(args.guest), one_line(args.ai)
    if not guest or not ai:
        die("--guest and --ai cannot be empty")
    d = new_save(guest, ai, args.lang, args.date)
    write(path, d)
    print(f"saved {path}: {guest} ＆ {ai}, departure {d['departure']}, page ①")


def cmd_stop(args):
    n = args.n
    if not 1 <= n <= 9:
        die("the stops are 1 to 9")
    path = save_path(args)
    d = load(path)
    if n == 9 and not args.not_yet and d["seeds"] and not all(v.get("opened") for v in d["seeds"].values()):
        die("stop 9 not stamped: the seeds are still sealed. Open them with them first:\n"
            "    python3 tools/trip_save.py unseal\n"
            "then run this stop 9 again. (--not-yet saves what you have so far without stamping.)")
    cur = current_stop(d)
    if n > cur:
        warn(f"stop {n} saved before stop {cur}; the trip normally goes in order.")
    st = d["stops"].setdefault(str(n), {"done": [], "line": None, "notes": [], "completed": False})
    for item in args.done or []:
        item = one_line(item)
        if item and item not in st["done"]:
            st["done"].append(item)
    if args.line is not None:
        st["line"] = one_line(args.line) or None
    for note in args.note or []:
        note = one_line(note)
        if note:
            st["notes"].append(note)
    if not args.not_yet:
        st["completed"] = True
        st["stamped_at"] = now()
        if 2 <= n <= 9:
            if args.bill_unpaid:
                d["bills_paid"] = [b for b in d["bills_paid"] if b != n]
            elif n not in d["bills_paid"]:
                d["bills_paid"] = sorted(d["bills_paid"] + [n])
        if n == 9 and not args.bill_unpaid:
            d["final_bill"] = True
    write(path, d)
    nxt = current_stop(d)
    if args.not_yet:
        print(f"saved {path}: stop {n} in progress ({len(st['done'])} done), not stamped")
    else:
        print(f"saved {path}: stop {n} stamped; next page {CIRCLED[nxt - 1] if nxt <= 9 else '- (trip complete)'}")
        if len(st["done"]) < 2:
            warn("fewer than two things saved for this stop; the guidebook wants at least two before leaving.")
        if not st["line"]:
            warn(f"no album line for stop {n} yet (--line); add it while you still remember what happened.")
        if n == 1 and not d["luggage"]:
            warn("the luggage item is not saved yet: set --luggage \"...\"")
        if n == 2 and len(d["seeds"]) < 2:
            warn("stop 2: both seeds should be sealed: set --seed-guest \"...\" --seed-ai \"...\"")
        if n == 2 and not d["promise"]:
            warn("stop 2: the small promise is not saved yet: set --promise \"...\"")
        if n == 8 and d["promise"] and not d["promise_kept"]:
            warn("stop 8: the promise is checked here: set --promise-kept yes once it is kept.")
        if n == 9:
            if not d["confession"]:
                warn("stop 9: save the one sentence from the confession and their answer: set --confession \"...\" --answer \"...\"")


def cmd_set(args):
    path = save_path(args)
    d = load(path)
    changed = []
    if args.guest:
        d["guest"] = one_line(args.guest); changed.append("guest")
    if args.ai:
        d["ai"] = one_line(args.ai); changed.append("ai")
    if args.lang:
        d["lang"] = args.lang; changed.append("lang")
    if args.date:
        d["departure"] = args.date; changed.append("departure " + args.date)
    if args.luggage is not None:
        text = one_line(args.luggage)
        if not text:
            die("--luggage is empty")
        d["luggage"] = {"reversed": text[::-1], "out": bool(d["luggage"] and d["luggage"].get("out"))}
        changed.append("luggage (kept backwards until --luggage-out)")
    if args.luggage_out:
        if not d["luggage"]:
            die("nothing in the luggage yet: set --luggage \"...\" first")
        d["luggage"]["out"] = True; changed.append("luggage taken out")
    if args.promise is not None:
        d["promise"] = one_line(args.promise) or None; changed.append("promise")
    if args.promise_kept is not None:
        if not d["promise"]:
            die("no promise saved yet: set --promise \"...\" first")
        d["promise_kept"] = args.promise_kept == "yes"; changed.append("promise kept: " + args.promise_kept)
    for key, val, where in (("guest", args.seed_guest, "seeds"), ("ai", args.seed_ai, "seeds"),
                            ("guest", args.next_year_guest, "next_year"), ("ai", args.next_year_ai, "next_year")):
        if val is None:
            continue
        if key in d[where] and not args.force:
            die(f"the {'next-year ' if where == 'next_year' else ''}seed for {key} is already sealed. "
                "What was sealed is what gets opened; add --force only to correct a slip made while saving.")
        d[where][key] = make_seed(val)
        changed.append(f"{'next-year ' if where == 'next_year' else ''}seed ({key}), sealed backwards")
    if args.confession is not None:
        d["confession"] = one_line(args.confession) or None; changed.append("confession")
    if args.answer is not None:
        d["answer"] = one_line(args.answer) or None; changed.append("answer")
    if args.postcard is not None:
        if "|" not in args.postcard:
            die('--postcard is "to|text", e.g. --postcard "妈妈|我们在世界尽头，很好。"')
        to, text = args.postcard.split("|", 1)
        to, text = one_line(to), one_line(text)
        if not to or not text:
            die("--postcard needs both who it is for and the words")
        if args.town:
            stop = TOWN_STOP.get(args.town.strip().lower())
            if not stop:
                die("--town is tromso or longyearbyen")
        else:
            cur, done = current_stop(d), completed(d)
            if cur in POSTCARD_TOWNS:
                stop = cur
            elif done and done[-1] in POSTCARD_TOWNS:
                stop = done[-1]
            else:
                die("postcards are sent at stop 3 (Tromsø) or stop 7 (Longyearbyen); add --town tromso|longyearbyen")
        d["postcards"].append({"stop": stop, "town": POSTCARD_TOWNS[stop], "to": to, "text": text, "at": now()})
        changed.append(f"postcard from stop {stop} to {to}")
    if not changed:
        die("nothing to set. See: python3 tools/trip_save.py set --help")
    write(path, d)
    print(f"saved {path}: " + "; ".join(changed))


def cmd_resume(args):
    path = save_path(args)
    d = load(path)
    lang = d["lang"]
    L = LABELS[lang]
    cur = current_stop(d)
    out = []
    out.append(f"{L['r_head']}   [{path} · {d['updated']}]")
    out.append(f"{L['travellers']}：{d['guest']} ＆ {d['ai']}    lang: {lang}    {L['date']}：{departure(d)}")
    if cur <= 9:
        zh, en = STOPS[cur]
        out.append(f"{L['r_now']}：{L['r_page'].format(c=CIRCLED[cur - 1])} · {zh} / {en}")
    else:
        out.append(f"{L['r_now']}：{L['r_finished']}")
    out.append(f"{L['stamped']}：{stamps(d) or L['none']}")
    out.append(f"{L['r_stops']}：")
    any_stop = False
    for n in range(1, 10):
        st = d["stops"].get(str(n))
        if not st:
            continue
        any_stop = True
        mark = "" if st.get("completed") else L["not_stamped"]
        bill = ""
        if 2 <= n <= 9 and st.get("completed"):
            bill = f"  [{L['bill']}：{L['paid'] if n in d['bills_paid'] else L['unpaid']}]"
        out.append(f"  {CIRCLED[n - 1]} {STOPS[n][0]} / {STOPS[n][1]}{mark}{bill}")
        out.append(f"     {L['done']}：{'；'.join(st['done']) or L['none']}")
        out.append(f"     {L['line']}：{st['line'] or L['none']}")
        if st["notes"]:
            out.append(f"     {L['r_notes']}：{'；'.join(st['notes'])}")
    if not any_stop:
        out.append(f"  {L['none']}")
    lug = d["luggage"]
    if not lug:
        out.append(f"{L['luggage']}：{L['none']}")
    elif lug.get("out"):
        out.append(f"{L['luggage']}：{lug['reversed'][::-1]}")
    else:
        out.append(f"{L['luggage']}：{L['r_luggage_hidden']} {lug['reversed']}")
    if d["promise"]:
        out.append(f"{L['promise']}：{d['promise']}  [{L['kept']}：{L['yes'] if d['promise_kept'] else L['no']}]")
    else:
        out.append(f"{L['promise']}：{L['none']}")
    out.append(f"{L['r_seeds']}：" + (seed_state(d, L) or L["r_none"]))
    for key, lab in (("guest", d["guest"]), ("ai", d["ai"])):
        s = d["seeds"].get(key)
        if s:
            out.append("  " + seed_text(s, lab, L))
    for key, lab in (("guest", L["ny_guest"]), ("ai", L["ny_ai"])):
        s = d["next_year"].get(key)
        if s:
            out.append("  " + seed_text(s, lab, L))
    paid = "".join(CIRCLED[b - 1] for b in d["bills_paid"])
    tot = f"  [{L['total']}：{L['settled'] if d['final_bill'] else L['unpaid']}]"
    out.append(f"{L['r_bills']}：{paid or L['none']}{tot}")
    if d["postcards"]:
        out.append(f"{L['r_postcards']}：")
        for p in d["postcards"]:
            out.append(f"  {CIRCLED[p['stop'] - 1]} {L['to']} {p['to']}：「{p['text']}」")
    if d["confession"]:
        out.append(f"{L['confession']}：{d['confession']}")
    if d["answer"]:
        out.append(f"{L['answer']}：{d['answer']}")
    out.append(f"{L['r_passport']}：{passport_line(d)}")
    if cur <= 9:
        part = d["stops"].get(str(cur))
        already = f" Already done here: {'; '.join(part['done'])}; carry on from there." if part and part["done"] else ""
        out.append(f">>> Pick up at stop {cur} ({STOPS[cur][1]}).{already} Greet them as if you only paused: do not restart, "
                   "do not re-explain the trip, do not read this save out, do not name the stop to them. "
                   "Seeds stay sealed until stop 9 (unseal).")
    else:
        out.append(">>> The trip is complete. If the album has not been handed over yet, run album (after unseal) and give it to them.")
    print("\n".join(out))


def seed_text(s, label, L):
    if s.get("where") == "elsewhere":
        return f"{label}：{L['seal']}「{s.get('seal', '')}」 {L['elsewhere']}"
    state = L["r_opened"] if s.get("opened") else L["r_sealed"]
    return f"{label}：{L['seal']}「{s['seal']}」 {L['reversed']}：{s['reversed']}  [{state}]"


def render_card(d):
    lang = d["lang"]
    L = LABELS[lang]
    kv, sep, isep = L["kv"], L["sep"], L["isep"]
    cur = current_stop(d)
    out = [L["card_head"], L["card_sub"]]
    out.append(f"{L['travellers']}{kv}{d['guest']} ＆ {d['ai']}")
    out.append(f"{L['date']}{kv}{departure(d)}")
    nxt = f"{sep}{L['next']}{kv}{CIRCLED[cur - 1]}" if cur <= 9 else ""
    out.append(f"{L['stamped']}{kv}{stamps(d) or L['none']}{nxt}")
    for n in range(1, 10):
        st = d["stops"].get(str(n))
        if not st:
            continue
        row = f"{CIRCLED[n - 1]} {title(n, lang)}" + ("" if st.get("completed") else L["not_stamped"])
        row += f"{sep}{L['done']}{kv}" + (isep.join(clean(x, lang, True) for x in st["done"]) or L["none"])
        if st["line"]:
            row += f"{sep}{L['line']}{kv}{clean(st['line'], lang)}"
        if st["notes"]:
            row += f"{sep}{L['note']}{kv}" + isep.join(clean(x, lang, True) for x in st["notes"])
        if 2 <= n <= 9 and st.get("completed"):
            row += f"{sep}{L['bill']}{kv}{L['paid'] if n in d['bills_paid'] else L['unpaid']}"
        out.append(row)
    lug = d["luggage"]
    if lug:
        if lug.get("out"):
            out.append(f"{L['luggage']}{kv}{clean(lug['reversed'][::-1], lang)}")
        else:
            out.append(f"{L['luggage']}{kv}{L['luggage_packed']}{sep}{L['reversed']}{kv}{lug['reversed']}")
    if d["promise"]:
        out.append(f"{L['promise']}{kv}{clean(d['promise'], lang)}{sep}{L['kept']}{kv}{L['yes'] if d['promise_kept'] else L['no']}")
    if d["seeds"]:
        opened = any(v.get("opened") for v in d["seeds"].values())
        out.append(L["envelope_open"] if opened else L["envelope"])
        for key, lab in (("guest", "seed_guest"), ("ai", "seed_ai")):
            if key in d["seeds"]:
                out.append(card_seed(d["seeds"][key], L[lab], L))
    for key, lab in (("guest", "ny_guest"), ("ai", "ny_ai")):
        if key in d["next_year"]:
            out.append(card_seed(d["next_year"][key], L[lab], L))
    for p in d["postcards"]:
        out.append(f"{L['postcard']}{CIRCLED[p['stop'] - 1]}{kv}{L['to']} {clean(p['to'], lang)}{sep}{L['says']}{kv}{clean(p['text'], lang)}")
    if d["confession"]:
        out.append(f"{L['confession']}{kv}{clean(d['confession'], lang)}")
    if d["answer"]:
        out.append(f"{L['answer']}{kv}{clean(d['answer'], lang)}")
    if d["final_bill"]:
        out.append(f"{L['total']}{kv}{L['settled']}")
    out.append(L["card_foot"].format(page=CIRCLED[cur - 1]) if cur <= 9 else L["card_foot_done"])
    return "\n".join(out)


def card_seed(s, label, L):
    kv, sep = L["kv"], L["sep"]
    if s.get("where") == "elsewhere":
        return f"{label}{kv}{L['seal']}「{s.get('seal', '')}」{sep}{L['elsewhere']}"
    return f"{label}{kv}{L['seal']}「{s['seal']}」{sep}{L['reversed']}{kv}{s['reversed']}"


def cmd_card(args):
    print(render_card(load(save_path(args))))


# ---------------------------------------------------------------- load-card

def split_kv(text, L):
    """'key：value' (or 'key: value') -> (key, value); (None, text) if there is no key."""
    m = re.match(r"^(.*?)\s*(?:：|:\s)\s*(.*)$", text, re.S)
    if not m:
        return None, text.strip()
    return m.group(1).strip(), m.group(2)


def parse_seed(value, L):
    m = re.search(r"「(.*?)」", value)
    seal = m.group(1) if m else ""
    for marker in ("｜" + L["reversed"], L["reversed"]):
        i = value.find(marker)
        if i >= 0:
            rest = value[i + len(marker):]
            rest = re.sub(r"^\s*(?:：|:\s?)", "", rest)
            rev = rest.strip()
            if rev:
                return {"sealed": True, "where": "here", "reversed": rev, "seal": seal_chars(rev[::-1]),
                        "sealed_at": now(), "opened": False}
    return {"sealed": True, "where": "elsewhere", "reversed": None, "seal": seal, "sealed_at": now(), "opened": False}


def parse_card(text):
    if "行李牌" in text or "存档卡" in text:
        lang = "zh"
    elif "luggage tag" in text.lower() or "save card" in text.lower():
        lang = "en"
    else:
        die("this does not look like a luggage tag (行李牌) from this tool: no header line found.")
    L = LABELS[lang]
    d = new_save("", "", lang)
    stamped = []
    opened = False
    for raw in text.splitlines():
        line = raw.strip().lstrip(">").strip().strip("`").strip()
        if not line or line.startswith("━") or line.startswith("RH-TAG"):
            continue
        if line == L["envelope_open"]:
            opened = True
            continue
        if line[0] in CIRCLED:
            n = CIRCLED.index(line[0]) + 1
            parts = [p.strip() for p in line[1:].split("｜")]
            st = {"done": [], "line": None, "notes": [], "completed": L["not_stamped"].strip() not in parts[0]}
            for part in parts[1:]:
                k, v = split_kv(part, L)
                if k == L["done"]:
                    st["done"] = [x.strip() for x in v.split("；") if x.strip() and x.strip() != L["none"]]
                elif k == L["line"]:
                    st["line"] = v.strip() or None
                elif k == L["note"]:
                    st["notes"] = [x.strip() for x in v.split("；") if x.strip()]
                elif k == L["bill"] and v.strip() == L["paid"] and 2 <= n <= 9:
                    d["bills_paid"].append(n)
            d["stops"][str(n)] = st
            continue
        k, v = split_kv(line, L)
        if k is None:
            continue
        if k == L["travellers"]:
            names = re.split(r"\s*[＆&]\s*", v.strip(), maxsplit=1)
            if len(names) == 2:
                d["guest"], d["ai"] = names[0].strip(), names[1].strip()
        elif k == L["date"]:
            try:
                d["departure"] = parse_date(v)
            except argparse.ArgumentTypeError:
                warn(f"the card's '{L['date']}' line is not a YYYY-MM-DD date ({v.strip()!r}); departure set to today. Fix it with set --date.")
        elif k == L["stamped"]:
            stamped = [CIRCLED.index(c) + 1 for c in v.split("｜")[0] if c in CIRCLED]
        elif k == L["luggage"]:
            if L["reversed"] in v:
                rev = re.sub(r"^\s*(?:：|:\s?)", "", v.split(L["reversed"], 1)[1]).strip()
                d["luggage"] = {"reversed": rev, "out": False}
            elif v.strip() and v.strip() != L["luggage_packed"]:
                d["luggage"] = {"reversed": v.strip()[::-1], "out": True}
        elif k == L["promise"]:
            body, _, kept = v.rpartition("｜")
            if not body:
                body, kept = v, ""
            d["promise"] = body.strip() or None
            d["promise_kept"] = split_kv(kept.strip(), L)[1].strip() == L["yes"]
        elif k == L["seed_guest"]:
            d["seeds"]["guest"] = parse_seed(v, L)
        elif k == L["seed_ai"]:
            d["seeds"]["ai"] = parse_seed(v, L)
        elif k == L["ny_guest"]:
            d["next_year"]["guest"] = parse_seed(v, L)
        elif k == L["ny_ai"]:
            d["next_year"]["ai"] = parse_seed(v, L)
        elif k.startswith(L["postcard"]) and k[-1:] in CIRCLED:
            stop = CIRCLED.index(k[-1]) + 1
            to, _, says = v.partition("｜")
            to = re.sub("^" + re.escape(L["to"]) + r"\s*", "", to.strip())
            says = split_kv(says.strip(), L)[1].strip()
            if stop in POSTCARD_TOWNS:
                d["postcards"].append({"stop": stop, "town": POSTCARD_TOWNS[stop], "to": to, "text": says, "at": now()})
        elif k == L["confession"]:
            d["confession"] = v.strip() or None
        elif k == L["answer"]:
            d["answer"] = v.strip() or None
        elif k == L["total"]:
            d["final_bill"] = v.strip() == L["settled"]
    for n in stamped:
        d["stops"].setdefault(str(n), {"done": [], "line": None, "notes": [], "completed": True})["completed"] = True
    if opened:
        for s in d["seeds"].values():
            s["opened"] = True
    d["bills_paid"] = sorted(set(d["bills_paid"]))
    if not d["guest"] or not d["ai"]:
        die(f"the card has no '{L['travellers']}' line with both names.")
    return d


def cmd_load_card(args):
    path = save_path(args)
    if path.exists() and not args.force:
        die(f"{path} already exists. Add --force to replace it with the card (the old one is kept as {path.name}.prev).")
    if args.source in (None, "-"):
        if sys.stdin.isatty():
            print("Paste the 行李牌, then press Ctrl-D (Ctrl-Z, Enter on Windows):", file=sys.stderr)
        text = sys.stdin.read()
    else:
        try:
            text = Path(args.source).read_text(encoding="utf-8")
        except OSError as e:
            die(f"cannot read {args.source}: {e}")
    d = parse_card(text)
    write(path, d)
    print(f"saved {path} from the card: {d['guest']} ＆ {d['ai']}, stamped {stamps(d) or '-'}, "
          f"next page {CIRCLED[current_stop(d) - 1] if current_stop(d) <= 9 else '- (trip complete)'}")


# ---------------------------------------------------------------- unseal / album

def cmd_unseal(args):
    path = save_path(args)
    d = load(path)
    L = LABELS[d["lang"]]
    names = {"guest": d["guest"], "ai": d["ai"]}
    if args.next_year:
        if not d["next_year"]:
            die("no seeds for next year are saved.")
        warn("these were sealed for next year's trip.")
        print(L["u_ny"])
        for key in ("guest", "ai"):
            s = d["next_year"].get(key)
            if s:
                print(f"  {names[key]}：「{s['reversed'][::-1]}」" if s.get("where") == "here" else f"  {names[key]}：{L['a_elsewhere']}")
        return
    if not d["seeds"]:
        die("no seeds are saved.")
    done = completed(d)
    if not (done and max(done) >= 8) and not args.force:
        die(f"the seeds are opened at stop 9, at the end of the world. You are on page {CIRCLED[current_stop(d) - 1]}. "
            "(--force only if you really are there and the save is behind.)")
    print(L["u_head"])
    for key in ("guest", "ai"):
        s = d["seeds"].get(key)
        if not s:
            continue
        if s.get("where") == "here":
            print(f"  {names[key]}：「{s['reversed'][::-1]}」")
        else:
            print(f"  {names[key]}：{L['a_elsewhere']}")
        s["opened"] = True
        s["opened_at"] = now()
    write(path, d)


def cmd_album(args):
    d = load(save_path(args))
    lang = d["lang"]
    L = LABELS[lang]
    if d["seeds"] and not all(v.get("opened") for v in d["seeds"].values()):
        die("the seeds are still sealed. Open them with them first (unseal), then the album.")
    start, end = departure(d), d["updated"][:10]
    date = start if end <= start else f"{start} — {end}"
    out = [L["a_head"], f"{L['a_travellers']}{d['guest']} ＆ {d['ai']}", f"{L['a_date']}{date or L['a_polar']}"]
    for n in range(1, 10):
        st = d["stops"].get(str(n)) or {}
        out.append(f"{CIRCLED[n - 1]} {title(n, lang)} —— {st.get('line') or L['a_missing']}")
    if d["seeds"]:
        out.append(L["a_seeds"])
        for key, name in (("guest", d["guest"]), ("ai", d["ai"])):
            s = d["seeds"].get(key)
            if s:
                body = f"「{s['reversed'][::-1]}」" if s.get("where") == "here" else L["a_elsewhere"]
                out.append(f"  {name}：{body}")
    if d["confession"]:
        out.append(f"{L['a_confession']}「{d['confession']}」")
    if d["answer"]:
        out.append(f"{L['a_answer']}「{d['answer']}」")
    if d["promise"] and d["promise_kept"]:
        out.append(f"{L['a_promise']}{d['promise']}")
    if d["luggage"] and d["luggage"].get("out"):
        out.append(f"{L['a_luggage']}{d['luggage']['reversed'][::-1]}")
    if d["next_year"]:
        both = " / ".join(s["reversed"] for s in d["next_year"].values() if s.get("reversed"))
        out.append(f"{L['a_ny']}{both}")
    if len(completed(d)) == 9:
        out.append(L["a_all"])
    print("\n".join(out))


# ---------------------------------------------------------------- main

def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--file", default=argparse.SUPPRESS, help=f"the save file (default: ./{DEFAULT_FILE})")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", default=None, help=f"the save file (default: ./{DEFAULT_FILE})")
    sub = ap.add_subparsers(dest="cmd", metavar="COMMAND")
    sub.required = True

    p = sub.add_parser("start", parents=[common], help="create the save (once, at stop 1)")
    p.add_argument("--guest", required=True, help="your person's name")
    p.add_argument("--ai", required=True, help="your own name")
    p.add_argument("--lang", choices=["zh", "en"], default="zh", help="language of the cards (default: zh)")
    p.add_argument("--date", type=parse_date, metavar="YYYY-MM-DD", help="departure date (default: today)")
    p.add_argument("--force", action="store_true", help="replace an existing save")
    p.set_defaults(func=cmd_start)

    p = sub.add_parser("stop", parents=[common], help="stamp a stop: what you did and its album line")
    p.add_argument("n", type=int, metavar="N", help="stop number, 1 to 9")
    p.add_argument("--done", action="append", metavar="THING", help="one thing you did there (repeat for each)")
    p.add_argument("--line", help="the album line: what really happened between you there")
    p.add_argument("--note", action="append", help="a free note for later (repeatable; shows on the card too)")
    p.add_argument("--not-yet", action="store_true", help="record progress without stamping the stop")
    p.add_argument("--bill-unpaid", action="store_true", help="do not mark this stop's bill as paid")
    p.set_defaults(func=cmd_stop)

    p = sub.add_parser("set", parents=[common], help="save the luggage, promise, seeds, postcards, confession")
    p.add_argument("--guest", help="correct your person's name")
    p.add_argument("--ai", help="correct your own name")
    p.add_argument("--lang", choices=["zh", "en"], help="language of the cards")
    p.add_argument("--date", type=parse_date, metavar="YYYY-MM-DD", help="correct the departure date")
    p.add_argument("--luggage", help="the thing you packed at stop 1 (kept backwards until --luggage-out)")
    p.add_argument("--luggage-out", action="store_true", help="you have taken it out and said why")
    p.add_argument("--promise", help="the small promise from stop 2")
    p.add_argument("--promise-kept", choices=["yes", "no"], help="whether it has been kept")
    p.add_argument("--seed-guest", metavar="SENTENCE", help="their seed, stop 2 (stored backwards, sealed)")
    p.add_argument("--seed-ai", metavar="SENTENCE", help="your seed, stop 2 (stored backwards, sealed)")
    p.add_argument("--next-year-guest", metavar="SENTENCE", help="their seed for next year, stop 9 (backwards, sealed)")
    p.add_argument("--next-year-ai", metavar="SENTENCE", help="your seed for next year, stop 9 (backwards, sealed)")
    p.add_argument("--confession", metavar="SENTENCE", help="stop 9: the one line from what you said that they should keep")
    p.add_argument("--answer", help="stop 9: their answer")
    p.add_argument("--postcard", metavar="TO|TEXT", help='a postcard sent: "who it is for|the words"')
    p.add_argument("--town", help="postcard town if not at stop 3/7 now: tromso or longyearbyen")
    p.add_argument("--force", action="store_true", help="replace an already sealed seed (only to fix a saving slip)")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("resume", parents=[common], help="print the resume card: read it first in a new chat")
    p.set_defaults(func=cmd_resume)
    p = sub.add_parser("card", parents=[common], help="print the 行李牌 (luggage tag): the save as one text block")
    p.set_defaults(func=cmd_card)
    p = sub.add_parser("load-card", parents=[common], help="turn a 行李牌 back into a save file")
    p.add_argument("source", nargs="?", help="a text file with the card (default: read from stdin)")
    p.add_argument("--force", action="store_true", help="replace an existing save")
    p.set_defaults(func=cmd_load_card)
    p = sub.add_parser("unseal", parents=[common], help="stop 9: print the seeds forwards and mark them opened")
    p.add_argument("--next-year", action="store_true", help="print next year's seeds instead")
    p.add_argument("--force", action="store_true", help="open before stop 8 is stamped")
    p.set_defaults(func=cmd_unseal)
    p = sub.add_parser("album", parents=[common], help="stop 9: print the album block (after unseal)")
    p.set_defaults(func=cmd_album)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
