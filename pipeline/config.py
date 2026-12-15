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
