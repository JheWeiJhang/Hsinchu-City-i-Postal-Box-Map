# 新竹市 i郵箱地圖

新竹市 i郵箱據點互動地圖，使用 Leaflet + OpenStreetMap 建置，提供新竹市各行政區 i郵箱位置、地址及地圖查詢。

**線上地圖：**  
https://jheweijhang.github.io/Hsinchu-City-i-Postal-Box-Map/

## 功能特色

- 顯示新竹市東區、北區、香山區的 i郵箱據點。
- 使用 Leaflet 搭配 OpenStreetMap 顯示互動地圖。
- 顯示 i郵箱名稱、行政區及地址。
- 自動更新政府公開資料。
- 自動補齊缺少的經緯度。
- 保留既有座標，避免每次更新資料時遺失。
- 支援人工座標修正。
- 標記精確位置及近似位置，方便確認資料品質。

## 專案檔案

| 檔案 | 說明 |
|---|---|
| `index.html` | 地圖網頁，使用 Leaflet 顯示 i郵箱位置 |
| `data.json` | i郵箱據點資料，包含名稱、地址及經緯度 |
| `update_data.py` | 從政府資料開放平臺下載及更新據點 |
| `geocode.py` | 使用 OpenStreetMap Nominatim 補齊缺少的座標 |
| `overrides.json` | 人工座標修正資料 |
| `.github/workflows/update.yml` | GitHub Actions 自動更新流程 |

## 資料來源

### 1. i郵箱據點資料

來源：中華郵政及政府資料開放平臺。

https://data.gov.tw/

### 2. 地理座標

使用 OpenStreetMap Nominatim 進行地址及地點搜尋。

https://nominatim.openstreetmap.org/

## 座標定位策略

本專案以盡可能接近 i郵箱實際櫃體位置為目標。

定位優先順序：

1. 人工確認的 i郵箱櫃體座標。
2. i郵箱名稱及地址搜尋。
3. 設置地點，例如郵局、建築物或宮廟。
4. 完整門牌地址。
5. 道路或街道附近位置。

若無法取得 i郵箱櫃體的精確位置，則使用其所在郵局、建築物或其他設置地點的座標作為近似位置。

### 座標欄位說明

`data.json` 每筆據點資料包含以下欄位：

| 欄位 | 說明 |
|---|---|
| `district` | 行政區 |
| `name` | i郵箱名稱 |
| `address` | 地址 |
| `lat` | 緯度 |
| `lng` | 經度 |
| `approx` | 是否為近似位置 |
| `coordinate_source` | 座標來源 |

### approx 說明

- `false`：已確認為 i郵箱櫃體本身的位置。
- `true`：郵局、建築物、宮廟、地址或道路附近的近似位置。

注意：自動 Geocoding 搜尋結果預設標記為近似位置，不代表已經確認櫃體的實際位置。

### coordinate_source 說明

| 值 | 說明 |
|---|---|
| `ibox` | i郵箱櫃體 |
| `post_office` | 郵局 |
| `building` | 建築物 |
| `temple` | 宮廟 |
| `address` | 地址 |
| `street` | 道路 |
| `manual` | 人工修正 |
| `government` | 政府資料提供的座標 |

## 人工座標修正

若自動定位無法找到正確位置，可以透過 `overrides.json` 手動設定。

範例：

```json
{
  "某某郵局ｉ郵箱": {
    "lat": 24.800000,
    "lng": 120.900000,
    "approx": false,
    "coordinate_source": "ibox"
  }
}
```

欄位說明：

- `lat`：緯度。
- `lng`：經度。
- `approx`：是否為近似位置。
- `coordinate_source`：座標來源。

人工座標優先於政府資料及自動 Geocoding 結果。

請注意：名稱必須與 `data.json` 中的 `name` 完全一致，包含全形及半形字元。

## 本機執行

### 環境需求

- Python 3
- 可連線至網際網路

### 更新資料

在專案根目錄執行：

```bash
python update_data.py
```

此步驟會：

1. 下載政府最新 i郵箱資料。
2. 篩選新竹市據點。
3. 保留原有資料中已存在的座標。
4. 套用 `overrides.json` 人工座標。

### 補齊座標

```bash
python geocode.py
```

此步驟會：

1. 優先套用人工座標。
2. 跳過已經具有有效座標的據點。
3. 對缺少座標的據點進行 Geocoding。
4. 將座標及來源寫入 `data.json`。

Nominatim 使用限制為每秒最多一個請求，程式會保留請求間隔。

### 本機預覽

```bash
python -m http.server 8000
```

瀏覽器開啟：

http://localhost:8000

## GitHub Actions 自動更新

本專案使用 GitHub Actions 自動更新 i郵箱資料。

### 執行流程

1. Checkout Repository。
2. 安裝 Python。
3. 執行 `update_data.py`。
4. 執行 `geocode.py`。
5. 檢查 JSON 格式。
6. 檢查所有據點是否具有有效座標。
7. 有資料變動時自動 Commit。

### 執行時間

每週一凌晨 03:00（台灣時間）。

也可以在 GitHub Actions 頁面手動執行 `workflow_dispatch`。

### 資料完整性檢查

GitHub Actions 會檢查：

- JSON 格式是否正確。
- 是否有缺少經緯度的據點。
- 經緯度是否落在合理的台灣範圍。

若有任何資料缺少座標或座標異常，Workflow 將停止 Commit，避免發布不完整資料。

## 發布到 GitHub Pages

1. 進入 Repository 的 Settings。
2. 選擇 Pages。
3. Source 選擇 `Deploy from a branch`。
4. Branch 選擇 `main`。
5. Folder 選擇 `/(root)`。
6. 儲存設定。

網站網址：

https://jheweijhang.github.io/Hsinchu-City-i-Postal-Box-Map/

## 注意事項

- Nominatim 搜尋結果不保證是 i郵箱櫃體的精確位置。
- 近似座標應透過人工確認逐步改善。
- 人工修正請使用 `overrides.json`，不要直接修改自動產生的 `data.json`。
- 若 GitHub Actions 因座標完整性檢查失敗，請查看執行 Log，並針對缺少座標的據點補充人工定位資料。
- 使用 OpenStreetMap 資料時，請遵守其著作權及標示規範。

## License

本專案供個人研究及地圖資料整理使用。

地圖資料及第三方服務請依各自授權條款使用。

Map data © OpenStreetMap contributors.
