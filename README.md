# 台灣海釣圖鑑
**▶ 開始玩：https://wanlingliang.github.io/fishing_game/**

像素風格的網頁釣魚遊戲。選一片海岸和月份，看看當季可能遇到哪些魚、出現機率多高，釣到後解鎖圖鑑。

- 47 種台灣岸釣魚、5 片海岸（東北角、西部、澎湖、南部、東部）、12 個月份
- 選「本月」時使用中央氣象署的即時海溫，釣魚畫面跟著當地天氣變化
- 賣魚價格來自農業部漁產品交易行情，每天更新

本專案的定位是海洋教育。機率代表公開紀錄與海溫條件下的相對出現程度，不是漁獲預測。

## 運作方式

GitHub Actions 定時抓取海溫、天氣和魚價，存成 JSON 檔；遊戲開啟時讀取這些檔案。海溫取近 24 小時平均，抓不到或超過 12 小時沒更新時，自動改用歷年月平均。遊戲不需要伺服器，玩家的進度存在自己的瀏覽器裡。

## 檔案

| 檔案 | 用途 |
|---|---|
| `index.html` | 遊戲本體 |
| `scripts/fetch_sea_temp.py` | 抓氣象署資料、輸出 `sea_temp.json` |
| `.github/workflows/sea-temp.yml` | 每小時自動執行上面的腳本 |
| `sea_temp.json`、`weather.json` | 第一次執行後自動產生，不用自己建立 |
| `scripts/fetch_weather.py` | 抓氣象署各釣點附近氣象站的現在天氣、輸出 `weather.json`（跟海溫同一個排程） |
| `scripts/fetch_fish_prices.py` | 抓農業部漁產品交易行情、輸出 `fish_prices.json` |
| `.github/workflows/fish-prices.yml` | 每天自動執行上面的腳本 |
| `fish_prices.json` | 第一次執行後自動產生，不用自己建立 |
| `data-processing/fish_code.ipynb` | 清理 GBIF 紀錄、分區，計算各海岸的出現機率與星等 |
| `data-processing/game_fish_probability.csv` | 上面程式的輸出，遊戲使用的機率與星等 |
| `data-processing/fishbase_params.R` | 從 FishBase 取得偏好水溫、體長與體重參數 |
| `data-processing/fishbase_params.json` | 上面程式的輸出 |

## 出現機率怎麼算

1. **基礎權重** = √(該海岸紀錄數 + 0.1 × 全台紀錄數)，再換算成同一海岸合計 100%。
2. **星等**：同一海岸依基礎機率排名，前 40% 為 ★，接著 30% 為 ★★，再 20% 為 ★★★，最後 10% 為 ★★★★。
3. **海溫適合度**：在偏好水溫內為 1，往外直線遞減，低於下限 5°C 或高於上限 3°C 時為 0。
4. **最終機率** = 基礎機率 × 適合度，再換算成合計 100%。

## 資料處理（`data-processing`）

這個資料夾是事先整理靜態資料用的，不會自動執行，也不影響遊戲運作。

**出現紀錄與機率（Python）**

1. 原始檔約 92 MB，沒有放進 repository。請到 GBIF 下載：[0014395-261203113834103](https://www.gbif.org/occurrence/download/0014395-261203113834103)
2. 安裝套件：`pip install pandas numpy requests jinja2 global-land-mask`
3. 開啟 `fish_code.ipynb`，把 `DATA_FOLDER` 改成 CSV 所在的資料夾，由上往下執行。查詢中文名那一節需要連線到 TaiCOL，時間較久，只要機率的話可以不跑。

| 步驟 | 剩餘筆數 |
|---|---|
| 原始資料 | 160,294 |
| 鑑定到種，且有座標與月份 | 148,364 |
| 落在五片海岸範圍內 | 143,628 |
| 位於海上，或離海約 1.5 公里以內 | 57,721 |

**生物參數（R）**

執行 `fishbase_params.R`，會輸出 `fishbase_params.json`。

重新計算後，新的數值要手動更新到 `index.html`，遊戲才會改變。

## 設定步驟

1. **建立 repository**
   GitHub 右上角「+」→ New repository，取個名字（例如 `fish-game`），選 **Public**（免費帳號的 GitHub Pages 需要公開）。

2. **上傳檔案**
   在 repository 頁面按 Add file → Upload files，把整個資料夾的內容拖進去，**資料夾結構要保留**（`.github/workflows/sea-temp.yml`、`scripts/fetch_sea_temp.py`）。
   `.github` 是隱藏資料夾，如果拖不進去，可以用 Add file → Create new file，檔名輸入 `.github/workflows/sea-temp.yml`，再把內容貼上。

3. **放入授權碼（不要寫進任何檔案）**
   Settings → Secrets and variables → Actions → New repository secret
   - Name：`CWA_API_KEY`
   - Secret：氣象署的授權碼

4. **開啟 GitHub Pages**
   Settings → Pages → Build and deployment → Source 選 **Deploy from a branch**，Branch 選 **main**、資料夾選 **/(root)**，按 Save。

5. **手動跑一次測試**
   Actions → 左邊選「更新即時海溫與天氣」→ Run workflow。
   成功後 repository 會多出 `sea_temp.json` 和 `weather.json`；點進執行紀錄可以看到每個測站的海溫。

6. **開遊戲**
   網址是 `https://你的帳號.github.io/repository名稱/`。選「本月」時，面板會顯示「即時觀測（近 24 小時平均，HH:MM 更新）」和與歷年平均的差距。

## 即時天氣（每小時更新）

跟即時海溫同一個排程、同一組授權碼，抓中央氣象署「現在天氣觀測報告」（O-A0003-001），依天氣描述切換釣魚畫面：晴、多雲、陰、下雨、雷雨、起霧。

| 釣點 | 氣象站（依序嘗試） |
|---|---|
| 東北角 | 基隆、鼻頭角、福隆 |
| 西部 | 梧棲、臺中 |
| 澎湖 | 澎湖、東吉島 |
| 南部 | 琉球、東港、高雄 |
| 東部 | 花蓮 |

- 資料超過 3 小時沒更新，或氣象站沒有天氣描述，就改用預設畫面（藍天、太陽和少量雲），不代表當地實際天氣。
- 面板上的「天氣」選單可以手動切換天氣，方便展示；手動時會標示「展示用，不是實際觀測」。

## 魚市價格（每天更新）

GitHub Actions 每天台灣時間 22:43 抓農業部「漁產品交易行情」，每種魚取**最近一個有成交的交易日**的中價（同一天有多個魚市成交時，依交易量加權平均），存成 `fish_prices.json`。遊戲裡的價格說明會顯示是哪一天的交易。

- 只更新依魚市行情的 37 種魚（其中牛港鰺、幽面仔、七星仔用「其他鰺類」，紅尾冬用「黑尾冬」，屬於同類參考價）。
- 組員自己查到的參考售價（厚殼仔、黑毛、春子、石鯛、蘇美、玳瑁、烏格、倒吊、海雞母、青旗）**不會被改動**。
- 不是每種魚每天都有成交，最多往前找 30 天；30 天內都沒有成交的魚種沿用原本的價格，檔案裡的 `missing` 會列出這些魚種。
- 單日價格會比多日平均波動大，成交量少的魚尤其明顯。
- 不需要授權碼。
- 手動測試：Actions → 左邊選「更新魚市價格」→ Run workflow。成功後會多出 `fish_prices.json`，遊戲裡的價格說明會顯示交易日期。

## 本機測試（Windows PowerShell）

```powershell
$env:CWA_API_KEY = "你的授權碼"
py scripts/fetch_sea_temp.py
```

如果顯示「一個測站都沒有解析到」，加上 `--dump` 再跑一次，會另存 `raw_cwa.json`，可以檢查氣象署回傳的格式。`raw_cwa.json` 不要上傳。

## 注意

- 授權碼只放在 GitHub Secrets，不要寫進程式或上傳。
- 公開的 repository 如果 60 天沒有任何活動，GitHub 會自動停用排程，要到 Actions 頁面重新啟用。
- 每小時更新會產生很多次提交紀錄，這是正常的。
- 兩個排程設定成不會同時執行，避免互相衝突。

## 資料來源

| 資料 | 提供者 |
|---|---|
| [臺灣岸釣特色魚種分布](https://www.oca.gov.tw/ch/home.jsp?id=191&parentpath=0%2C6%2C190&mcustomize=ocamaritime_view.jsp&dataserno=202001070004) | 海洋委員會海洋保育署 |
| [魚類出現紀錄](https://www.gbif.org/occurrence/download/0014395-261203113834103) | GBIF |
| [FishBase](https://www.fishbase.org)（以 rfishbase 取得） | FishBase |
| [臺灣物種名錄 TaiCOL](https://taicol.tw) | 林業及自然保育署 |
| [月平均海溫、即時海溫、天氣](https://opendata.cwa.gov.tw) | 中央氣象署 |
| [漁產品交易行情](https://data.gov.tw/dataset/7299) | 農業部漁業署 |
| [臺灣魚類資料庫](http://fishdb.sinica.edu.tw)、[農業知識入口網](https://kmweb.moa.gov.tw) | 圖鑑介紹查證 |
