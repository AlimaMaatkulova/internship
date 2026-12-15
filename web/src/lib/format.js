const NBSP = ' ';

/** 4200 -> «4 200», 0.4 -> «0,4» */
export function formatNumber(value, digits = 0) {
  return value
    .toLocaleString('ru-RU', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    .replace(/\s/g, NBSP);
}

/** words: [1 бар, 2 бара, 5 баров]. Для дробных чисел — «0,4 бара». */
export function plural(value, words) {
  if (!Number.isInteger(value)) return words[1];
  const n = Math.abs(value) % 100;
  const last = n % 10;
  if (n > 10 && n < 20) return words[2];
  if (last === 1) return words[0];
  if (last >= 2 && last <= 4) return words[1];
  return words[2];
}

/** Ожидаемое округляем до целого. Один знак после запятой оставляем, если оно
 *  совпало с реальным или превратилось в ноль («Обычно 0 баров» читается как ошибка). */
const needsDecimal = (expected, actual) => Math.round(expected) === actual || Math.round(expected) === 0;

export function formatExpected(expected, actual) {
  return needsDecimal(expected, actual) ? formatNumber(expected, 1) : formatNumber(Math.round(expected));
}

/** «Обычно 5 баров, здесь 2» */
export function usualPhrase(expected, actual, words) {
  // «2,0» читается как дробь, поэтому форма слова тоже дробная: «2,0 бара»
  const word = needsDecimal(expected, actual) ? words[1] : plural(Math.round(expected), words);
  return `Обычно ${formatExpected(expected, actual)}${NBSP}${word}, здесь${NBSP}${actual}`;
}

export function scoreText(score) {
  if (score >= 100) return 'Свободная ниша здесь больше, чем в любом другом квадрате микрорайонов';
  return `Свободная ниша здесь больше, чем примерно у ${score}% квадратов микрорайонов`;
}
