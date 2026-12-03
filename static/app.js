const $ = (selector) => document.querySelector(selector);

function showPageMessage(message) {
  const box = $('#pageMessage');
  box.textContent = message;
  box.hidden = !message;
}

async function fetchJson(url) {
  const response = await fetch(url);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'Could not load readings.');
  return data;
}

function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  return Number(value).toLocaleString('en-US', { maximumFractionDigits: 2 });
}

function formatDateTime(value) {
  if (!value) return '—';
  const date = new Date(value.replace(' ', 'T'));
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat('en-US', {
    day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  }).format(date);
}

async function loadReadings() {
  const params = new URLSearchParams();
  if ($('#fromDate').value) params.set('from', $('#fromDate').value);
  if ($('#toDate').value) params.set('to', $('#toDate').value);
  try {
    const rows = await fetchJson(`/api/readings?${params.toString()}`);
    renderReadings(rows);
    showPageMessage('');
  } catch (error) {
    showPageMessage(error.message);
    $('#readingsBody').innerHTML = '<tr><td colspan="5" class="empty-cell">Could not load data.</td></tr>';
    $('#tableCount').textContent = 'Data unavailable';
  }
}

function renderReadings(rows) {
  const body = $('#readingsBody');
  if (!rows.length) {
    body.innerHTML = '<tr><td colspan="5" class="empty-cell">No readings have been entered yet. Use the Enter data page to add one.</td></tr>';
    $('#tableCount').textContent = 'No records';
    return;
  }
  body.innerHTML = rows.map((row) => `<tr>
    <td class="reading-time">${formatDateTime(row.recorded_at)}</td>
    <td>${formatNumber(row.temperature_c)} °C</td>
    <td>${formatNumber(row.humidity_pct)}%</td>
    <td>${formatNumber(row.soil_moisture_pct)}%</td>
    <td>${formatNumber(row.rainfall_mm)} mm</td>
  </tr>`).join('');
  $('#tableCount').textContent = `${formatNumber(rows.length)} record${rows.length === 1 ? '' : 's'}`;
}

$('#filterForm').addEventListener('submit', (event) => {
  event.preventDefault();
  loadReadings();
});

loadReadings();
