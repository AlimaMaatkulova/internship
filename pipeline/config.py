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
# а оценка 0–100, топ-5 и файл для сайта — только по Джалу.
# В OpenStreetMap нет границ Верхнего/Среднего/Нижнего Джала, поэтому задаём
# прямоугольник вручную: от ул. Ахунбаева на севере до мкр Джал-29 и южнее.
AREA_BBOX = (42.826, 74.553, 42.852, 74.584)   # юг, запад, север, восток
# Деление по широте с севера на юг: (название, южная граница части).
# Нижний — Джал-15 (Артис) и север, Средний — Джал-23, Верхний — Джал-29 и юг.
AREA_PARTS = [
    ("Нижний Джал", 42.8435),
    ("Средний Джал", 42.8345),
    ("Верхний Джал", -90.0),
]

# --- Источники ---------------------------------------------------------------
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
KONTUR_URL = ("https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/"
              "kontur_datasets/kontur_population_KG_20231101.gpkg.gz")
KONTUR_GZ = RAW / "kontur_population_KG_20231101.gpkg.gz"
KONTUR_GPKG = RAW / "kontur_population_KG_20231101.gpkg"

# Признак -> фильтры Overpass (nwr = точки, линии и полигоны).
OSM_FEATURES = {
    # ниши
    "pharmacy":     ['["amenity"="pharmacy"]'],
    "clothes":      ['["shop"~"^(clothes|boutique)$"]'],
    "bar":          ['["amenity"~"^(bar|pub)$"]'],
    # окружение
    "coffee":       ['["amenity"="cafe"]'],
    "grocery":      ['["shop"~"^(supermarket|convenience|grocery)$"]'],
    "malls":        ['["shop"~"^(mall|department_store)$"]'],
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
        "malls", "coffee", "grocery"]
# Запасной набор признаков, если модель хуже среднего (раздел 7 описания).
REDUCED = ["population", "stops", "dist_center_km"]

# Важные объекты для плюса «Важных объектов рядом: N».
ANCHORS = {
    "pharmacy": ["hospitals"],
    "clothes": ["malls"],
    "bar": ["universities", "offices"],
}
