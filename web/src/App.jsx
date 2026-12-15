import { useCallback, useEffect, useMemo, useState } from 'react';
import AboutModal from './components/AboutModal.jsx';
import CellCard from './components/CellCard.jsx';
import CityMap from './components/CityMap.jsx';
import PanelHead from './components/PanelHead.jsx';
import { ErrorState, LoadingState } from './components/States.jsx';
import TopList from './components/TopList.jsx';
import { loadData, rankedCells } from './lib/data.js';
import { CITY_STATS, NICHES, PHONE } from './lib/niches.js';

const NO_PLACES = [];

export default function App() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [nicheKey, setNicheKey] = useState(NICHES[0].key);
  const [selectedCellId, setSelectedCellId] = useState(null);
  const [list, setList] = useState('rank'); // rank — топ-5, crowded_rank — где ниша занята
  const [isAboutOpen, setIsAboutOpen] = useState(false);

  useEffect(() => {
    let active = true;
    loadData().then(
      (loaded) => active && setData(loaded),
      (error) => {
        console.error(error);
        if (active) setFailed(true);
      },
    );
    return () => {
      active = false;
    };
  }, [attempt]);

  const niche = NICHES.find((n) => n.key === nicheKey);
  const top = useMemo(() => (data ? rankedCells(data.cells, nicheKey, list) : []), [data, nicheKey, list]);
  const hasRent = useMemo(() => !!data && [...data.cells.values()].some((c) => c.rent_per_m2 != null), [data]);
  const selected = data?.cells.get(selectedCellId) ?? null;
  const places = data?.places[selectedCellId]?.[nicheKey] ?? NO_PLACES;

  const selectCell = useCallback((id) => {
    setSelectedCellId(id);
    // На телефоне панель лежит под картой: возвращаемся наверх, чтобы были видны обе
    if (window.matchMedia(PHONE).matches) window.scrollTo({ top: 0, behavior: 'smooth' });
  }, []);

  const changeNiche = (key) => {
    setNicheKey(key);
    setSelectedCellId(null);
  };

  const retry = () => {
    setFailed(false);
    setAttempt((n) => n + 1);
  };

  return (
    <main className="app">
      {data ? (
        <CityMap data={data} niche={niche} top={top} list={list} selected={selected} places={places} onSelect={selectCell} />
      ) : (
        <div className="map-area" />
      )}
      <div className="panel">
        <PanelHead nicheKey={nicheKey} onNiche={changeNiche} onAbout={() => setIsAboutOpen(true)} />
        {selected ? (
          <CellCard key={selected.id} cell={selected} niche={niche} places={places} onBack={() => setSelectedCellId(null)} />
        ) : data ? (
          <TopList cells={top} niche={niche} list={list} onList={setList} onSelect={selectCell} />
        ) : failed ? (
          <ErrorState onRetry={retry} />
        ) : (
          <LoadingState />
        )}
        <footer className="foot">
          <p>Оценка предварительная и не гарантирует прибыль</p>
          <p className="foot-data">Учли {CITY_STATS.places} заведения и {CITY_STATS.stops} остановки Бишкека</p>
        </footer>
      </div>
      {isAboutOpen && (
        <AboutModal
          niche={niche}
          metrics={data?.metrics.niches?.[nicheKey]}
          hasRent={hasRent}
          onClose={() => setIsAboutOpen(false)}
        />
      )}
    </main>
  );
}
