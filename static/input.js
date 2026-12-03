const form = document.querySelector('#readingForm');
const formMessage = document.querySelector('#formMessage');
const saveSuccess = document.querySelector('#saveSuccess');

async function fetchJson(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The request could not be completed.');
  return data;
}

function setCurrentDateTime() {
  const now = new Date();
  document.querySelector('#recordedAt').value = new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button[type="submit"]');
  const payload = {
    recorded_at: document.querySelector('#recordedAt').value,
    temperature_c: document.querySelector('#inputTemperature').value,
    humidity_pct: document.querySelector('#inputHumidity').value,
    soil_moisture_pct: document.querySelector('#inputSoil').value,
    rainfall_mm: document.querySelector('#inputRain').value,
  };

  button.disabled = true;
  formMessage.textContent = 'Saving…';
  formMessage.classList.remove('error');
  saveSuccess.hidden = true;
  try {
    const result = await fetchJson('/api/readings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    formMessage.textContent = result.message;
    form.reset();
    setCurrentDateTime();
    document.querySelector('#inputRain').value = '0';
    saveSuccess.hidden = false;
  } catch (error) {
    formMessage.textContent = error.message;
    formMessage.classList.add('error');
  } finally {
    button.disabled = false;
  }
});

setCurrentDateTime();
