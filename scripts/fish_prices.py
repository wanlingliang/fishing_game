"""
fish_prices.py — 抓取農業部「漁產品交易行情」，整理台灣海釣圖鑑 47 種魚的魚市場批發價

資料來源：農業部漁業署 漁產品交易行情（政府資料開放授權條款第 1 版）
  https://data.gov.tw/dataset/7299
  API: https://data.moa.gov.tw/Service/OpenData/FromM/AquaticTransData.aspx

使用方式（只需要 Python 3.8 以上，不用另外安裝套件；Windows 請用 py 啟動）：
    py fish_prices.py                  # 抓最近 30 天（一次下載，會顯示下載進度）
    py fish_prices.py --days 60        # 抓最近 60 天
    py fish_prices.py --file 行情.json  # 改用瀏覽器存下來的 JSON 檔，不連網路

如果腳本一直連不上：用瀏覽器打開下面網址，等資料出來後按 Ctrl+S 存成 行情.json，
再用 --file 讀它：
    https://data.moa.gov.tw/Service/OpenData/FromM/AquaticTransData.aspx?IsTransData=1&UnitId=039

輸出：
    fish_prices.json        遊戲用：每種魚的中價（元/公斤，依交易量加權平均）與對到的市場品名
    market_names.csv        期間內所有出現過的市場品名與總交易量，用來檢查或手動補對照
    raw_records.csv         原始交易紀錄（方便自己再分析）

跑完把 fish_prices.json 和 market_names.csv 上傳回來即可。
"""

import argparse
import csv
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta

API = "https://data.moa.gov.tw/Service/OpenData/FromM/AquaticTransData.aspx"

# 遊戲裡的 47 種魚：id → (俗名, 中文名, [市場品名候選關鍵字，依優先順序])
# 魚市場用的是交易品名，跟俗名不一定一樣；腳本會依序找第一個「有交易紀錄」的關鍵字。
# 這些關鍵字是推測的，跑完請看 market_names.csv 確認有沒有對錯或漏掉。
FISH = {
    "abudefduf":     ("厚殼仔",   "條紋豆娘魚",     ["厚殼", "雀鯛"]),
    "tachiuo":       ("白帶",     "日本帶魚",       ["白帶"]),
    "umazura":       ("剝皮魚",   "單角革單棘魨",   ["剝皮", "單棘魨", "白達"]),
    "kuromo":        ("黑毛",     "瓜子鱲",         ["黑毛", "瓜子鱲", "瓜子"]),
    "sawara":        ("馬加",     "日本馬加鰆",     ["馬加"]),
    "saba":          ("花飛",     "白腹鯖",         ["花飛", "白腹鯖", "鯖"]),
    "kanpachi":      ("紅甘",     "杜氏鰤",         ["紅甘", "紅魽", "杜氏鰤"]),
    "aigo":          ("茄苳仔",   "褐臭肚魚",       ["臭肚", "象魚", "茄苳", "茄冬"]),
    "maruaji":       ("硬尾仔",   "藍圓鰺",         ["硬尾", "四破", "藍圓鰺"]),
    "nibe":          ("春子",     "鱗鰭叫姑魚",     ["春子", "叫姑"]),
    "otolithes":     ("三牙",     "紅牙鰔",         ["三牙", "紅牙"]),
    "arius":         ("成仔",     "斑海鯰",         ["成仔", "海鯰"]),
    "shigou":        ("石狗公",   "石狗公",         ["石狗公", "石狗"]),
    "ishidai":       ("石鯛",     "條石鯛",         ["石鯛"]),
    "suzuki":        ("七星鱸",   "日本花鱸",       ["七星鱸", "花鱸"]),
    "hedai":         ("黃錫鯛",   "平鯛",           ["黃錫", "邦頭", "平鯛"]),
    "shiroguchi":    ("白口",     "白姑魚",         ["白口", "白姑"]),
    "kibire":        ("黃鰭鯛",   "黃鰭棘鯛",       ["黃鰭鯛", "赤翅"]),
    "kiguchi":       ("黃花魚",   "大黃魚",         ["黃花", "黃魚"]),
    "kisu":          ("沙鮻",     "多鱗沙鮻",       ["沙鮻", "沙腸"]),
    "tsubame":       ("午仔",     "多鱗四指馬鮁",   ["午仔", "馬鮁"]),
    "taiwankurodai": ("琉球黑鯛", "臺灣棘鯛",       ["黑鯛", "烏格"]),
    "takasago":      ("紅尾冬",   "雙帶鱗鰭烏尾鮗", ["紅尾冬", "烏尾鮗"]),
    "kamasu":        ("竹梭",     "斑條金梭魚",     ["竹梭", "梭魚", "金梭"]),
    "sanyo":         ("蘇美",     "三葉唇魚",       ["蘇美", "三葉"]),
    "isaki":         ("雞仔魚",   "星雞魚",         ["雞仔", "星雞", "石鱸"]),
    "taimai":        ("玳瑁",     "玳瑁石斑魚",     ["玳瑁", "石斑"]),
    "kotohiki":      ("花身仔",   "花身鯻",         ["花身"]),
    "aigo2":         ("臭肚仔",   "刺臭肚魚",       ["臭肚", "象魚"]),
    "kurodai":       ("烏格",     "黑棘鯛",         ["黑鯛", "烏格"]),
    "kinsen":        ("金鼓",     "金錢魚",         ["金鼓", "金錢魚"]),
    "gomafuedai":    ("紅槽",     "銀紋笛鯛",       ["紅槽", "銀紋笛鯛"]),
    "aobudai":       ("青衣",     "藍點鸚哥魚",     ["青衣", "鸚哥"]),
    "hiiragi":       ("金錢仔",   "短棘鰏",         ["金錢仔", "鰏"]),
    "ikekatsuo":     ("七星仔",   "大口逆鉤鰺",     ["七星仔", "逆鉤鰺", "棘蔥"]),
    "suma":          ("煙仔",     "巴鰹",           ["煙仔", "巴鰹"]),
    "akame":         ("金目鱸",   "尖吻鱸",         ["金目鱸", "尖吻鱸", "鱸魚"]),
    "tachi2":        ("帶魚",     "南海帶魚",       ["白帶", "帶魚"]),
    "kurodai3":      ("黑鯛",     "太平洋棘鯛",     ["黑鯛", "烏格"]),
    "tamakai":       ("龍膽石斑", "鞍帶石斑魚",     ["龍膽"]),
    "nizadai":       ("倒吊",     "杜氏刺尾鯛",     ["倒吊", "粗皮", "刺尾鯛"]),
    "datsu":         ("青旗",     "鱷形叉尾鶴鱵",   ["青旗", "鶴鱵", "學仔"]),
    "sugi":          ("海鱺",     "海鱺",           ["海鱺", "軍曹"]),
    "shiira":        ("鬼頭刀",   "鬼頭刀",         ["鱰", "鬼頭刀", "飛烏虎"]),
    "gt":            ("牛港鰺",   "浪人鰺",         ["牛港", "浪人鰺"]),
    "kosaba":        ("幽面仔",   "斐氏鯧鰺",       ["幽面", "鯧鰺"]),
    "hanaguro":      ("海雞母",   "海雞母笛鯛",     ["海雞母"]),
}

# API 欄位名稱可能是中文或英文，這裡列出可能的寫法
KEYS = {
    "date":   ["交易日期", "TransDate", "Date"],
    "code":   ["品種代碼", "FishCode", "Code"],
    "name":   ["魚貨名稱", "FishName", "Name"],
    "market": ["市場名稱", "MarketName", "Market"],
    "high":   ["上價", "UpperPrice", "Upper_Price"],
    "mid":    ["中價", "MiddlePrice", "Middle_Price"],
    "low":    ["下價", "LowerPrice", "Lower_Price"],
    "volume": ["交易量", "TransQuantity", "Trans_Quantity"],
    "avg":    ["平均價", "AvgPrice", "Avg_Price"],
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
    """西元日期 → 民國日期字串，例如 2026-12-11 → 115.12.11"""
    return f"{d.year - 1911}.{d.month:02d}.{d.day:02d}"


def parse(text):
    data = json.loads(text) if text.strip() else []
    if isinstance(data, dict):  # 有些版本會包一層
        for k in ("Data", "data", "result", "Result"):
            if isinstance(data.get(k), list):
                return data[k]
        return []
    return data


def fetch(params, ctx):
    """一次下載，邊下載邊顯示進度"""
    url = API + "?" + urllib.parse.urlencode(params)
    print("  連線中：" + url)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fish-prices-script/1.1"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=180, context=ctx) as r:
                chunks, got, t0 = [], 0, time.time()
                while True:
                    c = r.read(65536)
                    if not c:
                        break
                    chunks.append(c)
                    got += len(c)
                    print(f"\r  已下載 {got / 1024:,.0f} KB（{time.time() - t0:.0f} 秒）", end="", flush=True)
                print()
            return parse(b"".join(chunks).decode("utf-8-sig"))
        except ssl.SSLError:
            raise
        except Exception as e:
            print(f"\n  第 {attempt + 1} 次失敗：{e}")
            if attempt == 2:
                return []
            time.sleep(3)
    return []


def to_date(v):
    """把各種日期寫法轉成 date：115.12.10、1151210、2026-12-10、2026/12/10"""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=30, help="往回抓幾天（預設 30）")
    ap.add_argument("--file", help="改讀瀏覽器存下來的 JSON 檔，不連網路")
    ap.add_argument("--insecure", action="store_true",
                    help="略過 SSL 憑證檢查（只有出現憑證錯誤時才用）")
    args = ap.parse_args()

    ctx = ssl.create_default_context()
    try:
        import certifi  # 有裝就用，憑證比較完整
        ctx = ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        pass
    if args.insecure:
        ctx = ssl._create_unverified_context()

    today = date.today()
    start, end = today - timedelta(days=args.days), today - timedelta(days=1)
    if args.file:
        print(f"讀取 {args.file}……")
        with open(args.file, encoding="utf-8-sig") as f:
            records = parse(f.read())
    else:
        print(f"抓取 {start} ~ {end} 的漁產品交易行情……")
        params = {"IsTransData": 1, "UnitId": "039",
                  "Start_time": roc(start), "End_time": roc(end)}
        try:
            records = fetch(params, ctx)
        except ssl.SSLError as e:
            print(f"\nSSL 憑證錯誤：{e}")
            print("可以先試 pip install certifi，再重跑；還是不行就加上 --insecure。")
            sys.exit(1)
    print(f"  收到 {len(records)} 筆")

    # 只留指定期間（API 若忽略日期參數，這裡會篩掉其他日子）
    if records and to_date(pick(records[0], "date")):
        kept = [r for r in records if (d := to_date(pick(r, "date"))) and start <= d <= end]
        if kept:
            records = kept
        else:
            print("  期間內沒有資料，改用檔案裡全部的日期。")
    days = [end, start]
    if not records:
        print("\n沒有抓到任何資料。可能是 API 參數格式改了，請把上面的訊息貼回來。")
        sys.exit(1)

    # 檢查欄位
    sample = records[0]
    missing = [f for f in ("name", "mid", "volume") if pick(sample, f) is None]
    if missing:
        print("\n找不到必要欄位，API 回傳的欄位是：", list(sample.keys()))
        sys.exit(1)

    # 去重複（API 若忽略日期參數，每天會拿到同一批）
    seen, uniq = set(), []
    for r in records:
        key = (pick(r, "date"), pick(r, "market"), pick(r, "code"), pick(r, "name"))
        if key not in seen:
            seen.add(key)
            uniq.append(r)
    dates = sorted({str(pick(r, "date")) for r in uniq})
    print(f"\n共 {len(uniq)} 筆不重複紀錄，涵蓋 {len(dates)} 個交易日")
    if len(dates) <= 1:
        print("注意：只拿到一天的資料，API 可能不支援日期參數，價格只代表那一天。")

    # 原始紀錄
    with open("raw_records.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["交易日期", "品種代碼", "魚貨名稱", "市場名稱", "上價", "中價", "下價", "交易量", "平均價"])
        for r in uniq:
            w.writerow([pick(r, k) for k in ("date", "code", "name", "market", "high", "mid", "low", "volume", "avg")])

    # 依市場品名彙總（中價、上價、下價皆依交易量加權）
    agg = defaultdict(lambda: {"vol": 0.0, "mid": 0.0, "high": 0.0, "low": 0.0, "n": 0})
    for r in uniq:
        name = str(pick(r, "name") or "").strip()
        vol, mid = num(pick(r, "volume")), num(pick(r, "mid"))
        if not name or not vol or not mid or vol <= 0 or mid <= 0:
            continue
        a = agg[name]
        a["vol"] += vol
        a["mid"] += mid * vol
        a["high"] += (num(pick(r, "high")) or mid) * vol
        a["low"] += (num(pick(r, "low")) or mid) * vol
        a["n"] += 1

    with open("market_names.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["魚貨名稱", "總交易量(kg)", "加權中價(元/kg)", "紀錄筆數"])
        for name, a in sorted(agg.items(), key=lambda x: -x[1]["vol"]):
            w.writerow([name, round(a["vol"], 1), round(a["mid"] / a["vol"], 1), a["n"]])

    # 對照 47 種魚
    result, unmatched = {}, []
    for fid, (common, cname, keys) in FISH.items():
        hit_key, names = None, []
        for k in keys:
            names = [n for n in agg if k in n]
            if names:
                hit_key = k
                break
        if not names:
            unmatched.append(fid)
            result[fid] = {"common": common, "name": cname, "price_mid": None,
                           "price_high": None, "price_low": None, "volume_kg": 0,
                           "matched_key": None, "matched_names": []}
            continue
        vol = sum(agg[n]["vol"] for n in names)
        result[fid] = {
            "common": common, "name": cname,
            "price_mid": round(sum(agg[n]["mid"] for n in names) / vol, 1),
            "price_high": round(sum(agg[n]["high"] for n in names) / vol, 1),
            "price_low": round(sum(agg[n]["low"] for n in names) / vol, 1),
            "volume_kg": round(vol, 1),
            "matched_key": hit_key,
            "matched_names": sorted(names, key=lambda n: -agg[n]["vol"]),
        }

    out = {
        "source": "農業部漁業署 漁產品交易行情（data.gov.tw/dataset/7299）",
        "retrieved": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "period": {"from": str(days[-1]), "to": str(days[0]), "trading_days": len(dates)},
        "unit": "元/公斤（中價、上價、下價皆依交易量加權平均）",
        "fish": result,
        "unmatched": unmatched,
    }
    with open("fish_prices.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(f"\n對到價格：{47 - len(unmatched)} 種；沒有對到：{len(unmatched)} 種")
    for fid, v in result.items():
        if v["price_mid"] is not None:
            shown = "、".join(v["matched_names"][:3]) + ("…" if len(v["matched_names"]) > 3 else "")
            print(f"  {v['common']:<6} {v['price_mid']:>7.1f} 元/kg  ← {shown}")
    if unmatched:
        print("  沒有對到：" + "、".join(result[f]["common"] for f in unmatched))
    print("\n已輸出 fish_prices.json、market_names.csv、raw_records.csv")


if __name__ == "__main__":
    main()
