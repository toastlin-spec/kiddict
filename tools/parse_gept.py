"""把 LTTC 全民英檢初級字表 PDF 轉成 CSV。

用法：
    pip install pdfplumber
    python3 parse_gept.py <GEPT_Elementary.pdf> <輸出 gept-elementary-2024.csv> [輸出 單字清單.txt]

PDF 請自行到 LTTC 官網下載：https://www.lttc.ntu.edu.tw/en/vocabulary
⚠️ 輸出的 CSV 含 LTTC 的中文解釋，有著作權，只能自用（例如 App 版），不要放進公開的倉庫。
   第三個參數會另外輸出「只有單字」的清單，公開網頁版只需要這一份。

PDF 欄位：字彙、詞類、中文、註解、級數、學術字彙。中文或註解太長換行時，
會出現在上下沒有字彙的行，這裡依位置併回對應的字。
"""
import csv, re, sys
import pdfplumber

src, dst = sys.argv[1], sys.argv[2]
words_txt = sys.argv[3] if len(sys.argv) > 3 else None
COLS = ["word", "pos", "zh", "note", "level", "academic"]
HDR = {"字彙": "word", "詞類": "pos", "中文": "zh", "註解": "note", "級數": "level", "學術字彙": "academic"}


def join(parts):
    out = ""
    for p in parts:
        if out and (re.search(r"[A-Za-z0-9.,=)]$", out) or re.match(r"^[A-Za-z0-9(=]", p)):
            out += " "
        out += p
    return out


entries = []
with pdfplumber.open(src) as pdf:
    for pno, page in enumerate(pdf.pages, 1):
        words = page.extract_words()
        hdr = {HDR[w["text"]]: w["x0"] for w in words if w["text"] in HDR and w["top"] < 70}
        if len(hdr) < 6:
            print("警告：第", pno, "頁找不到表頭", hdr)
            continue
        bounds = sorted((x, c) for c, x in hdr.items())
        hdr_top = max(w["top"] for w in words if w["text"] in HDR and w["top"] < 70)

        def col_of(x):
            c = bounds[0][1]
            for bx, bc in bounds:
                if x >= bx - 1.5:
                    c = bc
            return c

        lines = []
        for w in sorted((w for w in words if hdr_top + 2 < w["top"] < page.height - 40), key=lambda w: (w["top"], w["x0"])):
            if lines and abs(lines[-1]["top"] - w["top"]) < 1.5:
                lines[-1]["ws"].append(w)
            else:
                lines.append({"top": w["top"], "ws": [w]})
        rows = []
        for ln in lines:
            cells = {c: [] for c in COLS}
            for w in sorted(ln["ws"], key=lambda w: w["x0"]):
                cells[col_of(w["x0"])].append(w["text"])
            rows.append({"top": ln["top"], **{c: join(v) for c, v in cells.items()}})

        ent = [r for r in rows if r["word"]]
        frags = [r for r in rows if not r["word"]]
        for e in ent:
            e["frags"] = []
        for f in frags:
            # 優先併到「中文欄是空的」相鄰字彙；否則併到最近的字彙
            near = sorted(ent, key=lambda e: abs(e["top"] - f["top"]))[:2]
            target = next((e for e in near if not e["zh"] and abs(e["top"] - f["top"]) < 8), near[0])
            target["frags"].append(f)
        for e in ent:
            for c in ("zh", "note", "pos", "academic"):
                pieces = [(f["top"], f[c]) for f in e["frags"] if f[c]]
                if pieces:
                    pre = [p for t, p in sorted(pieces) if t < e["top"]]
                    post = [p for t, p in sorted(pieces) if t >= e["top"]]
                    mid = [e[c]] if e[c] else []
                    e[c] = "".join(pre + mid + post) if c == "zh" else join(pre + mid + post)
            e["page"] = pno
            entries.append(e)

with open(dst, "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f)
    w.writerow(["no"] + COLS + ["page"])
    for i, e in enumerate(entries, 1):
        w.writerow([i] + [e[c] for c in COLS] + [e["page"]])

uniq = []
for e in entries:
    if e["word"] not in uniq:
        uniq.append(e["word"])
if words_txt:
    open(words_txt, "w", encoding="utf-8").write("\n".join(uniq) + "\n")
print("共", len(entries), "列，", len(uniq), "個不同的字")
