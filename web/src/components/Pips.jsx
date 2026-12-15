/** Точка = одно заведение, как на карте. Чёрные уже есть, пустые — свободное место,
 *  оранжевые — лишние сверх обычного. Рядом всегда есть текст, поэтому для скринридера скрыто. */
export default function Pips({ expected, actual }) {
  const usual = Math.round(expected);
  const total = Math.min(Math.max(usual, actual), 16);
  if (total === 0) return null;
  return (
    <span className="pips" aria-hidden="true">
      {Array.from({ length: total }, (_, i) => (
        <i key={i} className={i >= actual ? 'free' : i >= usual ? 'extra' : undefined} />
      ))}
    </span>
  );
}
