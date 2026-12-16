import { ChartColumn, CircleAlert, Database, Target, X } from 'lucide-react';
import { useEffect, useRef } from 'react';
import { formatNumber } from '../lib/format.js';

function Section({ icon: Icon, title, warn, children }) {
  return (
    <section className={warn ? 'about-section warn' : 'about-section'}>
      <span className="about-icon"><Icon size={18} aria-hidden="true" /></span>
      <div>
        <h3>{title}</h3>
        {children}
      </div>
    </section>
  );
}

function ErrorBar({ label, value, max, kind }) {
  return (
    <div className={`error-bar ${kind}`}>
      <span>{label}</span>
      <div className="bar" aria-hidden="true"><i style={{ width: `${(value / max) * 100}%` }} /></div>
      <strong>{formatNumber(value, 2)}</strong>
    </div>
  );
}

export default function AboutModal({ niche, metrics, hasRent, onClose }) {
  const ref = useRef(null);

  // Обычный <dialog>: Esc, ловушка фокуса и возврат фокуса работают сами
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    return () => dialog.close();
  }, []);

  const hasMetrics = metrics?.mae_model != null && metrics?.mae_baseline != null;
  const max = hasMetrics ? Math.max(metrics.mae_model, metrics.mae_baseline) * 1.3 || 1 : 1;

  return (
    <dialog
      ref={ref}
      className="about"
      aria-labelledby="about-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => e.target === ref.current && onClose()}
    >
      <div className="about-body">
        <header>
          <div>
            <h2 id="about-title">Как мы считаем</h2>
            <p>Откуда данные, что значит оценка <span className="nowrap">0–100</span> и чего модель не знает</p>
          </div>
          <button type="button" className="close" aria-label="Закрыть" onClick={onClose}><X size={18} /></button>
        </header>

        <Section icon={Database} title="Источники данных">
          <ul>
            <li>
              <strong>OpenStreetMap</strong> — заведения, остановки, рестораны, больницы, ТЦ и рынки, дома и их этажность.{' '}
              <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">openstreetmap.org</a>
            </li>
            <li>
              <strong>Overture Maps</strong> — бары и магазины одежды, которых нет в OpenStreetMap.{' '}
              <a href="https://overturemaps.org" target="_blank" rel="noreferrer">overturemaps.org</a>
            </li>
            <li>
              <strong>Kontur Population</strong> — сколько всего людей живёт в городе, данные 2026 года.{' '}{' '}
              <a href="https://data.humdata.org/dataset/kontur-population-dataset" target="_blank" rel="noreferrer">data.humdata.org</a>
            </li>
            {hasRent && <li><strong>Lalafo</strong> — объявления об аренде магазинов и кафе. Показываем середину цен рядом, на оценку аренда не влияет</li>}
          </ul>
        </Section>

        <Section icon={ChartColumn} title="Как работает оценка">
          <p>
            Для каждого квадрата 500 × 500 м модель оценивает, сколько заведений ниши обычно бывает в местах с таким же
            населением, транспортом и окружением, и сравнивает с реальным числом. Ожидается 5, а есть 2 — значит, ниша
            может быть свободной. Модель учится на всём Бишкеке, а оцениваем мы микрорайоны.
          </p>
          <div className="note">
            <span className="pill">0–100</span>
            <p>Оценка 82 значит: свободная ниша больше, чем примерно у 82% квадратов. Это не вероятность успеха.</p>
          </div>
          <p className="after-note">Оранжевый квадрат значит, что ниша занята: заведений уже больше, чем обычно бывает в похожих местах.</p>
        </Section>

        {hasMetrics && (
          <Section icon={Target} title="Точность модели">
            <p>
              Сравниваем среднюю ошибку модели с простым прогнозом «как в среднем по городу». Модель полезна, только если
              ошибается меньше.
            </p>
            <div className="note errors">
              <ErrorBar label="Модель" value={metrics.mae_model} max={max} kind="model" />
              <ErrorBar label="Среднее по городу" value={metrics.mae_baseline} max={max} kind="baseline" />
              <p>Средняя ошибка, заведений на квадрат · ниша «{niche.title}» · проверка на всём Бишкеке</p>
            </div>
          </Section>
        )}

        <Section icon={CircleAlert} title="Ограничения" warn>
          <ul>
            <li>Оценка предварительная и не гарантирует прибыль</li>
            <li>На карте могут быть не все заведения</li>
            <li>{niche.rivals}</li>
            <li>Число жителей — оценка: население города распределено по домам с учётом площади и этажей</li>
            <li>Модель видит, где заведения открыты, но не знает их прибыль</li>
            <li>Не учитываем точный пешеходный поток — остановки служат косвенной оценкой</li>
          </ul>
        </Section>

        <footer><button type="button" className="primary" onClick={onClose}>Понятно</button></footer>
      </div>
    </dialog>
  );
}
