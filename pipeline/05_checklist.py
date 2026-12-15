"""Задача №5: список мест из топ-5 для ручной проверки в 2ГИС.

Читает web/public/data/cells.geojson и places.json, пишет data/check_2gis.md.
Запуск после 04_export.py: python pipeline/05_checklist.py
"""
import json
from urllib.parse import quote

from config import DATA, NICHES, WEB_DATA

TITLES = {"bar": "Бары", "pharmacy": "Аптеки", "clothes": "Магазины одежды"}
# Те же запросы, что у кнопки «Проверить в 2ГИС» на сайте (web/src/lib/niches.js)
QUERIES = {"bar": "бар", "pharmacy": "аптека", "clothes": "магазин одежды"}

INTRO = """# Проверка топ-5 в 2ГИС (задача №5)

Файл создаёт `pipeline/05_checklist.py`. После пересчёта модели список мест может поменяться.

Как проверять:

1. Откройте ссылку «2ГИС»: там поиск по нише рядом с центром квадрата.
2. Считайте только заведения **внутри квадрата**: его границы указаны в таблице, а на сайте он обведён.
3. Чего нет в столбце «Есть у нас», впишите в `data/extra_places.csv` строкой `feature,lat,lon,name`,
   например `bar,42.870000,74.600000,Название`.
4. Пересчитайте: `02_features.py`, `03_model.py`, `04_export.py`, `05_checklist.py`.
"""


def main() -> None:
    features = json.loads((WEB_DATA / "cells.geojson").read_text(encoding="utf-8"))["features"]
    places = json.loads((WEB_DATA / "places.json").read_text(encoding="utf-8"))
    lines = [INTRO]
    for niche in sorted(NICHES, key=list(TITLES).index):
        top = sorted((f for f in features if f["properties"][f"{niche}_rank"]),
                     key=lambda f: f["properties"][f"{niche}_rank"])
        lines += [f"## {TITLES[niche]}", "",
                  "`feature` для `extra_places.csv`: " + f"`{niche}`", "",
                  "| Место | Район | Обычно | Есть у нас | Границы: широта, долгота | Проверить | Нашли в 2ГИС |",
                  "|---|---|---|---|---|---|---|"]
        for f in top:
            p = f["properties"]
            lons, lats = zip(*[point[:2] for point in f["geometry"]["coordinates"][0]])
            lon, lat = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
            known = [x["name"] or "без названия" for x in places.get(p["id"], {}).get(niche, [])]
            url = f"https://2gis.kg/bishkek/search/{quote(QUERIES[niche])}?m={lon:.6f}%2C{lat:.6f}%2F17"
            lines.append(
                f"| {p[f'{niche}_rank']} | {p['district']} | {p[f'{niche}_expected']:.1f} "
                f"| {len(known)}{': ' + ', '.join(known) if known else ''} "
                f"| {min(lats):.5f}–{max(lats):.5f}, {min(lons):.5f}–{max(lons):.5f} | [2ГИС]({url}) | |")
        lines.append("")
    path = DATA / "check_2gis.md"
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"Готово -> {path}")


if __name__ == "__main__":
    main()
