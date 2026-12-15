"""Задача №9, часть 2: сетка 500 × 500 м и признаки каждого квадрата.

Читает data/raw/ и data/*.csv, пишет data/processed/cells_features.gpkg.
Запуск: python pipeline/02_features.py
"""
import json
import re

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import LineString, Point, box
from shapely.ops import polygonize, unary_union

from config import (AREA_MAX_DIST_M, AREA_NAME, AREA_NAMES, AREA_PATTERN, CELL_SIZE_M, CENTER_LAT, CENTER_LON, CRS_METERS, CRS_WEB,
                    DATA, KONTUR_GPKG, OSM_FEATURES, PROCESSED, RAW)


def read_osm(name: str) -> dict:
    return json.loads((RAW / f"osm_{name}.json").read_text(encoding="utf-8"))


def city_boundary() -> gpd.GeoSeries:
    """Собираем мультиполигон города из линий relation (outer минус inner)."""
    rel = next(e for e in read_osm("boundary")["elements"] if e["type"] == "relation")
    lines = {"outer": [], "inner": []}
    for m in rel["members"]:
        if m["type"] == "way" and m.get("geometry") and m.get("role") in lines:
            lines[m["role"]].append(LineString([(p["lon"], p["lat"]) for p in m["geometry"]]))
    outer = unary_union(list(polygonize(unary_union(lines["outer"]))))
    if lines["inner"]:
        outer = outer.difference(unary_union(list(polygonize(unary_union(lines["inner"])))))
    return gpd.GeoSeries([outer], crs=CRS_WEB).to_crs(CRS_METERS)


def osm_points(name: str) -> gpd.GeoDataFrame:
    """Точки из ответа Overpass; у линий и полигонов берём центр."""
    rows = []
    for e in read_osm(name)["elements"]:
        lat, lon = (e["lat"], e["lon"]) if "lat" in e else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
        if lat is None:
            continue
        tags = e.get("tags", {})
        rows.append({"name": tags.get("name:ru") or tags.get("name"), "lat": lat, "lon": lon})
    df = pd.DataFrame(rows, columns=["name", "lat", "lon"])
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=CRS_WEB).to_crs(CRS_METERS)


def extra_points(feature: str) -> gpd.GeoDataFrame | None:
    """Заведения, которые менеджер нашёл в 2ГИС, а в OSM их нет (data/extra_places.csv)."""
    path = DATA / "extra_places.csv"
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df = df[df["feature"] == feature]
    if df.empty:
        return None
    return gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=CRS_WEB).to_crs(CRS_METERS)


def make_grid(boundary: gpd.GeoSeries) -> gpd.GeoDataFrame:
    minx, miny, maxx, maxy = boundary.total_bounds
    minx, miny = np.floor(minx / CELL_SIZE_M) * CELL_SIZE_M, np.floor(miny / CELL_SIZE_M) * CELL_SIZE_M
    cols = int(np.ceil((maxx - minx) / CELL_SIZE_M))
    rows = int(np.ceil((maxy - miny) / CELL_SIZE_M))
    cells = [{"col": c, "row": r,
              "geometry": box(minx + c * CELL_SIZE_M, miny + r * CELL_SIZE_M,
                              minx + (c + 1) * CELL_SIZE_M, miny + (r + 1) * CELL_SIZE_M)}
             for r in range(rows) for c in range(cols)]
    grid = gpd.GeoDataFrame(cells, crs=CRS_METERS)
    city = boundary.iloc[0]
    grid = grid[grid.geometry.centroid.within(city)].reset_index(drop=True)
    grid = grid.sort_values(["row", "col"]).reset_index(drop=True)
    grid.insert(0, "id", [f"c_{i}" for i in range(len(grid))])
    return grid


def add_population(grid: gpd.GeoDataFrame, boundary: gpd.GeoSeries) -> gpd.GeoDataFrame:
    hexes = gpd.read_file(KONTUR_GPKG)[["population", "geometry"]].to_crs(CRS_METERS)
    hexes = hexes[hexes.intersects(boundary.iloc[0].buffer(CELL_SIZE_M))].copy()
    hexes["hex_area"] = hexes.area
    parts = gpd.overlay(hexes, grid[["id", "geometry"]], how="intersection", keep_geom_type=True)
    parts["population"] = parts["population"] * parts.area / parts["hex_area"]
    pop = parts.groupby("id")["population"].sum()
    grid["population"] = grid["id"].map(pop).fillna(0).round().astype(int)

    city_total = hexes[hexes.centroid.within(boundary.iloc[0])]["population"].sum()
    print(f"   население: в квадратах {grid['population'].sum():,.0f}, "
          f"в шестиугольниках внутри города {city_total:,.0f}")
    return grid


def add_counts(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    for feature in OSM_FEATURES:
        pts = osm_points(feature)
        extra = extra_points(feature)
        if extra is not None:
            pts = pd.concat([pts, extra[["name", "geometry"]]], ignore_index=True)
        joined = gpd.sjoin(pts[["geometry"]], grid[["id", "geometry"]], predicate="within")
        grid[feature] = grid["id"].map(joined.groupby("id").size()).fillna(0).astype(int)
        print(f"   {feature}: {grid[feature].sum()} в квадратах (всего найдено {len(pts)})")
    return grid


def add_population_near(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    pop = {(c, r): p for c, r, p in zip(grid["col"], grid["row"], grid["population"])}
    grid["population_near"] = [
        sum(pop.get((c + dc, r + dr), 0) for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr)
        for c, r in zip(grid["col"], grid["row"])
    ]
    return grid


def add_distance_and_district(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    center = gpd.GeoSeries([Point(CENTER_LON, CENTER_LAT)], crs=CRS_WEB).to_crs(CRS_METERS).iloc[0]
    grid["dist_center_km"] = (grid.geometry.centroid.distance(center) / 1000).round(2)

    places = osm_points("districts").dropna(subset=["name"])
    overrides = DATA / "overrides.csv"
    if overrides.exists():
        fix = pd.read_csv(overrides).dropna()
        places["name"] = places["name"].replace(dict(zip(fix["name"], fix["name_fixed"])))
    is_micro = places["name"].str.contains(AREA_PATTERN, case=False, regex=True)
    places["is_micro"] = is_micro
    places.loc[is_micro, "name"] = places.loc[is_micro, "name"].map(microdistrict_name)
    centroids = gpd.GeoDataFrame(grid[["id"]], geometry=grid.geometry.centroid, crs=CRS_METERS)
    nearest = gpd.sjoin_nearest(centroids, places[["name", "is_micro", "geometry"]],
                                distance_col="dist").drop_duplicates("id").set_index("id")
    grid["district"] = grid["id"].map(nearest["name"])
    grid["district_is_micro"] = grid["id"].map(nearest["is_micro"]).astype(bool)
    grid["district_dist"] = grid["id"].map(nearest["dist"])
    return grid


def microdistrict_name(name: str) -> str:
    """Одно название вместо разных вариантов из OSM:
    «9 кичирайону», «9-й микрорайон» -> «9-й микрорайон»;
    «Джал-23 микрорайон», «микрорайон Джал-15» -> «мкр Джал-23», «мкр Джал-15»."""
    s = re.sub(r"(?i)микрорайон|кичи\s*райо\w*|кичирайо\w*", " ", name)
    s = re.sub(r"\s+", " ", s).strip(" -")
    number = re.match(r"^(\d+)", s)
    if number:
        return f"{number.group(1)}-й микрорайон"
    s = re.sub(r"(\D)\s+(\d)", r"\1-\2", s)  # «Аламедин 1» -> «Аламедин-1»
    return f"мкр {s}"


def add_area_part(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """area_part: название микрорайона для квадратов района, иначе пусто."""
    in_area = grid["district_is_micro"] & (grid["district_dist"] <= AREA_MAX_DIST_M)
    if AREA_NAMES:
        in_area &= grid["district"].isin(AREA_NAMES)
    grid["area_part"] = grid["district"].where(in_area)
    grid = grid.drop(columns=["district_is_micro", "district_dist"])
    counts = grid["area_part"].value_counts()
    print(f"   {AREA_NAME}: {in_area.sum()} квадратов в {len(counts)} микрорайонах: {counts.to_dict()}")
    return grid


def add_rent(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Медиана аренды ближайшей зоны. Аренда только для карточки, на оценку не влияет."""
    grid["rent_per_m2"] = np.nan
    grid["rent_is_estimate"] = False
    rent_path, zones_path = DATA / "rent.csv", DATA / "zones.csv"
    if not (rent_path.exists() and zones_path.exists()):
        return grid
    rent, zones = pd.read_csv(rent_path), pd.read_csv(zones_path)
    if rent.empty or zones.empty:
        print("   аренда: rent.csv пустой, поле rent_per_m2 будет null")
        return grid
    price = rent["price_per_m2"].fillna(rent["price_month"] / rent["area_m2"])
    median = price.groupby(rent["zone"]).median()
    zones = gpd.GeoDataFrame(zones, geometry=gpd.points_from_xy(zones.lon, zones.lat), crs=CRS_WEB).to_crs(CRS_METERS)
    zones["median"] = zones["zone"].map(median)

    centroids = grid.geometry.centroid
    values, estimates = [], []
    for pt in centroids:
        order = zones.assign(d=zones.distance(pt)).sort_values("d")
        with_data = order.dropna(subset=["median"])
        if with_data.empty:
            values.append(np.nan); estimates.append(False); continue
        values.append(round(with_data.iloc[0]["median"]))
        estimates.append(with_data.index[0] != order.index[0])  # ближайшая зона без объявлений
    grid["rent_per_m2"], grid["rent_is_estimate"] = values, estimates
    print(f"   аренда: медианы по зонам {median.round().to_dict()}")
    return grid


if __name__ == "__main__":
    boundary = city_boundary()
    print(f"→ граница города: {boundary.area.iloc[0] / 1e6:.0f} км²")
    grid = make_grid(boundary)
    print(f"→ сетка: {len(grid)} квадратов")
    grid = add_population(grid, boundary)
    grid = add_counts(grid)
    grid = add_population_near(grid)
    grid = add_distance_and_district(grid)
    grid = add_rent(grid)
    grid = add_area_part(grid)
    out = PROCESSED / "cells_features.gpkg"
    grid.to_file(out, driver="GPKG")
    print(f"Готово: {len(grid)} квадратов, из них ≥300 жителей: {(grid['population'] >= 300).sum()} -> {out}")
