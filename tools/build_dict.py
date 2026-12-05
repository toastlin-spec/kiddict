"""建置字典資料庫 dict.sqlite（App 直接使用；網頁版再用 export_web.py 轉成 JSON）。

用法：
    pip install opencc-python-reimplemented
    # 公開網頁版（不含 LTTC 英檢字表的中文，只標示哪些字是英檢範圍）
    python3 build_dict.py --moe sources/moe-2000-clean.csv --wordking sources/wordking-2000.csv \\
        --gept wordlists/gept-elementary-words.txt --ecdict sources/ecdict.csv --out sources/dict-public.sqlite --public
    # App 版（自用，可用英檢字表依詞類分列的中文；需要 parse_gept.py 產生的 CSV）
    python3 build_dict.py ... --gept sources/gept-elementary-2024.csv --out sources/dict.sqlite

資料來源與優先順序：
    主中文（zh_short）：教育部 2000 字 → 國中單字王 → 全民英檢初級（App 版）→ ECDICT 精簡
    詞性分列（senses）：國中單字王 → 全民英檢初級（App 版）
    更多意思（more）：ECDICT（簡轉繁、台灣用語）
    收錄：教育部 2000 ∪ 英檢初級 ∪ ECDICT 常用前 20000 字
"""
import argparse, collections, csv, os, re, sqlite3
from opencc import OpenCC

ap = argparse.ArgumentParser(description="建置兒童英漢字典的 dict.sqlite")
ap.add_argument("--moe", required=True, help="clean_moe.py 整理後的教育部字表 CSV")
ap.add_argument("--wordking", required=True, help="國中單字王 2000 題庫 CSV")
ap.add_argument("--gept", required=True, help="英檢初級：parse_gept.py 的 CSV，或一行一個字的 .txt")
ap.add_argument("--ecdict", required=True, help="ECDICT 的 ecdict.csv")
ap.add_argument("--out", required=True, help="輸出的 sqlite 檔")
ap.add_argument("--public", action="store_true", help="公開版：不使用 LTTC 英檢字表的中文")
args = ap.parse_args()
PUBLIC = args.public

csv.field_size_limit(10**9)
TOP_N = 20000
cc = OpenCC("s2twp")

BASIC, ADVANCED, GEPT = 1, 2, 4

LIFE = ["動物與昆蟲", "食物與飲料", "學校", "房屋與居家", "家庭", "人物", "身體部位", "衣物與配件", "顏色", "數字",
        "時間", "天氣與自然", "交通", "地點與場所", "運動與嗜好", "職業", "個人特質", "健康", "金錢", "餐具",
        "節日", "尺寸與度量", "地理", "國家與地區", "稱謂", "語言"]
GRAMMAR = ["其他名詞", "其他動詞", "其他形容詞", "其他副詞", "介系詞", "代名詞", "冠詞與限定詞", "連接詞",
           "Be 動詞與助動詞", "疑問詞", "感嘆詞"]
EMOJI = dict(zip(LIFE + GRAMMAR,
                 "🐶 🍎 🏫 🏠 👨‍👩‍👧 🧑 👂 👕 🎨 🔢 ⏰ 🌦️ 🚌 📍 ⚽ 👩‍🚒 😊 🩺 💰 🍴 🎉 📏 🗺️ 🌏 🙋 💬 📦 🏃 ✨ 💨 📌 👉 🔤 🔗 ⚙️ ❓ ❗".split()))

WK_POS = {"名詞": "n.", "動詞": "v.", "形容詞": "adj.", "副詞": "adv.", "介系詞": "prep.", "代名詞": "pron.",
          "限定詞": "det.", "連接詞": "conj.", "所有格": "pron.", "疑問詞": "wh-", "代名詞(主格)": "pron.",
          "代名詞(受格)": "pron.", "代名詞(主/受格)": "pron.", "副詞/連接詞": "adv./conj."}
GEPT_POS = {"noun": "n.", "verb": "v.", "adj": "adj.", "adj.": "adj.", "adv.": "adv.", "prep.": "prep.",
            "pron.": "pron.", "conj.": "conj.", "aux.": "aux.", "art.": "art.", "determiner": "det.",
            "interj.": "int.", "number": "num."}
EXCHANGE_LABEL = {"p": "過去式", "d": "過去分詞", "i": "現在分詞", "3": "第三人稱單數", "s": "複數", "r": "比較級", "t": "最高級"}
DOMAIN_TAG = re.compile(r"^\[(醫|計|化|經|法|機|電|礦|農|生|地|天|物|數|建|軍|網路|網絡|医|计|经|机|电|矿|网络)\]")


def rank_of(r):
    vals = [int(r[k]) for k in ("frq", "bnc") if r[k] and r[k] != "0"]
    return min(vals) if vals else 999999


def ec_lines(r, limit=260):
    out, n = [], 0
    for raw in r["translation"].split("\\n"):
        line = cc.convert(raw.strip())
        if not line or DOMAIN_TAG.match(line):
            continue
        if n + len(line) > limit:
            break
        out.append(line)
        n += len(line)
    return out


def ec_short(r):
    lines = ec_lines(r, 80)
    if not lines:
        return ""
    body = re.sub(r"^[a-z]+\.\s*", "", lines[0])
    items = []
    for p in re.split(r"[,，;；]", body):
        p = p.strip()
        if p and p not in items:
            items.append(p)
    return "、".join(items[:3])


def first_line(text, limit=160):
    line = (text or "").split("\\n")[0].strip()
    return line[:limit]


print("讀取 ECDICT ...")
ec = {}
with open(args.ecdict, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        ec.setdefault(r["word"].lower(), r)

words = collections.OrderedDict()


def entry(word):
    lc = word.strip().lower()
    if lc not in words:
        words[lc] = {"word": word.strip(), "zh": "", "senses": [], "levels": 0, "topics": [], "variants": []}
    return words[lc]


# 1. 教育部 2000 字
for r in csv.DictReader(open(args.moe, encoding="utf-8")):
    e = entry(r["word"])
    e["zh"] = e["zh"] or r["zh"]
    e["levels"] |= BASIC if r["level"] == "1" else ADVANCED
    for t in r["topic"].split("、"):
        t = t.strip()
        if t in EMOJI and t not in e["topics"]:
            e["topics"].append(t)
    e["variants"] += [v for v in r["variants"].split("|") if v]

# 2. 全民英檢初級（CSV 有依詞類分列的中文；.txt 只有單字）
gept_senses = collections.defaultdict(list)
if args.gept.endswith(".txt"):
    for line in open(args.gept, encoding="utf-8"):
        if line.strip():
            entry(line)["levels"] |= GEPT
else:
    for r in csv.DictReader(open(args.gept, encoding="utf-8")):
        e = entry(r["word"])
        e["levels"] |= GEPT
        if PUBLIC:
            continue
        poses = [GEPT_POS.get(p.strip(), p.strip()) for p in r["pos"].split("/")]
        parts = [z.strip() for z in r["zh"].split("；") if z.strip()]
        lc = r["word"].strip().lower()
        if len(poses) == len(parts):
            gept_senses[lc] += list(zip(poses, parts))
        else:
            gept_senses[lc].append(("/".join(poses), "；".join(parts)))

# 3. 國中單字王（依詞性分列）
wk = collections.defaultdict(collections.OrderedDict)
for r in csv.DictReader(open(args.wordking, encoding="utf-8")):
    lc = r["word"].strip().lower()
    if lc not in words:
        continue
    pos = WK_POS.get(r["pos"], r["pos"])
    bucket = wk[lc].setdefault(pos, [])
    for z in re.split(r"[；;]", r["zh"]):
        z = z.strip()
        if z and z not in bucket:
            bucket.append(z)

# 4. ECDICT 常用字（單一英文字、有中文、COCA 或 BNC 排名前 20000）
common = [lc for lc, r in ec.items()
          if re.fullmatch(r"[a-z][a-z'-]*", lc) and r["translation"] and rank_of(r) <= TOP_N and ec_lines(r) and ec_short(r)]
for lc in common:
    if lc not in words:
        entry(ec[lc]["word"])

# 教育部字表的其他寫法（bike、TV、plane…）如果本身也是 ECDICT 常用字，沿用原字的級別、中文與主題
for lc, e in list(words.items()):
    for v in e["variants"]:
        ve = words.get(v.lower())
        if ve is not None and ve is not e and ve["levels"] == 0:
            ve["levels"] = e["levels"]
            ve["zh"] = ve["zh"] or e["zh"]
            ve["topics"] = ve["topics"] or list(e["topics"])

# 組合每個字的內容
for lc, e in words.items():
    r = ec.get(lc)
    if lc in wk:
        e["senses"] = [(p, "、".join(z)) for p, z in wk[lc].items()]
    elif lc in gept_senses:
        e["senses"] = gept_senses[lc]
    if not e["zh"]:
        if lc in wk:
            e["zh"] = "、".join(z for _, z in e["senses"])
        elif lc in gept_senses:
            e["zh"] = "、".join(gept_senses[lc][0][1].split("、")[:3])
        elif r:
            e["zh"] = ec_short(r)
    e["phonetic"] = r["phonetic"] if r else ""
    e["more"] = "\n".join(ec_lines(r)) if r else ""
    e["definition"] = first_line(r["definition"]) if r else ""
    e["rank"] = rank_of(r) if r else 999999
    forms_text, forms = [], []
    if r and r["exchange"]:
        pairs = dict(part.split(":", 1) for part in r["exchange"].split("/") if ":" in part)
        for k in EXCHANGE_LABEL:   # 依 過去式 → 過去分詞 → 現在分詞 → 第三人稱 → 複數 → 比較級 → 最高級
            f = pairs.get(k)
            if f:
                forms_text.append(f"{EXCHANGE_LABEL[k]} {f}")
                forms.append(f.lower())
    e["forms_text"] = "、".join(forms_text)
    e["forms"] = forms

if os.path.exists(args.out):
    os.remove(args.out)
con = sqlite3.connect(args.out)
con.executescript("""
CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE words(
    id INTEGER PRIMARY KEY,
    word TEXT NOT NULL,
    word_lc TEXT NOT NULL,
    phonetic TEXT NOT NULL DEFAULT '',
    zh_short TEXT NOT NULL DEFAULT '',
    more TEXT NOT NULL DEFAULT '',
    definition TEXT NOT NULL DEFAULT '',
    forms_text TEXT NOT NULL DEFAULT '',
    levels INTEGER NOT NULL DEFAULT 0,
    rank INTEGER NOT NULL DEFAULT 999999
);
CREATE TABLE senses(word_id INTEGER NOT NULL, ord INTEGER NOT NULL, pos TEXT NOT NULL, zh TEXT NOT NULL);
CREATE TABLE forms(form_lc TEXT PRIMARY KEY, word_id INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE topics(id INTEGER PRIMARY KEY, name TEXT NOT NULL, emoji TEXT NOT NULL, grp TEXT NOT NULL, sort INTEGER NOT NULL);
CREATE TABLE word_topics(word_id INTEGER NOT NULL, topic_id INTEGER NOT NULL);
""")
topic_id = {}
for i, name in enumerate(LIFE + GRAMMAR, 1):
    topic_id[name] = i
    con.execute("INSERT INTO topics VALUES(?,?,?,?,?)", (i, name, EMOJI[name], "life" if name in LIFE else "grammar", i))

ids = {}
for lc, e in sorted(words.items()):
    cur = con.execute(
        "INSERT INTO words(word,word_lc,phonetic,zh_short,more,definition,forms_text,levels,rank) VALUES(?,?,?,?,?,?,?,?,?)",
        (e["word"], lc, e["phonetic"], e["zh"], e["more"], e["definition"], e["forms_text"], e["levels"], e["rank"]))
    ids[lc] = cur.lastrowid
    for k, (pos, zh) in enumerate(e["senses"]):
        con.execute("INSERT INTO senses VALUES(?,?,?,?)", (cur.lastrowid, k, pos, zh))
    for t in e["topics"]:
        con.execute("INSERT INTO word_topics VALUES(?,?)", (cur.lastrowid, topic_id[t]))

# 變化形 → 原形（不覆蓋本身就是詞條的字；字表內的字優先）
form_map = {}
for lc, e in sorted(words.items(), key=lambda kv: (kv[1]["levels"] == 0, kv[1]["rank"])):
    for f in e["forms"] + [v.lower() for v in e["variants"]]:
        if f and f not in words and f not in form_map:
            form_map[f] = ids[lc]
con.executemany("INSERT INTO forms VALUES(?,?)", form_map.items())

con.executescript("""
CREATE INDEX idx_words_lc ON words(word_lc);
CREATE INDEX idx_senses_word ON senses(word_id);
CREATE INDEX idx_wt_word ON word_topics(word_id);
CREATE INDEX idx_wt_topic ON word_topics(topic_id);
""")
con.execute("INSERT INTO meta VALUES('version','M1')")
con.execute("INSERT INTO meta VALUES('edition',?)", ("public" if PUBLIC else "app",))
con.execute("INSERT INTO meta VALUES('word_count',?)", (str(len(words)),))
con.commit()
con.execute("VACUUM")
con.close()
print(f"完成：{len(words)} 字，變化形 {len(form_map)} 筆，檔案 {os.path.getsize(args.out) / 1e6:.1f} MB")
