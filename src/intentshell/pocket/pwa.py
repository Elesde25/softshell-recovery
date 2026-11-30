"""Pocket Crab PWA — Progressive Web App assets and manifest.

Generates the service worker, manifest, and HTML shell for the
mobile companion web app. Works offline-first with background sync.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from ..config import data_dir


# PWA Manifest
PWA_MANIFEST = {
    "name": "SoftShell Pocket",
    "short_name": "Pocket Crab",
    "description": "Mobile companion for SoftShell — monitor, approve, and learn from your phone",
    "start_url": "/",
    "display": "standalone",
    "background_color": "#1C344F",
    "theme_color": "#F54747",
    "orientation": "portrait-primary",
    "scope": "/",
    "icons": [
        {
            "src": "/icons/icon-72.png",
            "sizes": "72x72",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-96.png",
            "sizes": "96x96",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-128.png",
            "sizes": "128x128",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-144.png",
            "sizes": "144x144",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-152.png",
            "sizes": "152x152",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-192.png",
            "sizes": "192x192",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-384.png",
            "sizes": "384x384",
            "type": "image/png",
            "purpose": "any maskable"
        },
        {
            "src": "/icons/icon-512.png",
            "sizes": "512x512",
            "type": "image/png",
            "purpose": "any maskable"
        }
    ],
    "categories": ["utilities", "productivity", "developer"],
    "shortcuts": [
        {
            "name": "Incidents",
            "short_name": "Incidents",
            "description": "View active incidents",
            "url": "/incidents",
            "icons": [{"src": "/icons/incident.png", "sizes": "96x96"}]
        },
        {
            "name": "Approvals",
            "short_name": "Approvals",
            "description": "Pending approvals",
            "url": "/approvals",
            "icons": [{"src": "/icons/approve.png", "sizes": "96x96"}]
        },
        {
            "name": "School",
            "short_name": "School",
            "description": "Shell School progress",
            "url": "/school",
            "icons": [{"src": "/icons/school.png", "sizes": "96x96"}]
        }
    ],
    "prefer_related_applications": False,
}


# Service Worker
SERVICE_WORKER_JS = r"""
// SoftShell Pocket Service Worker
// Offline-first, background sync for approvals and notifications

const CACHE_NAME = 'pocket-crab-v1';
const STATIC_ASSETS = [
  '/',
  '/index.html',
  '/manifest.json',
  '/styles.css',
  '/app.js',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
];

const API_CACHE_NAME = 'pocket-crab-api-v1';
const API_CACHE_DURATION = 5 * 60 * 1000; // 5 minutes

// Install - cache static assets
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

// Activate - clean old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((k) => k !== CACHE_NAME && k !== API_CACHE_NAME)
          .map((k) => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

// Fetch - network-first for API, cache-first for static
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // API requests - network first with short cache
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(networkFirstThenCache(event.request, API_CACHE_NAME));
    return;
  }

  // Static assets - cache first
  event.respondWith(cacheFirstThenNetwork(event.request));
});

// Network first, then cache
async function networkFirstThenCache(request, cacheName) {
  const cache = await caches.open(cacheName);
  try {
    const response = await fetch(request);
    if (response.ok) {
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    const cached = await cache.match(request);
    if (cached) return cached;
    return new Response(JSON.stringify({ error: 'offline', offline: true }), {
      headers: { 'Content-Type': 'application/json' },
      status: 503,
    });
  }
}

// Cache first, then network
async function cacheFirstThenNetwork(request) {
  const cache = await caches.open(CACHE_NAME);
  const cached = await cache.match(request);
  if (cached) return cached;

  try {
    const response = await fetch(request);
    if (response.ok) {
      cache.put(request, response.clone());
    }
    return response;
  } catch (error) {
    return new Response('Offline', { status: 503 });
  }
}

// Background sync for approvals
self.addEventListener('sync', (event) => {
  if (event.tag === 'approval-sync') {
    event.waitUntil(syncPendingApprovals());
  }
  if (event.tag === 'notification-sync') {
    event.waitUntil(syncNotifications());
  }
});

async function syncPendingApprovals() {
  // Retrieve pending approvals from IndexedDB and submit
  const db = await openDB();
  const tx = db.transaction('pendingApprovals', 'readonly');
  const store = tx.objectStore('pendingApprovals');
  const pending = await store.getAll();

  for (const approval of pending) {
    try {
      await fetch('/api/approvals/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(approval),
      });
      // Remove from pending on success
      const delTx = db.transaction('pendingApprovals', 'readwrite');
      await delTx.objectStore('pendingApprovals').delete(approval.id);
    } catch (e) {
      // Keep for next sync
      console.log('Approval sync failed, will retry:', e);
    }
  }
}

async function syncNotifications() {
  // Similar for notifications
  const db = await openDB();
  const tx = db.transaction('pendingNotifications', 'readonly');
  const store = tx.objectStore('pendingNotifications');
  const pending = await store.getAll();

  for (const notif of pending) {
    try {
      await fetch('/api/notifications/ack', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(notif),
      });
      const delTx = db.transaction('pendingNotifications', 'readwrite');
      await delTx.objectStore('pendingNotifications').delete(notif.id);
    } catch (e) {
      console.log('Notification sync failed, will retry:', e);
    }
  }
}

// IndexedDB helper
function openDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('PocketCrabDB', 1);
    request.onerror = () => reject(request.error);
    request.onsuccess = () => resolve(request.result);
    request.onupgradeneeded = (event) => {
      const db = event.target.result;
      if (!db.objectStoreNames.contains('pendingApprovals')) {
        db.createObjectStore('pendingApprovals', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('pendingNotifications')) {
        db.createObjectStore('pendingNotifications', { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains('incidents')) {
        db.createObjectStore('incidents', { keyPath: 'id' });
      }
    };
  });
}

// Push notification handling
self.addEventListener('push', (event) => {
  const data = event.data ? event.data.json() : {};
  const title = data.title || 'SoftShell';
  const options = {
    body: data.body || '',
    icon: '/icons/icon-192.png',
    badge: '/icons/badge-72.png',
    vibrate: [200, 100, 200],
    tag: data.incident_id || 'softshell-notification',
    data: data,
    actions: data.actions || [],
    requireInteraction: data.severity === 'critical',
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const data = event.notification.data;

  if (event.action === 'approve') {
    // Send approval
    fetch('/api/approvals/quick', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ token: data.approval_token, approve: true }),
    });
  } else if (event.action === 'dismiss') {
    // Dismiss incident
    fetch('/api/incidents/dismiss', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ incident_id: data.incident_id }),
    });
  } else {
    // Default: open app
    event.waitUntil(clients.openWindow(data.url || '/'));
  }
});
"""


# Main HTML Shell
INDEX_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <meta name="theme-color" content="#F54747">
  <meta name="description" content="SoftShell Pocket — Mobile companion for your terminal">
  <title>SoftShell Pocket</title>
  <link rel="manifest" href="/manifest.json">
  <link rel="icon" type="image/png" sizes="192x192" href="/icons/icon-192.png">
  <link rel="apple-touch-icon" href="/icons/icon-192.png">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
  <meta name="apple-mobile-web-app-title" content="Pocket Crab">
  <link rel="stylesheet" href="/styles.css">
</head>
<body>
  <div id="app">
    <!-- App loads here via JavaScript -->
  </div>
  <script>
    // Register service worker
    if ('serviceWorker' in navigator) {
      navigator.serviceWorker.register('/sw.js')
        .then(reg => console.log('SW registered:', reg.scope))
        .catch(err => console.log('SW registration failed:', err));
    }

    // Request notification permission
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission();
    }

    // Load app
    import('/app.js').catch(console.error);
  </script>
</body>
</html>
"""


# Basic CSS
STYLES_CSS = r"""
/* SoftShell Pocket - Mobile-first styles */
:root {
  --primary: #F54747;
  --primary-dark: #D03A3A;
  --background: #1C344F;
  --surface: #2A4B6E;
  --surface-hover: #3A5B8E;
  --text: #FFFDED;
  --text-muted: #A8C2E0;
  --success: #27AE60;
  --warning: #F5A623;
  --danger: #E74C3C;
  --border: #3A5B8E;
  --shadow: rgba(0, 0, 0, 0.3);
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

html, body {
  height: 100%;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
  background: var(--background);
  color: var(--text);
  font-size: 16px;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

#app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

/* Header */
.app-header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  position: sticky;
  top: 0;
  z-index: 100;
}

.app-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: 700;
  font-size: 1.1rem;
  color: var(--primary);
}

.app-title .crab {
  font-size: 1.4rem;
}

/* Navigation */
.app-nav {
  display: flex;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  position: sticky;
  bottom: 0;
  z-index: 100;
}

.nav-item {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 10px 8px;
  background: none;
  border: none;
  color: var(--text-muted);
  font-size: 0.7rem;
  cursor: pointer;
  transition: color 0.2s;
}

.nav-item.active,
.nav-item:active {
  color: var(--primary);
}

.nav-item svg {
  width: 24px;
  height: 24px;
  margin-bottom: 4px;
}

/* Content */
.app-content {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  padding-bottom: 80px; /* Space for bottom nav */
}

/* Cards */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px;
  margin-bottom: 12px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.card-title {
  font-weight: 600;
  font-size: 1rem;
}

.card-badge {
  font-size: 0.7rem;
  padding: 2px 8px;
  border-radius: 999px;
  font-weight: 600;
}

.badge-critical { background: var(--danger); color: white; }
.badge-warning { background: var(--warning); color: var(--background); }
.badge-info { background: var(--primary); color: white; }
.badge-success { background: var(--success); color: white; }

/* Incident card */
.incident-card .incident-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.incident-source {
  font-family: monospace;
  font-size: 0.85rem;
  color: var(--text-muted);
}

.incident-message {
  font-size: 0.9rem;
  margin-bottom: 12px;
  line-height: 1.4;
}

.incident-actions {
  display: flex;
  gap: 8px;
}

.btn {
  flex: 1;
  padding: 10px 16px;
  border-radius: 8px;
  font-weight: 600;
  font-size: 0.9rem;
  border: none;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-primary {
  background: var(--primary);
  color: white;
}

.btn-primary:active {
  background: var(--primary-dark);
}

.btn-danger {
  background: var(--danger);
  color: white;
}

.btn-secondary {
  background: var(--border);
  color: var(--text);
}

/* Approval card */
.approval-card .approval-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.approval-command {
  font-family: monospace;
  font-size: 0.85rem;
  background: var(--background);
  padding: 8px 12px;
  border-radius: 6px;
  margin: 8px 0;
  overflow-x: auto;
}

.approval-risk {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8rem;
}

.risk-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.risk-low { background: var(--success); }
.risk-medium { background: var(--warning); }
.risk-high { background: var(--danger); }

/* School progress */
.progress-ring {
  width: 80px;
  height: 80px;
  margin: 0 auto 16px;
}

.progress-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 16px;
}

.stat {
  text-align: center;
}

.stat-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: var(--primary);
}

.stat-label {
  font-size: 0.7rem;
  color: var(--text-muted);
}

/* Pairing screen */
.pairing-screen {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 100vh;
  padding: 24px;
  text-align: center;
}

.pairing-qr {
  width: 240px;
  height: 240px;
  margin: 24px 0;
  border: 8px solid white;
  border-radius: 16px;
  box-shadow: 0 8px 32px var(--shadow);
}

.pairing-code {
  font-family: monospace;
  font-size: 3rem;
  font-weight: 700;
  letter-spacing: 0.5em;
  color: var(--primary);
  margin: 16px 0;
}

.pairing-timer {
  font-size: 0.9rem;
  color: var(--text-muted);
}

/* Empty state */
.empty-state {
  text-align: center;
  padding: 48px 16px;
  color: var(--text-muted);
}

.empty-state svg {
  width: 64px;
  height: 64px;
  margin-bottom: 16px;
  opacity: 0.5;
}

/* Loading */
.loading {
  display: inline-block;
  width: 20px;
  height: 20px;
  border: 2px solid var(--border);
  border-top-color: var(--primary);
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

/* Modal */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  z-index: 1000;
}

.modal {
  background: var(--surface);
  border-radius: 16px;
  padding: 24px;
  max-width: 90vw;
  width: 100%;
  max-height: 80vh;
  overflow-y: auto;
}

/* Utility */
.hidden { display: none !important; }
.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
"""


# Main App JS (simplified)
APP_JS = r"""
// SoftShell Pocket - Main App
// Mobile companion for SoftShell

class PocketApp {
  constructor() {
    this.currentView = 'dashboard';
    this.devices = [];
    this.incidents = [];
    this.approvals = [];
    this.schoolProgress = null;
    this.pairingSession = null;
    this.updateInterval = null;
  }

  async init() {
    this.bindEvents();
    await this.loadDashboard();
    this.startAutoRefresh();
  }

  bindEvents() {
    // Navigation
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.addEventListener('click', () => this.switchView(btn.dataset.view));
    });

    // Pairing
    document.getElementById('btn-pair')?.addEventListener('click', () => this.startPairing());
    document.getElementById('btn-cancel-pair')?.addEventListener('click', () => this.cancelPairing());
  }

  async switchView(view) {
    this.currentView = view;
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.view === view);
    });
    document.querySelectorAll('.view').forEach(v => v.classList.add('hidden'));
    document.getElementById(`view-${view}`)?.classList.remove('hidden');

    // Load view data
    switch (view) {
      case 'dashboard': await this.loadDashboard(); break;
      case 'incidents': await this.loadIncidents(); break;
      case 'approvals': await this.loadApprovals(); break;
      case 'school': await this.loadSchool(); break;
      case 'devices': await this.loadDevices(); break;
    }
  }

  async loadDashboard() {
    try {
      const res = await fetch('/api/status');
      const data = await res.json();
      this.renderDashboard(data);
    } catch (e) {
      console.error('Dashboard load failed:', e);
    }
  }

  renderDashboard(data) {
    const container = document.getElementById('view-dashboard');
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Overview</h3>
          <span class="card-badge badge-info">${data.paired_devices || 0} devices</span>
        </div>
        <div class="progress-stats">
          <div class="stat">
            <div class="stat-value">${data.shellwatch?.incidents || 0}</div>
            <div class="stat-label">Incidents</div>
          </div>
          <div class="stat">
            <div class="stat-value">${this.approvals.filter(a => !a.used).length}</div>
            <div class="stat-label">Pending</div>
          </div>
          <div class="stat">
            <div class="stat-value">${data.devices?.filter(d => d.online).length || 0}</div>
            <div class="stat-label">Online</div>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Quick Actions</h3>
        </div>
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
          <button class="btn btn-primary" onclick="app.switchView('incidents')">Incidents</button>
          <button class="btn btn-secondary" onclick="app.switchView('approvals')">Approvals</button>
          <button class="btn btn-secondary" onclick="app.switchView('school')">School</button>
          <button class="btn btn-secondary" onclick="app.switchView('devices')">Devices</button>
        </div>
      </div>
      ${data.devices && data.devices.length > 0 ? `
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Devices</h3>
          </div>
          ${data.devices.map(d => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--border);">
              <div>
                <div style="font-weight: 500;">${d.device_name}</div>
                <div style="font-size: 0.8rem; color: var(--text-muted);">${d.device_id}</div>
              </div>
              <span class="card-badge ${d.online ? 'badge-success' : 'badge-info'}">${d.online ? 'Online' : 'Offline'}</span>
            </div>
          `).join('')}
        </div>
      ` : ''}
    `;
  }

  async loadIncidents() {
    try {
      const res = await fetch('/api/incidents');
      const data = await res.json();
      this.incidents = data.incidents || [];
      this.renderIncidents();
    } catch (e) {
      console.error('Incidents load failed:', e);
    }
  }

  renderIncidents() {
    const container = document.getElementById('view-incidents');
    if (this.incidents.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"></path>
          </svg>
          <p>No active incidents</p>
          <p style="font-size: 0.85rem; margin-top: 8px;">All systems operational</p>
        </div>
      `;
      return;
    }

    container.innerHTML = this.incidents.map(inc => `
      <div class="card incident-card">
        <div class="incident-header">
          <span class="card-badge badge-${inc.severity || 'warning'}">${inc.severity || 'warning'}</span>
          <span class="incident-source">${inc.source || 'Unknown'}</span>
        </div>
        <div class="incident-message">${inc.message || 'No details'}</div>
        <div class="incident-actions">
          <button class="btn btn-primary" onclick="app.approveIncident('${inc.id}')">Approve Fix</button>
          <button class="btn btn-danger" onclick="app.dismissIncident('${inc.id}')">Dismiss</button>
        </div>
      </div>
    `).join('');
  }

  async loadApprovals() {
    try {
      const res = await fetch('/api/approvals/pending');
      const data = await res.json();
      this.approvals = data.approvals || [];
      this.renderApprovals();
    } catch (e) {
      console.error('Approvals load failed:', e);
    }
  }

  renderApprovals() {
    const container = document.getElementById('view-approvals');
    if (this.approvals.length === 0) {
      container.innerHTML = `
        <div class="empty-state">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
            <path d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>
          </svg>
          <p>No pending approvals</p>
        </div>
      `;
      return;
    }

    container.innerHTML = this.approvals.map(a => `
      <div class="card approval-card">
        <div class="approval-header">
          <span class="card-badge badge-${a.risk || 'medium'}">${a.risk || 'medium'} risk</span>
          <span>${a.incident_id ? 'Incident: ' + a.incident_id : 'Manual'}</span>
        </div>
        <div class="approval-command">${a.command || 'Unknown command'}</div>
        <div class="approval-risk">
          <span class="risk-dot risk-${a.risk || 'medium'}"></span>
          <span>Scope: ${a.scope}</span>
        </div>
        <div class="incident-actions">
          <button class="btn btn-primary" onclick="app.approve('${a.token_id}')">Approve</button>
          <button class="btn btn-danger" onclick="app.reject('${a.token_id}')">Reject</button>
        </div>
      </div>
    `).join('');
  }

  async loadSchool() {
    try {
      const res = await fetch('/api/school/progress');
      this.schoolProgress = await res.json();
      this.renderSchool();
    } catch (e) {
      console.error('School load failed:', e);
    }
  }

  renderSchool() {
    const container = document.getElementById('view-school');
    const p = this.schoolProgress || {};
    container.innerHTML = `
      <div class="card">
        <div class="progress-ring">
          <svg viewBox="0 0 100 100">
            <circle cx="50" cy="50" r="45" stroke="var(--border)" stroke-width="8" fill="none"/>
            <circle cx="50" cy="50" r="45" stroke="var(--primary)" stroke-width="8" fill="none"
              stroke-dasharray="${283 * (p.completion || 0) / 100} 283"
              stroke-linecap="round" transform="rotate(-90 50 50)"/>
          </svg>
        </div>
        <div style="text-align: center;">
          <div style="font-size: 1.5rem; font-weight: 700; color: var(--primary);">${p.completion || 0}%</div>
          <div style="color: var(--text-muted);">Overall Progress</div>
        </div>
      </div>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Tracks</h3>
        </div>
        <div class="progress-stats">
          <div class="stat">
            <div class="stat-value">${p.tracks_completed || 0}</div>
            <div class="stat-label">Completed</div>
          </div>
          <div class="stat">
            <div class="stat-value">${p.lessons_completed || 0}</div>
            <div class="stat-label">Lessons</div>
          </div>
          <div class="stat">
            <div class="stat-value">${p.achievements?.length || 0}</div>
            <div class="stat-label">Achievements</div>
          </div>
        </div>
      </div>
      <div class="card">
        <button class="btn btn-primary" style="width: 100%;" onclick="app.switchView('school')">Continue Learning</button>
      </div>
    `;
  }

  async loadDevices() {
    try {
      const res = await fetch('/api/pairing/list');
      const data = await res.json();
      this.devices = data.devices || [];
      this.renderDevices();
    } catch (e) {
      console.error('Devices load failed:', e);
    }
  }

  renderDevices() {
    const container = document.getElementById('view-devices');
    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Paired Devices</h3>
          <button class="btn btn-primary" style="padding: 6px 12px; font-size: 0.85rem;" onclick="app.startPairing()">+ Add Device</button>
        </div>
        ${this.devices.length === 0 ? `
          <div class="empty-state">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
              <rect x="5" y="2" width="14" height="20" rx="2" ry="2"></rect>
              <line x1="12" y1="18" x2="12.01" y2="18"></line>
            </svg>
            <p>No devices paired</p>
            <p style="font-size: 0.85rem; margin-top: 8px;">Tap "Add Device" to pair your phone</p>
          </div>
        ` : this.devices.map(d => `
          <div style="display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--border);">
            <div>
              <div style="font-weight: 500;">${d.device_name}</div>
              <div style="font-size: 0.8rem; color: var(--text-muted);">${d.device_id} · ${new Date(d.last_seen * 1000).toLocaleString()}</div>
            </div>
            <div style="display: flex; align-items: center; gap: 8px;">
              <span class="card-badge ${d.enabled ? 'badge-success' : 'badge-info'}">${d.enabled ? 'Enabled' : 'Disabled'}</span>
              <button class="btn btn-secondary" style="padding: 6px 12px; font-size: 0.8rem;" onclick="app.removeDevice('${d.device_id}')">Remove</button>
            </div>
          </div>
        `).join('')}
      </div>
    `;
  }

  async startPairing() {
    try {
      const res = await fetch('/api/pairing/initiate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ device_name: '' }),
      });
      const data = await res.json();
      this.pairingSession = data;
      this.showPairingScreen(data);
    } catch (e) {
      console.error('Pairing init failed:', e);
    }
  }

  showPairingScreen(data) {
    const container = document.getElementById('app');
    container.innerHTML = `
      <div class="pairing-screen">
        <h2>Pair New Device</h2>
        <p style="color: var(--text-muted); margin-bottom: 24px;">Scan with Pocket Crab app</p>
        <img class="pairing-qr" src="data:image/png;base64,${this.generateQR(data.qr_data)}" alt="Pairing QR code">
        <div class="pairing-code">${data.code.match(/.{3}/g).join(' ')}</div>
        <div class="pairing-timer">Expires in <span id="pair-timer">${Math.ceil((data.expires_at - Date.now() / 1000))}</span>s</div>
        <button class="btn btn-secondary" onclick="app.cancelPairing()" style="margin-top: 24px; width: 200px;">Cancel</button>
      </div>
    `;
    this.startPairingTimer(data.expires_at);
  }

  generateQR(text) {
    // Simplified - would use QRCode library in production
    // Return a placeholder data URI
    return 'data:image/svg+xml;base64,' + btoa(`
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240">
        <rect width="240" height="240" fill="white"/>
        <text x="120" y="120" font-family="monospace" font-size="12" text-anchor="middle" fill="black">${text.substring(0, 50)}</text>
      </svg>
    `);
  }

  startPairingTimer(expiresAt) {
    const timer = setInterval(() => {
      const remaining = Math.ceil(expiresAt - Date.now() / 1000);
      const el = document.getElementById('pair-timer');
      if (el) el.textContent = remaining;
      if (remaining <= 0) {
        clearInterval(timer);
        this.cancelPairing();
      }
    }, 1000);
    this.pairingTimer = timer;
  }

  cancelPairing() {
    if (this.pairingTimer) clearInterval(this.pairingTimer);
    this.pairingSession = null;
    this.loadDashboard();
  }

  async approveIncident(id) {
    // Would call approve endpoint
    console.log('Approve incident:', id);
    await this.loadIncidents();
  }

  async dismissIncident(id) {
    console.log('Dismiss incident:', id);
    await this.loadIncidents();
  }

  async approve(tokenId) {
    console.log('Approve:', tokenId);
    await this.loadApprovals();
  }

  async reject(tokenId) {
    console.log('Reject:', tokenId);
    await this.loadApprovals();
  }

  async removeDevice(deviceId) {
    if (confirm('Remove this device?')) {
      try {
        await fetch('/api/pairing/remove', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ device_id: deviceId }),
        });
        await this.loadDevices();
      } catch (e) {
        console.error('Remove device failed:', e);
      }
    }
  }

  startAutoRefresh() {
    this.updateInterval = setInterval(() => {
      if (this.currentView === 'dashboard') this.loadDashboard();
      else if (this.currentView === 'incidents') this.loadIncidents();
      else if (this.currentView === 'approvals') this.loadApprovals();
    }, 30000); // 30 seconds
  }
}

// Initialize app
const app = new PocketApp();
document.addEventListener('DOMContentLoaded', () => app.init());
"""


class PocketPWA:
    """Generates PWA assets for Pocket Crab mobile companion."""

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or (data_dir() / "pocket_pwa")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        (self.output_dir / "icons").mkdir(exist_ok=True)

    def generate_all(self) -> dict[str, Path]:
        """Generate all PWA assets."""
        assets = {}

        # Manifest
        manifest_path = self.output_dir / "manifest.json"
        manifest_path.write_text(json.dumps(PWA_MANIFEST, indent=2), encoding="utf-8")
        assets["manifest"] = manifest_path

        # Service Worker
        sw_path = self.output_dir / "sw.js"
        sw_path.write_text(SERVICE_WORKER_JS, encoding="utf-8")
        assets["service_worker"] = sw_path

        # Index HTML
        index_path = self.output_dir / "index.html"
        index_path.write_text(INDEX_HTML, encoding="utf-8")
        assets["index"] = index_path

        # Styles
        styles_path = self.output_dir / "styles.css"
        styles_path.write_text(STYLES_CSS, encoding="utf-8")
        assets["styles"] = styles_path

        # App JS
        app_path = self.output_dir / "app.js"
        app_path.write_text(APP_JS, encoding="utf-8")
        assets["app"] = app_path

        # Placeholder icons (would be replaced with actual PNGs)
        self._generate_placeholder_icons()

        return assets

    def _generate_placeholder_icons(self) -> None:
        """Generate placeholder SVG icons."""
        icons_dir = self.output_dir / "icons"
        icons_dir.mkdir(exist_ok=True)

        svg_template = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" fill="#1C344F" rx="80"/>
  <text x="256" y="320" font-family="sans-serif" font-size="280" font-weight="bold" fill="#F54747" text-anchor="middle">🦀</text>
</svg>'''

        for size in [72, 96, 128, 144, 152, 192, 384, 512]:
            # In production, would convert SVG to PNG at each size
            # For now, create SVG placeholder
            (icons_dir / f"icon-{size}.svg").write_text(svg_template, encoding="utf-8")


def generate_pwa_manifest(output_dir: Optional[Path] = None) -> dict:
    """Generate PWA manifest and return the manifest dict."""
    pwa = PocketPWA(output_dir)
    assets = pwa.generate_all()
    return {"manifest": PWA_MANIFEST, "assets": {k: str(v) for k, v in assets.items()}}


def write_pwa_assets(output_dir: Optional[Path] = None) -> dict[str, str]:
    """Write all PWA assets to disk and return paths."""
    pwa = PocketPWA(output_dir)
    assets = pwa.generate_all()
    return {k: str(v) for k, v in assets.items()}