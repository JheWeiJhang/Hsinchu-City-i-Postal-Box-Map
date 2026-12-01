
"""自動更新 data.json：從政府資料開放平臺下載 i郵箱位置，篩出新竹市。

由 GitHub Actions 定期執行，也可在本機手動執行：
python update_data.py
"""

import csv
import io
import json
import re
import sys
import datetime
import urllib.request

# 政府資料下載網址
SOURCE_URL = "https://quality.data.gov.tw/dq_download_json.php?nid=52779&md5_url=fb1f60aa1ebe91e977a7e0e02fe89571"

OVERRIDES_FILE = "overrides.json"
MIN_EXPECTED = 20


def fetch(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "ibox-hsinchu-map/1.0"}
    )

    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()

    content = raw.decode("utf-8-sig", errors="replace")

    try:
        data = json.loads(content)

        if isinstance(data, dict):
            data = next(
                (v for v in data.values() if isinstance(v, list)),
                []
            )

        return data

    except json.JSONDecodeError:
        return list(csv.DictReader(io.StringIO(content)))


def pick(rec, *needles):
    """依關鍵字找欄位，不分大小寫。"""

    for k, v in rec.items():
        kk = str(k).lower().replace(" ", "")

        if any(n in kk for n in needles) and v not in (None, ""):
            return v

    return None


def to_float(v):
    try:
        return float(str(v).strip())
    except (TypeError, ValueError):
        return None


def normalize_coord(x, y):
    """回傳 (lat, lng)，自動處理經緯度顛倒。"""

    x = to_float(x)
    y = to_float(y)

    if x is None or y is None:
        return None

    for lat, lng in ((y, x), (x, y)):
        if 21 <= lat <= 26 and 118 <= lng <= 123:
            return round(lat, 6), round(lng, 6)

    return None


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def main():

    if SOURCE_URL.startswith("請"):
        sys.exit("請先設定 SOURCE_URL")

    # 1. 讀取舊資料
    old = load_json("data.json", {"items": []})

    old_map = {}

    for item in old.get("items", []):
        key = (
            item.get("district"),
            item.get("name"),
            item.get("address")
        )
        old_map[key] = item

    # 2. 下載政府最新資料
    records = fetch(SOURCE_URL)

    if not records:
        sys.exit("下載到的資料是空的")

    print("政府資料欄位：", list(records[0].keys()))

    items = []

    for r in records:

        addr = str(pick(r, "地址", "address") or "")

        m = re.search(
            r"新竹市(東區|北區|香山區)(.+)",
            addr
        )

        if not m:
            continue

        name = str(pick(r, "名稱", "name") or "").strip()

        pos = normalize_coord(
            pick(r, "x座標", "xcoordinate", "經度", "lng", "lon"),
            pick(r, "y座標", "coordinatey", "ycoordinate", "緯度", "lat")
        )

        item = {
            "district": m.group(1),
            "name": name,
            "address": m.group(2).strip()
        }

        # 3. 優先使用政府資料提供的座標
        if pos:
            item["lat"], item["lng"] = pos

        else:
            # 4. 政府沒有提供座標時，保留舊資料
            key = (
                item["district"],
                item["name"],
                item["address"]
            )

            previous = old_map.get(key)

            if previous:
                if (
                    previous.get("lat") is not None
                    and previous.get("lng") is not None
                ):
                    item["lat"] = previous["lat"]
                    item["lng"] = previous["lng"]

                    if "approx" in previous:
                        item["approx"] = previous["approx"]

                    print("保留舊座標：", name)

        items.append(item)

    # 5. 套用人工修正座標
    overrides = load_json(OVERRIDES_FILE, {})

    for item in items:
        override = overrides.get(item["name"])

        if override:
            item.update(override)
            print("套用人工座標：", item["name"])

    # 6. 檢查資料筆數
    if len(items) < MIN_EXPECTED:
        sys.exit(
            f"只找到 {len(items)} 筆新竹市資料，"
            "疑似異常，保留舊的 data.json"
        )

    # 7. 排序
    order = {
        "東區": 0,
        "北區": 1,
        "香山區": 2
    }

    items.sort(
        key=lambda i: (
            order[i["district"]],
            i["name"]
        )
    )

    out = {
        "updated": datetime.date.today().isoformat(),
        "source": "中華郵政 i郵箱位置（政府資料開放平臺）",
        "items": items
    }

    # 8. 寫入 data.json
    if old.get("items") == items:
        print("資料沒有變動")
        return

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(
            out,
            f,
            ensure_ascii=False,
            indent=1
        )

    missing = sum(
        1 for i in items
        if i.get("lat") is None or i.get("lng") is None
    )

    print(f"已更新：{len(items)} 筆")
    print(f"缺少座標：{missing} 筆")


if __name__ == "__main__":
    main()
