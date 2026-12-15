import { GRID_COLORS, GRID_CROWDED, GRID_EMPTY } from './niches.js';

const BASEMAP = 'https://tiles.openfreemap.org/styles/positron';
const RUSSIAN_NAME = ['coalesce', ['get', 'name:ru'], ['get', 'name']];

// Если подложка недоступна, квадраты и номера всё равно показываем на ровном фоне.
const EMPTY_STYLE = {
  version: 8,
  sources: {},
  layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#edeeea' } }],
};

/** 5 оттенков по оценке: 0–19, 20–39, 40–59, 60–79, 80–100. Нет оценки — серый, ниша занята — оранжевый. */
export function fillColor(niche) {
  const score = ['get', `${niche}_score`];
  const [c1, c2, c3, c4, c5] = GRID_COLORS;
  const steps = ['step', score, c1, 20, c2, 40, c3, 60, c4, 80, c5];
  return ['case', ['==', score, null], GRID_EMPTY, ['==', ['get', `${niche}_crowded`], true], GRID_CROWDED, steps];
}

export const topFilter = (niche, field = 'rank') => ['!=', ['get', `${niche}_${field}`], null];
/** Точки заведений выбранного квадрата */
export const placesGeojson = (places) => ({
  type: 'FeatureCollection',
  features: places.map((p) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: [p.lon, p.lat] }, properties: {} })),
});

export const selectedFilter = (id) => ['==', ['get', 'id'], id ?? ''];

async function loadBasemap() {
  try {
    const response = await fetch(BASEMAP, { signal: AbortSignal.timeout(8000) });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return await response.json();
  } catch (error) {
    console.warn('Подложка карты недоступна:', error);
    return EMPTY_STYLE;
  }
}

/** Подложка с русскими подписями, под которыми лежат квадраты. */
export async function buildStyle(geojson, niche) {
  const base = await loadBasemap();
  const layers = base.layers.map((layer) => {
    const text = layer.layout?.['text-field'];
    if (!text || !JSON.stringify(text).includes('name')) return layer;
    const labelled = { ...layer, layout: { ...layer.layout, 'text-field': RUSSIAN_NAME } };
    if (!layer.id.startsWith('highway-name')) return labelled;
    // Названия улиц должны читаться и на тёмно-зелёных квадратах
    const readable = { 'text-color': '#333333', 'text-halo-color': '#ffffffcc', 'text-halo-width': 1.4 };
    return { ...labelled, paint: { ...layer.paint, ...readable } };
  });
  const firstLabel = layers.findIndex((layer) => layer.type === 'symbol');
  const cellLayers = [
    { id: 'cells', type: 'fill', source: 'cells', paint: { 'fill-color': fillColor(niche), 'fill-opacity': 0.6 } },
    { id: 'cells-border', type: 'line', source: 'cells', paint: { 'line-color': '#ffffff', 'line-width': 1 } },
    {
      id: 'cells-top', type: 'line', source: 'cells', filter: topFilter(niche),
      paint: { 'line-color': '#0e4a2a', 'line-width': 2 },
    },
    {
      id: 'cells-selected', type: 'line', source: 'cells', filter: selectedFilter(null),
      paint: { 'line-color': '#1a1718', 'line-width': 4 },
    },
  ];
  layers.splice(firstLabel === -1 ? layers.length : firstLabel, 0, ...cellLayers);
  layers.push({
    id: 'places', type: 'circle', source: 'places',
    paint: { 'circle-radius': 6, 'circle-color': '#1a1718', 'circle-stroke-color': '#ffffff', 'circle-stroke-width': 2 },
  });
  const sources = {
    ...base.sources,
    cells: { type: 'geojson', data: geojson },
    places: { type: 'geojson', data: placesGeojson([]) },
  };
  return { ...base, sources, layers };
}
