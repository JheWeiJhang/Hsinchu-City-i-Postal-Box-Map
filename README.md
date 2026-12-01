# 新竹市 i郵箱地圖

純靜態網頁（Leaflet + OpenStreetMap），資料來源為中華郵政官方據點資料（2026/1/28）。

## 檔案
- `index.html`：地圖頁面（讀取 data.json）
- `data.json`：據點資料（名稱、行政區、地址、座標）
- `geocode.py`：把地址轉成座標，只需執行一次

## 更新座標
```
python geocode.py
```
執行後抽查地圖；橘色圖釘代表只定位到路段（非精確門牌），可直接在 `data.json` 手動修正 `lat` / `lng`。

## 本機預覽
```
python -m http.server 8000
```
開啟 http://localhost:8000

## 發布到 GitHub Pages
Repo → Settings → Pages → Source 選 `Deploy from a branch`，Branch 選 `main` / `(root)`。
網址會是 `https://<帳號>.github.io/<repo 名稱>/`，把這個網址放進 repo 的 About → Website，點進 repo 就能一鍵到地圖。

## 使用github觀察此網站的結果
https://jheweijhang.github.io/Hsinchu-City-i-Postal-Box-Map/
