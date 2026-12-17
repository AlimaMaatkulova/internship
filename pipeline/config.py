"""Общие настройки пайплайна. Все скрипты импортируют их отсюда."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"                       # ответы Overpass и файл Kontur
PROCESSED = DATA / "processed"           # промежуточные таблицы между шагами
WEB_DATA = ROOT / "web" / "public" / "data"  # сюда кладём файлы для сайта

for p in (RAW, PROCESSED, WEB_DATA):
    p.mkdir(parents=True, exist_ok=True)

# --- География ---------------------------------------------------------------
CITY_RELATION_ID = 8493930               # граница Бишкека в OpenStreetMap
CRS_METERS = "EPSG:32643"                # UTM 43N: считаем расстояния и площади в метрах
CRS_WEB = "EPSG:4326"                    # широта/долгота для сайта
CELL_SIZE_M = 500                        # сторона квадрата
CENTER_LAT, CENTER_LON = 42.876, 74.604  # площадь Ала-Тоо
MIN_POPULATION = 300                     # меньше: квадрат серый, не оцениваем

# --- Район, который показываем на сайте ---------------------------------------
# Модель учится на всём Бишкеке (ей нужно много примеров «как обычно бывает»),
# а оценка 0–100, топ-5 и файл для сайта — только по микрорайонам (22 штуки:
# 3–12-й, Джал-15, Джал-23, Асанбай, Восток-5, Юг-2, Кок-Жар, Тунгуч и т. д.).
# Квадрат входит в район, если ближайшее к нему название из OpenStreetMap —
# микрорайон и до этой точки не дальше AREA_MAX_DIST_M.
AREA_NAME = "Микрорайоны Бишкека"
AREA_PATTERN = r"микрорайон|кичи\s*райо|кичирайо"   # как узнать микрорайон по названию
# Только выбранные микрорайоны, например [f"{n}-й микрорайон" for n in range(3, 13)].
# Пустой список = все микрорайоны. Внимание: в Kontur почти нет жителей в мкр 4–12,
# поэтому только 3–12 дают почти серую карту.
AREA_NAMES = []
AREA_MAX_DIST_M = 1000

# --- Источники ---------------------------------------------------------------
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
KONTUR_URL = ("https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/"
              "kontur_datasets/kontur_population_KG_20261201.gpkg.gz")
KONTUR_GZ = RAW / "kontur_population_KG_20261201.gpkg.gz"
KONTUR_GPKG = RAW / "kontur_population_KG_20261201.gpkg"

# Здания OpenStreetMap (готовая выгрузка HOT по стране, 90 МБ). Храним только Бишкек.
# По ним делим жителей между квадратами: в Kontur микрорайоны почти пустые.
BUILDINGS_URL = ("https://production-raw-data-api.s3.amazonaws.com/"
                 "ISO3/KGZ/_layers/osm/buildings.parquet")
BUILDINGS_CSV = RAW / "osm_buildings.csv.gz"

# Overture Maps Places: бары и магазины одежды, которых нет в OpenStreetMap.
# Аптеки не берём: в OSM их 328, а в Overture 41 и много мусора.
OVERTURE_URL = "s3://overturemaps-us-west-2/release/2026-11-18.0/theme=places/type=place/*"
OVERTURE_CSV = RAW / "overture_places.csv"
OVERTURE_MIN_CONFIDENCE = 0.7
OVERTURE_FEATURES = {
    "bar": ["bar", "pub", "beer_bar", "wine_bar", "cocktail_bar", "dance_club"],
    "clothes": ["clothing_store", "womens_clothing_store", "mens_clothing_store",
                "childrens_clothing_store", "fashion_boutique", "designer_clothing", "lingerie_store"],
}
BBOX = (74.40, 42.75, 74.80, 43.00)      # запад, юг, восток, север: с запасом вокруг города

# Признак -> фильтры Overpass (nwr = точки, линии и полигоны).
OSM_FEATURES = {
    # ниши
    "pharmacy":     ['["amenity"="pharmacy"]'],
    "clothes":      ['["shop"~"^(clothes|boutique)$"]'],
    "bar":          ['["amenity"~"^(bar|pub|nightclub)$"]'],
    # окружение
    "coffee":       ['["amenity"="cafe"]'],
    "grocery":      ['["shop"~"^(supermarket|convenience|grocery)$"]'],
    "malls":        ['["shop"~"^(mall|department_store)$"]'],
    "markets":      ['["amenity"="marketplace"]'],
    "restaurants":  ['["amenity"="restaurant"]'],
    "stops":        ['["highway"="bus_stop"]'],
    "schools":      ['["amenity"="school"]'],
    "universities": ['["amenity"~"^(university|college)$"]'],
    "hospitals":    ['["amenity"~"^(hospital|clinic)$"]'],
    "offices":      ['["office"]'],
}
DISTRICT_FILTER = '["place"~"^(suburb|neighbourhood|quarter)$"]'

# --- Модель ------------------------------------------------------------------
NICHES = ["pharmacy", "clothes", "bar"]
# Кафе, продуктовые и ТЦ больше не ниши, но хорошо показывают оживлённые улицы.
BASE = ["population", "population_near", "stops", "schools",
        "universities", "hospitals", "offices", "dist_center_km",
        "malls", "markets", "coffee", "restaurants", "grocery",
        "restaurants_near", "coffee_near", "stops_near", "offices_near",
        "shop_area", "tall_buildings"]
# Что ещё считаем в 8 соседних квадратах. Саму нишу сюда добавлять нельзя: модель подсмотрит ответ.
NEAR_FEATURES = ["restaurants", "coffee", "stops", "offices"]
SHOP_BUILDINGS = ["retail", "commercial", "supermarket", "kiosk", "mall", "shop", "hotel", "office"]
# Сила регуляризации регрессии: 0.1 лучше 0.03, 0.3 и 1.0 в среднем по нишам.
ALPHA = 0.1
# Прогноз = среднее по стольким разбиениям города: топ-5 меньше зависит от случайного разбиения.
N_SPLITS = 16
# Свободная ниша считается по окрестности: gap = свой квадрат + NEAR_WEIGHT × 8 соседних.
# Граница квадрата условная: аптека через дорогу в соседнем квадрате тоже конкурент.
NEAR_WEIGHT = 0.5
# Сосед добавляет к gap не больше NEAR_WEIGHT × NEAR_GAP_CAP. Иначе один ТЦ, где в OSM нет магазинов
# (модель ждёт там 30, видит 1), поднимает все квадраты вокруг. Топ-5 при 2 и 3 одинаковый.
NEAR_GAP_CAP = 2.0
# «Ниша занята»: в окрестности заведений больше ожидаемого хотя бы на столько.
# Окрестность весит как ~5 квадратов, поэтому порог выше прежнего 0.5 для одного квадрата:
# при 2 доля занятых квадратов почти как раньше.
CROWDED_GAP = 2.0
# В топ-5 только квадраты, где и сами по себе обычно есть хотя бы столько заведений ниши
# и заведений меньше ожидаемого: иначе высокую оценку дали только соседи.
MIN_EXPECTED_TOP = 0.5

# Важные объекты для плюса «Важных объектов рядом: N».
ANCHORS = {
    "pharmacy": ["hospitals"],
    "clothes": ["malls", "markets"],
    "bar": ["restaurants"],
}
ANCHOR_TEXT = {
    "pharmacy": "Рядом больниц и клиник",
    "clothes": "Рядом ТЦ и рынков",
    "bar": "Рядом ресторанов",
}

# --- Аудитория рядом (только для карточки) -----------------------------------
# Возраста жителей по квадратам нет: у Meta (Data for Good) доля молодёжи в Бишкеке одна на весь район
# города (20.8% или 24.2%). Поэтому смотрим, что стоит в квадрате и 8 соседних:
# вузы, колледжи и общежития — студенты и молодёжь; школы и детсады — семьи с детьми.
AUDIENCE_YOUTH_MIN = 5                   # вузов + общежитий в окрестности: так примерно у 1/4 квадратов микрорайонов
AUDIENCE_FAMILY_MIN = 12                 # школ + детсадов в окрестности: тоже примерно у 1/4
# Какой нише какая аудитория подходит: в карточке это плюс.
AUDIENCE_FIT = {"bar": "youth", "pharmacy": "families"}

# --- Аренда (только для карточки) ---------------------------------------------
RENT_RADIUS_M = 1000                     # объявления рядом с квадратом
RENT_RADIUS_FAR_M = 1500                 # если рядом мало: берём шире, rent_is_estimate = true
RENT_MIN_ADS = 5                         # меньше объявлений: аренду не показываем
