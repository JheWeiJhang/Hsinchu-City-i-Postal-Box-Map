"""把 data.json 裡每個據點的地址轉成經緯度（只需執行一次）。
用法：python geocode.py
- 使用 OpenStreetMap Nominatim（免費，限制每秒 1 次請求，所以約需 1 分鐘）
- 找不到完整門牌時，會退而求其次用「路名」定位，並標記 approx=true
- 同一地址（例如郵務大樓 A/B/C）只查一次
- 執行完請抽查地圖，必要時直接手動修改 data.json 的 lat / lng
"""
import json, re, time, urllib.parse, urllib.request

HEADERS = {"User-Agent": "ibox-hsinchu-map/1.0 (personal project)"}

def query(q):
    url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
        {"q": q, "format": "json", "limit": 1, "countrycodes": "tw"})
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = json.load(r)
    time.sleep(1.1)  # 遵守 Nominatim 使用規範
    return (float(data[0]["lat"]), float(data[0]["lon"])) if data else None

def candidates(district, address):
    base = f"新竹市{district}"
    a = re.sub(r"對面$", "", address)
    a = a.split("、")[0]                        # 「25、27號」→「25」
    a = a if a.endswith("號") else a + "號"
    yield base + a, False                       # 完整門牌
    street = re.split(r"\d", a, maxsplit=1)[0]  # 只留路名（含段）
    yield base + street, True                   # 只有路名 → 近似位置

def main():
    doc = json.load(open("data.json", encoding="utf-8"))
    cache = {}
    for it in doc["items"]:
        key = (it["district"], it["address"])
        if key not in cache:
            cache[key] = None
            for q, approx in candidates(*key):
                try:
                    pos = query(q)
                except Exception as e:
                    print("錯誤", q, e); pos = None
                if pos:
                    cache[key] = (*pos, approx); break
        if cache[key]:
            it["lat"], it["lng"], it["approx"] = cache[key]
        print(("OK  " if cache[key] else "FAIL"), it["name"], it["address"],
              "(近似)" if cache[key] and cache[key][2] else "")
    json.dump(doc, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
