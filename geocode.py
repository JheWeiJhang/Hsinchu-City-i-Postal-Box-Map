
"""將 data.json 中缺少座標的據點轉換成經緯度。

使用 OpenStreetMap Nominatim。
只處理缺少 lat/lng 的資料。
"""

import json
import re
import time
import urllib.parse
import urllib.request

HEADERS = {
    "User-Agent": "ibox-hsinchu-map/1.0 (personal project)"
}

REQUEST_INTERVAL = 1.1


def query(q):

    url = (
        "https://nominatim.openstreetmap.org/search?"
        + urllib.parse.urlencode({
            "q": q,
            "format": "json",
            "limit": 1,
            "countrycodes": "tw"
        })
    )

    req = urllib.request.Request(
        url,
        headers=HEADERS
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)

        if data:
            return (
                float(data[0]["lat"]),
                float(data[0]["lon"])
            )

        return None

    finally:
        # 即使請求失敗，也遵守請求間隔
        time.sleep(REQUEST_INTERVAL)


def candidates(district, address):

    base = f"新竹市{district}"

    address = re.sub(r"對面$", "", address)
    address = address.split("、")[0]

    address = (
        address
        if address.endswith("號")
        else address + "號"
    )

    # 優先查詢完整門牌
    yield base + address, False

    # 完整門牌找不到，再查詢路名
    street = re.split(
        r"\d",
        address,
        maxsplit=1
    )[0]

    if street:
        yield base + street, True


def main():

    with open("data.json", encoding="utf-8") as f:
        doc = json.load(f)

    success = 0
    failed = 0
    skipped = 0
    approximate = 0

    # 相同地址只查詢一次
    cache = {}

    for item in doc["items"]:

        # 已有座標就跳過
        if (
            item.get("lat") is not None
            and item.get("lng") is not None
        ):
            print("SKIP", item["name"], "已有座標")
            skipped += 1
            continue

        key = (
            item["district"],
            item["address"]
        )

        # 查詢過的地址使用快取
        if key not in cache:

            cache[key] = None

            for q, approx in candidates(*key):

                try:
                    print("GEOCODE:", q)
                    pos = query(q)

                except Exception as e:
                    print("ERROR:", q, e)
                    pos = None

                if pos:
                    cache[key] = (
                        pos[0],
                        pos[1],
                        approx
                    )
                    break

        result = cache[key]

        if result:

            item["lat"] = result[0]
            item["lng"] = result[1]
            item["approx"] = result[2]

            success += 1

            if result[2]:
                approximate += 1

            print(
                "OK",
                item["name"],
                item["address"],
                "(近似)" if result[2] else ""
            )

        else:
            failed += 1

            print(
                "FAIL",
                item["name"],
                item["address"]
            )

    # 寫回 JSON
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(
            doc,
            f,
            ensure_ascii=False,
            indent=1
        )

    print("\n========== Geocoding 結果 ==========")
    print("成功定位：", success)
    print("近似定位：", approximate)
    print("查詢失敗：", failed)
    print("原有座標跳過：", skipped)
    print("===================================")


if __name__ == "__main__":
    main()
