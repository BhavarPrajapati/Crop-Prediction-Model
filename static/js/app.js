document.addEventListener('DOMContentLoaded', function () {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('is-visible');
      }
    });
  }, { threshold: 0.12 });

  document.querySelectorAll('.reveal').forEach(el => observer.observe(el));

  const hero = document.getElementById('hero');
  if (hero) {
    window.addEventListener('scroll', () => {
      const offset = window.pageYOffset;
      hero.style.backgroundPosition = `center ${Math.max(-20, -offset * 0.12)}px`;
    }, { passive: true });
  }
});

document.addEventListener('DOMContentLoaded', function () {
  const useLocationBtn = document.getElementById('useLocation');
  const openMapBtn = document.getElementById('openMap');
  const mapContainer = document.getElementById('mapContainer');
  const mapEl = document.getElementById('map');
  const latInput = document.getElementById('latitude');
  const lonInput = document.getElementById('longitude');
  const predictBtn = document.getElementById('predictByDateLocation');
  const dateInput = document.getElementById('obsDate');

  let map, marker;

  if (openMapBtn && mapEl) {
    openMapBtn.addEventListener('click', (e) => {
      e.preventDefault();
      mapContainer.style.display = mapContainer.style.display === 'none' ? 'block' : 'none';
      if (!map) {
        map = L.map('map').setView([20.5937,78.9629], 5);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
          maxZoom: 19,
          attribution: '© OpenStreetMap'
        }).addTo(map);
        map.on('click', function(e){
          const {lat,lng} = e.latlng;
          if (marker) marker.setLatLng(e.latlng);
          else marker = L.marker(e.latlng).addTo(map);
          latInput.value = lat.toFixed(6);
          lonInput.value = lng.toFixed(6);
        });
      }
    });
  }

  if (useLocationBtn) {
    useLocationBtn.addEventListener('click', (e) => {
      e.preventDefault();
      if (!navigator.geolocation) {
        alert('Geolocation is not supported by your browser');
        return;
      }
      navigator.geolocation.getCurrentPosition((pos) => {
        const lat = pos.coords.latitude.toFixed(6);
        const lon = pos.coords.longitude.toFixed(6);
        latInput.value = lat;
        lonInput.value = lon;
        if (map) {
          const ll = [pos.coords.latitude, pos.coords.longitude];
          map.setView(ll, 13);
          if (marker) marker.setLatLng(ll); else marker = L.marker(ll).addTo(map);
        }
      }, (err) => {
        alert('Unable to retrieve your location: ' + err.message);
      });
    });
  }

  if (predictBtn) {
    predictBtn.addEventListener('click', async (e) => {
      e.preventDefault();
      let date = dateInput.value;
      let latitude = latInput.value;
      let longitude = lonInput.value;

      function normalizeDate(d) {
        if (!d) return null;
        if (d.includes('/')) {
          const parts = d.split('/');
          if (parts.length === 3) {
            const [dd, mm, yyyy] = parts;
            return `${yyyy.padStart(4,'0')}-${mm.padStart(2,'0')}-${dd.padStart(2,'0')}`;
          }
        }
        return d;
      }

      date = normalizeDate(date);

      if (!date) {
        alert('Please provide a valid date.');
        return;
      }

      const addressEl = document.getElementById('address');
      const address = addressEl ? addressEl.value : '';
      if ((!latitude || !longitude) && address) {
        try {
          const georesp = await fetch(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(address)}`);
          const gdata = await georesp.json();
          if (gdata && gdata.length > 0) {
            latitude = gdata[0].lat;
            longitude = gdata[0].lon;
            latInput.value = latitude;
            lonInput.value = longitude;
          }
        } catch (e) {
          console.warn('Geocoding failed', e);
        }
      }

      if (!latitude || !longitude) {
        alert('Please pick a location on the map or use My Location (latitude & longitude required).');
        return;
      }

      predictBtn.disabled = true;
      predictBtn.textContent = 'Predicting...';

      try {
        const resp = await fetch('/predict_crops', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ date, latitude, longitude })
        });
        const text = await resp.text();
        let data;
        try {
          data = JSON.parse(text);
        } catch (e) {
          throw new Error(resp.status + ' ' + resp.statusText + '\n' + text);
        }
        if (!resp.ok) {
          const msg = data.error || data.details || JSON.stringify(data);
          throw new Error(msg);
        }
        showPredictionResults(data);
      } catch (err) {
        alert('Prediction failed: ' + err.message);
      } finally {
        predictBtn.disabled = false;
        predictBtn.textContent = 'Predict Crops';
      }
    });
  }

  function showPredictionResults(data) {
    let container = document.getElementById('locationResults');
    if (!container) {
      const panelContent = document.getElementById('navPanelContent');
      if (panelContent) {
        container = panelContent.querySelector('.date-location-result') || document.createElement('div');
        if (!panelContent.querySelector('.date-location-result')) {
          container.className = 'card result-card reveal date-location-result';
          container.innerHTML = '<h3>Location Prediction</h3><div class="result-content"></div>';
          panelContent.appendChild(container);
        }
      } else {
        container = document.querySelector('.result-card.date-location-result');
        if (!container) {
          container = document.createElement('div');
          container.className = 'card result-card reveal date-location-result';
          container.innerHTML = '<h3>Location Prediction</h3><div class="result-content"></div>';
          document.body.appendChild(container);
        }
      }
    }
    let content = container.querySelector('.result-content');
    if (!content) {
      content = document.createElement('div');
      content.className = 'result-content';
      container.appendChild(content);
    }
    const weather = data.weather || {};
    const crops = data.crops || [];
    let html = `<div><strong>Weather</strong>: Avg Temp ${weather.avg_temp ?? 'N/A'} °C, Precip ${weather.precipitation_mm ?? 'N/A'} mm</div>`;
    if (data.requested_date || weather.used_date || data.location) {
      html += '<div style="margin-top:6px;font-size:13px;color:#dcdcdc">';
      if (data.requested_date) html += `Requested: ${data.requested_date} `;
      if (weather.used_date) html += `| Used: ${weather.used_date} `;
      if (weather.note) html += `<div style="margin-top:3px;color:#f0c674">Note: ${weather.note}</div>`;
      if (data.location) html += `<div style="margin-top:3px">Coords: ${data.location.latitude.toFixed(4)}, ${data.location.longitude.toFixed(4)}</div>`;
      html += '</div>';
    }
    html += '<ol style="margin-top:8px">';
    crops.forEach(c => {
      html += `<li><strong>${c.name}</strong> — ${c.probability}%</li>`;
    });
    html += '</ol>';
    content.innerHTML = html;
    container.classList.add('is-visible');
  }

  const soilForm = document.getElementById('soilForm');
  if (soilForm) {
    soilForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const resultsContainer = document.getElementById('soilResults');
      if (resultsContainer) resultsContainer.innerHTML = '<div class="muted">Predicting...</div>';
      try {
        const formData = new FormData(soilForm);
        const body = new URLSearchParams();
        for (const pair of formData.entries()) body.append(pair[0], pair[1]);
        const resp = await fetch(soilForm.action, {
          method: 'POST',
          headers: { 'X-Requested-With': 'XMLHttpRequest', 'Content-Type': 'application/x-www-form-urlencoded' },
          body: body.toString()
        });
        const data = await resp.json();
        if (!resp.ok) throw new Error(data.error || 'Prediction failed');
        const html = `<div class="card result-card"><h3>Prediction</h3><div class="result-content"><strong>${data.prediction}</strong></div></div>`;
        if (resultsContainer) resultsContainer.innerHTML = html;
      } catch (err) {
        if (document.getElementById('soilResults')) document.getElementById('soilResults').innerHTML = `<div class="muted">Error: ${err.message}</div>`;
      }
    });
  }

});

document.addEventListener('DOMContentLoaded', function(){
  const navSoil = document.getElementById('navSoil');
  const navDate = document.getElementById('navDate');
  const navPanel = document.getElementById('navPanel');
  const navPanelContent = document.getElementById('navPanelContent');
  const navPanelClose = document.getElementById('navPanelClose');

  let currentPanelSection = null;

  function openPanelFor(sectionId){
    if (!navPanel) return;
    if (navPanel.classList.contains('open') && navPanel.dataset.openFor === sectionId){
      closePanel();
      return;
    }
    const section = document.getElementById(sectionId);
    if (!section) { alert('Feature not available'); return; }
    const source = section.querySelector('.section-card') || section.querySelector('.card') || section;
    navPanelContent.innerHTML = source.outerHTML;
    navPanel.classList.add('open');
    navPanel.setAttribute('aria-hidden','false');
    navPanel.dataset.openFor = sectionId;
    currentPanelSection = sectionId;
    navPanelContent.querySelectorAll('.reveal').forEach(el=>el.classList.add('is-visible'));
    const firstInput = navPanelContent.querySelector('input,button,select,textarea');
    if (firstInput) firstInput.focus();
  }

  function closePanel(){
    if (!navPanel) return;
    navPanel.classList.remove('open');
    navPanel.setAttribute('aria-hidden','true');
    delete navPanel.dataset.openFor;
    currentPanelSection = null;
    setTimeout(()=>{ navPanelContent.innerHTML = ''; }, 260);
  }

  document.addEventListener('keydown', function(e){
    if (e.key === 'Escape' && navPanel && navPanel.classList.contains('open')){
      closePanel();
    }
  });

  if (navPanelClose) navPanelClose.addEventListener('click', function(e){ e.preventDefault(); closePanel(); });

  if (navSoil){
    navSoil.addEventListener('click', function(e){ e.preventDefault(); openPanelFor('soil-predict-section'); });
  }
  if (navDate){
    navDate.addEventListener('click', function(e){ e.preventDefault(); openPanelFor('date-predict-section'); });
  }

  const ctaSoil = document.getElementById('ctaSoil');
  const ctaLocation = document.getElementById('ctaLocation');
  if (ctaSoil) ctaSoil.addEventListener('click', function(e){ e.preventDefault(); openPanelFor('soil-predict-section'); });
  if (ctaLocation) ctaLocation.addEventListener('click', function(e){ e.preventDefault(); openPanelFor('date-predict-section'); });
});
