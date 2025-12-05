let map, marker, chart, chartData = [];

async function fetchAQI(lat, lon) {
  try {
    const res = await fetch('/api/latest', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({lat, lon})
    });
    const data = await res.json();
    if (data.aqi) {
      document.getElementById('status').innerText = `Live data for ${data.city}`;
      document.getElementById('aqiValue').innerText = `AQI: ${data.aqi}`;
      if (data.aqi > 150 && Notification.permission === "granted") {
        new Notification('⚠️ Air Quality Alert', {body: `AQI ${data.aqi} — Unhealthy!`});
      }
      chartData.push({x: new Date(), y: data.aqi});
      chart.data.datasets[0].data = chartData.slice(-60);
      chart.update();
      if (marker) marker.setLatLng([lat, lon]);
    } else {
      document.getElementById('status').innerText = 'Error fetching AQI data';
    }
  } catch (err) {
    console.error(err);
    document.getElementById('status').innerText = 'Failed to fetch AQI';
  }
}

function initDashboard() {
  if (Notification.permission !== "granted") {
    Notification.requestPermission();
  }

  if (!navigator.geolocation) {
    document.getElementById('status').innerText = 'Geolocation not supported.';
    return;
  }

  navigator.geolocation.getCurrentPosition(pos => {
    const {latitude, longitude} = pos.coords;
    document.getElementById('status').innerText = `Location detected: ${latitude.toFixed(2)}, ${longitude.toFixed(2)}`;

    map = L.map('map').setView([latitude, longitude], 12);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18,
    }).addTo(map);

    marker = L.marker([latitude, longitude]).addTo(map);

    const ctx = document.getElementById('aqiChart').getContext('2d');
    chart = new Chart(ctx, {
      type: 'line',
      data: {datasets: [{label: 'AQI (Last Hour)', data: [], borderColor: 'red'}]},
      options: {scales: {x: {type: 'time', time: {unit: 'minute'}}}}
    });

    fetchAQI(latitude, longitude);
    setInterval(() => fetchAQI(latitude, longitude), 60000);
  }, (err) => {
    document.getElementById('status').innerText = 'Unable to get location.';
    console.error(err);
  }, {enableHighAccuracy: true});
}

window.onload = initDashboard;
