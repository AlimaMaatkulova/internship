"""Задача №8: тестовый cells.geojson для фронтенда.

Данные выдуманные, но поля и типы точно как в разделе 8 описания.
Фронтенд может работать с этим файлом, пока считается настоящая модель.
Запуск: python pipeline/00_test_data.py
"""
import json
import random
from datetime import date

from config import NICHES, WEB_DATA

random.seed(42)

COLS, ROWS = 12, 10
LAT0, LON0 = 42.815, 74.590          # юго-западный угол тестовой сетки (микрорайоны)
DLAT, DLON = 0.0045, 0.0061          # примерно 500 м на широте Бишкека
DISTRICTS = ["5-й микрорайон", "7-й микрорайон", "мкр Асанбай", "мкр Джал-23", "мкр Восток-5", "мкр Юг-2"]
RANK_CELLS = {  # несоседние квадраты для топ-5 каждой ниши
    "pharmacy": [(1, 1), (6, 8), (9, 5), (4, 4), (11, 1)],
    "clothes": [(5, 5), (2, 7), (8, 2), (10, 8), (3, 2)],
    "bar": [(7, 7), (2, 4), (10, 3), (5, 1), (0, 8)],
}


def square(col, row):
    x0, y0 = LON0 + col * DLON, LAT0 + row * DLAT
    x1, y1 = x0 + DLON, y0 + DLAT
    r = lambda v: round(v, 5)
    return [[[r(x0), r(y0)], [r(x1), r(y0)], [r(x1), r(y1)], [r(x0), r(y1)], [r(x0), r(y0)]]]


features = []
for row in range(ROWS):
    for col in range(COLS):
        population = random.choice([0, 120, 250]) if random.random() < 0.12 else random.randint(400, 9000)
        stops = random.randint(0, 6)
        rent = random.choice([None, 600, 750, 900, 1100])
        props = {
            "id": f"c_{row * COLS + col}",
            "district": random.choice(DISTRICTS),
            "population": population,
            "stops": stops,
            "rent_per_m2": rent,
            "rent_is_estimate": rent is not None and random.random() < 0.3,
            "audience": random.choice([None, None, "youth", "families", "mixed"]),
            "audience_universities": random.randint(0, 6),
            "audience_dormitories": random.randint(0, 2),
            "audience_schools": random.randint(0, 10),
            "audience_kindergartens": random.randint(0, 5),
        }
        gray = population < 300
        for niche in NICHES:
            rank = RANK_CELLS[niche].index((col, row)) + 1 if (col, row) in RANK_CELLS[niche] else None
            if gray:
                score = expected = rank = None
            elif rank:
                score, expected = 100 - rank, round(random.uniform(3, 6), 1)
            else:
                score, expected = random.randint(0, 90), round(random.uniform(0, 4), 1)
            actual = random.randint(0, 3) if rank else random.randint(0, 5)
            anchors = random.randint(0, 4)
            pros, cons = [], []
            if not gray:
                if rank or (expected or 0) > actual + 1:
                    pros.append("Рядом заведений меньше, чем в похожих местах")
                if stops >= 4:
                    pros.append(f"Рядом остановок: {stops}")
                if anchors >= 3:
                    pros.append(f"Важных объектов рядом: {anchors}")
                if rent and rent >= 1100:
                    cons.append("Аренда выше средней")
                elif stops == 0:
                    cons.append("Мало остановок")
            props.update({
                f"{niche}_score": score,
                f"{niche}_rank": rank,
                f"{niche}_crowded": not gray and actual - expected >= 0.5,
                f"{niche}_crowded_rank": None,
                f"{niche}_expected": expected,
                f"{niche}_actual": actual,
                f"{niche}_near_expected": None if gray else round(random.uniform(2, 15), 1),
                f"{niche}_near_actual": None if gray else random.randint(0, 15),
                f"{niche}_anchors": anchors,
                f"{niche}_pros": pros[:2],
                f"{niche}_cons": cons[:1],
            })
        features.append({"type": "Feature",
                         "geometry": {"type": "Polygon", "coordinates": square(col, row)},
                         "properties": props})

geojson = {"type": "FeatureCollection", "features": features}
(WEB_DATA / "cells.geojson").write_text(json.dumps(geojson, ensure_ascii=False), encoding="utf-8")
metrics = {"generated_at": date.today().isoformat(),
           "niches": {n: {"mae_model": 0.0, "mae_baseline": 0.0} for n in NICHES}}
(WEB_DATA / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Тестовый файл: {len(features)} квадратов -> {WEB_DATA / 'cells.geojson'}")
