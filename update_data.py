
"""自動更新新竹市 i郵箱資料。

資料來源：政府資料開放平臺
執行方式：python update_data.py
"""

import csv
import io
import json
import re
import sys
import datetime
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://quality.data.gov.tw/dq_download_json.php"
    "?nid=52779&md5_url=fb1f60aa1ebe91e977a7e0e02fe89571"
)

DATA_FILE = Path("data.json")
OVERRIDES_FILE = Path("overrides.json")

MIN_EXPECTED = 20

DISTRICT_ORDER = {
    "東區": 0,
    "北區": 1,
    "香山區": 2,
}


def load_json(path, default):
    if not path.exists():
        return default

    with path.open(encoding="utf-8") as f:
        return json.load(f)


def fetch(url):
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "ibox-hsinchu-map/1.0"}
    )

    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read()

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


def pick(record, *needles):
    for key, value in record.items():
        normalized = str(key).lower().replace(" ", "")

        if any(n.lower() in normalized for n in needles):
            if value not in (None, ""):
                return value

    return None


def to_float(value):
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def normalize_coord(x, y):
    """自動判斷政府資料的經緯度欄位順序。"""

    x = to_float(x)
    y = to_float(y)

    if x is None or y is None:
        return None

    for lat, lng in ((y, x), (x, y)):
        if 21 <= lat <= 26 and 118 <= lng <= 123:
            return round(lat, 7), round(lng, 7)

    return None


def item_key(item):
    return (
        item.get("district", "").strip(),
        item.get("name", "").strip(),
        item.get("address", "").strip()
    )


def apply_overrides(items, overrides):
    """人工座標優先於其他所有座標來源。"""

    for item in items:
        override = overrides.get(item["name"])

        if not isinstance(override, dict):
            continue

        if "lat" not in override or "lng" not in override:
            continue

        lat = to_float(override["lat"])
        lng = to_float(override["lng"])

        if lat is None or lng is None:
            raise ValueError(
                f"overrides.json 座標格式錯誤：{item['name']}"
            )

        if not (21 <= lat <= 26 and 118 <= lng <= 123):
            raise ValueError(
                f"overrides.json 座標超出臺灣範圍：{item['name']}"
            )

        item["lat"] = lat
        item["lng"] = lng
        item["approx"] = bool(override.get("approx", True))
        item["coordinate_source"] = override.get(
            "coordinate_source", "manual"
        )

        print("MANUAL OVERRIDE:", item["name"])


def main():

    old_data = load_json(DATA_FILE, {"items": []})
    overrides = load_json(OVERRIDES_FILE, {})

    if not isinstance(overrides, dict):
        sys.exit("overrides.json 格式錯誤，必須是 JSON object")

    old_map = {
        item_key(item): item
        for item in old_data.get("items", [])
    }

    print("下載政府 i郵箱資料...")

    records = fetch(SOURCE_URL)

    if not records:
        sys.exit("政府資料為空，停止更新")

    print("政府資料欄位：", list(records[0].keys()))

    items = []

    for record in records:

        address = str(
            pick(record, "地址", "address") or ""
        ).strip()

        match = re.search(
            r"新竹市(東區|北區|香山區)(.+)",
            address
        )

        if not match:
            continue

        name = str(
            pick(record, "名稱", "name") or ""
        ).strip()

        if not name:
            continue

        district = match.group(1)
        local_address = match.group(2).strip()

        pos = normalize_coord(
            pick(
                record,
                "x座標",
                "xcoordinate",
                "經度",
                "lng",
                "lon"
            ),
            pick(
                record,
                "y座標",
                "ycoordinate",
                "緯度",
                "lat"
            )
        )

        item = {
            "district": district,
            "name": name,
            "address": local_address
        }

        # 政府資料提供的座標優先
        if pos:
            item["lat"], item["lng"] = pos
            item["approx"] = False
            item["coordinate_source"] = "government"

        else:
            # 政府沒有座標，保留完全相同的舊據點座標
            previous = old_map.get(item_key(item))

            if previous:
                if (
                    previous.get("lat") is not None
                    and previous.get("lng") is not None
                ):
                    item["lat"] = previous["lat"]
                    item["lng"] = previous["lng"]

                    item["approx"] = previous.get(
                        "approx", True
                    )

                    item["coordinate_source"] = previous.get(
                        "coordinate_source", "previous"
                    )

                    print("PRESERVE:", name)

        items.append(item)

    if len(items) < MIN_EXPECTED:
        sys.exit(
            f"資料筆數異常：只取得 {len(items)} 筆，"
            "不覆蓋原始 data.json"
        )

    items.sort(
        key=lambda item: (
            DISTRICT_ORDER[item["district"]],
            item["name"]
        )
    )

    # 人工座標最後套用，確保優先權最高
    apply_overrides(items, overrides)

    output = {
        "updated": datetime.date.today().isoformat(),
        "source": "中華郵政 i郵箱位置（政府資料開放平臺）",
        "items": items
    }

    missing = sum(
        1 for item in items
        if item.get("lat") is None
        or item.get("lng") is None
    )

    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(
            output,
            f,
            ensure_ascii=False,
            indent=1
        )
        f.write("\n")

    print("\n========== 更新結果 ==========")
    print("總筆數：", len(items))
    print("缺少座標：", missing)
    print("更新日期：", output["updated"])
    print("==============================")

    print("update_data.py 完成")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("更新失敗：", error)
        sys.exit(1)
