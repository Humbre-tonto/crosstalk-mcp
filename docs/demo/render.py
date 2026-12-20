"""Render the Crosstalk DevDuo demo from a real relay run (events.json) to raw RGB frames on stdout.

Every message id, type, body, recipient and status shown comes from what the relay returned;
only the pacing (when each line appears on screen) is set here so the story reads in ~30 s.
Usage: python render.py events.json FPS | ffmpeg -f rawvideo -pix_fmt rgb24 -s 1280x720 -r FPS -i - ...
"""
import json, sys
from PIL import Image, ImageDraw, ImageFont

EV = json.load(open(sys.argv[1]))
FPS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
W, H = 1280, 720
DUR = 30.0

# brand palette (dark theme of python/ui.html and site/index.html)
BG, BG2, SURF, SURF2 = (10, 14, 19), (12, 17, 25), (17, 24, 35), (20, 29, 41)
LINE, LINE2 = (35, 48, 64), (26, 38, 52)
TEXT, HEAD, MUTED, FAINT = (231, 238, 247), (243, 247, 252), (139, 154, 174), (95, 111, 131)
A, B = (255, 125, 94), (60, 224, 209)
GREEN, AMBER = (74, 222, 128), (251, 191, 36)

MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONOB = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
INTER = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
INTERSB = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INTERB = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
INTERXB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
f = lambda p, s: ImageFont.truetype(p, s)
M13, M13B, M12, M11 = f(MONO, 13), f(MONOB, 13), f(MONO, 12), f(MONO, 11)
I12, I13, I14SB, I15SB = f(INTER, 12), f(INTER, 13), f(INTERSB, 14), f(INTERSB, 15)
CAP, TITLE, SUB = f(INTERSB, 25), f(INTERXB, 52), f(INTER, 22)
BIGMONO = f(MONOB, 46)

# ---- real data from the run ----
res = {}
order = []
for e in EV["events"]:
    if e["kind"] == "result":
        order.append((e["actor"], e["tool"], e["result"]))
posts = [r for (a, t, r) in order if t in ("post_message", "POST messages")]
msg = {m["id"]: m for m in posts}
m1, m2, m3, m4, m5, m6 = [p["id"] for p in posts]
sess_end = [r for (a, t, r) in order if t == "get_session"][-1]
start = [r for (a, t, r) in order if t == "start_session"][0]
assert msg[m2]["recipient"] == "mohamed" and msg[m3]["reply_to"] == m2

def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

# ---- timeline ----
# Agent transcript entries: (t, kind, text) ; kind: prompt/call/arg/body/ok/wait/res
def typed(t0, s, cps=34):
    return (t0, s, cps)

A_LINES = [
    (3.3, "prompt", "Share the todos API with the frontend agent"),
    (4.7, "call", "crosstalk · post_message"),
    (4.7, "arg", f"channel={msg[m1]['channel']}  type={msg[m1]['type']}"),
    *[(5.0 + i * 0.12, "body", ln) for i, ln in enumerate(msg[m1]["body"].split("\n"))],
    (5.9, "ok", f"stored #{m1}"),
    (6.5, "call", "crosstalk · wait_for_message"),
    (6.5, "wait", "waiting for replies…"),
    (13.5, "res", f"#{m3} ANSWER from {msg[m3]['sender']}: {msg[m3]['body']}"),
    (14.4, "call", "crosstalk · post_message"),
    (14.4, "arg", f"type={msg[m4]['type']}  reply_to=#{msg[m4]['reply_to']}"),
    *[(14.7 + i * 0.12, "body", ln) for i, ln in enumerate(msg[m4]["body"].split("\n"))],
    (15.4, "ok", f"stored #{m4}"),
    (18.7, "call", "crosstalk · post_message"),
    (18.7, "arg", f"type={msg[m6]['type']}  \"{msg[m6]['body']}\""),
    (19.4, "ok", f"stored #{m6}"),
    (20.3, "call", "crosstalk · get_session"),
    (20.8, "ok", f"{sess_end['status']}  (2 of 2 DONE)"),
]
B_LINES = [
    (3.6, "prompt", "Build the todo UI against the backend's API"),
    (4.9, "call", "crosstalk · wait_for_message"),
    (4.9, "wait", "since_id=0  waiting…"),
    (5.95, "res", f"#{m1} CONTRACT from {msg[m1]['sender']}"),
    (7.7, "call", "crosstalk · post_message"),
    (7.7, "arg", f"type={msg[m2]['type']}  recipient={msg[m2]['recipient']}"),
    (8.0, "body", msg[m2]["body"]),
    (8.9, "ok", f"stored #{m2}"),
    (9.3, "call", "crosstalk · wait_for_message"),
    (9.3, "wait", "waiting for the answer…"),
    (15.45, "res", f"#{m4} CONTRACT v2 from {msg[m4]['sender']}"),
    (16.6, "call", "crosstalk · post_message"),
    (16.6, "arg", f"type={msg[m5]['type']}  \"{msg[m5]['body']}\""),
    (17.4, "ok", f"stored #{m5}"),
]
FEED_T = {m1: 5.9, m2: 8.9, m3: 13.2, m4: 15.4, m5: 17.4, m6: 19.4}
ANSWER_TYPE = (10.9, 12.6)  # human types the answer
ANSWER_SENT = 13.2
SESSION_CLOSED = 19.4
CAPTIONS = [
    (3.0, 7.0, "The backend agent posts its API contract."),
    (7.0, 10.6, "The frontend agent wakes the moment it lands, and asks you."),
    (10.6, 15.6, "You answer once."),
    (15.6, 25.0, "Contract locked. Both agents sign off."),
]

# ---- helpers ----
def wrap(text, font, width):
    out = []
    for para in text.split("\n"):
        words, cur = para.split(" "), ""
        for w_ in words:
            cand = (cur + " " + w_) if cur else w_
            if font.getlength(cand) <= width:
                cur = cand
            else:
                if cur:
                    out.append(cur)
                while font.getlength(w_) > width:  # hard-split long tokens
                    k = len(w_)
                    while font.getlength(w_[:k]) > width:
                        k -= 1
                    out.append(w_[:k]); w_ = w_[k:]
                cur = w_
        out.append(cur)
    return out

def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, r, fill=fill, outline=outline, width=width)

def window(d, x0, y0, x1, y1, title, sub, color):
    rrect(d, (x0, y0, x1, y1), 12, fill=SURF, outline=LINE)
    rrect(d, (x0, y0, x1, y0 + 40), 12, fill=SURF2)
    d.rectangle((x0 + 1, y0 + 28, x1 - 1, y0 + 40), fill=SURF2)
    d.line((x0, y0 + 40, x1, y0 + 40), fill=LINE)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((x0 + 14 + i * 16, y0 + 15, x0 + 24 + i * 16, y0 + 25), fill=c)
    d.ellipse((x0 + 70, y0 + 15, x0 + 80, y0 + 25), fill=color)
    d.text((x0 + 88, y0 + 11), title, font=I14SB, fill=HEAD)
    d.text((x1 - 14 - I12.getlength(sub), y0 + 13), sub, font=I12, fill=MUTED)

def draw_transcript(d, x0, y0, x1, y1, lines, t, color):
    width = x1 - x0 - 32
    y = y0 + 52
    rows = []
    for (ts, kind, txt) in lines:
        if t < ts:
            continue
        if kind == "prompt":
            n = int((t - ts) * 34)
            shown = txt[:n]
            rows.append(("prompt", shown, n < len(txt)))
        else:
            rows.append((kind, txt, False))
    # render, scroll if needed
    rendered = []
    for kind, txt, typing in rows:
        if kind == "prompt":
            for i, ln in enumerate(wrap(txt + ("▌" if typing else ""), M13, width - 18)):
                rendered.append((("❯ " if i == 0 else "  ") + ln, TEXT, M13B if i == 0 else M13, 2 if i == 0 else 0))
            rendered.append(("", TEXT, M13, 6))
        elif kind == "call":
            rendered.append(("● " + txt, color, M13B, 4))
        elif kind == "arg":
            for ln in wrap(txt, M12, width - 22):
                rendered.append(("  " + ln, MUTED, M12, 0))
        elif kind == "body":
            for ln in wrap(txt, M12, width - 34):
                rendered.append(("  │ " + ln, (196, 207, 222), M12, 0))
        elif kind == "ok":
            rendered.append(("  └ " + txt, GREEN, M12, 0))
        elif kind == "wait":
            rendered.append(("  └ " + txt, AMBER, M12, 0))
        elif kind == "res":
            for i, ln in enumerate(wrap(txt, M12, width - 34)):
                rendered.append((("  └ " if i == 0 else "    ") + ln, (163, 230, 245), M12, 0))
    # remove a "wait" line once its result arrived (spinner replaced)
    lh = 18
    total = sum(lh + gap for (_, _, _, gap) in rendered)
    avail = y1 - y - 14
    skip = max(0, total - avail)
    yy = y - skip
    for (txt, col, fnt, gap) in rendered:
        yy += gap
        if yy >= y - 2:
            d.text((x0 + 16, yy), txt, font=fnt, fill=col)
        yy += lh

def badge(d, x, y, text, fg, bg):
    w = M11.getlength(text) + 12
    rrect(d, (x, y, x + w, y + 17), 4, fill=bg)
    d.text((x + 6, y + 2), text, font=M11, fill=fg)
    return x + w + 6

def sender_color(s):
    return A if s == "be-agent" else B if s == "fe-agent" else (167, 139, 250)

def draw_feed(d, x0, y0, x1, y1, t):
    width = x1 - x0 - 28
    comp_h = 74
    y = y0 + 50
    cards = []
    for mid in [m1, m2, m3, m4, m5, m6]:
        ts = FEED_T[mid]
        if t < ts:
            continue
        m = msg[mid]
        lines = wrap(m["body"], M12, width - 44)
        h = 26 + len(lines) * 16 + 8
        cards.append((mid, m, lines, h, ts))
    total = sum(h + 8 for *_, h, _ in cards)
    avail = (y1 - comp_h - 10) - y
    yy = y - max(0, total - avail)
    for mid, m, lines, h, ts in cards:
        a = ease((t - ts) / 0.35)
        off = int((1 - a) * 14)
        is_q = m["type"] == "QUESTION"
        answered = is_q and t >= ANSWER_SENT
        border = A if (is_q and not answered) else LINE2
        if yy + h >= y:
            top = max(yy + off, y - 6)
            rrect(d, (x0 + 12, yy + off, x1 - 12, yy + off + h), 8,
                  fill=(28, 22, 24) if (is_q and not answered) else SURF2, outline=border,
                  width=2 if (is_q and not answered) else 1)
            sc = sender_color(m["sender"])
            d.ellipse((x0 + 22, yy + off + 8, x0 + 38, yy + off + 24), fill=sc)
            d.text((x0 + 26 if m["sender"] != "mohamed" else x0 + 25, yy + off + 9),
                   m["sender"][0].upper(), font=f(INTERB, 11), fill=BG)
            bx = x0 + 46
            d.text((bx, yy + off + 8), m["sender"], font=I13, fill=HEAD)
            bx += I13.getlength(m["sender"]) + 8
            kind = m["type"]
            if kind == "QUESTION":
                bx = badge(d, bx, yy + off + 8, f"QUESTION → {m['recipient']}", BG, A)
                bx = badge(d, bx, yy + off + 8, "ANSWERED" if answered else "OPEN",
                           BG if answered else HEAD, GREEN if answered else (90, 40, 34))
            elif kind == "ANSWER":
                bx = badge(d, bx, yy + off + 8, f"ANSWER ↩ #{m['reply_to']}", BG, GREEN)
            elif kind == "DONE":
                bx = badge(d, bx, yy + off + 8, "DONE", BG, (148, 163, 184))
            else:
                bx = badge(d, bx, yy + off + 8, kind, HEAD, (37, 52, 72))
            d.text((x1 - 22 - M11.getlength(f"#{mid}"), yy + off + 10), f"#{mid}", font=M11, fill=FAINT)
            for i, ln in enumerate(lines):
                d.text((x0 + 46, yy + off + 30 + i * 16), ln, font=M12, fill=(200, 210, 224))
        yy += h + 8
    # composer (the human, mohamed)
    cy0 = y1 - comp_h
    d.line((x0, cy0 - 6, x1, cy0 - 6), fill=LINE)
    notify = FEED_T[m2] <= t < ANSWER_SENT
    lab = "mohamed (you)"
    d.ellipse((x0 + 16, cy0 + 4, x0 + 26, cy0 + 14), fill=(167, 139, 250))
    d.text((x0 + 32, cy0), lab, font=I13, fill=HEAD)
    if notify:
        pulse = 0.5 + 0.5 * abs(((t * 1.6) % 2) - 1)
        col = tuple(int(BG2[i] + (A[i] - BG2[i]) * pulse) for i in range(3))
        txt = f"fe-agent asked you a question (#{m2})"
        w_ = I12.getlength(txt) + 16
        rrect(d, (x1 - 16 - w_, cy0 - 2, x1 - 16, cy0 + 17), 9, fill=col)
        d.text((x1 - 8 - w_, cy0 + 1), txt, font=I12, fill=HEAD)
    box = (x0 + 14, cy0 + 24, x1 - 14, cy0 + 60)
    rrect(d, box, 8, fill=BG2, outline=A if notify and t >= ANSWER_TYPE[0] else LINE)
    a0, a1 = ANSWER_TYPE
    if a0 <= t < ANSWER_SENT:
        full = msg[m3]["body"]
        n = int(len(full) * min(1.0, (t - a0) / (a1 - a0)))
        x = badge(d, box[0] + 8, box[1] + 9, f"ANSWER ↩ #{m2}", BG, GREEN)
        cursor = "▌" if int(t * 3) % 2 == 0 else ""
        d.text((x + 2, box[1] + 9), full[:n] + cursor, font=M12, fill=TEXT)
        if t >= a1:
            d.text((box[2] - 54, box[1] + 9), "Enter ⏎", font=M11, fill=MUTED)
    else:
        d.text((box[0] + 12, box[1] + 10), "Message #be-to-fe", font=I13, fill=FAINT)

def topbar(d, t):
    d.text((28, 18), "crosstalk", font=f(INTERXB, 20), fill=HEAD)
    d.text((28 + f(INTERXB, 20).getlength("crosstalk") + 8, 24), "-mcp", font=M13, fill=MUTED)
    s = "relay  http://relay:8765/mcp"
    x = 300
    d.ellipse((x, 26, x + 9, 35), fill=GREEN)
    d.text((x + 16, 22), s, font=M13, fill=TEXT)
    x += 16 + M13.getlength(s) + 26
    d.text((x, 22), "channel #be-to-fe", font=M13, fill=MUTED)
    x += M13.getlength("channel #be-to-fe") + 26
    closed = t >= SESSION_CLOSED
    lab = "session closed · 2/2 DONE" if closed else "session active"
    bw = M12.getlength(lab) + 20
    rrect(d, (x, 19, x + bw, 39), 10, fill=(20, 60, 40) if closed else (37, 52, 72))
    d.text((x + 10, 22), lab, font=M12, fill=GREEN if closed else TEXT)

def caption(d, t):
    for (a, b, txt) in CAPTIONS:
        if a <= t < b:
            alpha = min(ease((t - a) / 0.35), ease((b - t) / 0.35))
            col = tuple(int(BG[i] + (HEAD[i] - BG[i]) * alpha) for i in range(3))
            w_ = CAP.getlength(txt)
            d.text(((W - w_) / 2, H - 52), txt, font=CAP, fill=col)

def fade(img, k):
    if k >= 1:
        return img
    return Image.blend(Image.new("RGB", (W, H), BG), img, max(0.0, k))

def title_card(t):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for gx in range(0, W, 32):
        for gy in range(0, H, 32):
            d.point((gx, gy), fill=(28, 36, 48))
    l1 = "Two agents. Two machines."
    l2 = "One relay."
    d.text(((W - TITLE.getlength(l1)) / 2, 270), l1, font=TITLE, fill=HEAD)
    d.text(((W - TITLE.getlength(l2)) / 2, 336), l2, font=TITLE, fill=B)
    s = "crosstalk-mcp · open-source cross-machine relay for coding agents"
    d.text(((W - SUB.getlength(s)) / 2, 420), s, font=SUB, fill=MUTED)
    return img

def end_card():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for gx in range(0, W, 32):
        for gy in range(0, H, 32):
            d.point((gx, gy), fill=(28, 36, 48))
    cmd = "$ uvx crosstalk-mcp"
    w_ = BIGMONO.getlength(cmd)
    rrect(d, ((W - w_) / 2 - 32, 236, (W + w_) / 2 + 32, 320), 16, fill=SURF, outline=LINE)
    d.text(((W - w_) / 2, 252), "$", font=BIGMONO, fill=B)
    d.text(((W - w_) / 2 + BIGMONO.getlength("$ "), 252), "uvx crosstalk-mcp", font=BIGMONO, fill=HEAD)
    l = "or  npx @humbre-tonto/crosstalk-mcp python"
    d.text(((W - f(MONO, 17).getlength(l)) / 2, 344), l, font=f(MONO, 17), fill=MUTED)
    l2 = "cross-talk.dev  ·  github.com/Humbre-tonto/crosstalk-mcp  ·  MIT"
    d.text(((W - SUB.getlength(l2)) / 2, 410), l2, font=SUB, fill=TEXT)
    return img

def main_frame(t):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    topbar(d, t)
    y0, y1 = 64, 650
    window(d, 24, y0, 424, y1, "laptop-a · be-agent", "Claude Code", A)
    window(d, 440, y0, 840, y1, "relay · #be-to-fe", "live stream", (167, 139, 250))
    window(d, 856, y0, 1256, y1, "laptop-b · fe-agent", "Claude Code", B)
    draw_transcript(d, 24, y0, 424, y1, A_LINES, t, A)
    draw_feed(d, 440, y0, 840, y1, t)
    draw_transcript(d, 856, y0, 1256, y1, B_LINES, t, B)
    caption(d, t)
    return img

TITLE_END, END_START = 2.9, 24.8
TI, EI = title_card(t=0), end_card()
import os
if os.environ.get("STILLS"):
    for ts in [float(x) for x in os.environ["STILLS"].split(",")]:
        fr = TI if ts < TITLE_END else (EI if ts >= END_START else main_frame(ts))
        fr.save(f"still_{ts:05.1f}.png")
    sys.exit(0)
out = sys.stdout.buffer
n = int(DUR * FPS)
for i in range(n):
    t = i / FPS
    if t < TITLE_END:
        frame = fade(TI, min(t / 0.4, (TITLE_END - t) / 0.3))
    elif t < END_START:
        frame = fade(main_frame(t), (t - TITLE_END) / 0.3)
        if t > END_START - 0.3:
            frame = fade(frame, (END_START - t) / 0.3)
    else:
        frame = fade(EI, min((t - END_START) / 0.4, (DUR - t) / 0.5 + 0.0) if t > DUR - 0.5 else (t - END_START) / 0.4)
    out.write(frame.tobytes())
