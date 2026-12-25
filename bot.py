import os, sys, json, time, hashlib, subprocess, re, html, urllib.parse
import requests, feedparser
from PIL import Image, ImageDraw, ImageFont

E = os.environ
TG = f"https://api.telegram.org/bot{E['TG_TOKEN']}"
CHAT = str(E["TG_CHAT_ID"])
MODEL = E.get("GEMINI_MODEL") or "gemini-flash-lite-latest"
REPO = E["GITHUB_REPOSITORY"]
FETCH_EVERY = 2 * 3600      # news check: 2 hours
MAX_PER_RUN = 5             # one check-ku max drafts

# ---- template settings: un template vandha idha maathalam ----
TEMPLATE = "template.jpg"
PAGE_ID = "Seidhi Surukkam"  # un Instagram ID peru inga maathu
BOX = (80, 300, 1000, 1150)  # text area: left, top, right, bottom
TITLE_COLOR, BODY_COLOR = "#FFD400", "#FFFFFF"
FONT = "/usr/share/fonts/truetype/noto/NotoSansTamil-%s.ttf"

QUERIES = ["தமிழ்நாடு when:1d", "தமிழக அரசியல் when:1d", "இந்தியா முக்கிய செய்தி when:1d",
           "விளையாட்டு when:1d", "தங்கம் விலை when:1d", "சென்செக்ஸ் நிஃப்டி when:1d",
           "டாலர் ரூபாய் மதிப்பு when:1d",
           "தமிழ் சினிமா when:1d", "கல்வி தேர்வு பள்ளி விடுமுறை when:1d", "வேலைவாய்ப்பு அறிவிப்பு when:1d",
           "வானிலை மழை எச்சரிக்கை when:1d", "தொழில்நுட்பம் when:1d", "உலக செய்தி when:1d"]

def load():
    try:
        with open("state.json", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {"seen": [], "pending": {}, "offset": 0, "last_fetch": 0}

def save(s):
    s["seen"] = s["seen"][-1500:]
    with open("state.json", "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)

def tg(method, **kw):
    return requests.post(f"{TG}/{method}", timeout=60, **kw).json()

def say(text):
    tg("sendMessage", data={"chat_id": CHAT, "text": text[:4000]})

def publish(p):
    token = E["IG_TOKEN"]
    host = "https://graph.facebook.com" if token.startswith("EAA") else "https://graph.instagram.com"
    base = f"{host}/{E['IG_USER_ID']}"
    url = f"https://raw.githubusercontent.com/{REPO}/main/{p['image']}"
    r = requests.post(base + "/media", timeout=60,
                      data={"image_url": url, "caption": p["caption"], "access_token": token}).json()
    if "id" not in r:
        raise RuntimeError(r.get("error", {}).get("message", r))
    for _ in range(12):
        st = requests.get(f"{host}/{r['id']}", timeout=30,
                          params={"fields": "status_code", "access_token": token}).json()
        if st.get("status_code") == "FINISHED":
            break
        time.sleep(5)
    r = requests.post(base + "/media_publish", timeout=60,
                      data={"creation_id": r["id"], "access_token": token}).json()
    if "id" not in r:
        raise RuntimeError(r.get("error", {}).get("message", r))

def approvals(s):
    res = tg("getUpdates", data={"offset": s["offset"], "timeout": 0,
                                 "allowed_updates": json.dumps(["message", "callback_query"])})
    if not res.get("ok"):
        raise RuntimeError(f"Telegram: {res.get('description')}")
    if E.get("GITHUB_EVENT_NAME") == "workflow_dispatch":  # manual run-la report
        ups = res.get("result", [])
        clicks = [u["callback_query"] for u in ups if "callback_query" in u]
        mine = sum(str(q["message"]["chat"]["id"]) == CHAT for q in clicks)
        say(f"🔎 Check: updates {len(ups)}, clicks {len(clicks)}, un chat clicks {mine}, waiting drafts {len(s['pending'])}")
    for u in res.get("result", []):
        s["offset"] = u["update_id"] + 1
        q = u.get("callback_query")
        m = u.get("message")
        if q and str(q["message"]["chat"]["id"]) == CHAT:
            action, key = q["data"].split(":")
            tg("answerCallbackQuery", data={"callback_query_id": q["id"]})
        elif m and str(m["chat"]["id"]) == CHAT:  # draft-kku "ok" / "no" reply
            action = m.get("text", "").strip().lower()
            if action not in ("ok", "no"):
                continue
            original = m.get("reply_to_message", {}).get("text", "").strip()
            key = next((k for k, v in s["pending"].items()
                        if v["caption"][:4000].strip() == original), None)
            if key is None:
                say("⚠️ Draft-oda text message-kku (buttons irukkuradhu) reply panni ok nu anuppu.")
                continue
        else:
            continue
        p = s["pending"].pop(key, None)
        save(s)  # pop first: same post twice aagadhu
        if not p:
            say("⚠️ Indha draft bot list-la illa (pazhaya draft, illa state.json delete aayirukku). Pudhu draft-la click pannu.")
            continue
        if action == "no":
            say("❌ Skip pannitten: " + p["title"])
            continue
        try:
            publish(p)
            say("✅ Post aayiduchu: " + p["title"])
        except Exception as ex:
            s["pending"][key] = p
            say(f"⚠️ Post aagala: {ex}\nThirumba ✅ click pannu.")
        save(s)

def headlines(s):
    out = []
    for q in QUERIES:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": q, "hl": "ta", "gl": "IN", "ceid": "IN:ta"})
        for e in feedparser.parse(url).entries[:8]:
            h = hashlib.sha1(e.title.encode()).hexdigest()[:10]
            if h not in s["seen"]:
                s["seen"].append(h)
                summary = re.sub("<[^>]+>", " ", html.unescape(e.get("summary", "")))
                out.append({"title": e.title, "info": summary[:300], "date": e.get("published", "")})
    return out

def dollar():
    try:
        d = requests.get("https://open.er-api.com/v6/latest/USD", timeout=30).json()
        return f"1 USD = ₹{d['rates']['INR']:.2f} ({d['time_last_update_utc'][:16]})"
    except Exception:
        return ""

def trends():
    feed = feedparser.parse("https://trends.google.com/trending/rss?geo=IN")
    return ", ".join(e.title for e in feed.entries[:20])

def pick(items, recent):
    prompt = f"""You edit a Tamil news page. From the headlines, pick at most {MAX_PER_RUN} important or widely interesting items, from different categories where possible
(Tamil Nadu, India, world, politics, sports, movies, education, jobs, weather, technology, gold, dollar, share market).
For movies use only confirmed announcements and releases, no celebrity private life.
If nothing is truly important, return []. Skip gossip, rumours, opinion, graphic crime, and anything
similar to these already drafted: {recent}
Use only facts present in the input. Never invent numbers or names. Write in your own words.
Stay politically neutral.
Return a JSON array of objects: "title" (Tamil, max 8 words), "body" (Tamil, max 30 words),
"source" (publisher name from the headline),
"hook" (one Tamil line that makes a new reader stop; truthful, no clickbait),
"question" (one short neutral Tamil question inviting comments; for deaths or tragedies use ""),
"keywords" (list of 8 English search phrases people would type),
"hashtags" (list of exactly 5 English hashtags, specific to this story; mix popular and niche).
Today's Google Trends in India, use one ONLY if it truly matches the story: {trends()}
Exchange rate reference: {dollar()}
Headlines: {json.dumps(items, ensure_ascii=False)}"""
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": E["GEMINI_KEY"]}, timeout=120,
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    r.raise_for_status()
    return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])[:MAX_PER_RUN]

def runs(text, font):
    # Tamil font-la English letters illa, so adhukku vera font
    bold = "Bold" if "Bold" in font.path else "Regular"
    latin = ImageFont.truetype(FONT.replace("SansTamil", "Sans") % bold, font.size)
    return [(t, latin if re.match("[A-Za-z]", t) else font)
            for t in re.split("([A-Za-z]+)", text) if t]

def width_of(d, text, font):
    return sum(d.textlength(t, font=f) for t, f in runs(text, font))

def write(d, x, y, text, font, color):
    base = y + font.size
    for t, f in runs(text, font):
        d.text((x, base), t, font=f, fill=color, anchor="ls")
        x += d.textlength(t, font=f)

def wrap(d, text, font, width):
    lines, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if width_of(d, t, font) <= width or not line:
            line = t
        else:
            lines.append(line)
            line = w
    return lines + [line]

def design():
    img = Image.new("RGB", (1080, 1350))
    d = ImageDraw.Draw(img)
    for y in range(1350):  # dark blue gradient
        t = y / 1350
        d.line((0, y, 1080, y), fill=(int(8 + 10 * t), int(20 + 30 * t), int(48 + 50 * t)))
    d.rectangle((0, 0, 1080, 14), fill="#E5232E")
    d.rounded_rectangle((70, 90, 560, 190), 18, fill="#E5232E")
    write(d, 105, 108, "முக்கிய செய்தி", ImageFont.truetype(FONT % "Bold", 48), "#FFFFFF")
    d.rectangle((70, 250, 230, 262), fill=TITLE_COLOR)
    return img

def card(n, path):
    if os.path.exists(TEMPLATE):
        img = Image.open(TEMPLATE).convert("RGB").resize((1080, 1350))
    else:
        img = design()
    d = ImageDraw.Draw(img)
    left, top, right, bottom = BOX
    for size in range(76, 27, -4):  # box-kulla fit aagura varaikkum
        rows = []
        for text, weight, sz, c in ((n["title"], "Bold", size, TITLE_COLOR),
                                    (n["body"], "Regular", int(size * .68), BODY_COLOR)):
            f = ImageFont.truetype(FONT % weight, sz)
            rows += [(x, f, c, int(sz * 1.55)) for x in wrap(d, text, f, right - left)]
            rows.append(("", f, c, 50))
        if sum(r[3] for r in rows) <= bottom - top:
            break
    y = top
    for text, f, c, h in rows:
        write(d, left, y, text, f, c)
        y += h
    d.text((left, bottom + 40), PAGE_ID, fill=BODY_COLOR,
           font=ImageFont.truetype("Lobster-Regular.ttf", 36))
    img.save(path, "JPEG", quality=92)

def git_push():
    subprocess.run("git add -A state.json posts && (git diff --cached --quiet || git commit -m update) && git push",
                   shell=True, check=True)

def drafts(s):
    if time.time() - s["last_fetch"] < FETCH_EVERY:
        return
    before = list(s["seen"])
    items = headlines(s)
    if items:
        recent = [p["title"] for p in s["pending"].values()] + s.get("recent", [])
        try:
            news = pick(items, recent)
        except Exception:
            s["seen"] = before
            raise
        os.makedirs("posts", exist_ok=True)
        for n in news:
            key = hashlib.sha1(n["title"].encode()).hexdigest()[:10]
            path = f"posts/{key}.jpg"
            card(n, path)
            tags = " ".join("#" + t.lstrip("#").replace(" ", "") for t in n["hashtags"][:5])
            parts = [n.get("hook", ""), n["title"], n["body"], n.get("question", ""),
                     "📲 மேலும் செய்திகளுக்கு Follow பண்ணுங்க @seidhisurukkam",
                     "Source: " + n["source"], "Keywords: " + ", ".join(n["keywords"]), tags]
            caption = "\n\n".join(p for p in parts if p)[:2200]
            s["pending"][key] = {"title": n["title"], "image": path, "caption": caption}
            s["recent"] = (s.get("recent", []) + [n["title"]])[-30:]
            buttons = {"inline_keyboard": [[{"text": "✅ Post", "callback_data": "ok:" + key},
                                            {"text": "❌ Skip", "callback_data": "no:" + key}]]}
            with open(path, "rb") as f:
                tg("sendPhoto", data={"chat_id": CHAT}, files={"photo": f})
            tg("sendMessage", data={"chat_id": CHAT, "text": caption[:4000],
                                    "reply_markup": json.dumps(buttons)})
    s["last_fetch"] = time.time()

if __name__ == "__main__":
    s = load()
    try:
        approvals(s)
        drafts(s)
    except Exception as ex:
        msg = str(ex)
        for k in ("TG_TOKEN", "IG_TOKEN", "GEMINI_KEY"):
            msg = msg.replace(E.get(k) or "\0", "***")
        say("⚠️ Error: " + msg)
        sys.exit(1)
    finally:
        save(s)
        git_push()
