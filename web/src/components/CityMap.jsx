import { Minus, Plus } from 'lucide-react';
import { Map as MapLibreMap, Marker, ScaleControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { useEffect, useMemo, useRef, useState } from 'react';
import { buildStyle, fillColor, placesGeojson, selectedFilter, topFilter } from '../lib/mapStyle.js';
import { GRID_COLORS, GRID_CROWDED, GRID_EMPTY, PHONE } from '../lib/niches.js';

// Без этого MapLibre ищет worker рядом со сборкой, и на GitHub Pages получается 404
setWorkerUrl(workerUrl);

const LOCALE = {
  'ScaleControl.Meters': 'м',
  'ScaleControl.Kilometers': 'км',
  'AttributionControl.ToggleAttribution': 'Источники карты',
  'Map.Title': 'Карта микрорайонов Бишкека',
};

// Панель лежит поверх карты, поэтому центрируем по свободной части экрана
const isPhone = () => window.matchMedia(PHONE).matches;
const panelWidth = () => document.querySelector('.panel')?.offsetWidth ?? 0;
const viewPadding = () =>
  isPhone()
    ? { top: 64, right: 24, bottom: 48, left: 24 }
    : { top: 32, right: 72, bottom: 72, left: panelWidth() + 48 };
const viewOffset = () => (isPhone() ? [0, 8] : [(panelWidth() + 16) / 2, 0]);

const center = ([west, south, east, north]) => [(west + east) / 2, (south + north) / 2];

export default function CityMap({ data, niche, top, list, selected, places, onSelect }) {
  const containerRef = useRef(null);
  const [map, setMap] = useState(null);
  const [unsupported, setUnsupported] = useState(false);

  const overview = useMemo(() => {
    const all = [...data.cells.values()].map((c) => c.bounds);
    return [
      Math.min(...all.map((b) => b[0])),
      Math.min(...all.map((b) => b[1])),
      Math.max(...all.map((b) => b[2])),
      Math.max(...all.map((b) => b[3])),
    ];
  }, [data]);

  // Карту создаём один раз. Дальше меняем только стиль слоёв:
  // ниша здесь нужна лишь для первой раскраски, её смену обрабатывает эффект ниже.
  useEffect(() => {
    let instance;
    let cancelled = false;
    buildStyle(data.geojson, niche.key).then((style) => {
      if (cancelled) return;
      try {
        instance = new MapLibreMap({
          container: containerRef.current,
          style,
          bounds: overview,
          fitBoundsOptions: { padding: viewPadding() },
          minZoom: 9,
          maxZoom: 17,
          dragRotate: false,
          pitchWithRotate: false,
          locale: LOCALE,
          attributionControl: { compact: false, customAttribution: [] }, // OpenFreeMap и OpenStreetMap видны всегда
        });
      } catch (error) {
        console.error(error); // например, в браузере выключен WebGL
        setUnsupported(true);
        return;
      }
      instance.touchZoomRotate.disableRotation();
      instance.addControl(new ScaleControl({ maxWidth: 90 }), 'bottom-right');
      instance.on('click', 'cells', (e) => onSelect(e.features[0].properties.id));
      instance.on('mouseenter', 'cells', () => {
        instance.getCanvas().style.cursor = 'pointer';
      });
      instance.on('mouseleave', 'cells', () => {
        instance.getCanvas().style.cursor = '';
      });
      instance.once('style.load', () => !cancelled && setMap(instance));
    });
    return () => {
      cancelled = true;
      setMap(null);
      instance?.remove();
    };
  }, [data, overview, onSelect]);

  // Смена ниши или списка: цвета, обводка топ-5 и номера
  useEffect(() => {
    if (!map) return undefined;
    map.setPaintProperty('cells', 'fill-color', fillColor(niche.key));
    map.setFilter('cells-top', topFilter(niche.key, list));
    map.setPaintProperty('cells-top', 'line-color', list === 'rank' ? '#0e4a2a' : '#9a3a08');
    const markers = top.map((cell) => {
      const rank = cell[`${niche.key}_${list}`];
      const badge = document.createElement('button');
      badge.type = 'button';
      badge.className = list === 'rank' ? 'badge' : 'badge crowded';
      badge.textContent = rank;
      badge.addEventListener('click', (e) => {
        e.stopPropagation();
        onSelect(cell.id);
      });
      const marker = new Marker({ element: badge }).setLngLat(center(cell.bounds)).addTo(map);
      badge.setAttribute('aria-label', `Место ${rank}: ${cell.district}`);
      return marker;
    });
    return () => markers.forEach((m) => m.remove());
  }, [map, niche, top, list, onSelect]);

  // Точки заведений ниши в выбранном квадрате
  useEffect(() => {
    map?.getSource('places').setData(placesGeojson(places));
  }, [map, places]);

  // Выбранный квадрат: обводка, подпись и приближение. Без выбора — общий вид
  const wasSelected = useRef(false);
  useEffect(() => {
    if (!map) return undefined;
    map.setFilter('cells-selected', selectedFilter(selected?.id));
    const duration = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900;
    if (!selected) {
      if (wasSelected.current) map.fitBounds(overview, { padding: viewPadding(), duration });
      wasSelected.current = false;
      return undefined;
    }
    wasSelected.current = true;
    map.easeTo({ center: center(selected.bounds), zoom: Math.max(map.getZoom(), 14), offset: viewOffset(), duration });

    const tip = document.createElement('div');
    tip.className = selected[`${niche.key}_crowded`] ? 'tip crowded' : 'tip';
    tip.append(selected.district);
    const score = selected[`${niche.key}_score`];
    if (score != null) {
      const value = document.createElement('b');
      value.textContent = score;
      tip.append(value);
    }
    const marker = new Marker({ element: tip, anchor: 'bottom', offset: [0, -8] })
      .setLngLat([center(selected.bounds)[0], selected.bounds[3]])
      .addTo(map);
    return () => marker.remove();
  }, [map, selected, niche, overview]);

  return (
    <section className="map-area" aria-label="Карта">
      <div className="map" ref={containerRef} />
      {unsupported && <p className="map-message">Браузер не может показать карту. Список мест работает и без неё.</p>}
      <div className="legend">
        <span>Слабее</span>
        <span className="legend-scale" aria-hidden="true">
          {GRID_COLORS.map((c) => <i key={c} style={{ background: c }} />)}
        </span>
        <span>Перспективнее</span>
        <span className="legend-empty"><i style={{ background: GRID_CROWDED }} aria-hidden="true" />Ниша занята</span>
        <span className="legend-empty"><i style={{ background: GRID_EMPTY }} aria-hidden="true" />Мало жителей</span>
      </div>
      <div className="zoom">
        <button type="button" aria-label="Приблизить" onClick={() => map?.zoomIn()}><Plus size={18} /></button>
        <button type="button" aria-label="Отдалить" onClick={() => map?.zoomOut()}><Minus size={18} /></button>
      </div>
    </section>
  );
}
