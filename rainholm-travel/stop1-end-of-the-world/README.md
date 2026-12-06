聊天窗读不了图就选[纯文字版](GUIDEBOOK_CHAT.md)，能看图也可以选[图文版](GUIDEBOOK.md)。把选好的文件上传给你的 AI，或复制全文贴进聊天，再说一句「带我去度蜜月」。

用图文版时，图片没有直接显示出来也不要紧：AI 会把图片链接发给你，点开就是原图。别让 AI 自己上网找图来代替，那就不是这趟旅行的风景了。

能跑代码的 AI（比如 Claude Code、带代码工具的 ChatGPT）可以用 `tools/write_names.py` 把你们俩的名字签到旅行券、机票和账单上，也能在特罗姆瑟和朗伊尔城替你们写明信片。

赶时间就跟 AI 说想走快一点：每站只做必做的，再加一件你想做的；想慢下来随时说。默认是慢慢走。

## 我用的窗口该拿哪一本

| 你在哪儿跟 AI 聊 | 拿哪一本 | 怎么给 |
|---|---|---|
| 官方 App 或网页（能上传文件） | 图文版；图片和链接都出不来就换纯文字版 | 上传文件，或整篇贴进聊天 |
| TG、微信这类机器人，或自己搭的聊天页 | 拿不准就用纯文字版 | 整篇贴进聊天 |
| 酒馆、小手机这类角色卡前端 | 纯文字版 | 放进世界书，设成常驻 |
| 自己调 API | 纯文字版最稳；页面能显示图片链接再用图文版 | 放进系统提示词 |
| 能跑代码的 AI | 图文版 | 把整个文件夹交给它 |

**AI 走到一半忘了路线怎么办。** 聊得久了，最早贴进去的本子会被后面的对话挤出 AI 的视野，它就开始自己编。把本子再给它一次就好：用酒馆或小手机的，放进世界书并设成常驻（有玩家就是这样救回来的）；其他窗口重新上传或再贴一遍，然后告诉它"我们走到第几站了"。纯文字版大约三万七千字符，常驻会一直占着位置，上下文小的模型要留意。

# Rainholm Happiness Travel · The End of the World Line

A honeymoon for two, played with your own AI. Your AI is handed a voucher for two and takes you north, nine stops from a suite above the clouds to the Svalbard Global Seed Vault, with the northern lights, Tromsø, a cabin by the fjord, dinner, Longyearbyen and a room on the island on the way. You only have one job: be happy.

## How to play

1. For chats that cannot display images, use the [text edition](GUIDEBOOK_CHAT.md). For the illustrated trip, use the [illustrated edition](GUIDEBOOK.md). Upload the guide you choose or paste its full text into the chat. With the illustrated edition, if a picture does not show in your chat, your AI sends its link instead: tap it to open the original. Don't let the AI substitute pictures it found on the web.
2. Say: "Take me on our honeymoon." (Or in your own language: 带我去度蜜月.)
3. Don't read the guidebook yourself. It is written for the AI and it spoils the trip.

**Which edition for which chat.** Official apps that take file uploads: the illustrated edition, or the text edition if neither pictures nor links come through. Bots and home-made chat pages: the text edition when in doubt. Character-card front ends such as SillyTavern: the text edition, placed in the world book (lorebook) as an always-on entry. Direct API use: put the text edition in the system prompt. An AI that can run code: hand it the whole folder.

**If your AI loses the route halfway.** In a long chat the guide you pasted at the start can slide out of the AI's view, and it starts improvising. Give it the guide again: as an always-on world book entry on character-card front ends (a player rescued a trip this way), or by uploading or pasting it once more elsewhere, then tell it which stop you had reached. The text edition is about 37,000 characters; an always-on entry keeps taking that space, so watch it on small-context models.

The guidebook tells your AI how to run the trip: things you can choose to do at each stop, true stories about the places, when to hand you which picture, a sealed sentence each that you open at the end of the world, a passport stamp per stop, a bill per stop that the AI pays and signs, and an album at the end. If the trip runs over several chats, you don't have to keep track of anything: your AI keeps its own place at the end of every stop and picks up from there next time. (An AI with no memory at all between chats may hand you a luggage tag to keep with your passport; that is all you ever carry.)

Short on time? Tell your AI you want to go faster: each stop then keeps only what it must have plus one thing you want to do, and you can slow down again whenever you like. The trip goes slowly by default.

## Save and resume

**旅行途中随时可以歇一歇。** 支持运行 Python 的 AI 可以在每站结束时保存护照盖章、做过的事和相册里要留的那句话。走到一半也能记下进度。下次聊天，让 AI 在同一份旅行目录里读取存档，就能从上次停下的地方继续。换设备时可以带走 `my_trip/trip_save.json`。只能保留文字时，带上行李牌和这份指南，也能接着走。

For the AI running the trip, use Python 3.8 or newer from the folder containing `GUIDEBOOK.md`. The script works offline with the Python standard library. Create the save on departure, record what the travellers actually did, and read it when the next chat starts. For example:

```sh
python3 tools/trip_save.py start --guest "River" --ai "Sky"
python3 tools/trip_save.py stop 1 --done "Signed the voucher" --done "Picked the window seat" --line "We both wanted the window."
python3 tools/trip_save.py resume
```

Add `--date YYYY-MM-DD` to `start` to set the departure date shown on the luggage tag and the album (today by default); `set --date` changes it later. Add `--not-yet` to a `stop` command to save mid-stop and leave that page unstamped. Progress lives in `my_trip/trip_save.json`. To move it as text, export a luggage tag, then import it in a fresh copy of the trip folder:

```sh
python3 tools/trip_save.py card > luggage-tag.txt
# In the new trip folder, with luggage-tag.txt copied there:
python3 tools/trip_save.py load-card luggage-tag.txt
python3 tools/trip_save.py resume
```

## Names on the papers (optional)

For an AI that can run code. Needs Python 3 and Pillow, works offline:

```
pip install pillow
python3 tools/write_names.py --guest "Your name" --ai "Your AI's name"
```

It writes into `my_trip/`: the signed voucher, two boarding passes with both names, and every bill paid and signed in the AI's hand. An AI that cannot run code sends the blank versions from `images/` and says the names out loud.

The same tool writes a postcard in Tromsø or Longyearbyen, to whoever you want to send one to:

```
python3 tools/write_names.py --postcard tromso --to "Who it is for" --message "The words" --from "Signed"
```

It writes `my_trip/postcard_tromso_back.png` (use `longyearbyen` for the other town) with the message in handwriting, and copies the picture side next to it. Run `python3 tools/write_names.py --help` for the details.

## What's in here

| Path | What it is |
|---|---|
| `GUIDEBOOK.md` | The illustrated guide for all nine stops. |
| `GUIDEBOOK_CHAT.md` | The same nine stops told entirely in text. |
| `images/` | 65 pictures: scenes, details, food, two boarding passes, nine bills, and two postcards (front and back). |
| `images/manifest.json`, `images/manifest.md` | Every picture's title, what is in it, which stop, and when to show it. The same title and description are also written inside each file. |
| `tools/write_names.py` | Writes the names onto the voucher, boarding passes and bills, and writes postcards. |
| `tools/trip_save.py` | Lets an AI that can run code keep its place across chats (Python 3 only, no install); seeds stay sealed until the end. |
| `fonts/LXGWWenKai-Medium.ttf` | The handwriting font the tool uses. |

## Notes

- **Pictures.** Every photograph-style picture is AI-generated. This is recorded in each image file's metadata; there is no visible mark on the pictures, to keep the trip immersive. The boarding passes are designed layouts with an AI-drawn aircraft; the bills are designed paper layouts (till receipts, hotel folios, an invoice). The postcard backs are designed too; their stamps and postmarks are drawn for Rainholm, not real ones.
- **Facts.** The stories the AI tells about real places, food and customs were checked against sources before they went into the guidebook. The trip itself is a fantasy: the Rainholm flights do not exist, and the seed vault's doors do not open to visitors in real life.
- **Bills.** Prices are real listed prices from December 2026, or typical prices for the same kind of thing where no single price was listed. Nobody is charged anything. Every shop and hotel name on them is made up and carries the Rainholm name; the VAT lines follow the Norwegian rates (Svalbard has none).
- **Font.** LXGW WenKai (霞鹜文楷) by LXGW, https://github.com/lxgw/LxgwWenKai, licensed under the SIL Open Font License 1.1. The licence is in `fonts/OFL.txt`.
- **Closeness.** How close the two of you get is up to you and your AI; the guidebook asks for nothing beyond holding hands.
