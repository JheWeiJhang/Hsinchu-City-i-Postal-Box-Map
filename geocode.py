
"""新竹市 i郵箱 Geocoding。

定位優先順序：
1. overrides.json 人工座標
2. i郵箱名稱 + 地址
3. 設置地點名稱
4. 完整門牌
5. 道路位置

已經有座標的資料不會重複查詢。
"""

import json
import re
import time
import urllib.parse
import urllib.request
import sys

from pathlib import Path

DATA_FILE = Path("data.json")
OVERRIDES_FILE = Path("overrides.json")

HEADERS = {
    "User-Agent": "Hsinchu-City-i-Postal-Box-Map/1.0"
}

REQUEST_INTERVAL = 1.1

DISTRICT_PREFIX = {
    "東區": "新竹市東區",
    "北區": "新竹市北區",
    "香山區": "新竹市香山區",
}


def load_json(path, default):
    if not path.exists():
        return default

    with path.open(encoding="utf-8") as f:
        return json.load(f)


def valid_coord(lat, lng):
    try:
        lat = float(lat)
        lng = float(lng)
    except (TypeError, ValueError):
        return False

    return 21 <= lat <= 26 and 118 <= lng <= 123


def normalize_name(name):
    """移除 i郵箱字樣，保留實際設置地點名稱。"""

    name = re.sub(r"[ｉi]\s*郵箱", "", name, flags=re.I)
    return name.strip()


def build_candidates(item):
    district = item["district"]
    name = item["name"]
    address = item["address"]

    prefix = DISTRICT_PREFIX[district]

    full_address = prefix + address

    # 清理地址
    cleaned_address = re.sub(r"對面$", "", address)
    cleaned_address = cleaned_address.split("、")[0]

    anchor_name = normalize_name(name)

    candidates = []

    def add(query, source):
        query = query.strip()

        if query and not any(
            old_query == query
            for old_query, _ in candidates
        ):
            candidates.append((query, source))

    # 1. 優先搜尋 i郵箱名稱 + 地址
    add(
        f"{name} {full_address}",
        "ibox_search"
    )

    # 2. 搜尋設置地點名稱
    add(
        f"{anchor_name} {prefix}",
        "place_name"
    )

    # 3. 搜尋完整門牌
    add(
        full_address,
        "address"
    )

    if not cleaned_address.endswith("號"):
        cleaned_address += "號"

    add(
        prefix + cleaned_address,
        "address"
    )

    # 4. 搜尋道路位置
    street = re.split(
        r"\d",
        cleaned_address,
        maxsplit=1
    )[0]

    add(
        prefix + street,
        "street"
    )

    return candidates


def query_nominatim(search_text):

    url = (
        "https://nominatim.openstreetmap.org/search?"
        + urllib.parse.urlencode({
            "q": search_text,
            "format": "jsonv2",
            "limit": 1,
            "countrycodes": "tw"
        })
    )

    request = urllib.request.Request(
        url,
        headers=HEADERS
    )

    try:
        with urllib.request.urlopen(
            request,
            timeout=30
        ) as response:
            data = json.load(response)

        if not data:
            return None

        lat = float(data[0]["lat"])
        lng = float(data[0]["lon"])

        if not valid_coord(lat, lng):
            return None

        return round(lat, 7), round(lng, 7)

    finally:
        # 不論成功或失敗，都遵守請求間隔
        time.sleep(REQUEST_INTERVAL)


def apply_override(item, overrides):

    override = overrides.get(item["name"])

    if not isinstance(override, dict):
        return False

    lat = override.get("lat")
    lng = override.get("lng")

    if not valid_coord(lat, lng):
        raise ValueError(
            f"人工座標無效：{item['name']}"
        )

    item["lat"] = float(lat)
    item["lng"] = float(lng)

    item["approx"] = bool(
        override.get("approx", True)
    )

    item["coordinate_source"] = override.get(
        "coordinate_source",
        "manual"
    )

    print("MANUAL:", item["name"])

    return True


def geocode_item(item, cache):

    for search_text, source in build_candidates(item):

        if search_text not in cache:

            try:
                print("SEARCH:", search_text)

                cache[search_text] = query_nominatim(
                    search_text
                )

            except Exception as error:
                print("ERROR:", search_text, error)
                cache[search_text] = None

        position = cache[search_text]

        if position:
            item["lat"] = position[0]
            item["lng"] = position[1]

            # Nominatim 搜尋結果都視為近似位置。
            # 只有經過人工確認的櫃體座標才可設 approx=false。
            item["approx"] = True
            item["coordinate_source"] = source

            print(
                "OK:",
                item["name"],
                source,
                position
            )

            return True

    print(
        "FAIL:",
        item["name"],
        item["address"]
    )

    return False


def main():

    doc = load_json(DATA_FILE, None)

    if not doc or not isinstance(doc.get("items"), list):
        sys.exit("data.json 格式錯誤")

    overrides = load_json(OVERRIDES_FILE, {})

    if not isinstance(overrides, dict):
        sys.exit("overrides.json 必須是 JSON object")

    cache = {}

    success = 0
    failed = 0
    skipped = 0
    manual = 0

    for item in doc["items"]:

        # 人工座標優先
        if apply_override(item, overrides):
            manual += 1
            success += 1
            continue

        # 已有座標不重複查詢
        if (
            item.get("lat") is not None
            and item.get("lng") is not None
        ):
            if not valid_coord(
                item["lat"],
                item["lng"]
            ):
                print("INVALID EXISTING:", item["name"])
                item.pop("lat", None)
                item.pop("lng", None)
                item.pop("approx", None)
                item.pop("coordinate_source", None)
            else:
                print("SKIP:", item["name"])
                skipped += 1
                continue

        if geocode_item(item, cache):
            success += 1
        else:
            failed += 1

    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(
            doc,
            f,
            ensure_ascii=False,
            indent=1
        )
        f.write("\n")

    print("\n========== Geocoding 結果 ==========")
    print("總筆數：", len(doc["items"]))
    print("成功：", success)
    print("人工座標：", manual)
    print("跳過既有座標：", skipped)
    print("失敗：", failed)
    print("===================================")

    if failed:
        print("仍有資料需要人工補充 overrides.json")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Geocoding 執行失敗：", error)
        sys.exit(1)
