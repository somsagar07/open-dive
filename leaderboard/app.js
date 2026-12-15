// The page already contains the full tables. Only fetch a trace when a reader opens it.
const $ = selector => document.querySelector(selector);
const suites = [...document.querySelectorAll('.suite')];
const tabs = [...document.querySelectorAll('nav a')];
const dialog = $('#inspector');
const list = $('#cases');
const search = $('input[type=search]');
const group = $('#group');
const statusFilter = $('#status');
const downloads = $('#downloads');
let current = 'workflows';
let selection = '';
let records = [];
let trigger;
let request;

const duration = ms => ms >= 1000 ? (ms / 1000).toFixed(2) + ' s' : Math.round(ms) + ' ms';
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}

function sortBy(table, column, ascending) {
  const body = table.tBodies[0];
  const rows = [...body.rows];
  const value = row => row.cells[column].dataset.value;
  rows.sort((a, b) => {
    const diff = column ? Number(value(a)) - Number(value(b)) : value(a).localeCompare(value(b));
    return (ascending ? diff : -diff) || Number(a.cells[3].dataset.value) - Number(b.cells[3].dataset.value);
  });
  body.append(...rows);
  table.querySelectorAll('th').forEach(th => th.removeAttribute('aria-sort'));
  table.tHead.rows[0].cells[column].setAttribute('aria-sort', ascending ? 'ascending' : 'descending');
}

function replay(row, host) {
  const frame = node('div', undefined, 'screen');
  const img = node('img');
  const marker = node('span', undefined, 'marker');
  marker.title = 'Predicted click';
  frame.append(img, marker);
  const controls = node('div', undefined, 'actions');
  const prev = node('button', '←');
  const next = node('button', '→');
  prev.setAttribute('aria-label', 'Previous step');
  next.setAttribute('aria-label', 'Next step');
  const caption = node('span');
  caption.setAttribute('aria-live', 'polite');
  controls.append(prev, caption, next);
  const action = node('pre');
  host.append(frame, controls, action);
  let i = 0;
  function show(step) {
    i = step;
    const move = row.actions[i];
    img.src = 'screens/' + row.frames[i];
    img.alt = 'Simulated screen before step ' + (i + 1);
    marker.hidden = move?.action !== 'click';
    if (!marker.hidden) {
      marker.style.left = move.x / 10 + '%';
      marker.style.top = move.y / 10 + '%';
    }
    caption.textContent = 'Step ' + (i + 1) + ' of ' + row.frames.length + ' · ' + duration(row.timings[i]);
    action.textContent = move ? JSON.stringify(move) : 'Invalid response';
    prev.disabled = i === 0;
    next.disabled = i === row.frames.length - 1;
  }
  prev.onclick = () => show(i - 1);
  next.onclick = () => show(i + 1);
  show(0);
}

function explain(row, target) {
  const box = node('div', undefined, 'result');
  if (row.frames) {
    replay(row, box);
  } else if (row.suite === 'writer') {
    box.append(node('h3', 'Document score ' + row.before + ' → ' + row.score),
      node('p', 'Grader · ' + row.metric),
      node('p', 'Controller stopped · ' + row.outcome),
      node('p', row.steps + ' inputs · ' + row.repairs + ' repairs · ' + row.calls + ' model calls'));
    const link = node('a', 'Original task specification ↗');
    link.href = 'https://github.com/xlang-ai/OSWorld/blob/824274da89357f35f0be3d2dcb5c1f568c0ebf80/evaluation_examples/examples/libreoffice_writer/' + encodeURIComponent(row.id) + '.json';
    box.append(link);
  } else {
    if (Object.keys(row.initial).length) {
      box.append(node('h3', 'Starting workspace'), node('pre', JSON.stringify(row.initial, null, 2)));
    }
    row.task.split('\n').forEach((prompt, i, prompts) => {
      const end = row.turn_ends[i];
      const timing = row.timings[i] == null ? 'Not reached' : duration(row.timings[i]);
      box.append(node('h3', (prompts.length > 1 ? 'Request ' + (i + 1) : 'Actions') + ' · ' + timing));
      if (prompts.length > 1) box.append(node('p', prompt));
      if (end != null) {
        const commands = row.actions.slice(row.turn_ends[i - 1] || 0, end);
        box.append(node('pre', commands.map(command => JSON.stringify(command)).join('\n') || 'No actions'));
      }
    });
  }
  if (row.failure) box.append(node('p', row.failure + (row.error ? ' · ' + row.error : ''), 'failure'));
  if (row.reply) box.append(node('h3', 'Recorded reply'), node('pre', row.reply));
  target.append(box);
}

function updateLink(number) {
  const hash = '#' + selection + (number ? '/' + number : '');
  if (location.hash !== hash) history.replaceState(null, '', hash);
  $('#share').textContent = 'Copy link';
}

function showCases(number) {
  const needle = search.value.trim().toLowerCase();
  list.replaceChildren();
  let passes = 0;
  let count = 0;
  records.forEach((row, n) => {
    const state = row.passed ? 'pass' : 'fail';
    if (group.value && group.value !== row.group) return;
    if (statusFilter.value && statusFilter.value !== state) return;
    if (![row.task, row.group, row.failure, row.error, row.outcome, row.metric].join(' ').toLowerCase().includes(needle)) return;
    count++;
    if (row.passed) passes++;
    const item = node('details');
    const summary = node('summary');
    const title = node('div');
    title.append(node('small', '#' + (n + 1) + (row.group ? ' · ' + row.group : '')), node('span', row.task.split('\n')[0]));
    summary.append(node('span', row.passed ? 'Pass' : 'Fail', 'badge ' + state), title, node('small', duration(row.ms)));
    item.append(summary);
    list.append(item);
    item.ontoggle = () => {
      if (!item.isConnected) return;
      if (item.open) {
        list.querySelectorAll('details[open]').forEach(other => { if (other !== item) other.open = false; });
        if (!item.querySelector('.result')) explain(row, item);
        updateLink(n + 1);
        item.scrollIntoView({block:'start'});
      } else if (!list.querySelector('details[open]')) {
        updateLink();
      }
    };
    if (number === n + 1) item.open = true;
  });
  $('#matches').textContent = count + ' of ' + records.length + ' tasks · ' + passes + ' passed';
  if (!count) list.append(node('p', 'No matching tasks. Try another filter.', 'intro'));
  list.scrollTop = 0;
}

async function inspect(suite, row, number) {
  selection = suite.id + '/' + row.dataset.key;
  $('#profile-link').href = 'models/' + row.dataset.key + '/';
  trigger = row.querySelector('a');
  $('#detail-title').textContent = trigger.textContent;
  const stats = [suite.getAttribute('aria-label'), row.cells[2].textContent + ' passed',
    row.cells[3].textContent + ' median', row.cells[4].textContent + ' P95'];
  if (row.querySelector('.col-5')) stats.push(row.cells[5].textContent + ' peak GPU');
  $('#suite-name').textContent = stats.join(' · ');
  search.value = group.value = statusFilter.value = '';
  group.hidden = true;
  records = [];
  list.replaceChildren();
  $('#matches').textContent = 'Loading attempts…';
  $('#share').textContent = 'Copy link';
  if (!dialog.open) dialog.showModal();
  request = new AbortController();
  try {
    const response = await fetch('attempts/' + suite.id + '-' + row.dataset.key + '.json', {signal:request.signal});
    if (!response.ok) throw new Error('Missing report');
    records = await response.json();
    const groups = [...new Set(records.map(r => r.group).filter(Boolean))];
    group.replaceChildren(new Option('All groups', ''), ...groups.map(g => new Option(g, g)));
    group.hidden = !groups.length;
    showCases(number);
  } catch (error) {
    if (error.name !== 'AbortError') $('#matches').textContent = 'Couldn’t load attempts. Close and retry.';
  }
}

function route() {
  request?.abort();
  const [name, key, num] = location.hash.slice(1).split('/');
  const suite = suites.find(s => s.id === name) || document.getElementById(current);
  current = suite.id;
  suites.forEach(s => { s.hidden = s !== suite; });
  tabs.forEach(tab => {
    if (tab.hash === '#' + current) tab.setAttribute('aria-current', 'page');
    else tab.removeAttribute('aria-current');
  });
  const row = [...suite.querySelectorAll('tbody tr')].find(r => r.dataset.key === key);
  if (row) inspect(suite, row, Number(num));
  else if (dialog.open) dialog.close();
  if (name === 'scoring') $('#scoring').scrollIntoView();
}

function closeDetails() {
  history.replaceState(null, '', '#' + current);
  route();
  trigger?.focus({preventScroll:true});
}

dialog.addEventListener('cancel', event => { event.preventDefault(); closeDetails(); });
dialog.addEventListener('click', event => {
  if (event.target === dialog) {
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) closeDetails();
  }
});
$('.close').onclick = closeDetails;
for (const input of [search, group, statusFilter]) {
  input.oninput = () => { updateLink(); showCases(); };
}
$('#share').onclick = async () => {
  try {
    await navigator.clipboard.writeText(location.href);
    $('#share').textContent = 'Copied!';
  } catch {
    $('#share').textContent = 'Copy the address in your browser';
  }
};

for (const suite of suites) {
  const table = suite.querySelector('table');
  for (const button of table.querySelectorAll('th button')) {
    button.onclick = () => {
      const column = Number(button.dataset.column);
      const sorted = button.parentElement.getAttribute('aria-sort');
      sortBy(table, column, sorted ? sorted === 'descending' : ![1, 2].includes(column));
    };
  }
  sortBy(table, 1, false);
}
document.addEventListener('click', event => {
  if (!event.target.closest('#downloads summary')) downloads.open = false;
  if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || event.button !== 0) return;
  const link = event.target.closest('nav a') || event.target.closest('tbody tr')?.querySelector('a');
  if (!link) return;
  event.preventDefault();
  history.pushState(null, '', link.hash);
  route();
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') downloads.open = false;
});
window.addEventListener('hashchange', route);
document.documentElement.classList.add('enhanced');
route();
// Direct links to a suite should keep its navigation and context in view.
window.addEventListener('load', () => {
  if (location.hash === '#' + current) requestAnimationFrame(() => window.scrollTo(0, 0));
});
