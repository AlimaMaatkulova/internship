import assert from 'node:assert/strict';
import test from 'node:test';
import { audienceText, formatExpected, formatNumber, plural, usualPhrase } from './format.js';

const bars = ['бар', 'бара', 'баров'];
const plain = (s) => s.replace(/ /g, ' ');

test('склонение', () => {
  const forms = [0, 1, 2, 5, 11, 12, 21, 22, 111].map((n) => plural(n, bars));
  assert.deepEqual(forms, ['баров', 'бар', 'бара', 'баров', 'баров', 'баров', 'бар', 'бара', 'баров']);
  assert.equal(plural(0.4, bars), 'бара');
});

test('фраза «Обычно…, здесь…»', () => {
  assert.equal(plain(usualPhrase(5.0, 2, bars)), 'Обычно 5 баров, здесь 2');
  assert.equal(plain(usualPhrase(0.6, 0, bars)), 'Обычно 1 бар, здесь 0');
  // округлилось до реального числа -> показываем один знак после запятой
  assert.equal(plain(usualPhrase(0.4, 0, bars)), 'Обычно 0,4 бара, здесь 0');
  assert.equal(plain(usualPhrase(2, 2, bars)), 'Обычно 2,0 бара, здесь 2');
  assert.equal(formatExpected(2.3, 2), '2,3');
  // ноль после округления не показываем
  assert.equal(plain(usualPhrase(0.3, 3, bars)), 'Обычно 0,3 бара, здесь 3');
});

test('числа', () => {
  assert.equal(plain(formatNumber(4200)), '4 200');
  assert.equal(formatNumber(0.581, 2), '0,58');
});

test('аудитория рядом', () => {
  const cell = { audience_universities: 4, audience_dormitories: 1, audience_schools: 9, audience_kindergartens: 4 };
  assert.deepEqual(audienceText({ ...cell, audience: 'youth' }), {
    title: 'Студенты и молодёжь',
    detail: 'вузов и колледжей 4, общежитий 1',
  });
  assert.equal(audienceText({ ...cell, audience: 'mixed' }).detail, 'вузов и колледжей 4, общежитий 1; школ 9, детсадов 4');
  assert.deepEqual(audienceText({ ...cell, audience: null }), {
    title: 'Без явного перевеса',
    detail: 'вузов и общежитий 5, школ и детсадов 13',
  });
});
