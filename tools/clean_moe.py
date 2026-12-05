"""整理教育部 2000 字表：拆開 a/an、bicycle (bike)、be (am, is, …) 這類寫法。

用法：python3 clean_moe.py <moe-2000.csv> <輸出 moe-2000-clean.csv>

輸出欄位：no, word, variants（其他寫法，用 | 分隔）, zh, level（1＝基本、2＝其他常用）, topic, original
"""
import csv, re, sys

src, dst = sys.argv[1], sys.argv[2]
# ECDICT 查不到的寫法 → 對應的標準拼法
FIX = {"dodge ball": "dodgeball", "hair dresser": "hairdresser", "over-weight": "overweight",
       "r.o.c.": "R.O.C.", "soy-sauce": "soy sauce", "women's room": "women's room"}
rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
with open(dst, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["no", "word", "variants", "zh", "level", "topic", "original"])
    for r in rows:
        raw = r["英文"].strip()
        m = re.match(r"^(.*?)\s*\((.*)\)\s*$", raw)
        main, alts = (m.group(1), [a.strip() for a in m.group(2).split(",")]) if m else (raw, [])
        mains = [x.strip() for x in main.split("/")]
        head = FIX.get(mains[0].lower(), mains[0])
        variants = mains[1:] + alts
        level = 1 if r["級別"] == "基本" else 2
        w.writerow([r["#"], head, "|".join(variants), r["中文"], level, r["主題（課綱表三）"], raw])
print("整理完成", len(rows), "筆")
