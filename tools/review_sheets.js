// Writes docs/review/<language>.csv: every line of the app beside its English, for a native speaker
// to check in Excel or Google Sheets. What everyone sees comes first. docs/review/start-here/ holds
// only the most-seen lines, for a reviewer with little time. Run it again after changing text: marks
// already filled in, in either sheet, are kept for lines that have not changed.
//
//     node tools/review_sheets.js
'use strict';
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const OUT = path.join(ROOT, 'docs', 'review');
const LANGS = ['hi', 'te', 'ta', 'kn', 'ml'];
const HEAD = ['Key', 'English', 'Translation', 'Correct? (yes/no)', 'Better wording'];
// What people see most: the first screen, sign-in, speaking, the questions, the results and why each
// matched, and every scheme's name and one line.
const MOST_SEEN = new RegExp('^(ui\\.(hero_|mic_(idle|start|stop|off_here|none)$|not_official$|type_|ask_button$'
  + '|try_title$|ex_|sign_|google_|account_|pin_(title|label|hint|safer|new)$|new_here$|name_label$|listen|try_again$'
  + '|err_(denied|nospeech|network|other|server)$|chat_title$|start_over$|about_you$|q_|occ_|g_|m_|yes$|no$'
  + '|answer_hint$|skip$|checking$|noted$|not_caught|reply_|see_schemes$|pass_|group_|stamp_|still_need$'
  + '|why_match$|show_|hide_|state_missing$|apply_|rule_|need_)|scheme\\.[^.]+\\.(name|line)$)');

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

function write(file, rows) {
  const body = [HEAD, ...rows].map(row => row.map(cell).join(',')).join('\r\n');
  fs.writeFileSync(file, `\uFEFF${body}\r\n`, 'utf8');
}

fs.mkdirSync(path.join(OUT, 'start-here'), { recursive: true });
for (const lang of LANGS) {
  const full = path.join(OUT, `${lang}.csv`);
  const short = path.join(OUT, 'start-here', `${lang}.csv`);
  const marks = new Map();
  for (const row of [full, short].flatMap(file => read(file).slice(1))) {
    if (row[3] || row[4] || !marks.has(row[0])) marks.set(row[0], row);
  }
  const rows = lines(lang).map(([key, en, text]) => {
    const old = marks.get(key);
    return [key, en, text, ...(old && old[2] === text ? [old[3] || '', old[4] || ''] : ['', ''])];
  });
  const first = rows.filter(row => MOST_SEEN.test(row[0]));
  write(full, rows);
  write(short, first);
  console.log(`docs/review/${lang}.csv: ${rows.length} lines, ${first.length} of them in start-here/`);
}
