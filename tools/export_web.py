"""把公開版 dict.sqlite 匯出成網頁版用的 data/dict-v1.json。

用法：python3 export_web.py <dict-public.sqlite> <輸出 dict-v1.json>

格式：
{
  "version": "1",
  "topics": [[id, name, emoji, grp], ...],
  "words":  [[word, phonetic, zh_short, senses, levels, topic_ids, more, rank, forms_text], ...],
  "forms":  {"went": 單字索引, ...}
}
senses = [[pos, zh], ...]，more 為多行字串，單字索引是 words 陣列的位置。
"""
import collections, json, sqlite3, sys

src, dst = sys.argv[1], sys.argv[2]
con = sqlite3.connect(src)
edition = dict(con.execute("SELECT key, value FROM meta").fetchall()).get("edition")
if edition != "public":
    sys.exit("請用 build_dict.py --public 產生的公開版字典（不含 LTTC 中文）")

topics = [list(r) for r in con.execute("SELECT id, name, emoji, grp FROM topics ORDER BY sort")]
senses = collections.defaultdict(list)
for wid, pos, zh in con.execute("SELECT word_id, pos, zh FROM senses ORDER BY word_id, ord"):
    senses[wid].append([pos, zh])
wtopics = collections.defaultdict(list)
for wid, tid in con.execute("SELECT word_id, topic_id FROM word_topics"):
    wtopics[wid].append(tid)

words, index = [], {}
for wid, word, ph, zh, levels, more, rank, forms_text in con.execute(
        "SELECT id, word, phonetic, zh_short, levels, more, rank, forms_text FROM words ORDER BY word_lc"):
    index[wid] = len(words)
    # 字表外的字，「更多意思」縮短一點，讓檔案小一些
    if not levels and len(more) > 140:
        more = more[:140].rsplit(",", 1)[0]
    words.append([word, ph, zh, senses.get(wid, []), levels, sorted(wtopics.get(wid, [])), more, rank, forms_text])

forms = {f: index[wid] for f, wid in con.execute("SELECT form_lc, word_id FROM forms")}
data = {"version": "1", "topics": topics, "words": words, "forms": forms}
s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
open(dst, "w", encoding="utf-8").write(s)
print(f"匯出 {len(words)} 字、{len(forms)} 個變化形，{len(s.encode()) / 1e6:.1f} MB")
