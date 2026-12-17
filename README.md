# 台灣海釣圖鑑：串接即時海溫

遊戲放在 GitHub Pages。GitHub Actions 每小時向中央氣象署抓一次 5 個測站的海溫，存成 `sea_temp.json`，遊戲在選「本月」時會改用即時海溫（近 24 小時平均）。抓不到或資料超過 12 小時沒更新，會自動退回歷年月平均。

## 檔案

| 檔案 | 用途 |
|---|---|
| `index.html` | 遊戲本體 |
| `scripts/fetch_sea_temp.py` | 抓氣象署資料、輸出 `sea_temp.json` |
| `.github/workflows/sea-temp.yml` | 每小時自動執行上面的腳本 |
| `sea_temp.json` | 第一次執行後自動產生，不用自己建立 |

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
   Actions → 左邊選「更新即時海溫」→ Run workflow。
   成功後 repository 會多出 `sea_temp.json`；點進執行紀錄可以看到每個測站的海溫。

6. **開遊戲**
   網址是 `https://你的帳號.github.io/repository名稱/`。選「本月」時，面板會顯示「即時觀測（近 24 小時平均，HH:MM 更新）」和與歷年平均的差距。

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
