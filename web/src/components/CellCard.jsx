import { ArrowLeft, Baby, Banknote, Bus, Check, ChevronDown, ExternalLink, GraduationCap, Landmark, Minus, Users, UsersRound } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { audienceText, formatExpected, formatNumber, scoreText } from '../lib/format.js';
import Pips from './Pips.jsx';

function Metric({ icon: Icon, label, children }) {
  return (
    <div className="metric">
      <dt><Icon size={18} aria-hidden="true" />{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

const AUDIENCE_ICONS = { youth: GraduationCap, families: Baby, mixed: GraduationCap };

// Возраст жителей по квадратам неизвестен: подсказываем по вузам, общежитиям, школам и детсадам рядом
function Audience({ cell }) {
  if (cell.audience === undefined) return null; // старый файл данных без этих полей
  const { title, detail } = audienceText(cell);
  const Icon = AUDIENCE_ICONS[cell.audience] ?? UsersRound;
  return (
    <div className="metric audience">
      <dt><Icon size={18} aria-hidden="true" />Аудитория рядом</dt>
      <dd>{title}<small>{detail}</small></dd>
    </div>
  );
}

function Reasons({ title, items, kind }) {
  if (!items?.length) return null;
  const Icon = kind === 'pro' ? Check : Minus;
  return (
    <section className={`reasons ${kind}`}>
      <h3>{title}</h3>
      <ul>
        {items.map((text) => (
          <li key={text}><span><Icon size={13} strokeWidth={3} aria-hidden="true" /></span>{text}</li>
        ))}
      </ul>
    </section>
  );
}

// Ссылки по координатам: открывают точку, даже если у заведения нет названия
const mapLinks = ({ lat, lon }) => [
  { label: '2ГИС', href: `https://2gis.kg/bishkek/geo/${lon}%2C${lat}` },
  { label: 'Google Maps', href: `https://www.google.com/maps/search/?api=1&query=${lat}%2C${lon}` },
];

// Поиск ниши вокруг центра квадрата: проверить наши данные, особенно там, где у нас 0
const searchLink = ([west, south, east, north], query) => {
  const point = [(west + east) / 2, (south + north) / 2].map((n) => n.toFixed(6));
  return `https://2gis.kg/bishkek/search/${encodeURIComponent(query)}?m=${point.join('%2C')}%2F17`;
};

function Places({ places, niche }) {
  if (!places.length) return null;
  return (
    <details className="places">
      <summary>Что здесь уже есть ({places.length})<ChevronDown size={16} aria-hidden="true" /></summary>
      <ul>
        {places.map((place) => {
          const name = place.name ?? niche.noName;
          return (
            <li key={`${place.lat},${place.lon},${name}`}>
              <span className="place-name">{name}</span>
              <span className="place-links">
                {mapLinks(place).map((link) => (
                  <a key={link.label} href={link.href} target="_blank" rel="noreferrer" aria-label={`${name}: открыть в ${link.label}`}>
                    {link.label}
                  </a>
                ))}
              </span>
            </li>
          );
        })}
      </ul>
    </details>
  );
}

export default function CellCard({ cell, niche, places, onBack }) {
  const backRef = useRef(null);
  const get = (field) => cell[`${niche.key}_${field}`];
  const score = get('score');
  const rank = get('rank');
  const cons = get('cons');
  const crowded = get('crowded');

  // Карточка заменяет список: переносим фокус, чтобы клавиатура не терялась
  useEffect(() => backRef.current?.focus({ preventScroll: true }), []);

  return (
    <article className="body card">
      <div className="card-head">
        <button type="button" className="back" ref={backRef} onClick={onBack}>
          <ArrowLeft size={18} aria-hidden="true" />
          Назад к списку
        </button>
        {rank != null && <span className="pill">Место {rank} в топ-5</span>}
        {crowded && <span className="pill crowded">Ниша занята</span>}
      </div>
      <h2>{cell.district}</h2>
      <p className="muted">Квадрат 500 × 500 м</p>

      {score == null ? (
        <p className="no-score"><i aria-hidden="true" />Здесь мало жителей, поэтому мы не даём оценку</p>
      ) : (
        <>
          <div className={crowded ? 'verdict crowded' : 'verdict'}>
            <p className="verdict-score"><strong>{score}</strong><span>из 100</span></p>
            <p>{crowded ? 'Здесь и в соседних квадратах таких заведений уже больше, чем обычно бывает в похожих местах' : scoreText(score)}</p>
          </div>

          <div className={crowded ? 'compare crowded' : 'compare'}>
            <p>
              Обычно в похожих местах: <strong>{formatExpected(get('expected'), get('actual'))}</strong>, здесь:{' '}
              <strong>{get('actual')}</strong>
            </p>
            <Pips expected={get('expected')} actual={get('actual')} />
            {get('near_actual') != null && (
              // Оценка считается по квадрату вместе с соседями: конкурент через дорогу тоже конкурент
              <p className="near">
                В 8 соседних квадратах обычно{' '}
                <strong>{formatExpected(get('near_expected'), get('near_actual'))}</strong>, там:{' '}
                <strong>{get('near_actual')}</strong>
              </p>
            )}
            <Places places={places} niche={niche} />
            <a className="check-link" href={searchLink(cell.bounds, niche.search)} target="_blank" rel="noreferrer">
              Проверить в 2ГИС<ExternalLink size={16} aria-hidden="true" />
            </a>
          </div>

          <Reasons title="Плюсы" items={get('pros')} kind="pro" />
          <Reasons title={cons?.length > 1 ? 'Минусы' : 'Минус'} items={cons} kind="con" />

          <h3>Что вокруг</h3>
          <dl className="metrics">
            <Metric icon={Users} label="Жители">≈ {formatNumber(Math.round(cell.population / 100) * 100)}</Metric>
            <Audience cell={cell} />
            <Metric icon={Bus} label="Остановки">{cell.stops}</Metric>
            <Metric icon={Landmark} label={niche.anchorsLabel}>{get('anchors')}</Metric>
            {cell.rent_per_m2 != null && (
              <Metric icon={Banknote} label="Аренда рядом">
                {cell.rent_is_estimate ? 'примерно ' : '≈ '}{formatNumber(cell.rent_per_m2)} сом/м²
              </Metric>
            )}
          </dl>
        </>
      )}
    </article>
  );
}
