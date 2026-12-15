import { usualPhrase } from '../lib/format.js';
import Pips from './Pips.jsx';

const LISTS = [
  {
    key: 'rank',
    tab: 'Перспективные',
    about: 'Пять мест, где таких заведений меньше, чем в похожих районах города',
    empty: 'Для этой ниши пока нет подходящих мест',
  },
  {
    key: 'crowded_rank',
    tab: 'Ниша занята',
    about: 'Пять мест, где таких заведений уже больше обычного',
    empty: 'Для этой ниши занятых мест не нашли',
  },
];

export default function TopList({ cells, niche, list, onList, onSelect }) {
  const current = LISTS.find((l) => l.key === list);
  return (
    <section className="body">
      <div className="tabs" role="group" aria-label="Какие места показать">
        {LISTS.map((l) => (
          <button key={l.key} type="button" aria-pressed={l.key === list} onClick={() => onList(l.key)}>{l.tab}</button>
        ))}
      </div>
      <p className="muted list-about">{cells.length ? current.about : current.empty}</p>
      <ol className={list === 'rank' ? 'top-list' : 'top-list crowded'}>
        {cells.map((cell) => {
          const expected = cell[`${niche.key}_expected`];
          const actual = cell[`${niche.key}_actual`];
          const score = cell[`${niche.key}_score`];
          return (
            <li key={cell.id}>
              <button type="button" onClick={() => onSelect(cell.id)}>
                <span className="rank">{cell[`${niche.key}_${list}`]}</span>
                <span className="place">
                  <strong>{cell.district}</strong>
                  <span>{usualPhrase(expected, actual, niche.words)}</span>
                  <Pips expected={expected} actual={actual} />
                </span>
                <span className="score" aria-label={`Оценка ${score} из 100`}>{score}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
