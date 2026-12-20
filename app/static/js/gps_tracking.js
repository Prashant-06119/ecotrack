/**
 * EcoTrack Real-Time GPS Truck Tracking Client
 * Uses Browser Geolocation API (real smartphone/browser GPS) + Leaflet.js + OpenStreetMap
 */
(function (window) {
  'use strict';

  function escapeMarkup(value) {
    const node = document.createElement('span');
    node.textContent = String(value ?? '');
    return node.innerHTML;
  }

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  async function apiJson(url, options = {}) {
    const headers = Object.assign(
      { 'Content-Type': 'application/json', 'Accept': 'application/json' },
      options.headers || {}
    );
    if ((options.method || 'GET').toUpperCase() !== 'GET') {
      const csrf = getCsrfToken();
      if (csrf) headers['X-CSRFToken'] = csrf;
    }
    const resp = await fetch(url, Object.assign({}, options, { headers }));
    let data = {};
    try {
      data = await resp.json();
    } catch (_) {
      data = {};
    }
    if (!resp.ok) {
      const msg = data.error || `Request failed (${resp.status})`;
      throw new Error(msg);
    }
    return data;
  }

  function formatTimestamp(isoString) {
    if (!isoString) return 'Not yet updated';
    const d = new Date(isoString);
    if (Number.isNaN(d.getTime())) return 'Not yet updated';
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  }

  function createTruckIcon(isLive) {
    const color = isLive ? '#059669' : '#64748B';
    const pulse = isLive
      ? '<span class="eco-truck-pulse"></span>'
      : '';
    return L.divIcon({
      className: 'eco-truck-marker-wrap',
      html: `<div class="eco-truck-pin" style="--pin-color:${color};">
               ${pulse}
               <div class="eco-truck-pin-core">
                 <svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                   <path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/>
                   <path d="M15 18H9"/>
                   <path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/>
                   <circle cx="17" cy="18" r="2"/>
                   <circle cx="7" cy="18" r="2"/>
                 </svg>
               </div>
             </div>`,
      iconSize: [40, 40],
      iconAnchor: [20, 20],
      popupAnchor: [0, -20],
    });
  }

  function createDestinationIcon() {
    return L.divIcon({
      className: 'eco-dest-marker-wrap',
      html: `<div class="eco-dest-pin">
               <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
                 <path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/>
                 <circle cx="12" cy="10" r="3"/>
               </svg>
             </div>`,
      iconSize: [34, 34],
      iconAnchor: [17, 30],
      popupAnchor: [0, -28],
    });
  }

  function attachOpenStreetMapTiles(map) {
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map);
  }

  function geolocationErrorMessage(err) {
    if (!err) return 'Unable to access GPS location.';
    switch (err.code) {
      case 1:
        return 'GPS permission denied. Please allow location access in your browser settings to share live truck coordinates.';
      case 2:
        return 'GPS position is currently unavailable. Check device location services and try again.';
      case 3:
        return 'GPS location request timed out. Move to an open area or retry.';
      default:
        return err.message || 'Unable to capture GPS coordinates.';
    }
  }

  /**
   * Collection Staff GPS Tracker
   */
  class EcoStaffTracker {
    constructor(opts) {
      this.requestId = opts.requestId;
      this.statusEl = document.getElementById(opts.statusElId);
      this.coordsEl = document.getElementById(opts.coordsElId);
      this.errorEl = document.getElementById(opts.errorElId);
      this.startBtn = document.getElementById(opts.startBtnId);
      this.completeBtn = document.getElementById(opts.completeBtnId);
      this.stopBtn = opts.stopBtnId ? document.getElementById(opts.stopBtnId) : null;
      this.mapElId = opts.mapElId || null;
      this.intervalMs = opts.intervalMs || 7000;

      this.watchId = null;
      this.sendTimer = null;
      this.latestCoords = null;
      this.isTracking = false;
      this.map = null;
      this.truckMarker = null;

      if (this.mapElId && document.getElementById(this.mapElId) && window.L) {
        this.map = L.map(this.mapElId, { zoomControl: true }).setView([20.5937, 78.9629], 5);
        attachOpenStreetMapTiles(this.map);
      }

      if (opts.autoResume) {
        this.checkExistingSession();
      }
    }

    setError(msg) {
      if (!this.errorEl) return;
      if (!msg) {
        this.errorEl.style.display = 'none';
        this.errorEl.textContent = '';
      } else {
        this.errorEl.style.display = 'flex';
        this.errorEl.textContent = msg;
      }
    }

    setStatus(label, isLive) {
      if (!this.statusEl) return;
      this.statusEl.textContent = label;
      this.statusEl.className = 'gps-status-pill ' + (isLive ? 'is-live' : 'is-idle');
    }

    updateCoordsUI(lat, lng, accuracy) {
      if (this.coordsEl) {
        const accTxt = accuracy ? ` (±${Math.round(accuracy)}m)` : '';
        this.coordsEl.textContent = `${lat.toFixed(6)}, ${lng.toFixed(6)}${accTxt} · Sent ${new Date().toLocaleTimeString()}`;
      }
      if (this.map && window.L) {
        if (!this.truckMarker) {
          this.truckMarker = L.marker([lat, lng], { icon: createTruckIcon(true) })
            .addTo(this.map)
            .bindPopup('<strong>Your Truck (Live GPS)</strong>');
          this.map.setView([lat, lng], 15);
        } else {
          this.truckMarker.setLatLng([lat, lng]);
        }
      }
    }

    async checkExistingSession() {
      try {
        const data = await apiJson(`/api/tracking/request/${this.requestId}`);
        if (data.truck_location) {
          const tl = data.truck_location;
          this.updateCoordsUI(tl.latitude, tl.longitude, tl.accuracy_meters);
        }
        if (data.tracking_active) {
          this.setStatus('Live GPS Active', true);
          this.toggleButtons(true);
        }
      } catch (_) {
        // Non-fatal on initial check
      }
    }

    toggleButtons(active) {
      this.isTracking = active;
      if (this.startBtn) {
        this.startBtn.disabled = active;
        this.startBtn.innerHTML = active
          ? '<i data-lucide="radio" width="16" height="16"></i> GPS Tracking Active'
          : '<i data-lucide="navigation" width="16" height="16"></i> Start Pickup &amp; Enable GPS';
      }
      if (this.stopBtn) {
        this.stopBtn.disabled = !active;
      }
      if (window.lucide) window.lucide.createIcons();
    }

    start() {
      this.setError('');
      if (!('geolocation' in navigator)) {
        this.setError('Geolocation is not supported by this browser.');
        return;
      }

      if (this.startBtn) {
        this.startBtn.disabled = true;
        this.startBtn.textContent = 'Requesting GPS Permission...';
      }

      navigator.geolocation.getCurrentPosition(
        async (pos) => {
          const { latitude, longitude, accuracy } = pos.coords;
          this.latestCoords = { latitude, longitude, accuracy };
          try {
            await apiJson('/api/tracking/start', {
              method: 'POST',
              body: JSON.stringify({
                request_id: this.requestId,
                latitude,
                longitude,
                accuracy,
              }),
            });
            this.updateCoordsUI(latitude, longitude, accuracy);
            this.setStatus('Live GPS Active', true);
            this.toggleButtons(true);
            this.beginWatchAndInterval();
          } catch (err) {
            this.setError(err.message);
            this.toggleButtons(false);
          }
        },
        (err) => {
          this.setError(geolocationErrorMessage(err));
          this.toggleButtons(false);
        },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
      );
    }

    beginWatchAndInterval() {
      if (this.watchId !== null) {
        navigator.geolocation.clearWatch(this.watchId);
      }
      if (this.sendTimer !== null) {
        clearInterval(this.sendTimer);
      }

      this.watchId = navigator.geolocation.watchPosition(
        (pos) => {
          this.latestCoords = {
            latitude: pos.coords.latitude,
            longitude: pos.coords.longitude,
            accuracy: pos.coords.accuracy,
          };
          this.setError('');
        },
        (err) => {
          this.setError(geolocationErrorMessage(err));
        },
        { enableHighAccuracy: true, timeout: 15000, maximumAge: 5000 }
      );

      this.sendTimer = setInterval(() => this.pushLatestCoords(), this.intervalMs);
    }

    async pushLatestCoords() {
      if (!this.isTracking || !this.latestCoords) return;
      try {
        const { latitude, longitude, accuracy } = this.latestCoords;
        await apiJson('/api/tracking/update', {
          method: 'POST',
          body: JSON.stringify({
            request_id: this.requestId,
            latitude,
            longitude,
            accuracy,
          }),
        });
        this.updateCoordsUI(latitude, longitude, accuracy);
        this.setError('');
      } catch (err) {
        this.setError(`Location sync error: ${err.message}`);
        if (err.message.includes('closed') || err.message.includes('completed')) {
          this.cleanupTimers();
          this.toggleButtons(false);
          this.setStatus('Tracking Stopped', false);
        }
      }
    }

    cleanupTimers() {
      if (this.watchId !== null) {
        navigator.geolocation.clearWatch(this.watchId);
        this.watchId = null;
      }
      if (this.sendTimer !== null) {
        clearInterval(this.sendTimer);
        this.sendTimer = null;
      }
    }

    destroy() {
      this.cleanupTimers();
      if (this.map) {
        this.map.remove();
        this.map = null;
        this.truckMarker = null;
      }
    }

    async stop(completePickup = false, notes = '') {
      this.cleanupTimers();
      const btn = completePickup ? this.completeBtn : this.stopBtn;
      if (btn) btn.disabled = true;

      try {
        const res = await apiJson('/api/tracking/stop', {
          method: 'POST',
          body: JSON.stringify({
            request_id: this.requestId,
            complete_pickup: completePickup,
            completion_notes: notes,
          }),
        });
        this.toggleButtons(false);
        this.setStatus(completePickup ? 'Completed · GPS Off' : 'Tracking Stopped', false);
        if (this.truckMarker) {
          this.truckMarker.setIcon(createTruckIcon(false));
        }
        if (completePickup) {
          window.location.reload();
        }
        return res;
      } catch (err) {
        this.setError(err.message);
        if (btn) btn.disabled = false;
      }
    }
  }

  /**
   * Citizen Live Pickup Map
   */
  class EcoCitizenMap {
    constructor(opts) {
      this.requestId = opts.requestId;
      this.mapElId = opts.mapElId;
      this.statusEl = document.getElementById(opts.statusElId);
      this.updatedEl = document.getElementById(opts.updatedElId);
      this.metaEl = opts.metaElId ? document.getElementById(opts.metaElId) : null;
      this.intervalMs = opts.intervalMs || 7000;

      const el = document.getElementById(this.mapElId);
      if (!el || !window.L) return;

      this.map = L.map(this.mapElId, { zoomControl: true }).setView([20.5937, 78.9629], 5);
      attachOpenStreetMapTiles(this.map);
      this.truckMarker = null;
      this.destMarker = null;
      this.routeLine = null;
      this.hasCentered = false;
      this.pollTimer = null;

      this.refresh();
      this.pollTimer = setInterval(() => this.refresh(), this.intervalMs);
    }

    destroy() {
      if (this.pollTimer) {
        clearInterval(this.pollTimer);
        this.pollTimer = null;
      }
      if (this.map) {
        this.map.remove();
        this.map = null;
        this.truckMarker = null;
        this.destMarker = null;
        this.routeLine = null;
      }
    }

    async refresh() {
      try {
        const data = await apiJson(`/api/tracking/request/${this.requestId}`);
        this.render(data);
        if (['completed', 'cancelled', 'rejected'].includes(data.request_status)) {
          if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
          }
        }
      } catch (err) {
        if (this.metaEl) {
          this.metaEl.textContent = `Unable to refresh tracking: ${err.message}`;
        }
      }
    }

    render(data) {
      if (this.statusEl) {
        this.statusEl.textContent = data.pickup_status || 'Waiting for Assignment';
        this.statusEl.className = 'gps-status-pill ' + (data.tracking_active ? 'is-live' : 'is-idle');
      }

      const tl = data.truck_location;
      const dest = data.destination;

      if (this.updatedEl) {
        this.updatedEl.textContent = tl
          ? `Last updated: ${formatTimestamp(tl.timestamp)}`
          : 'Waiting for staff GPS signal...';
      }

      if (this.metaEl) {
        if (data.staff) {
          this.metaEl.textContent = `Assigned Staff: ${data.staff.name}${tl ? ` · (${tl.latitude.toFixed(5)}, ${tl.longitude.toFixed(5)})` : ''}`;
        } else {
          this.metaEl.textContent = 'Awaiting collection staff assignment.';
        }
      }

      const bounds = [];

      if (dest && dest.latitude != null && dest.longitude != null) {
        const dPos = [dest.latitude, dest.longitude];
        bounds.push(dPos);
        const destPopup = `<strong>Pickup Destination</strong><br>${escapeMarkup(data.address || data.area || '')}`;
        if (!this.destMarker) {
          this.destMarker = L.marker(dPos, { icon: createDestinationIcon() })
            .addTo(this.map)
            .bindPopup(destPopup);
        } else {
          this.destMarker.setLatLng(dPos).setPopupContent(destPopup);
        }
      }

      if (tl && tl.latitude != null && tl.longitude != null) {
        const tPos = [tl.latitude, tl.longitude];
        bounds.push(tPos);
        const truckPopup = `<strong>Waste Collection Truck</strong><br>Staff: ${escapeMarkup(tl.staff_name || 'Assigned Driver')}<br>Status: ${data.pickup_status}<br>Updated: ${formatTimestamp(tl.timestamp)}`;
        if (!this.truckMarker) {
          this.truckMarker = L.marker(tPos, { icon: createTruckIcon(data.tracking_active) })
            .addTo(this.map)
            .bindPopup(truckPopup);
        } else {
          this.truckMarker.setLatLng(tPos).setIcon(createTruckIcon(data.tracking_active)).setPopupContent(truckPopup);
        }

        if (this.destMarker) {
          const lineCoords = [tPos, [dest.latitude, dest.longitude]];
          if (!this.routeLine) {
            this.routeLine = L.polyline(lineCoords, { color: '#059669', weight: 3, dashArray: '6 8', opacity: 0.75 }).addTo(this.map);
          } else {
            this.routeLine.setLatLngs(lineCoords);
          }
        }
      }

      if (!this.hasCentered && bounds.length > 0) {
        if (bounds.length === 1) {
          this.map.setView(bounds[0], 15);
        } else {
          this.map.fitBounds(bounds, { padding: [40, 40] });
        }
        this.hasCentered = true;
      }
    }
  }

  /**
   * Admin Multi-Truck Fleet Tracking Map
   */
  class EcoAdminFleetMap {
    constructor(opts) {
      this.mapElId = opts.mapElId;
      this.listEl = document.getElementById(opts.listElId);
      this.countEl = document.getElementById(opts.countElId);
      this.updatedEl = document.getElementById(opts.updatedElId);
      this.detailEl = opts.detailElId ? document.getElementById(opts.detailElId) : null;
      this.intervalMs = opts.intervalMs || 7000;

      const el = document.getElementById(this.mapElId);
      if (!el || !window.L) return;

      this.map = L.map(this.mapElId, { zoomControl: true }).setView([20.5937, 78.9629], 5);
      attachOpenStreetMapTiles(this.map);
      this.markers = new Map();
      this.hasCentered = false;

      this.refresh();
      setInterval(() => this.refresh(), this.intervalMs);
    }

    async refresh() {
      try {
        const data = await apiJson('/api/tracking/fleet');
        this.render(data.trucks || []);
      } catch (err) {
        if (this.updatedEl) {
          this.updatedEl.textContent = `Fleet sync error: ${err.message}`;
        }
      }
    }

    focusTruck(truck) {
      const marker = this.markers.get(truck.request_id);
      if (marker) {
        this.map.setView(marker.getLatLng(), 15, { animate: true });
        marker.openPopup();
      }
      if (this.detailEl) {
        this.detailEl.style.display = 'block';
        this.detailEl.innerHTML = `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:1rem;flex-wrap:wrap;">
            <div>
              <div style="font-size:.75rem;color:var(--color-text-muted);font-family:var(--font-mono);">${truck.request_code}</div>
              <div style="font-weight:700;font-size:1rem;">${escapeMarkup(truck.staff_name || 'Staff')} · ${escapeMarkup(truck.category)} (${truck.quantity_kg} kg)</div>
              <div style="font-size:.8125rem;color:var(--color-text-secondary);">${escapeMarkup(truck.area)} — ${escapeMarkup(truck.address)}</div>
              <div style="font-size:.75rem;color:var(--color-text-muted);margin-top:.25rem;">GPS: ${truck.latitude.toFixed(5)}, ${truck.longitude.toFixed(5)} · Last ping: ${formatTimestamp(truck.timestamp)}</div>
            </div>
            <a href="/admin/requests/${truck.request_id}" style="display:inline-flex;align-items:center;gap:.375rem;padding:.5rem .9rem;background:var(--color-primary);color:#fff;border-radius:var(--radius-md);font-size:.8125rem;font-weight:600;text-decoration:none;">
              Inspect Request
            </a>
          </div>
        `;
      }
    }

    render(trucks) {
      if (this.countEl) this.countEl.textContent = String(trucks.length);
      if (this.updatedEl) this.updatedEl.textContent = `Last synced: ${new Date().toLocaleTimeString()}`;

      const activeIds = new Set(trucks.map((t) => t.request_id));
      for (const [reqId, marker] of this.markers.entries()) {
        if (!activeIds.has(reqId)) {
          this.map.removeLayer(marker);
          this.markers.delete(reqId);
        }
      }

      const bounds = [];
      trucks.forEach((t) => {
        const pos = [t.latitude, t.longitude];
        bounds.push(pos);
        const popup = `
          <div style="min-width:190px;">
            <strong>${escapeMarkup(t.staff_name || 'Staff')}</strong><br>
            <span style="font-family:monospace;font-size:12px;">${t.request_code}</span><br>
            Status: <strong>${t.pickup_status}</strong><br>
            Area: ${escapeMarkup(t.area)}<br>
            Updated: ${formatTimestamp(t.timestamp)}<br>
            <a href="/admin/requests/${t.request_id}" style="color:#059669;font-weight:600;">Inspect Details &rarr;</a>
          </div>
        `;
        if (this.markers.has(t.request_id)) {
          this.markers.get(t.request_id).setLatLng(pos).setPopupContent(popup);
        } else {
          const m = L.marker(pos, { icon: createTruckIcon(true) })
            .addTo(this.map)
            .bindPopup(popup);
          m.on('click', () => this.focusTruck(t));
          this.markers.set(t.request_id, m);
        }
      });

      if (!this.hasCentered && bounds.length > 0) {
        if (bounds.length === 1) {
          this.map.setView(bounds[0], 14);
        } else {
          this.map.fitBounds(bounds, { padding: [40, 40] });
        }
        this.hasCentered = true;
      }

      if (this.listEl) {
        if (trucks.length === 0) {
          this.listEl.innerHTML = `
            <div style="padding:2rem 1rem;text-align:center;color:var(--color-text-muted);font-size:.875rem;">
              No active trucks are currently broadcasting GPS. Trucks appear here as soon as collection staff start a pickup.
            </div>`;
        } else {
          this.listEl.innerHTML = '';
          trucks.forEach((t) => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'fleet-truck-item';
            btn.innerHTML = `
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:.25rem;">
                <strong style="font-size:.875rem;color:var(--color-text);">${escapeMarkup(t.staff_name || 'Staff')}</strong>
                <span class="gps-status-pill is-live" style="font-size:.6875rem;padding:.15rem .5rem;">Live</span>
              </div>
              <div style="font-family:var(--font-mono);font-size:.75rem;color:var(--color-primary);font-weight:600;">${t.request_code}</div>
              <div style="font-size:.75rem;color:var(--color-text-secondary);margin-top:.15rem;">${escapeMarkup(t.area)} · ${t.pickup_status}</div>
              <div style="font-size:.7rem;color:var(--color-text-muted);margin-top:.2rem;">Ping: ${formatTimestamp(t.timestamp)}</div>
            `;
            btn.addEventListener('click', () => this.focusTruck(t));
            this.listEl.appendChild(btn);
          });
        }
      }
    }
  }

  window.EcoTracking = {
    EcoStaffTracker,
    EcoCitizenMap,
    EcoAdminFleetMap,
    geolocationErrorMessage,
  };
})(window);
