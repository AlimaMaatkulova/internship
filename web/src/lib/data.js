async function getJson(name) {
  const response = await fetch(`${import.meta.env.BASE_URL}data/${name}`);
  if (!response.ok) throw new Error(`${name}: HTTP ${response.status}`);
  return response.json();
}

/** Файлы бэкенда загружаем один раз, дальше всё берём из памяти. */
export async function loadData() {
  const [geojson, metrics, places] = await Promise.all([
    getJson('cells.geojson'),
    getJson('metrics.json'),
    // Список заведений — дополнение: без него карта и карточки работают как обычно
    getJson('places.json').catch((error) => {
      console.warn(error);
      return {};
    }),
  ]);
  const cells = new Map(
    geojson.features.map((f) => {
      const ring = f.geometry.coordinates[0];
      const lons = ring.map((p) => p[0]);
      const lats = ring.map((p) => p[1]);
      const bounds = [Math.min(...lons), Math.min(...lats), Math.max(...lons), Math.max(...lats)];
      return [f.properties.id, { ...f.properties, bounds }];
    }),
  );
  return { geojson, metrics, cells, places };
}

/** Оба списка уже выбраны бэкендом: берём квадраты с местом и сортируем.
 *  field: rank — перспективные, crowded_rank — где ниша занята. */
export function rankedCells(cells, niche, field) {
  const key = `${niche}_${field}`;
  return [...cells.values()].filter((cell) => cell[key] != null).sort((a, b) => a[key] - b[key]);
}
