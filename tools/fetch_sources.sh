#!/usr/bin/env bash
# 下載建置字典需要的原始資料到 tools/sources/（這個資料夾不放進 Git）
#   - ECDICT 開源英漢字典（MIT 授權）
#   - 教育部「國民中小學英語文參考字彙」2000 字、國中單字王 2000 題庫
#     （取自 GitHub 專案 isaohuangpromeritage/bonnie-english，固定在 2026-10-27 的版本）
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p sources

BONNIE="https://raw.githubusercontent.com/isaohuangpromeritage/bonnie-english/02d391955cce34a62e876bc99a3e40d3a56002a6/data-src"
curl -fsSL -o sources/moe-2000.csv "$BONNIE/moe-2000.csv"
curl -fsSL -o sources/wordking-2000.csv "$BONNIE/wordking-2000.csv"
curl -fsSL -o sources/ecdict.csv "https://raw.githubusercontent.com/skywind3000/ECDICT/master/ecdict.csv"

ls -la sources
