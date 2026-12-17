"""
fetch_fish_prices.py — 每天抓農業部「漁產品交易行情」，更新遊戲裡魚市價的部分，存成 fish_prices.json

資料來源：農業部漁業署 漁產品交易行情（政府資料開放授權條款第 1 版）
  https://data.gov.tw/dataset/7299
  API: https://data.moa.gov.tw/Service/OpenData/FromM/AquaticTransData.aspx

只更新「依魚市行情」的魚種（下面 MARKET 對照表裡的 37 種，其中 3 種用「其他鰺類」當同類參考價）。
組員自己查到的參考售價（黑毛、石鯛、厚殼仔……共 10 種）不在這裡，遊戲裡維持原本的價格。

計算方式：每種魚取「最近一個有成交的交易日」的中價；同一天有多個魚市成交時，依交易量加權平均（元/公斤）。
不是每種魚每天都有成交，所以最多往前找 LOOKBACK 天；這段期間都沒有成交的魚種不輸出，遊戲會沿用原本的價格。
API 一次最多回傳約 1 萬筆（大約兩週），所以會用 $skip 往前翻頁。

本機測試（Windows 請用 py 啟動）：
    py scripts/fetch_fish_prices.py
    py scripts/fetch_fish_prices.py --file 行情.json    # 改讀瀏覽器存下來的 JSON，不連網路

不需要授權碼，只用 Python 內建模組。
"""

import argparse
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

API = "https://data.moa.gov.tw/Service/OpenData/FromM/AquaticTransData.aspx"
TW = timezone(timedelta(hours=8))
LOOKBACK = 30
MAX_PAGES = 8

# 遊戲魚種 id → 魚市「魚貨名稱」（要完全相同才算，冷凍、加工品不會被算進來）
# 這份對照是人工核對過的，跟遊戲裡原本的價格表一致
MARKET = {
    "tachiuo":       ["（日本）白帶魚"],
    "tachi2":        ["（日本）白帶魚"],
    "umazura":       ["剝皮魚"],
    "sawara":        ["馬加"],
    "saba":          ["鯖魚"],
    "kanpachi":      ["紅魽"],
    "aigo":          ["象魚(臭肚)", "象魚、臭肚"],
    "aigo2":         ["象魚(臭肚)", "象魚、臭肚"],
    "maruaji":       ["硬尾"],
    "otolithes":     ["三牙"],
    "arius":         ["海鯰"],
    "shigou":        ["石狗公"],
    "suzuki":        ["七星鱸"],
    "hedai":         ["黃鍚鯛"],
    "shiroguchi":    ["白口"],
    "kibire":        ["赤翅"],
    "kiguchi":       ["黃花"],
    "kisu":          ["沙腸"],
    "tsubame":       ["午仔魚"],
    "taiwankurodai": ["黑鯛"],
    "kurodai3":      ["黑鯛"],
    "kamasu":        ["竹梭"],
    "isaki":         ["青筆、雞仔魚"],
    "kotohiki":      ["花身"],
    "kinsen":        ["變身苦"],
    "gomafuedai":    ["紅鰽", "紅鰽海"],
    "aobudai":       ["青衣"],
    "hiiragi":       ["三角仔、金錢仔"],
    "suma":          ["煙仔虎", "巴鰹、三點仔"],
    "akame":         ["金目鱸"],
    "tamakai":       ["龍膽石斑"],
    "sugi":          ["海鱺", "黑魽"],
    "shiira":        ["暑魚"],
    "takasago":      ["黑尾冬"],        # 同類參考價
    "ikekatsuo":     ["其他鰺類"],      # 同類參考價
    "gt":            ["其他鰺類"],      # 同類參考價
    "kosaba":        ["其他鰺類"],      # 同類參考價
}

KEYS = {
    "date":   ["交易日期", "TransDate", "Date"],
    "code":   ["品種代碼", "FishCode", "Code"],
    "name":   ["魚貨名稱", "FishName", "Name"],
    "market": ["市場名稱", "MarketName", "Market"],
    "mid":    ["中價", "MiddlePrice", "Middle_Price"],
    "volume": ["交易量", "TransQuantity", "Trans_Quantity"],
}


def pick(rec, field):
    for k in KEYS[field]:
        if k in rec:
            return rec[k]
    return None


def num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def roc(d):
    return f"{d.year - 1911}.{d.month:02d}.{d.day:02d}"


def to_date(v):
    """115.12.10、1151210、2026-12-10、2026/12/10 → date"""
    t = str(v or "").strip().replace("/", ".").replace("-", ".")
    try:
        if "." in t:
            y, m, d = (int(x) for x in t.split(".")[:3])
        elif len(t) == 7:
            y, m, d = int(t[:3]), int(t[3:5]), int(t[5:7])
        elif len(t) == 8:
            y, m, d = int(t[:4]), int(t[4:6]), int(t[6:8])
        else:
            return None
        if y < 1911:
            y += 1911
        return date(y, m, d)
    except ValueError:
        return None


def parse(text):
    data = json.loads(text) if text.strip() else []
    if isinstance(data, dict):
        for k in ("Data", "data", "result", "Result"):
            if isinstance(data.get(k), list):
                return data[k]
        return []
    return data


def get(url, ctx):
    req = urllib.request.Request(url, headers={"User-Agent": "twfish-price-bot/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180, context=ctx) as r:
                return parse(r.read().decode("utf-8-sig")), ctx
        except ssl.SSLError as e:
            # 政府網站偶爾缺中繼憑證；這是公開、唯讀的行情資料，改用不驗證憑證的連線再試
            print(f"SSL 憑證錯誤（{e}），改用不驗證憑證的連線重試")
            ctx = ssl._create_unverified_context()
        except Exception as e:
            print(f"第 {attempt + 1} 次失敗：{e}")
            time.sleep(5)
    return None, ctx


def fetch(start, end):
    """這個 API 會忽略日期參數，每次只回傳最新的一批（約 1 萬筆、兩週左右），
    要用 $skip 往前翻頁，翻到比 start 更早的日期為止。"""
    ctx = ssl.create_default_context()
    records, skip = [], 0
    for page in range(MAX_PAGES):
        params = {"IsTransData": 1, "UnitId": "039", "$skip": skip}
        url = API + "?" + urllib.parse.urlencode(params, safe="$")
        print(f"第 {page + 1} 頁：{url}")
        data, ctx = get(url, ctx)
        if data is None:
            return records or None
        if not data:
            break
        records.extend(data)
        oldest = min((d for d in (to_date(pick(r, "date")) for r in data) if d), default=None)
        print(f"  {len(data)} 筆，最早到 {oldest}")
        if oldest is None or oldest < start:
            break
        skip += len(data)
    return records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="改讀存下來的行情 JSON 檔，不連網路")
    ap.add_argument("--out", default="fish_prices.json")
    args = ap.parse_args()

    today = datetime.now(TW).date()
    start, end = today - timedelta(days=LOOKBACK), today

    if args.file:
        with open(args.file, encoding="utf-8-sig") as f:
            records = parse(f.read())
    else:
        records = fetch(start, end)
    if not records:
        print("沒有抓到資料，這次不更新 fish_prices.json（遊戲會沿用上一版或原本的價格）")
        sys.exit(0)
    print(f"收到 {len(records)} 筆")

    # 只留期間內、去除重複
    seen, rows, dates = set(), [], set()
    for r in records:
        d = to_date(pick(r, "date"))
        if not args.file and (not d or not (start <= d <= end)):
            continue
        key = (pick(r, "date"), pick(r, "market"), pick(r, "code"), pick(r, "name"))
        if key in seen:
            continue
        seen.add(key)
        rows.append(r)
        if d:
            dates.add(d)
    if not rows:
        print("期間內沒有資料，這次不更新")
        sys.exit(0)

    # 名稱 → 日期 → [總量, 中價×量, 筆數]
    agg = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0]))
    for r in rows:
        name = str(pick(r, "name") or "").strip()
        d = to_date(pick(r, "date"))
        vol, mid = num(pick(r, "volume")), num(pick(r, "mid"))
        if name and d and vol and mid and vol > 0 and mid > 0:
            a = agg[name][d]
            a[0] += vol
            a[1] += mid * vol
            a[2] += 1

    prices, missing = {}, []
    for fid, names in MARKET.items():
        days = {d for n in names if n in agg for d in agg[n]}
        if not days:
            missing.append(fid)
            continue
        last = max(days)
        hit = [agg[n][last] for n in names if n in agg and last in agg[n]]
        vol, val, cnt = sum(h[0] for h in hit), sum(h[1] for h in hit), sum(h[2] for h in hit)
        prices[fid] = [round(val / vol, 1), round(vol, 1), cnt, last.isoformat()]

    d1 = max(dates) if dates else end
    out = {
        "source": "農業部漁業署 漁產品交易行情",
        "updated": datetime.now(TW).isoformat(timespec="minutes"),
        "latest_trading_day": d1.isoformat(),
        "unit": "元/公斤；每筆為 [最近交易日的中價（多個魚市依交易量加權）, 當日交易量 kg, 當日紀錄筆數, 交易日期]",
        "prices": prices,
        "missing": missing,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"更新 {len(prices)} 種；{LOOKBACK} 天內都沒有成交、沿用原價 {len(missing)} 種：{'、'.join(missing) or '無'}")
    for fid, v in prices.items():
        print(f"  {fid:<14}{v[0]:>8.1f} 元/kg  {v[3]}（{v[2]} 筆）")


if __name__ == "__main__":
    main()
