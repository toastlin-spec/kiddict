"""產生網頁版的片語資料 data/phrases-v1.json。

用法：
    pip install opencc-python-reimplemented
    python3 tools/build_phrases.py <ecdict.csv> data/dict-v1.json data/phrases-v1.json

ecdict.csv 下載：https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv（MIT 授權）

篩選規則：
    - ECDICT 裡 2～5 個字的小寫片語
    - 片語裡每個字都在字典的字表內（教育部 2000 字、全民英檢初級，含變化形），
      另外允許 sb、sth、one's、oneself 等代稱
    - 排除人名、地名、專業領域（醫、法、計算機…）的解釋
常用分數（ECDICT 沒有片語頻率，用規則估計）：
    國中小常見片語 +8、牛津標記 +4、全由基本 1200 字組成 +3、片語動詞（動詞＋副詞／介系詞）+2、
    2～3 個字 +1、解釋帶 <口>、方言、俚語等標記 -2、中文解釋過長 -1
輸出格式：{"version": "1", "phrases": [[片語, 簡短中文, 更多意思, 分數], ...]}（依分數由高到低）
"""
import csv, json, re, sys
from opencc import OpenCC

csv.field_size_limit(10**9)
ECDICT_CSV, DICT_JSON, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
cc = OpenCC("s2twp")

d = json.load(open(DICT_JSON, encoding="utf-8"))
words = d["words"]                       # [word, ph, zh, senses, levels, topics, more, rank, forms]
existing = {w[0].lower() for w in words}
in_list = {w[0].lower() for w in words if w[4]}
basic = {w[0].lower() for w in words if w[4] & 1}
forms_in_list = {f for f, i in d["forms"].items() if words[i][4]}
PLACEHOLDERS = {"sb", "sth", "one's", "oneself", "someone", "something", "somebody", "sb's"}
vocab = in_list | forms_in_list | PLACEHOLDERS
basic_like = basic | {f for f, i in d["forms"].items() if words[i][4] & 1} | PLACEHOLDERS

# 國中小課本常見片語：直接給高分，排在最前面
CORE = set("""a lot of|lots of|a little|a few|a bit|a cup of|a glass of|a piece of|a pair of|a kind of|all day|all the time|after school|after class|as soon as|as well|as well as|at first|at last|at least|at home|at night|at school|at once|at the same time|at the end of|be able to|be afraid of|be busy with|be careful|be good at|be interested in|be late for|be proud of|be ready for|be sorry for|be full of|be famous for|be different from|be going to|be made of|both and|by bus|by car|by the way|by oneself|come back|come from|come in|come on|clean up|do one's homework|each other|eat out|either or|fall asleep|fall down|feel like|fill in|find out|from now on|get along with|get home|get into|get off|get on|get out of|get ready for|get to|get up|give up|go away|go back|go home|go on|go out|go shopping|go swimming|go to bed|go to school|go to sleep|grow up|have a good time|have fun|have to|help oneself|hear from|hurry up|in front of|in the morning|in the afternoon|in the evening|in time|instead of|in fact|in the end|in the middle of|just a moment|keep on|kind of|laugh at|learn from|listen to|look after|look at|look for|look forward to|look like|look out|look up|make friends|make a mistake|make fun of|make up|more and more|neither nor|next to|no longer|not at all|not only but also|of course|on foot|on time|on the left|on the right|on one's way|on weekends|one day|out of|pay for|pick up|play with|put away|put down|put on|right away|right now|run away|say goodbye|say hello|see you|sit down|so that|some day|stand up|stay up|such as|take a bath|take a break|take a photo|take a picture|take a rest|take a shower|take a walk|take care|take care of|take off|take out|take part in|talk about|talk to|thank you|thanks for|think about|think of|throw away|too to|try on|turn down|turn left|turn off|turn on|turn right|turn up|wait for|wake up|walk to|watch out|watch tv|what about|how about|how many|how much|how old|how long|how often|why not|with the help of|worry about|write down|would like|would you like|you are welcome|excuse me|good morning|good night|happy birthday|see you later|have a seat|take one's time|this morning|last night|next week|every day|for example|for a long time|because of|so far""".split("|"))

# ECDICT 沒有收錄或被篩掉的常見片語：直接補上中文（分數 12）
MANUAL = {
    "lots of": "許多", "a glass of": "一杯（玻璃杯裝的）", "after class": "下課後", "be busy with": "忙於",
    "be careful": "小心", "be going to": "將要、打算", "be late for": "（做某事）遲到",
    "do one's homework": "做功課", "go shopping": "去購物、去買東西", "go swimming": "去游泳",
    "happy birthday": "生日快樂", "instead of": "代替、而不是", "no longer": "不再",
    "on one's way": "在（去某處的）路上", "on the right": "在右邊", "on weekends": "在週末",
    "say goodbye": "說再見", "say hello": "打招呼、問好", "see you": "再見",
    "see you later": "待會見、回頭見", "thanks for": "謝謝（某事）", "walk to": "走路到",
    "would you like": "你想要……嗎？",
}

PARTICLES = {"up", "down", "on", "off", "in", "out", "away", "back", "over", "after", "for", "about",
             "around", "into", "through", "along", "across", "by", "with", "at", "to"}
DOMAIN = re.compile(r"^\[(医|计|化|经|法|机|电|矿|农|生|地|天|物|数|建|军|网络|網絡|網路|人名|地名|英国|美国|俚语|医学|植|动|解|微|核|海|纺|冶|船|航|铁|无|印|体|心|宗|哲|史|语|空|气|环|社|统|会|管|商)\]")
INFORMAL = re.compile(r"<[^>]*>|俚|方言|古|废|罕|粗")


def clean_lines(r):
    out = []
    for raw in r["translation"].split("\\n"):
        line = raw.strip()
        if not line or DOMAIN.match(line):
            continue
        out.append(cc.convert(line))
    return out


def short_zh(line):
    body = re.sub(r"\[[^\]]*\]", "", line)                 # 去掉 [體]、[法] 這類領域標記
    # 去掉開頭的詞性和符號，例如「vt. & vi. 」
    body = re.sub(r"^(?:[\s&~～·]+|(?:n|v|vt|vi|adj|adv|a|prep|conj|pron|int|phr)\.\s*)+", "", body)
    items = []
    for p in re.split(r"[,，;；]", body):
        p = p.strip()
        if p and p not in items:
            items.append(p)
    return "、".join(items[:4])


phrases = []
with open(ECDICT_CSV, encoding="utf-8") as f:
    for r in csv.DictReader(f):
        w = r["word"].strip()
        if " " not in w or w != w.lower() or w in existing:
            continue
        toks = w.split()
        if not 2 <= len(toks) <= 5:
            continue
        if not all(re.fullmatch(r"[a-z][a-z'\-]*", t) for t in toks):
            continue
        if not all(t in vocab for t in toks):
            continue
        lines = clean_lines(r)
        if not lines:
            continue
        zh = short_zh(lines[0])
        if not zh:
            continue
        score = 0
        if w in CORE:
            score += 8
        if r["oxford"] not in ("", "0") or r["collins"] not in ("", "0"):
            score += 4
        if all(t in basic_like for t in toks):
            score += 3
        if len(toks) in (2, 3) and toks[-1] in PARTICLES and toks[0] not in PARTICLES:
            score += 2
        if len(toks) <= 3:
            score += 1
        if INFORMAL.search(lines[0]):
            score -= 2
        if len(zh) > 24:
            score -= 1
        more = "\n".join(lines)[:220]
        phrases.append([w, zh, more, score])

have = {p[0] for p in phrases}
for w, zh in MANUAL.items():
    if w not in have and w not in existing:
        phrases.append([w, zh, "", 12])

phrases.sort(key=lambda p: (-p[3], len(p[0]), p[0]))
data = {"version": "1", "phrases": phrases}
s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
open(OUT, "w", encoding="utf-8").write(s)
print(f"片語 {len(phrases)} 個，{len(s.encode()) / 1e6:.1f} MB")
