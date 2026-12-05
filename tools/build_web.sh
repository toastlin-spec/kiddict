#!/usr/bin/env bash
# 一鍵重建網頁版的字典資料：data/dict-v1.json、data/phrases-v1.json
# 需要：python3、pip install opencc-python-reimplemented
set -euo pipefail
cd "$(dirname "$0")"

[ -f sources/ecdict.csv ] || bash fetch_sources.sh

python3 -I clean_moe.py sources/moe-2000.csv sources/moe-2000-clean.csv
python3 -I build_dict.py --public \
  --moe sources/moe-2000-clean.csv \
  --wordking sources/wordking-2000.csv \
  --gept wordlists/gept-elementary-words.txt \
  --ecdict sources/ecdict.csv \
  --out sources/dict-public.sqlite
python3 -I export_web.py sources/dict-public.sqlite ../data/dict-v1.json
python3 -I build_phrases.py sources/ecdict.csv ../data/dict-v1.json ../data/phrases-v1.json

echo
echo "完成。記得把 index.html 的 APP_VERSION 和 sw.js 的 VERSION 改成新的版本號，手機才會更新。"
