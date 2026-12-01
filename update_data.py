"""自動更新 data.json：從政府資料開放平臺下載 i郵箱位置，篩出新竹市。
由 GitHub Actions 定期執行，也可在本機手動執行：python update_data.py
"""
import csv, io, json, re, sys, datetime, urllib.request

# ★ 請到 https://data.gov.tw/dataset/52779 複製「資料資源下載網址」(JSON 或 CSV) 貼在這裡
SOURCE_URL = "https://quality.data.gov.tw/dq_download_json.php?nid=52779&md5_url=fb1f60aa1ebe91e977a7e0e02fe89571"

OVERRIDES_FILE = "overrides.json"   # 選用：手動修正，格式 {"據點名稱": {"lat":..,"lng":..}}
MIN_EXPECTED = 20                   # 少於這個數量視為異常，不覆蓋舊資料

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "ibox-hsinchu-map/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    text = raw.decode("utf-8-sig", errors="replace")
    try:
        data = json.loads(text)
        if isinstance(data, dict):  # 有些 API 會包一層
            data = next((v for v in data.values() if isinstance(v, list)), [])
        return data
    except json.JSONDecodeError:
        return list(csv.DictReader(io.StringIO(text)))

def pick(rec, *needles):
    """依關鍵字找欄位（不分大小寫、含括號說明也可）"""
    for k, v in rec.items():
        kk = str(k).lower().replace(" ", "")
        if any(n in kk for n in needles) and v not in (None, ""):
            return v
    return None

def to_float(v):
    try: return float(str(v).strip())
    except Exception: return None

def normalize_coord(x, y):
    """回傳 (lat, lng)；自動處理經緯度顛倒，座標異常則回傳 None"""
    x, y = to_float(x), to_float(y)
    if x is None or y is None: return None
    for lat, lng in ((y, x), (x, y)):
        if 21 <= lat <= 26 and 118 <= lng <= 123:
            return round(lat, 6), round(lng, 6)
    return None

def main():
    if SOURCE_URL.startswith("請"):
        sys.exit("請先在 update_data.py 設定 SOURCE_URL")
    records = fetch(SOURCE_URL)
    if not records:
        sys.exit("下載到的資料是空的")
    print("欄位：", list(records[0].keys()))

    items = []
    for r in records:
        addr = str(pick(r, "地址", "address") or "")
        m = re.search(r"新竹市(東區|北區|香山區)(.+)", addr)
        if not m:
            continue
        name = str(pick(r, "名稱", "name") or "").strip()
        pos = normalize_coord(pick(r, "x座標", "xcoordinate", "經度", "lng", "lon"),
                              pick(r, "y座標", "coordinatey", "ycoordinate", "緯度", "lat"))
        item = {"district": m.group(1), "name": name, "address": m.group(2).strip()}
        if pos: item["lat"], item["lng"] = pos
        items.append(item)

    try:
        overrides = json.load(open(OVERRIDES_FILE, encoding="utf-8"))
    except FileNotFoundError:
        overrides = {}
    for it in items:
        if it["name"] in overrides:
            it.update(overrides[it["name"]])

    if len(items) < MIN_EXPECTED:
        sys.exit(f"只找到 {len(items)} 筆新竹市資料，疑似異常，保留舊的 data.json")

    order = {"東區": 0, "北區": 1, "香山區": 2}
    items.sort(key=lambda i: (order[i["district"]], i["name"]))
    out = {"updated": datetime.date.today().isoformat(),
           "source": "中華郵政 i郵箱位置（政府資料開放平臺）", "items": items}

    try:
        old = json.load(open("data.json", encoding="utf-8"))
        if old.get("items") == items:
            print("資料沒有變動")
            return
    except FileNotFoundError:
        pass
    json.dump(out, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    miss = sum(1 for i in items if "lat" not in i)
    print(f"已更新：{len(items)} 筆，其中 {miss} 筆沒有座標")

if __name__ == "__main__":
    main()
