"""Задача №9, часть 2: сетка 500 × 500 м и признаки каждого квадрата.

Читает data/raw/ и data/*.csv, пишет data/processed/cells_features.gpkg.
Запуск: python pipeline/02_features.py
"""
import json
import re
from difflib import SequenceMatcher

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, box
from shapely.ops import polygonize, unary_union

from config import (AREA_MAX_DIST_M, AREA_NAME, AREA_NAMES, AREA_PATTERN, BUILDINGS_CSV, CELL_SIZE_M, CENTER_LAT, CENTER_LON,
                    CRS_METERS, CRS_WEB, DATA, KONTUR_GPKG, OSM_FEATURES, OVERTURE_CSV, OVERTURE_FEATURES,
                    NEAR_FEATURES, OVERTURE_MIN_CONFIDENCE, NICHES, PROCESSED, RAW, RENT_MIN_ADS, RENT_RADIUS_FAR_M,
                    RENT_RADIUS_M, SHOP_BUILDINGS)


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
        rows.append({"name": tags.get("name:ru") or tags.get("name") or tags.get("brand"), "lat": lat, "lon": lon})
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


TRANSLIT = str.maketrans(dict(zip("абвгдеёзийклмнопрстуфхцыэ", "abvgdeeziiklmnoprstufhcye"))
                         | {"ж": "zh", "ш": "sh", "ч": "ch", "я": "ya", "ю": "yu", "ь": "", "ъ": ""})


def same_name(a, b) -> bool:
    """«Бар Вестерн» и «Vestern Bar»-подобные пары: сравниваем транслитом, без пробелов и знаков."""
    a, b = (re.sub(r"[^a-z0-9]", "", str(s).lower().translate(TRANSLIT)) for s in (a, b))
    return bool(a and b) and SequenceMatcher(None, a, b).ratio() >= 0.7


def overture_points(feature: str, known: gpd.GeoDataFrame) -> gpd.GeoDataFrame | None:
    """Заведения из Overture, которых нет в OSM. Отбрасываем:
    - сомнительные записи и «свалки», где на одну точку повешено 5 и больше мест;
    - дубли OSM: ближе 50 м или похожее название в радиусе 400 м;
    - повторы внутри самой Overture: похожее название в радиусе 1 км."""
    if feature not in OVERTURE_FEATURES or not OVERTURE_CSV.exists():
        return None
    df = pd.read_csv(OVERTURE_CSV)
    df = df[df["kind"].isin(OVERTURE_FEATURES[feature])
            & (df["confidence"] >= OVERTURE_MIN_CONFIDENCE) & (df["same_point"] < 5)]
    df = df.sort_values(["confidence", "id"], ascending=[False, True])
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=CRS_WEB).to_crs(CRS_METERS)
    kept = []
    for row in pts.itertuples():
        dist = known.distance(row.geometry)
        if (dist < 50).any() or any(same_name(row.name, n) for n in known.loc[dist < 400, "name"].dropna()):
            continue
        if any(row.geometry.distance(k.geometry) < 1000 and same_name(row.name, k.name) for k in kept):
            continue
        kept.append(row)
    return pts.loc[[k.Index for k in kept]] if kept else None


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


def residential_floor_area(grid: gpd.GeoDataFrame) -> pd.Series:
    """Жилая площадь (площадь дома × этажи) по квадратам. Этажность в OSM есть не у всех домов:
    у частных домов считаем 1 этаж, у больших — медиану соседних многоэтажек в радиусе 500 м."""
    df = pd.read_csv(BUILDINGS_CSV, keep_default_na=False, na_values={"levels": [""]})
    b = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=CRS_WEB).to_crs(CRS_METERS)
    b = gpd.sjoin(b, grid[["id", "geometry"]], predicate="within").reset_index(drop=True)
    size, levels, kind = b["area"], b["levels"], b["building"]
    houses = kind.isin(["house", "detached", "semidetached_house", "terrace", "bungalow", "hut", "ger"])
    blocks = kind.isin(["apartments", "residential", "dormitory"])
    unknown = kind.isin(["yes", ""])          # тип не указан: судим по размеру и этажам

    xy = np.c_[b.geometry.x, b.geometry.y]
    tall = levels.between(3, 30) & (size >= 300) & (blocks | unknown)
    near = cKDTree(xy[tall]).query_ball_point(xy, 500)
    tall_levels = levels[tall].to_numpy()
    typical = pd.Series([np.median(tall_levels[i]) if len(i) >= 3 else np.nan for i in near], index=b.index)

    floors = pd.Series(0.0, index=b.index)    # магазины, заводы, школы и т. д. остаются с нулём
    floors[houses] = levels.fillna(1).clip(1, 3)
    floors[blocks] = levels.fillna(typical).fillna(3)
    small = unknown & size.between(25, 300)
    floors[small] = levels.fillna(1).clip(1, 16)
    large = unknown & (size > 300) & (size <= 4000)
    floors[large] = levels.where(levels >= 3).fillna(typical.where(levels.isna())).fillna(0)
    return (size * floors).groupby(b["id"]).sum()


def add_population(grid: gpd.GeoDataFrame, boundary: gpd.GeoSeries) -> gpd.GeoDataFrame:
    """Сколько всего жителей — берём из Kontur, а между квадратами делим по жилой площади домов.
    Сам Kontur ставит в микрорайоны 4–12 и Асанбай по 100 человек на квадрат с девятиэтажками."""
    hexes = gpd.read_file(KONTUR_GPKG)[["population", "geometry"]].to_crs(CRS_METERS)
    hexes = hexes[hexes.intersects(boundary.iloc[0].buffer(CELL_SIZE_M))].copy()
    hexes["hex_area"] = hexes.area
    parts = gpd.overlay(hexes, grid[["id", "geometry"]], how="intersection", keep_geom_type=True)
    parts["population"] = parts["population"] * parts.area / parts["hex_area"]
    pop = parts.groupby("id")["population"].sum()
    kontur = grid["id"].map(pop).fillna(0)
    if BUILDINGS_CSV.exists():
        floor = grid["id"].map(residential_floor_area(grid)).fillna(0)
        print(f"   жилая площадь {floor.sum() / 1e6:.1f} км², на человека {floor.sum() / kontur.sum():.0f} м²")
        grid["population"] = (floor / floor.sum() * kontur.sum()).round().astype(int)
    else:
        grid["population"] = kontur.round().astype(int)

    city_total = hexes[hexes.centroid.within(boundary.iloc[0])]["population"].sum()
    print(f"   население: в квадратах {grid['population'].sum():,.0f}, "
          f"в шестиугольниках внутри города {city_total:,.0f}")
    return grid


def add_counts(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    places = []  # сами заведения ниш: сайт показывает их списком в карточке
    for feature in OSM_FEATURES:
        pts = osm_points(feature).assign(source="OpenStreetMap")
        for source, extra in (("Overture", overture_points(feature, pts)), ("2ГИС", extra_points(feature))):
            if extra is not None:
                print(f"   {feature}: +{len(extra)} из {source}")
                pts = pd.concat([pts, extra[["name", "lat", "lon", "geometry"]].assign(source=source)], ignore_index=True)
        joined = gpd.sjoin(pts, grid[["id", "geometry"]], predicate="within")
        if feature in NICHES:
            places.append(joined[["id", "name", "lat", "lon", "source"]].assign(niche=feature))
        grid[feature] = grid["id"].map(joined.groupby("id").size()).fillna(0).astype(int)
        print(f"   {feature}: {grid[feature].sum()} в квадратах (всего найдено {len(pts)})")
    pd.concat(places).to_csv(PROCESSED / "places.csv", index=False)
    return grid


def add_population_near(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    pop = {(c, r): p for c, r, p in zip(grid["col"], grid["row"], grid["population"])}
    grid["population_near"] = [
        sum(pop.get((c + dc, r + dr), 0) for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr)
        for c, r in zip(grid["col"], grid["row"])
    ]
    return grid


def add_surroundings(grid: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Окружение: что есть в 8 соседних квадратах, площадь торговых зданий и число многоэтажек."""
    for feature in NEAR_FEATURES:
        count = {(c, r): n for c, r, n in zip(grid["col"], grid["row"], grid[feature])}
        grid[f"{feature}_near"] = [
            sum(count.get((c + dc, r + dr), 0) for dc in (-1, 0, 1) for dr in (-1, 0, 1) if dc or dr)
            for c, r in zip(grid["col"], grid["row"])
        ]
    df = pd.read_csv(BUILDINGS_CSV, keep_default_na=False, na_values={"levels": [""]})
    b = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df.lon, df.lat), crs=CRS_WEB).to_crs(CRS_METERS)
    b = gpd.sjoin(b, grid[["id", "geometry"]], predicate="within")
    shops = b["area"].where(b["building"].isin(SHOP_BUILDINGS), 0).groupby(b["id"]).sum()
    tall = ((b["levels"] >= 4) & (b["area"] >= 300)).groupby(b["id"]).sum()
    grid["shop_area"] = grid["id"].map(shops).fillna(0)
    grid["tall_buildings"] = grid["id"].map(tall).fillna(0).astype(int)
    # Для подписи «Аудитория рядом» на сайте (в модель не идут)
    for feature, tag in (("dormitories", "dormitory"), ("kindergartens", "kindergarten")):
        grid[feature] = grid["id"].map((b["building"] == tag).groupby(b["id"]).sum()).fillna(0).astype(int)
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
    """Медиана аренды по объявлениям рядом с квадратом. Только для карточки, на оценку не влияет.
    Если объявлений мало, оставляем пусто: сайт прячет строку."""
    grid["rent_per_m2"] = np.nan
    grid["rent_is_estimate"] = False
    rent_path, zones_path = DATA / "rent.csv", DATA / "zones.csv"
    if not rent_path.exists():
        return grid
    rent = pd.read_csv(rent_path)
    if rent.empty:
        print("   аренда: rent.csv пустой, поле rent_per_m2 будет null")
        return grid
    # Строкам без координат (внесены вручную) ставим центр зоны
    for col in ("lat", "lon"):
        if col not in rent:
            rent[col] = np.nan
        if zones_path.exists():
            zones = pd.read_csv(zones_path).drop_duplicates("zone").set_index("zone")
            rent[col] = rent[col].fillna(rent["zone"].map(zones[col]))
    rent["price"] = rent["price_per_m2"].fillna(rent["price_month"] / rent["area_m2"])
    rent = rent.dropna(subset=["lat", "lon", "price"])
    pts = gpd.GeoSeries(gpd.points_from_xy(rent.lon, rent.lat), crs=CRS_WEB).to_crs(CRS_METERS)
    tree = cKDTree(np.c_[pts.x, pts.y])
    centers = grid.geometry.centroid
    price = rent["price"].to_numpy()
    # Сначала ищем в 1 км, если объявлений мало — в 1,5 км и помечаем как примерную
    for radius, estimate in ((RENT_RADIUS_M, False), (RENT_RADIUS_FAR_M, True)):
        for i, near in zip(grid.index, tree.query_ball_point(np.c_[centers.x, centers.y], radius)):
            if pd.isna(grid.at[i, "rent_per_m2"]) and len(near) >= RENT_MIN_ADS:
                grid.at[i, "rent_per_m2"] = round(np.median(price[near]) / 100) * 100
                grid.at[i, "rent_is_estimate"] = estimate
    shown = grid[grid["area_part"].notna()]
    print(f"   аренда: {len(rent)} объявлений, медиана {np.median(price):.0f} сом/м², "
          f"есть у {shown['rent_per_m2'].notna().sum()} из {len(shown)} квадратов микрорайонов")
    return grid


if __name__ == "__main__":
    boundary = city_boundary()
    print(f"→ граница города: {boundary.area.iloc[0] / 1e6:.0f} км²")
    grid = make_grid(boundary)
    print(f"→ сетка: {len(grid)} квадратов")
    grid = add_population(grid, boundary)
    grid = add_counts(grid)
    grid = add_population_near(grid)
    grid = add_surroundings(grid)
    grid = add_distance_and_district(grid)
    grid = add_area_part(grid)
    grid = add_rent(grid)
    out = PROCESSED / "cells_features.gpkg"
    grid.to_file(out, driver="GPKG")
    print(f"Готово: {len(grid)} квадратов, из них ≥300 жителей: {(grid['population'] >= 300).sum()} -> {out}")
