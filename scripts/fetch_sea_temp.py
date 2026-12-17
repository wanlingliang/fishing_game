"""
fetch_sea_temp.py — 從中央氣象署抓 5 個測站的即時海溫，存成 sea_temp.json 給遊戲讀

資料來源：中央氣象署開放資料平台
  「海象監測資料-48小時浮標站與潮位站海況監測資料」（O-B0075-001）

授權碼從環境變數 CWA_API_KEY 讀取，不要寫進程式或上傳到 GitHub。

本機測試（Windows PowerShell）：
    $env:CWA_API_KEY = "你的授權碼"
    py scripts/fetch_sea_temp.py
    py scripts/fetch_sea_temp.py --dump      # 另存原始回應 raw_cwa.json，格式對不上時用來檢查

只需要 Python 內建模組，不用另外安裝套件。
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/O-B0075-001"
TW = timezone(timedelta(hours=8))

# 遊戲五個釣點用的測站（代碼要跟遊戲裡的 STA 一致）
STATIONS = {
    "46694A": "龍洞浮標",    # 東北角
    "C6F01":  "臺中浮標",    # 西部
    "1356":   "馬公潮位站",  # 澎湖
    "46714D": "小琉球浮標",  # 南部
    "46699A": "花蓮浮標",    # 東部
}


def walk(obj):
    """走過整個 JSON，逐一回傳每個 dict"""
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def find(obj, key):
    """在 obj 裡（含所有子層）找第一個名為 key 的值"""
    for d in walk(obj):
        if key in d:
            return d[key]
    return None


def to_temp(v):
    """海溫字串轉數字；None、空字串、-99 之類的缺值回傳 None"""
    try:
        t = float(str(v).strip())
    except (TypeError, ValueError):
        return None
    return t if -2 < t < 40 else None


def to_time(v):
    try:
        t = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=TW)


def fetch(key):
    url = API + "?" + urllib.parse.urlencode({"Authorization": key, "format": "JSON"})
    req = urllib.request.Request(url, headers={"User-Agent": "fish-game-sea-temp/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8-sig"))
        except Exception as e:  # 不印出網址，避免授權碼出現在紀錄裡
            print(f"第 {attempt + 1} 次請求失敗：{type(e).__name__} {e}".replace(key, "***"))
            if attempt == 2:
                raise SystemExit(1)
            time.sleep(5)


def parse(data):
    """
    找出每個測站的觀測序列。
    不依賴固定的巢狀路徑：只要某個 dict 裡有 StationID，
    就把它底下所有帶 DateTime 的紀錄當作該站的觀測。
    """
    result = {}
    for d in walk(data):
        sid = d.get("StationID") if isinstance(d.get("StationID"), str) else None
        if sid is None and isinstance(d.get("Station"), dict):
            sid = d["Station"].get("StationID")
        if sid not in STATIONS or sid in result:
            continue
        obs = []
        for o in walk(d):
            if "DateTime" in o:
                t, temp = to_time(o["DateTime"]), to_temp(find(o, "SeaTemperature"))
                if t and temp is not None:
                    obs.append((t, temp))
        if obs:
            result[sid] = sorted(obs)
    return result


def summarize(obs):
    latest_t, latest = obs[-1]
    day = [v for t, v in obs if t > latest_t - timedelta(hours=24)]
    return {
        "avg24": round(sum(day) / len(day), 2),  # 近 24 小時平均：遊戲用這個
        "latest": latest,
        "latest_time": latest_t.astimezone(TW).isoformat(),
        "n": len(day),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="store_true", help="另存原始回應 raw_cwa.json")
    ap.add_argument("--out", default="sea_temp.json")
    args = ap.parse_args()

    key = os.environ.get("CWA_API_KEY", "").strip()
    if not key:
        print("找不到授權碼：請設定環境變數 CWA_API_KEY")
        sys.exit(1)

    data = fetch(key)
    if args.dump:
        with open("raw_cwa.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        print("已另存原始回應 raw_cwa.json")

    if str(find(data, "success")).lower() == "false":
        print("氣象署回應失敗，請確認授權碼是否正確。")
        sys.exit(1)

    series = parse(data)
    stations = {sid: summarize(obs) for sid, obs in series.items()}
    for sid, name in STATIONS.items():
        s = stations.get(sid)
        print(f"  {name:<6} {sid:<7} " + (f"近 24 小時平均 {s['avg24']:.1f}°C（{s['n']} 筆，最新 {s['latest']}°C）" if s else "沒有資料"))

    if not stations:
        print("一個測站都沒有解析到。請用 --dump 另存原始回應，檢查格式。")
        sys.exit(1)

    out = {
        "updated": datetime.now(TW).replace(microsecond=0).isoformat(),
        "source": "中央氣象署 海象監測資料-48小時浮標站與潮位站海況監測資料（O-B0075-001）",
        "stations": stations,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"已輸出 {args.out}（{len(stations)}/{len(STATIONS)} 個測站）")


if __name__ == "__main__":
    main()
