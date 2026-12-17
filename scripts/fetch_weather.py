"""
fetch_weather.py — 從中央氣象署抓各釣點附近氣象站的「現在天氣」，存成 weather.json 給遊戲換天氣畫面

資料來源：中央氣象署開放資料平台
  「現在天氣觀測報告」（O-A0003-001），欄位 Weather 是觀測員記錄的天氣現象（晴、多雲、陰、陰有雨、有雷聲……）

授權碼跟即時海溫共用，從環境變數 CWA_API_KEY 讀取，不要寫進程式或上傳到 GitHub。

本機測試（Windows PowerShell）：
    $env:CWA_API_KEY = "你的授權碼"
    py scripts/fetch_weather.py
    py scripts/fetch_weather.py --dump     # 另存原始回應 raw_weather.json，格式對不上時用來檢查

只需要 Python 內建模組。
"""

import argparse
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

API = "https://opendata.cwa.gov.tw/api/v1/rest/datastore/O-A0003-001"
TW = timezone(timedelta(hours=8))

# 各釣點依序嘗試的氣象站（用站名比對；前面的站沒有天氣資料就用下一個）
SPOTS = {
    "ne": ["基隆", "鼻頭角", "福隆"],   # 東北角
    "w":  ["梧棲", "臺中", "台中"],     # 西部
    "p":  ["澎湖", "東吉島"],           # 澎湖
    "s":  ["琉球", "東港", "高雄"],     # 南部
    "e":  ["花蓮"],                     # 東部
}

BAD = {"", "-99", "-99.0", "X", "x", "None", "null"}


def walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk(v)


def find(obj, key):
    """在巢狀 dict 裡找第一個叫 key 的值（不分大小寫）"""
    for d in walk(obj):
        for k, v in d.items():
            if k.lower() == key.lower() and not isinstance(v, (dict, list)):
                return v
    return None


def num(v):
    try:
        x = float(v)
        return None if x <= -90 else x
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="store_true")
    args = ap.parse_args()

    key = os.environ.get("CWA_API_KEY", "").strip()
    if not key:
        print("沒有設定 CWA_API_KEY")
        sys.exit(1)

    url = API + "?" + urllib.parse.urlencode({"Authorization": key, "format": "JSON"})
    data = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url), timeout=60) as r:
                data = json.loads(r.read().decode("utf-8"))
            break
        except Exception as e:
            print(f"第 {attempt + 1} 次失敗：{type(e).__name__}")   # 不印網址，避免授權碼出現在紀錄裡
            time.sleep(5)
    if data is None:
        print("抓不到資料，這次不更新 weather.json")
        sys.exit(0)
    if args.dump:
        with open("raw_weather.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)

    stations = {}
    for d in walk(data):
        name = d.get("StationName") or d.get("stationName")
        if name and ("StationId" in d or "StationID" in d or "stationId" in d):
            stations[str(name).strip()] = d
    print(f"共 {len(stations)} 個測站")

    spots = {}
    for sid, names in SPOTS.items():
        # 先找有天氣描述的站；都沒有，才退而用雨量判斷有沒有下雨
        cands = []
        for n in names:
            st = stations.get(n)
            if not st:
                continue
            w = find(st, "Weather")
            w = None if w is None or str(w).strip() in BAD else str(w).strip()
            pr = num(find(st, "Precipitation"))
            if w is not None or pr is not None:
                cands.append((w is None, n, st, w, pr))
        for _, n, st, w, pr in sorted(cands, key=lambda c: c[0]):
            spots[sid] = {
                "station": n,
                "weather": w,
                "precip": pr,
                "temp": num(find(st, "AirTemperature")),
                "time": find(st, "DateTime"),
            }
            print(f"  {sid}: {n} {w or '（無天氣描述）'} 雨量 {pr}")
            break
        else:
            print(f"  {sid}: 找不到可用的測站（{'、'.join(names)}）")

    if not spots:
        print("一個測站都沒有解析到，這次不更新。可以加 --dump 檢查格式。")
        sys.exit(0)
    out = {"source": "中央氣象署 現在天氣觀測報告 O-A0003-001",
           "updated": datetime.now(TW).isoformat(timespec="minutes"), "spots": spots}
    with open("weather.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
