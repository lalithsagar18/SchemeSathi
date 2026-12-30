// Writes docs/review/<language>.csv: every line of the app beside its English, for a native speaker
// to check in Excel or Google Sheets. What everyone sees comes first. Run it again after changing
// text: marks already filled in are kept for lines that have not changed.
//
//     node tools/review_sheets.js
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const OUT = path.join(ROOT, 'docs', 'review');
const LANGS = ['hi', 'te', 'ta', 'kn', 'ml'];
const HEAD = ['Key', 'English', 'Translation', 'Correct? (yes/no)', 'Better wording'];

global.window = {};
require(path.join(ROOT, 'frontend', 'js', 'i18n.js'));
const strings = global.window.SS.strings;
const data = JSON.parse(fs.readFileSync(path.join(ROOT, 'backend', 'catalog.json'), 'utf8'));

// [key, English, translation] for every line in one language, in the order to check them.
function lines(lang) {
  const found = [];
  const add = (key, en, text) => {
    if (typeof en === 'string') found.push([key, en, text || '']);
    else for (const part of Object.keys(en || {})) add(`${key}.${part}`, en[part], (text || {})[part]);
  };
  for (const key of Object.keys(strings.en)) add(`ui.${key}`, strings.en[key], strings[lang][key]);
  for (const s of data.schemes) {
    for (const field of ['name', 'line']) add(`scheme.${s.id}.${field}`, s[field].en, s[field][lang]);
  }
  for (const [id, names] of Object.entries(data.documents)) add(`document.${id}`, names.en, names[lang]);
  for (const state of data.states) add(`state.${state.id}`, state.en, state[lang]);
  for (const s of data.schemes) {
    add(`scheme.${s.id}.note`, s.note.en, s.note[lang]);
    for (const field of ['benefit', 'steps']) {
      s[field].en.forEach((en, i) => add(`scheme.${s.id}.${field}.${i + 1}`, en, s[field][lang][i]));
    }
    s.stub.forEach((part, i) => add(`scheme.${s.id}.stub.${i + 1}`, part.en, part[lang]));
    if (s.payment_note) add(`scheme.${s.id}.payment_note`, s.payment_note.en, s.payment_note[lang]);
  }
  return found;
}

const cell = value => `"${String(value).replace(/"/g, '""')}"`;

// The rows of a CSV file as written here (quoted cells), or nothing if it is not there yet.
function read(file) {
  if (!fs.existsSync(file)) return [];
  const text = fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '');
  const rows = [];
  let row = [];
  let value = '';
  let quoted = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (quoted) {
      if (c !== '"') value += c;
      else if (text[i + 1] === '"') value += text[++i];
      else quoted = false;
    } else if (c === '"') quoted = true;
    else if (c === ',') { row.push(value); value = ''; }
    else if (c === '\n') { row.push(value); rows.push(row); row = []; value = ''; }
    else if (c !== '\r') value += c;
  }
  if (value || row.length) rows.push([...row, value]);
  return rows;
}

fs.mkdirSync(OUT, { recursive: true });
for (const lang of LANGS) {
  const file = path.join(OUT, `${lang}.csv`);
  const marks = new Map(read(file).slice(1).map(row => [row[0], row]));
  const rows = lines(lang).map(([key, en, text]) => {
    const old = marks.get(key);
    return [key, en, text, ...(old && old[2] === text ? [old[3] || '', old[4] || ''] : ['', ''])];
  });
  const body = [HEAD, ...rows].map(row => row.map(cell).join(',')).join('\r\n');
  fs.writeFileSync(file, `\uFEFF${body}\r\n`, 'utf8');
  console.log(`docs/review/${lang}.csv: ${rows.length} lines`);
}
