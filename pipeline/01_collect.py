"""Задача №9, часть 1: скачиваем исходные данные в data/raw/.

- граница Бишкека (OpenStreetMap, relation 8493930);
- заведения, остановки, школы и т. д. (OpenStreetMap через Overpass API);
- названия микрорайонов (OpenStreetMap);
- население (Kontur Population, шестиугольники 400 м).

Уже скачанные файлы не качаем повторно: если Overpass лежит, работаем с ними.
Чтобы обновить данные, удалите нужный файл из data/raw/ и запустите снова.
Запуск: python pipeline/01_collect.py
"""
import gzip
import json
import shutil
import time

import requests

from config import (CITY_RELATION_ID, DISTRICT_FILTER, KONTUR_GPKG, KONTUR_GZ,
                    KONTUR_URL, OSM_FEATURES, OVERPASS_URLS, RAW)

HEADERS = {"User-Agent": "bishkek-business-map-hackathon/1.0"}
AREA_ID = 3_600_000_000 + CITY_RELATION_ID  # так Overpass называет область из relation


def overpass(query: str, tries: int = 10) -> dict:
    """Запрос к Overpass с паузами и повторами: сервер часто отвечает 429/504."""
    last_error = None
    for attempt in range(tries):
        url = OVERPASS_URLS[attempt % len(OVERPASS_URLS)]
        try:
            r = requests.post(url, data={"data": query}, headers=HEADERS, timeout=200)
            if r.status_code == 200:
                return r.json()
            last_error = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            last_error = str(e)
        wait = min(10 * (attempt + 1), 40)
        print(f"   Overpass: {last_error}, повтор через {wait} с")
        time.sleep(wait)
    raise RuntimeError(f"Overpass не ответил: {last_error}")


def save_overpass(name: str, query: str) -> None:
    path = RAW / f"osm_{name}.json"
    if path.exists():
        print(f"✓ {path.name} уже есть")
        return
    print(f"→ скачиваю {name} …")
    data = overpass(query)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    print(f"✓ {path.name}: {len(data.get('elements', []))} объектов")
    time.sleep(3)  # пауза, чтобы Overpass нас не заблокировал


def collect_osm() -> None:
    save_overpass("boundary", f"[out:json][timeout:180];relation({CITY_RELATION_ID});out geom;")
    for name, filters in OSM_FEATURES.items():
        body = "".join(f"nwr{f}(area.city);" for f in filters)
        save_overpass(name, f"[out:json][timeout:180];area({AREA_ID})->.city;({body});out center tags;")
    save_overpass("districts",
                  f"[out:json][timeout:180];area({AREA_ID})->.city;nwr{DISTRICT_FILTER}(area.city);out center tags;")


def collect_kontur() -> None:
    if KONTUR_GPKG.exists():
        print(f"✓ {KONTUR_GPKG.name} уже есть")
        return
    if not KONTUR_GZ.exists():
        print("→ скачиваю Kontur Population …")
        with requests.get(KONTUR_URL, headers=HEADERS, stream=True, timeout=300) as r:
            r.raise_for_status()
            with open(KONTUR_GZ, "wb") as f:
                shutil.copyfileobj(r.raw, f)
    with gzip.open(KONTUR_GZ, "rb") as src, open(KONTUR_GPKG, "wb") as dst:
        shutil.copyfileobj(src, dst)
    print(f"✓ {KONTUR_GPKG.name}")


if __name__ == "__main__":
    collect_osm()
    collect_kontur()
    print("Готово: исходные данные в data/raw/")
