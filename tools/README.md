# 字典資料建置工具

這個資料夾放的是產生字典資料的腳本，網站本身用不到。

## 一鍵重建網頁版資料

```bash
pip install opencc-python-reimplemented
bash tools/build_web.sh
```

會產生（覆蓋）：

| 檔案 | 內容 |
|---|---|
| `data/dict-v1.json` | 22,473 個字：教育部 2000 字、全民英檢初級、ECDICT 常用前 2 萬字 |
| `data/phrases-v1.json` | 22,065 個片語 |

改完資料後，要把 `index.html` 的 `APP_VERSION` 和 `sw.js` 的 `VERSION` 改成新的版本號，手機和 iPad 才會換成新資料。

## 流程與每個腳本

```
fetch_sources.sh ─┬─ sources/ecdict.csv          ECDICT（MIT 授權）
                  ├─ sources/moe-2000.csv        教育部 2000 字表
                  └─ sources/wordking-2000.csv   國中單字王 2000 題庫
clean_moe.py      → sources/moe-2000-clean.csv   拆開 a/an、bicycle (bike) 這類寫法
build_dict.py     → sources/dict-public.sqlite   合併所有來源（--public：不用 LTTC 中文）
export_web.py     → data/dict-v1.json            網頁版字典
build_phrases.py  → data/phrases-v1.json         網頁版片語
```

- `sources/` 是下載下來的原始資料，不放進 Git（見 `.gitignore`）。
- 教育部和單字王字表取自 GitHub 專案 [isaohuangpromeritage/bonnie-english](https://github.com/isaohuangpromeritage/bonnie-english)，下載網址固定在 2026-10-27 的版本，重建結果不會因為對方更新而改變。
- 2026-12-05 驗證過：照這個流程重建，產生的 `data/dict-v1.json` 和 `data/phrases-v1.json` 與網站上的檔案完全相同。

## 全民英檢初級字表

- `wordlists/gept-elementary-words.txt`：只有單字（2,218 個），網頁版用來標示「英檢」徽章。
- LTTC 字表的中文有著作權，**不放進這個公開倉庫**。App 版（自用）要用英檢的中文時：
  1. 到 [LTTC 官網](https://www.lttc.ntu.edu.tw/en/vocabulary) 下載初級字表 PDF
  2. `pip install pdfplumber`
  3. `python3 tools/parse_gept.py GEPT_Elementary.pdf tools/sources/gept-elementary-2024.csv`
  4. `build_dict.py` 的 `--gept` 改用這個 CSV，並拿掉 `--public`，產生 App 用的 `dict.sqlite`

## 片語的篩選規則

見 `build_phrases.py` 開頭的說明。要補充國中小常見片語，加進檔案裡的 `CORE`（ECDICT 已有的片語）或 `MANUAL`（ECDICT 沒有、要自己寫中文的片語）。
