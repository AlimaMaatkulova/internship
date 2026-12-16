"""Задача №11: выгрузка файлов для сайта — cells.geojson, metrics.json и places.json.

Формат — договор с фронтендом (раздел 8 описания). Меняем только вместе!
Плюсы и минусы собираем по шаблонам, без ИИ:
показатель в лучших 25% квадратов — плюс, в худших 25% — минус.
Запуск: python pipeline/04_export.py
"""
import json
import math
from datetime import date

import geopandas as gpd
import pandas as pd

from config import ANCHOR_TEXT, ANCHORS, CRS_WEB, MIN_POPULATION, NICHES, PROCESSED, WEB_DATA


def none_if_nan(v):
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else v


def quartiles(series: pd.Series) -> tuple[float, float, float]:
    s = series.dropna()
    return s.quantile(0.25), s.median(), s.quantile(0.75)


def is_high(v, q):  # в лучших 25% и заметно выше середины (защита от одинаковых значений)
    return v is not None and v >= q[2] and v > q[1]


def is_low(v, q):
    return v is not None and v <= q[0] and v < q[1]


def pros_cons(cell: dict, niche: str, q: dict) -> tuple[list[str], list[str]]:
    if cell[f"{niche}_score"] is None:
        return [], []  # серый квадрат: оценку не даём, плюсы не придумываем
    gap, anchors, rent = cell[f"{niche}_gap"], cell[f"{niche}_anchors"], cell["rent_per_m2"]
    if cell["rent_is_estimate"]:
        rent = None  # рядом мало объявлений: число показываем, но выводов не делаем
    pros, cons = [], []
    if is_high(gap, q[f"{niche}_gap"]) and gap > 0:
        pros.append("Заведений меньше, чем в похожих местах")
    if anchors > 0 and is_high(anchors, q[f"{niche}_anchors"]):
        pros.append(f"{ANCHOR_TEXT[niche]}: {anchors}")
    if is_high(cell["population"], q["population"]):
        pros.append("Много жителей")
    if cell["stops"] > 0 and is_high(cell["stops"], q["stops"]):
        pros.append(f"Рядом остановок: {cell['stops']}")
    if is_low(rent, q["rent_per_m2"]):
        pros.append("Аренда ниже средней")

    if is_low(gap, q[f"{niche}_gap"]) and gap < 0:
        cons.append("Заведений больше, чем в похожих местах")
    if is_low(cell["population"], q["population"]):
        cons.append("Мало жителей")
    if is_low(cell["stops"], q["stops"]):
        cons.append("Мало остановок")
    if is_high(rent, q["rent_per_m2"]):
        cons.append("Аренда выше средней")
    return pros[:2], cons[:1]


if __name__ == "__main__":
    grid = gpd.read_file(PROCESSED / "cells_features.gpkg")
    scores = pd.read_csv(PROCESSED / "scores.csv")
    grid = grid.merge(scores, on="id", how="left")
    for niche in NICHES:
        grid[f"{niche}_anchors"] = grid[ANCHORS[niche]].sum(axis=1)

    # На сайт идут только квадраты микрорайонов, в district — название микрорайона
    grid = grid[grid["area_part"].notna()].copy()
    grid["district"] = grid["area_part"]

    # Квартили считаем по оцениваемым квадратам района (≥300 жителей):
    # «Много жителей» значит «больше, чем в большинстве квадратов микрорайонов»
    rated = grid[grid["population"] >= MIN_POPULATION]
    q = {c: quartiles(rated[c]) for c in ["population", "stops", "rent_per_m2"]}
    for niche in NICHES:
        q[f"{niche}_gap"] = quartiles(rated[f"{niche}_gap"])
        q[f"{niche}_anchors"] = quartiles(rated[f"{niche}_anchors"])

    grid = grid.to_crs(CRS_WEB)
    features = []
    for _, row in grid.iterrows():
        cell = {k: none_if_nan(v) for k, v in row.drop("geometry").items()}
        props = {
            "id": cell["id"],
            "district": cell["district"],
            "population": int(cell["population"]),
            "stops": int(cell["stops"]),
            "rent_per_m2": None if cell["rent_per_m2"] is None else int(cell["rent_per_m2"]),
            "rent_is_estimate": bool(cell["rent_is_estimate"]),
        }
        for niche in NICHES:
            score, rank, expected = cell[f"{niche}_score"], cell[f"{niche}_rank"], cell[f"{niche}_expected"]
            pros, cons = pros_cons(cell, niche, q)
            props.update({
                f"{niche}_score": None if score is None else int(score),
                f"{niche}_rank": None if rank is None else int(rank),
                f"{niche}_crowded": bool(cell[f"{niche}_crowded"]),
                f"{niche}_crowded_rank": None if cell[f"{niche}_crowded_rank"] is None else int(cell[f"{niche}_crowded_rank"]),
                f"{niche}_expected": None if expected is None else round(float(expected), 1),
                f"{niche}_actual": int(cell[niche]),
                f"{niche}_anchors": int(cell[f"{niche}_anchors"]),
                f"{niche}_pros": pros,
                f"{niche}_cons": cons,
            })
        ring = [[round(x, 5), round(y, 5)] for x, y in row.geometry.exterior.coords]
        features.append({"type": "Feature",
                         "geometry": {"type": "Polygon", "coordinates": [ring]},
                         "properties": props})

    geojson = {"type": "FeatureCollection", "features": features}
    (WEB_DATA / "cells.geojson").write_text(json.dumps(geojson, ensure_ascii=False), encoding="utf-8")

    # Заведения по квадратам: {id квадрата: {ниша: [{name, lat, lon, source}]}}
    places = pd.read_csv(PROCESSED / "places.csv", keep_default_na=False)
    places = places[places["id"].isin(set(grid["id"]))].sort_values(["id", "niche", "name", "lat"])
    by_cell = {}
    for p in places.itertuples():
        by_cell.setdefault(p.id, {}).setdefault(p.niche, []).append(
            {"name": p.name or None, "lat": round(p.lat, 6), "lon": round(p.lon, 6), "source": p.source})
    (WEB_DATA / "places.json").write_text(json.dumps(by_cell, ensure_ascii=False), encoding="utf-8")

    report = json.loads((PROCESSED / "model_report.json").read_text(encoding="utf-8"))
    metrics = {"generated_at": date.today().isoformat(),
               "niches": {n: {"mae_model": report[n]["mae_model"],
                              "mae_baseline": report[n]["mae_baseline"]} for n in NICHES}}
    (WEB_DATA / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")

    size_kb = (WEB_DATA / "cells.geojson").stat().st_size / 1024
    print(f"Готово: {len(features)} квадратов, cells.geojson {size_kb:.0f} КБ, metrics.json -> {WEB_DATA}")
    for niche in NICHES:
        top = sorted((f["properties"] for f in features if f["properties"][f"{niche}_rank"]),
                     key=lambda p: p[f"{niche}_rank"])
        print(f"\n{niche}:")
        for p in top:
            print(f"  {p[niche + '_rank']}. {p['district']} ({p['id']}) — оценка {p[niche + '_score']}, "
                  f"обычно {p[niche + '_expected']}, здесь {p[niche + '_actual']}; плюсы {p[niche + '_pros']}, минус {p[niche + '_cons']}")
