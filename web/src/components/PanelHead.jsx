import { NICHES } from '../lib/niches.js';

/** Вместо шапки: вопрос, в котором ниша выбирается прямо внутри фразы */
export default function PanelHead({ nicheKey, onNiche, onAbout }) {
  return (
    <header className="head">
      <div className="head-bar">
        <span className="logo" aria-hidden="true"><i /><i /><i /><i /></span>
        <strong>CityScope</strong>
        <span className="city">Бишкек</span>
        <button type="button" className="text-button" onClick={onAbout}>Как мы считаем</button>
      </div>
      <h1 id="question">Где открыть</h1>
      <div className="niches" role="group" aria-labelledby="question">
        {NICHES.map((n) => (
          <button key={n.key} type="button" aria-pressed={n.key === nicheKey} onClick={() => onNiche(n.key)}>
            {n.answer}
          </button>
        ))}
      </div>
    </header>
  );
}
