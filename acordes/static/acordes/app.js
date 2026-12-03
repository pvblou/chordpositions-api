(() => {
  'use strict';

  const API = '/api';
  const $ = (selector) => document.querySelector(selector);
  const $$ = (selector) => Array.from(document.querySelectorAll(selector));

  const state = {
    access: localStorage.getItem('cp_access') || '',
    refresh: localStorage.getItem('cp_refresh') || '',
    user: null,
    tab: 'explorar',
    google: null,
    googleReady: false,
    filtros: { search: '', instrumento: '', dificultad: '' },
    posturas: new Map(),
    instrumentos: [],
    acordes: [],
    colecciones: [],
  };

  const roleLabels = {
    admin: 'Administrador',
    profesor: 'Profesor',
    estudiante: 'Estudiante',
  };

  const difficultyClass = {
    principiante: 'badge-principiante',
    intermedio: 'badge-intermedio',
    avanzado: 'badge-avanzado',
  };

  function escapeHtml(value) {
    return String(value ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function unwrap(data) {
    if (Array.isArray(data)) return data;
    return data?.results || [];
  }

  function toast(message, type = '') {
    const box = $('#toast');
    box.textContent = message;
    box.className = `toast ${type}`.trim();
    box.classList.remove('hidden');
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => box.classList.add('hidden'), 3800);
  }

  function setBusy(button, busy, text = '') {
    if (!button) return;
    if (busy) {
      button.dataset.original = button.innerHTML;
      button.disabled = true;
      button.innerHTML = text || 'Procesando…';
    } else {
      button.disabled = false;
      if (button.dataset.original) button.innerHTML = button.dataset.original;
    }
  }

  async function refreshAccessToken() {
    if (!state.refresh) throw new Error('No hay refresh token.');
    const response = await fetch(`${API}/auth/refresh/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh: state.refresh }),
    });
    if (!response.ok) {
      clearSession();
      throw new Error('Tu sesión expiró. Vuelve a ingresar.');
    }
    const data = await response.json();
    state.access = data.access;
    if (data.refresh) state.refresh = data.refresh;
    localStorage.setItem('cp_access', state.access);
    localStorage.setItem('cp_refresh', state.refresh);
  }

  async function api(path, options = {}) {
    const { method = 'GET', body, auth = true, retry = true } = options;
    const headers = { 'Content-Type': 'application/json' };
    if (auth && state.access) headers.Authorization = `Bearer ${state.access}`;

    let response;
    try {
      response = await fetch(`${API}${path}`, {
        method,
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
      });
    } catch (error) {
      throw new Error('No se pudo conectar con el servidor.');
    }

    if (response.status === 401 && auth && retry && state.refresh) {
      await refreshAccessToken();
      return api(path, { ...options, retry: false });
    }

    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = data?.mensaje || data?.detail || `Error ${response.status}`;
      const error = new Error(message);
      error.payload = data;
      error.status = response.status;
      throw error;
    }
    return data;
  }

  function setSession(data) {
    state.access = data.access;
    state.refresh = data.refresh;
    state.user = data.usuario;
    localStorage.setItem('cp_access', state.access);
    localStorage.setItem('cp_refresh', state.refresh);
    enterApp();
  }

  function clearSession() {
    state.access = '';
    state.refresh = '';
    state.user = null;
    localStorage.removeItem('cp_access');
    localStorage.removeItem('cp_refresh');
    $('#app-view').classList.add('hidden');
    $('#login-view').classList.remove('hidden');
    closeModal();
  }

  function showApp() {
    $('#login-view').classList.add('hidden');
    $('#app-view').classList.remove('hidden');
  }

  function renderUser() {
    if (!state.user) return;
    const initial = (state.user.nombre || state.user.email || '?').trim().charAt(0).toUpperCase();
    $('#user-avatar').textContent = initial;
    $('#user-name').textContent = state.user.nombre || state.user.email;
    $('#user-role').textContent = roleLabels[state.user.rol] || state.user.rol;
    $$('.teacher-only').forEach((element) => {
      element.classList.toggle('hidden', !state.user.puede_crear_posturas);
    });
  }

  function enterApp() {
    showApp();
    renderUser();
    state.tab = 'explorar';
    loadInstrumentos().catch(() => {});
    loadResumen().catch(() => {});
    switchTab('explorar');
  }

  /* ---------------------------------------------------------------------- */
  /* Login y Google                                                          */
  /* ---------------------------------------------------------------------- */

  async function loadGoogleConfig() {
    try {
      const response = await fetch(`${API}/auth/google/config/`);
      state.google = await response.json();
      const label = $('#google-mode-label');
      if (label) {
        label.textContent = state.google.modo === 'real'
          ? 'Google OAuth real'
          : 'Google OAuth demo';
      }
      if (state.google.modo === 'real' && state.google.client_id) {
        await setupGoogleReal(state.google);
      } else {
        const googleButton = $('#google-login');
        if (googleButton && state.google.modo === 'real') {
          googleButton.title = 'Falta configurar GOOGLE_CLIENT_ID';
        }
      }
    } catch (error) {
      const label = $('#google-mode-label');
      if (label) label.textContent = 'Google no disponible';
    }
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      if (document.querySelector(`script[src="${src}"]`)) {
        resolve();
        return;
      }
      const script = document.createElement('script');
      script.src = src;
      script.async = true;
      script.defer = true;
      script.onload = resolve;
      script.onerror = () => reject(new Error('No se pudo cargar Google Identity Services.'));
      document.head.appendChild(script);
    });
  }

  async function setupGoogleReal(config) {
    try {
      await loadScript(config.script_url);
      if (!window.google?.accounts?.id) throw new Error('Google Identity Services no está disponible.');
      window.handleGoogleCredential = async (response) => {
        try {
          const data = await api('/auth/google/', {
            method: 'POST',
            body: { credential: response.credential },
            auth: false,
          });
          setSession(data);
          toast(`Bienvenido, ${data.usuario.nombre}.`, 'success');
        } catch (error) {
          toast(error.message, 'error');
        }
      };
      window.google.accounts.id.initialize({
        client_id: config.client_id,
        callback: window.handleGoogleCredential,
        ux_mode: 'popup',
      });
      const slot = $('#google-button');
      if (slot) {
        window.google.accounts.id.renderButton(slot, {
          theme: 'outline',
          size: 'large',
          shape: 'pill',
          text: 'continue_with',
          width: 330,
        });
      }
      state.googleReady = true;
    } catch (error) {
      toast(error.message, 'error');
    }
  }

  function openGoogleDemo() {
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">Google OAuth · modo demo</span>
      <h2>Elige una cuenta de Google</h2>
      <p class="muted">El modo demo simula la identidad de Google y emite un JWT real del backend. En producción, cambia <code>GOOGLE_MODO=real</code> y configura el Client ID.</p>
      <div class="stack" style="margin-top:1.2rem">
        <button class="btn btn-primary" data-google-demo="estudiante">Continuar como estudiante demo</button>
        <button class="btn btn-ghost" data-google-demo="profesor">Continuar como profesor demo</button>
      </div>
      <p class="form-help" style="margin-top:1rem">También puedes usar las cuentas demo con correo y contraseña.</p>
    `);
    $$('[data-google-demo]').forEach((button) => {
      button.addEventListener('click', async () => {
        setBusy(button, true, 'Conectando con Google…');
        try {
          const data = await api('/auth/google/demo/', {
            method: 'POST',
            body: { tipo: button.dataset.googleDemo },
            auth: false,
          });
          closeModal();
          setSession(data);
          toast(`Sesión iniciada con Google (${data.usuario.rol}).`, 'success');
        } catch (error) {
          toast(error.message, 'error');
          setBusy(button, false);
        }
      });
    });
  }

  async function loginWith(email, password) {
    const data = await api('/auth/login/', {
      method: 'POST',
      body: { email, password },
      auth: false,
    });
    setSession(data);
    toast(`Bienvenido, ${data.usuario.nombre}.`, 'success');
  }

  function bindLogin() {
    const loginForm = $('#login-form');
    const registerForm = $('#register-form');
    let registerMode = false;

    loginForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = loginForm.querySelector('button[type="submit"]');
      setBusy(button, true, 'Ingresando…');
      try {
        await loginWith($('#login-email').value.trim(), $('#login-password').value);
      } catch (error) {
        toast(error.message, 'error');
        setBusy(button, false);
      }
    });

    registerForm.addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = registerForm.querySelector('button[type="submit"]');
      setBusy(button, true, 'Creando cuenta…');
      const payload = {
        nombre: $('#register-name').value.trim(),
        email: $('#register-email').value.trim(),
        rol: $('#register-role').value,
        password: $('#register-password').value,
        password2: $('#register-password').value,
      };
      try {
        await api('/auth/registro/', { method: 'POST', body: payload, auth: false });
        toast('Cuenta creada. Iniciando sesión…', 'success');
        await loginWith(payload.email, payload.password);
      } catch (error) {
        toast(error.message, 'error');
        setBusy(button, false);
      }
    });

    $('#auth-toggle').addEventListener('click', () => {
      registerMode = !registerMode;
      loginForm.classList.toggle('hidden', registerMode);
      registerForm.classList.toggle('hidden', !registerMode);
      $('#auth-title').textContent = registerMode ? 'Crea tu cuenta' : 'Bienvenido de vuelta';
      $('#auth-subtitle').textContent = registerMode
        ? 'Regístrate como estudiante o profesor para comenzar.'
        : 'Ingresa para explorar el catálogo de posturas.';
      $('#auth-switch-text').textContent = registerMode ? '¿Ya tienes cuenta?' : '¿No tienes cuenta?';
      $('#auth-toggle').textContent = registerMode ? 'Inicia sesión' : 'Regístrate';
    });

    $$('.demo-account').forEach((button) => {
      button.addEventListener('click', async () => {
        setBusy(button, true, 'Entrando…');
        try {
          await loginWith(button.dataset.email, button.dataset.password);
        } catch (error) {
          toast(error.message, 'error');
          setBusy(button, false);
        }
      });
    });

    $('#google-login').addEventListener('click', () => {
      if (state.google?.modo === 'real') {
        if (!state.google.client_id) {
          toast('Falta configurar GOOGLE_CLIENT_ID en el servidor.', 'error');
        } else if (state.googleReady) {
          window.google.accounts.id.prompt();
        }
        return;
      }
      if (state.google?.demo_habilitado) {
        openGoogleDemo();
      } else {
        toast('El modo demo de Google está deshabilitado.', 'error');
      }
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Navegación principal                                                    */
  /* ---------------------------------------------------------------------- */

  function switchTab(tab) {
    state.tab = tab;
    $$('.nav-item').forEach((button) => {
      button.classList.toggle('active', button.dataset.tab === tab);
    });
    $('#explore-bar').classList.toggle('hidden', tab !== 'explorar');
    renderTab();
  }

  async function loadInstrumentos() {
    const data = await api('/instrumentos/?page_size=100');
    state.instrumentos = unwrap(data);
    const select = $('#instrument-filter');
    if (!select) return;
    const current = select.value;
    select.innerHTML = '<option value="">Todos los instrumentos</option>' +
      state.instrumentos.map((instrumento) =>
        `<option value="${instrumento.id}">${escapeHtml(instrumento.nombre)}</option>`
      ).join('');
    select.value = current;
  }

  async function loadResumen() {
    try {
      const data = await api('/resumen/');
      const cards = [
        [data.posturas_visibles, 'posturas'],
        [data.acordes, 'acordes'],
        [data.mis_favoritos, 'favoritos'],
        [data.compartidas_conmigo, 'compartidas'],
      ];
      $('#stats-grid').innerHTML = cards.map(([value, label]) =>
        `<div class="stat-card"><strong>${escapeHtml(value)}</strong><span>${label}</span></div>`
      ).join('');
    } catch (error) {
      // El resumen es complementario; no bloquea la vista principal.
    }
  }

  function loadingView(message = 'Cargando posturas…') {
    $('#content').innerHTML = `<div class="loading"><span class="spinner"></span><span>${escapeHtml(message)}</span></div>`;
  }

  function emptyState(title, text, action = '') {
    return `<div class="empty-state"><h3>${escapeHtml(title)}</h3><p>${escapeHtml(text)}</p>${action}</div>`;
  }

  function sectionHead(title, subtitle, action = '') {
    return `<div class="section-head"><div><h2>${escapeHtml(title)}</h2><p>${escapeHtml(subtitle)}</p></div>${action}</div>`;
  }

  async function renderTab() {
    if (!state.user) return;
    if (state.tab === 'explorar') return loadPosturas();
    if (state.tab === 'favoritos') return loadFavoritos();
    if (state.tab === 'colecciones') return loadColecciones();
    if (state.tab === 'canciones') return loadCanciones();
    if (state.tab === 'compartidos') return loadCompartidos();
    if (state.tab === 'crear') return loadCrear();
    if (state.tab === 'perfil') return loadPerfil();
    return loadPosturas();
  }

  /* ---------------------------------------------------------------------- */
  /* Posturas                                                                */
  /* ---------------------------------------------------------------------- */

  function posturaCard(postura, options = {}) {
    const favorite = options.favorite ?? postura.es_favorita;
    return `
      <article class="chord-card" data-postura-card="${postura.id}">
        <div class="chord-top">
          <span class="chord-name">${escapeHtml(postura.acorde_nombre)}</span>
          <span class="badge ${difficultyClass[postura.dificultad] || 'badge-neutral'}">${escapeHtml(postura.dificultad_display || postura.dificultad)}</span>
        </div>
        <div class="diagram">${postura.diagrama_svg}</div>
        <div class="card-body">
          <h3>${escapeHtml(postura.nombre)}</h3>
          <p>${escapeHtml(postura.instrumento_nombre)} · ${escapeHtml(postura.propietario_nombre || 'ChordPositions')}</p>
          <div class="card-actions">
            <button class="favorite-button ${favorite ? 'is-favorite' : ''}" data-action="favorite" data-id="${postura.id}" title="Favorito">${favorite ? '♥' : '♡'}</button>
            <button class="btn btn-ghost btn-small" data-action="detail" data-id="${postura.id}">Ver postura</button>
          </div>
        </div>
      </article>
    `;
  }

  async function loadPosturas() {
    loadingView();
    const params = new URLSearchParams({ page_size: '100' });
    if (state.filtros.search) params.set('search', state.filtros.search);
    if (state.filtros.instrumento) params.set('instrumento', state.filtros.instrumento);
    if (state.filtros.dificultad) params.set('dificultad', state.filtros.dificultad);
    try {
      const data = await api(`/posturas/?${params.toString()}`);
      const posturas = unwrap(data);
      posturas.forEach((postura) => state.posturas.set(postura.id, postura));
      if (!posturas.length) {
        $('#content').innerHTML = emptyState(
          'No encontramos posturas',
          'Prueba con otro acorde, instrumento o dificultad.',
        );
        return;
      }
      $('#content').innerHTML = `
        ${sectionHead('Explora las posturas', `${posturas.length} resultados con diagramas interactivos.`)}
        <div class="cards-grid">${posturas.map((postura) => posturaCard(postura)).join('')}</div>
      `;
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudo cargar el catálogo', error.message);
    }
  }

  async function loadFavoritos() {
    loadingView('Cargando tus favoritos…');
    try {
      const data = await api('/favoritos/?page_size=100');
      const favoritos = unwrap(data);
      const posturas = favoritos.map((favorito) => ({
        ...favorito.postura_detalle,
        es_favorita: true,
      }));
      posturas.forEach((postura) => state.posturas.set(postura.id, postura));
      if (!posturas.length) {
        $('#content').innerHTML = emptyState(
          'Todavía no tienes favoritos',
          'Pulsa el corazón de una postura para guardarla aquí.',
        );
        return;
      }
      $('#content').innerHTML = `
        ${sectionHead('Tus favoritos', `${posturas.length} posturas guardadas.`)}
        <div class="cards-grid">${posturas.map((postura) => posturaCard(postura, { favorite: true })).join('')}</div>
      `;
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudieron cargar los favoritos', error.message);
    }
  }

  async function toggleFavorite(id, button) {
    if (button) setBusy(button, true, '…');
    try {
      const result = await api('/favoritos/alternar/', {
        method: 'POST',
        body: { postura_id: Number(id) },
      });
      const cached = state.posturas.get(Number(id));
      if (cached) cached.es_favorita = result.favorito;
      toast(result.favorito ? 'Agregado a favoritos.' : 'Quitado de favoritos.', 'success');
      await loadResumen();
      if (state.tab === 'favoritos') {
        await loadFavoritos();
      } else {
        $$(`[data-action="favorite"][data-id="${id}"]`).forEach((element) => {
          element.classList.toggle('is-favorite', result.favorito);
          element.textContent = result.favorito ? '♥' : '♡';
        });
      }
      if (button) setBusy(button, false);
    } catch (error) {
      toast(error.message, 'error');
      if (button) setBusy(button, false);
    }
  }

  /* ---------------------------------------------------------------------- */
  /* Detalle de postura                                                      */
  /* ---------------------------------------------------------------------- */

  async function openPostura(id) {
    let postura = null;
    try {
      postura = await api(`/posturas/${id}/`);
      state.posturas.set(postura.id, postura);
    } catch (error) {
      postura = state.posturas.get(Number(id));
      if (!postura) {
        toast(error.message, 'error');
        return;
      }
    }
    const favorite = postura.es_favorita;
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">${escapeHtml(postura.instrumento_nombre)}</span>
      <h2>${escapeHtml(postura.acorde_nombre)} · ${escapeHtml(postura.nombre)}</h2>
      <p class="muted">${escapeHtml(postura.descripcion || 'Sin descripción adicional.')}</p>
      <div class="detail-meta">
        <span class="pill">${escapeHtml(postura.dificultad_display || postura.dificultad)}</span>
        <span class="pill">${postura.es_publica ? 'Pública' : 'Privada'}</span>
        <span class="pill">Creada por ${escapeHtml(postura.propietario_nombre || '—')}</span>
      </div>
      <div class="modal-diagram">${postura.diagrama_svg}</div>
      <div class="modal-actions">
        <button class="btn ${favorite ? 'btn-coral' : 'btn-amber'}" data-modal-action="favorite" data-id="${postura.id}">${favorite ? '♥ Quitar de favoritos' : '♡ Guardar en favoritos'}</button>
        <button class="btn btn-ghost" data-modal-action="add-collection" data-id="${postura.id}">＋ Agregar a colección</button>
        ${postura.puede_editar ? `<button class="btn btn-ghost" data-modal-action="share" data-id="${postura.id}">↗ Compartir</button>` : ''}
        ${postura.puede_editar ? `<button class="btn btn-danger" data-modal-action="delete" data-id="${postura.id}">Eliminar</button>` : ''}
      </div>
      <p class="form-help" style="margin-top:1rem">Trastes: ${escapeHtml((postura.trastes || []).join(' · '))} · Dedos: ${escapeHtml((postura.dedos || []).join(' · '))}</p>
    `);
    bindModalActions(postura);
  }

  function bindModalActions(postura) {
    $$('[data-modal-action]').forEach((button) => {
      button.addEventListener('click', async () => {
        const action = button.dataset.modalAction;
        if (action === 'favorite') {
          await toggleFavorite(postura.id, button);
          await openPostura(postura.id);
        }
        if (action === 'share') openShareForm(postura);
        if (action === 'add-collection') openAddToCollection(postura);
        if (action === 'delete') {
          if (!window.confirm(`¿Eliminar la postura "${postura.nombre}"?`)) return;
          setBusy(button, true, 'Eliminando…');
          try {
            await api(`/posturas/${postura.id}/`, { method: 'DELETE' });
            closeModal();
            toast('Postura eliminada.', 'success');
            await loadResumen();
            await loadPosturas();
          } catch (error) {
            toast(error.message, 'error');
            setBusy(button, false);
          }
        }
      });
    });
  }

  function openShareForm(postura) {
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">Django Guardian</span>
      <h2>Compartir “${escapeHtml(postura.nombre)}”</h2>
      <p class="muted">El usuario recibirá permiso de lectura por objeto. Si marcas la casilla, también podrá editarla.</p>
      <form class="modal-form" id="share-form">
        <div class="form-error" id="share-error"></div>
        <label>Correo del usuario
          <input type="email" id="share-email" placeholder="estudiante2@chordpos.cl" required>
        </label>
        <label class="inline-check"><input type="checkbox" id="share-edit"> Permitir edición</label>
        <button class="btn btn-primary" type="submit">Compartir postura</button>
      </form>
      <p class="form-help">También puedes revocar el acceso más adelante desde la API o el admin.</p>
    `);
    $('#share-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      const errorBox = $('#share-error');
      errorBox.textContent = '';
      setBusy(button, true, 'Compartiendo…');
      try {
        const result = await api(`/posturas/${postura.id}/compartir/`, {
          method: 'POST',
          body: {
            email: $('#share-email').value.trim(),
            puede_editar: $('#share-edit').checked,
          },
        });
        toast(result.mensaje, 'success');
        closeModal();
      } catch (error) {
        errorBox.textContent = error.message;
        setBusy(button, false);
      }
    });
  }

  async function openAddToCollection(postura) {
    try {
      const data = await api('/colecciones/?page_size=100');
      const colecciones = unwrap(data).filter((coleccion) => coleccion.puede_editar);
      if (!colecciones.length) {
        closeModal();
        openCollectionForm();
        toast('Primero crea una colección.', 'success');
        return;
      }
      renderModal(`
        <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
        <span class="eyebrow">Colecciones</span>
        <h2>Agregar a una colección</h2>
        <p class="muted">Elige dónde guardar “${escapeHtml(postura.nombre)}”.</p>
        <form class="modal-form" id="add-collection-form">
          <div class="form-error" id="add-collection-error"></div>
          <label>Colección
            <select id="collection-select">
              ${colecciones.map((coleccion) => `<option value="${coleccion.id}">${escapeHtml(coleccion.nombre)} (${coleccion.total_posturas})</option>`).join('')}
            </select>
          </label>
          <button class="btn btn-primary" type="submit">Agregar postura</button>
        </form>
      `);
      $('#add-collection-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const button = event.target.querySelector('button[type="submit"]');
        const errorBox = $('#add-collection-error');
        errorBox.textContent = '';
        setBusy(button, true, 'Agregando…');
        try {
          await api(`/colecciones/${$('#collection-select').value}/agregar-postura/`, {
            method: 'POST',
            body: { postura_id: postura.id },
          });
          toast('Postura agregada a la colección.', 'success');
          closeModal();
        } catch (error) {
          errorBox.textContent = error.message;
          setBusy(button, false);
        }
      });
    } catch (error) {
      toast(error.message, 'error');
    }
  }

  /* ---------------------------------------------------------------------- */
  /* Colecciones                                                             */
  /* ---------------------------------------------------------------------- */

  async function loadColecciones() {
    loadingView('Cargando colecciones…');
    try {
      const data = await api('/colecciones/?page_size=100');
      state.colecciones = unwrap(data);
      if (!state.colecciones.length) {
        $('#content').innerHTML = emptyState(
          'Aún no hay colecciones',
          'Crea una colección para agrupar posturas por clase, canción o nivel.',
          '<button class="btn btn-primary" data-action="collection-new">Crear colección</button>',
        );
        return;
      }
      $('#content').innerHTML = `
        ${sectionHead('Colecciones', 'Agrupa posturas y compártelas con permisos por objeto.', '<button class="btn btn-primary btn-small" data-action="collection-new">＋ Nueva colección</button>')}
        <div class="collection-grid">
          ${state.colecciones.map((coleccion) => `
            <article class="collection-card">
              <div class="collection-icon">♫</div>
              <h3>${escapeHtml(coleccion.nombre)}</h3>
              <p class="muted">${escapeHtml(coleccion.descripcion || 'Sin descripción.')}</p>
              <div class="collection-meta">
                <span class="pill">${coleccion.total_posturas} posturas</span>
                <span class="pill">${coleccion.es_publica ? 'Pública' : 'Privada'}</span>
                ${coleccion.puede_editar ? '<span class="pill">Tuya</span>' : '<span class="pill">Compartida</span>'}
              </div>
              <button class="btn btn-ghost btn-small" data-action="collection-open" data-id="${coleccion.id}">Abrir colección</button>
            </article>
          `).join('')}
        </div>
      `;
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudieron cargar las colecciones', error.message);
    }
  }

  async function openCollection(id) {
    try {
      const coleccion = await api(`/colecciones/${id}/`);
      renderModal(`
        <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
        <span class="eyebrow">Colección ${coleccion.es_publica ? 'pública' : 'privada'}</span>
        <h2>${escapeHtml(coleccion.nombre)}</h2>
        <p class="muted">${escapeHtml(coleccion.descripcion || 'Sin descripción.')} · ${coleccion.total_posturas} posturas · ${escapeHtml(coleccion.propietario_nombre)}</p>
        <div class="collection-postures">
          ${coleccion.posturas.length ? coleccion.posturas.map((postura) => `
            <div class="collection-posture">
              <div class="mini-diagram">${postura.diagrama_svg}</div>
              <div class="mini-info">
                <strong>${escapeHtml(postura.acorde_nombre)} · ${escapeHtml(postura.nombre)}</strong>
                <small>${escapeHtml(postura.instrumento_nombre)} · ${escapeHtml(postura.dificultad_display)}</small>
              </div>
              ${coleccion.puede_editar ? `<button class="icon-button" data-remove-postura="${postura.id}" title="Quitar">−</button>` : ''}
            </div>
          `).join('') : '<p class="muted">Esta colección todavía no tiene posturas.</p>'}
        </div>
        ${coleccion.puede_editar ? `<div class="modal-actions"><button class="btn btn-ghost" data-action="share-collection" data-id="${coleccion.id}" data-email="">↗ Compartir colección</button></div>` : ''}
      `);
      $$('[data-remove-postura]').forEach((button) => {
        button.addEventListener('click', async () => {
          try {
            await api(`/colecciones/${coleccion.id}/quitar-postura/`, {
              method: 'POST',
              body: { postura_id: Number(button.dataset.removePostura) },
            });
            toast('Postura quitada de la colección.', 'success');
            await openCollection(coleccion.id);
            await loadResumen();
          } catch (error) {
            toast(error.message, 'error');
          }
        });
      });
      const shareButton = $('[data-action="share-collection"]');
      if (shareButton) {
        shareButton.addEventListener('click', () => openShareCollectionForm(coleccion));
      }
    } catch (error) {
      toast(error.message, 'error');
    }
  }

  function openCollectionForm() {
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">Nueva colección</span>
      <h2>Agrupa tus posturas</h2>
      <p class="muted">Puedes mantenerla privada o compartirla después con Guardian.</p>
      <form class="modal-form" id="collection-form">
        <div class="form-error" id="collection-error"></div>
        <label>Nombre
          <input type="text" id="collection-name" placeholder="Rutina de verano" required maxlength="120">
        </label>
        <label>Descripción
          <textarea id="collection-description" placeholder="¿Para qué usarás esta colección?"></textarea>
        </label>
        <label class="inline-check"><input type="checkbox" id="collection-public"> Hacerla pública</label>
        <button class="btn btn-primary" type="submit">Crear colección</button>
      </form>
    `);
    $('#collection-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      const errorBox = $('#collection-error');
      errorBox.textContent = '';
      setBusy(button, true, 'Creando…');
      try {
        await api('/colecciones/', {
          method: 'POST',
          body: {
            nombre: $('#collection-name').value.trim(),
            descripcion: $('#collection-description').value.trim(),
            es_publica: $('#collection-public').checked,
          },
        });
        toast('Colección creada.', 'success');
        closeModal();
        await loadColecciones();
        await loadResumen();
      } catch (error) {
        errorBox.textContent = error.message;
        setBusy(button, false);
      }
    });
  }

  function openShareCollectionForm(coleccion) {
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">Django Guardian</span>
      <h2>Compartir “${escapeHtml(coleccion.nombre)}”</h2>
      <form class="modal-form" id="share-collection-form">
        <div class="form-error" id="share-collection-error"></div>
        <label>Correo del usuario
          <input type="email" id="share-collection-email" placeholder="estudiante2@chordpos.cl" required>
        </label>
        <label class="inline-check"><input type="checkbox" id="share-collection-edit"> Permitir edición</label>
        <button class="btn btn-primary" type="submit">Compartir colección</button>
      </form>
    `);
    $('#share-collection-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      const errorBox = $('#share-collection-error');
      errorBox.textContent = '';
      setBusy(button, true, 'Compartiendo…');
      try {
        const result = await api(`/colecciones/${coleccion.id}/compartir/`, {
          method: 'POST',
          body: {
            email: $('#share-collection-email').value.trim(),
            puede_editar: $('#share-collection-edit').checked,
          },
        });
        toast(result.mensaje, 'success');
        closeModal();
      } catch (error) {
        errorBox.textContent = error.message;
        setBusy(button, false);
      }
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Canciones                                                               */
  /* ---------------------------------------------------------------------- */

  async function loadCanciones() {
    loadingView('Cargando canciones…');
    try {
      const data = await api('/canciones/?page_size=100');
      const canciones = unwrap(data);
      if (!canciones.length) {
        $('#content').innerHTML = emptyState(
          'Aún no hay canciones',
          'Agrega una progresión para practicar con las posturas del catálogo.',
          '<button class="btn btn-primary" data-action="song-new">Crear canción</button>',
        );
        return;
      }
      $('#content').innerHTML = `
        ${sectionHead('Canciones y progresiones', 'Practica con secuencias de acordes reales.', '<button class="btn btn-primary btn-small" data-action="song-new">＋ Nueva canción</button>')}
        <div class="song-grid">
          ${canciones.map((cancion) => `
            <article class="song-card">
              <h3>${escapeHtml(cancion.titulo)}</h3>
              <p class="artist">${escapeHtml(cancion.artista || 'Anónimo')} · ${escapeHtml(cancion.genero || 'Sin género')} · ${cancion.bpm} BPM</p>
              <div class="progression">
                ${cancion.progresion.map((acorde, index) => `${index ? '<span class="progression-arrow">→</span>' : ''}<span class="chord-chip">${escapeHtml(acorde)}</span>`).join('')}
              </div>
              <p class="muted" style="margin-top:.8rem;font-size:.75rem">${escapeHtml(cancion.descripcion || '')}</p>
            </article>
          `).join('')}
        </div>
      `;
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudieron cargar las canciones', error.message);
    }
  }

  function openSongForm() {
    renderModal(`
      <button class="modal-close" data-modal-close aria-label="Cerrar">×</button>
      <span class="eyebrow">Nueva canción</span>
      <h2>Guarda una progresión</h2>
      <form class="modal-form" id="song-form">
        <div class="form-error" id="song-error"></div>
        <label>Título
          <input type="text" id="song-title" placeholder="Mi canción" required maxlength="150">
        </label>
        <label>Artista
          <input type="text" id="song-artist" placeholder="Tradicional">
        </label>
        <label>Progresión (separada por comas)
          <input type="text" id="song-progression" placeholder="C, G, Am, F" required>
        </label>
        <label>BPM
          <input type="number" id="song-bpm" value="90" min="30" max="300" required>
        </label>
        <label class="inline-check"><input type="checkbox" id="song-public" checked> Pública</label>
        <button class="btn btn-primary" type="submit">Crear canción</button>
      </form>
    `);
    $('#song-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      const errorBox = $('#song-error');
      errorBox.textContent = '';
      setBusy(button, true, 'Guardando…');
      try {
        const progresion = $('#song-progression').value
          .split(',')
          .map((acorde) => acorde.trim())
          .filter(Boolean);
        if (!progresion.length) throw new Error('Agrega al menos un acorde.');
        await api('/canciones/', {
          method: 'POST',
          body: {
            titulo: $('#song-title').value.trim(),
            artista: $('#song-artist').value.trim(),
            progresion,
            bpm: Number($('#song-bpm').value),
            es_publica: $('#song-public').checked,
          },
        });
        toast('Canción creada.', 'success');
        closeModal();
        await loadCanciones();
      } catch (error) {
        errorBox.textContent = error.message;
        setBusy(button, false);
      }
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Compartidos                                                             */
  /* ---------------------------------------------------------------------- */

  async function loadCompartidos() {
    loadingView('Cargando contenido compartido…');
    try {
      const [posturasData, coleccionesData] = await Promise.all([
        api('/posturas/compartidos-conmigo/?page_size=100'),
        api('/colecciones/compartidas-conmigo/?page_size=100'),
      ]);
      const posturas = unwrap(posturasData);
      const colecciones = unwrap(coleccionesData);
      posturas.forEach((postura) => state.posturas.set(postura.id, postura));
      let html = sectionHead('Compartido conmigo', 'Contenido privado que otros usuarios compartieron contigo mediante Guardian.');
      if (!posturas.length && !colecciones.length) {
        html += emptyState('Nada compartido todavía', 'Cuando un profesor comparta una postura o colección, aparecerá aquí.');
      } else {
        if (posturas.length) {
          html += `<div class="shared-section"><h3>Posturas</h3><div class="cards-grid">${posturas.map((postura) => posturaCard(postura)).join('')}</div></div>`;
        }
        if (colecciones.length) {
          html += `<div class="shared-section"><h3>Colecciones</h3><div class="collection-grid">${colecciones.map((coleccion) => `
            <article class="collection-card">
              <div class="collection-icon">♫</div>
              <h3>${escapeHtml(coleccion.nombre)}</h3>
              <p class="muted">${escapeHtml(coleccion.descripcion || 'Sin descripción.')}</p>
              <div class="collection-meta"><span class="pill">${coleccion.total_posturas} posturas</span><span class="pill">${escapeHtml(coleccion.propietario_nombre)}</span></div>
              <button class="btn btn-ghost btn-small" data-action="collection-open" data-id="${coleccion.id}">Abrir colección</button>
            </article>
          `).join('')}</div></div>`;
        }
      }
      $('#content').innerHTML = html;
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudo cargar el contenido compartido', error.message);
    }
  }

  /* ---------------------------------------------------------------------- */
  /* Crear postura                                                           */
  /* ---------------------------------------------------------------------- */

  async function loadCrear() {
    if (!state.user?.puede_crear_posturas) {
      $('#content').innerHTML = emptyState('Solo profesores y administradores', 'Tu rol actual no puede crear posturas.');
      return;
    }
    loadingView('Preparando el formulario…');
    try {
      if (!state.instrumentos.length) await loadInstrumentos();
      if (!state.acordes.length) {
        const data = await api('/acordes/?page_size=100');
        state.acordes = unwrap(data);
      }
      $('#content').innerHTML = `
        ${sectionHead('Crear una postura', 'Agrega una digitación nueva al catálogo. Los diagramas se generan automáticamente.')}
        <div class="panel">
          <form id="postura-form">
            <div class="form-error" id="postura-error"></div>
            <div class="form-grid">
              <label>Acorde
                <select id="postura-acorde" required>
                  <option value="">Selecciona un acorde</option>
                  ${state.acordes.map((acorde) => `<option value="${acorde.id}">${escapeHtml(acorde.nombre)} · ${escapeHtml(acorde.calidad_display)}</option>`).join('')}
                </select>
              </label>
              <label>Instrumento
                <select id="postura-instrumento" required>
                  <option value="">Selecciona un instrumento</option>
                  ${state.instrumentos.map((instrumento) => `<option value="${instrumento.id}" data-cuerdas="${instrumento.cuerdas}">${escapeHtml(instrumento.nombre)} (${instrumento.cuerdas} cuerdas)</option>`).join('')}
                </select>
              </label>
              <label class="span-2">Nombre de la postura
                <input type="text" id="postura-nombre" placeholder="Do mayor con cejilla en 3" required maxlength="120">
              </label>
              <label class="span-2">Descripción
                <textarea id="postura-descripcion" placeholder="Indicaciones de digitación, uso o nivel."></textarea>
              </label>
              <label>Dificultad
                <select id="postura-dificultad">
                  <option value="principiante">Principiante</option>
                  <option value="intermedio">Intermedio</option>
                  <option value="avanzado">Avanzado</option>
                </select>
              </label>
              <label>Posición (traste base)
                <input type="number" id="postura-posicion" value="1" min="1" max="24" required>
              </label>
              <label class="span-2">Trastes
                <input type="text" id="postura-trastes" placeholder="-1, 3, 2, 0, 1, 0" required>
                <span class="form-help">De la cuerda más grave a la más aguda. Usa -1 para apagada y 0 para al aire.</span>
              </label>
              <label class="span-2">Dedos
                <input type="text" id="postura-dedos" placeholder="0, 3, 2, 0, 1, 0" required>
                <span class="form-help">0 sin dedo, 1 índice, 2 medio, 3 anular, 4 meñique.</span>
              </label>
              <label>Cejilla (traste, 0 = sin cejilla)
                <input type="number" id="postura-cejilla" value="0" min="0" max="24">
              </label>
              <label>¿Pública?
                <select id="postura-publica"><option value="true">Sí, visible para todos</option><option value="false">No, solo yo</option></select>
              </label>
              <label>Cejilla desde cuerda
                <input type="number" id="postura-cejilla-desde" min="1" max="12" placeholder="2">
              </label>
              <label>Cejilla hasta cuerda
                <input type="number" id="postura-cejilla-hasta" min="1" max="12" placeholder="6">
              </label>
            </div>
            <div class="form-actions">
              <button class="btn btn-ghost" type="button" id="postura-cancel">Cancelar</button>
              <button class="btn btn-primary" type="submit">Crear postura</button>
            </div>
          </form>
        </div>
      `;
      $('#postura-cancel').addEventListener('click', () => switchTab('explorar'));
      $('#postura-form').addEventListener('submit', crearPostura);
    } catch (error) {
      $('#content').innerHTML = emptyState('No se pudo preparar el formulario', error.message);
    }
  }

  async function crearPostura(event) {
    event.preventDefault();
    const button = event.target.querySelector('button[type="submit"]');
    const errorBox = $('#postura-error');
    errorBox.textContent = '';
    setBusy(button, true, 'Creando…');
    try {
      const acorde = Number($('#postura-acorde').value);
      const instrumento = Number($('#postura-instrumento').value);
      const cuerdas = Number($('#postura-instrumento').selectedOptions[0].dataset.cuerdas || 0);
      const trastes = $('#postura-trastes').value.split(',').map((value) => Number(value.trim()));
      const dedos = $('#postura-dedos').value.split(',').map((value) => Number(value.trim()));
      if (trastes.length !== cuerdas) throw new Error(`Debes indicar ${cuerdas} trastes, uno por cuerda.`);
      if (dedos.length !== cuerdas) throw new Error(`Debes indicar ${cuerdas} dedos, uno por cuerda.`);
      if (trastes.some((value) => !Number.isInteger(value))) throw new Error('Los trastes deben ser números enteros.');
      if (dedos.some((value) => !Number.isInteger(value))) throw new Error('Los dedos deben ser números enteros.');
      const cejilla = Number($('#postura-cejilla').value || 0);
      const payload = {
        acorde,
        instrumento,
        nombre: $('#postura-nombre').value.trim(),
        descripcion: $('#postura-descripcion').value.trim(),
        dificultad: $('#postura-dificultad').value,
        posicion: Number($('#postura-posicion').value || 1),
        trastes,
        dedos,
        cejilla,
        cejilla_desde: cejilla ? Number($('#postura-cejilla-desde').value || 1) : null,
        cejilla_hasta: cejilla ? Number($('#postura-cejilla-hasta').value || cuerdas) : null,
        es_publica: $('#postura-publica').value === 'true',
      };
      const postura = await api('/posturas/', { method: 'POST', body: payload });
      toast('Postura creada. Ya aparece en el catálogo.', 'success');
      state.posturas.set(postura.id, postura);
      await loadResumen();
      switchTab('explorar');
    } catch (error) {
      errorBox.textContent = error.message;
      setBusy(button, false);
    }
  }

  /* ---------------------------------------------------------------------- */
  /* Perfil                                                                  */
  /* ---------------------------------------------------------------------- */

  async function loadPerfil() {
    if (!state.user) return;
    const u = state.user;
    $('#content').innerHTML = `
      ${sectionHead('Mi perfil', 'Datos de la cuenta y seguridad.')}
      <div class="profile-grid">
        <div class="profile-card">
          <div class="profile-avatar">${escapeHtml((u.nombre || '?').charAt(0).toUpperCase())}</div>
          <h3>${escapeHtml(u.nombre)}</h3>
          <p class="muted">${escapeHtml(u.email)}</p>
          <div class="kv">
            <div class="kv-row"><span>Rol</span><span>${escapeHtml(roleLabels[u.rol] || u.rol)}</span></div>
            <div class="kv-row"><span>Proveedor</span><span>${escapeHtml(u.proveedor_auth)}</span></div>
            <div class="kv-row"><span>Puede crear posturas</span><span>${u.puede_crear_posturas ? 'Sí' : 'No'}</span></div>
            <div class="kv-row"><span>Miembro desde</span><span>${escapeHtml(new Date(u.fecha_registro).toLocaleDateString('es-CL'))}</span></div>
          </div>
        </div>
        <div class="profile-card">
          <h3>Cambiar contraseña</h3>
          <p class="muted">Al cambiarla se invalidan todos los refresh tokens.</p>
          <form id="password-form" class="modal-form">
            <div class="form-error" id="password-error"></div>
            <label>Contraseña actual
              <input type="password" id="password-actual" required autocomplete="current-password">
            </label>
            <label>Nueva contraseña
              <input type="password" id="password-nuevo" minlength="8" required autocomplete="new-password">
            </label>
            <label>Repetir nueva contraseña
              <input type="password" id="password-nuevo2" minlength="8" required autocomplete="new-password">
            </label>
            <button class="btn btn-primary" type="submit">Actualizar contraseña</button>
          </form>
        </div>
      </div>
    `;
    $('#password-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const button = event.target.querySelector('button[type="submit"]');
      const errorBox = $('#password-error');
      errorBox.textContent = '';
      setBusy(button, true, 'Actualizando…');
      try {
        await api('/auth/cambiar-password/', {
          method: 'POST',
          body: {
            password_actual: $('#password-actual').value,
            password_nuevo: $('#password-nuevo').value,
            password_nuevo2: $('#password-nuevo2').value,
          },
        });
        toast('Contraseña actualizada. Inicia sesión nuevamente.', 'success');
        clearSession();
      } catch (error) {
        errorBox.textContent = error.message;
        setBusy(button, false);
      }
    });
  }

  /* ---------------------------------------------------------------------- */
  /* Modales y eventos                                                       */
  /* ---------------------------------------------------------------------- */

  function renderModal(html) {
    $('#modal-root').innerHTML = `<div class="modal-backdrop"><div class="modal" role="dialog" aria-modal="true">${html}</div></div>`;
  }

  function closeModal() {
    $('#modal-root').innerHTML = '';
  }

  function bindAppEvents() {
    $$('.nav-item').forEach((button) => {
      button.addEventListener('click', () => switchTab(button.dataset.tab));
    });

    $('#logout-button').addEventListener('click', async () => {
      try {
        if (state.refresh) {
          await api('/auth/logout/', {
            method: 'POST',
            body: { refresh: state.refresh },
          });
        }
      } catch (error) {
        // La sesión local se cierra igual.
      }
      clearSession();
      toast('Sesión cerrada.', 'success');
    });

    $('#profile-button').addEventListener('click', () => switchTab('perfil'));

    let searchTimer;
    $('#search-input').addEventListener('input', (event) => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        state.filtros.search = event.target.value.trim();
        loadPosturas();
      }, 280);
    });
    $('#instrument-filter').addEventListener('change', (event) => {
      state.filtros.instrumento = event.target.value;
      loadPosturas();
    });
    $('#difficulty-filter').addEventListener('change', (event) => {
      state.filtros.dificultad = event.target.value;
      loadPosturas();
    });
    $('#clear-filters').addEventListener('click', () => {
      state.filtros = { search: '', instrumento: '', dificultad: '' };
      $('#search-input').value = '';
      $('#instrument-filter').value = '';
      $('#difficulty-filter').value = '';
      loadPosturas();
    });

    $('#content').addEventListener('click', (event) => {
      const target = event.target.closest('[data-action]');
      if (!target) return;
      const action = target.dataset.action;
      if (action === 'favorite') toggleFavorite(target.dataset.id, target);
      if (action === 'detail') openPostura(target.dataset.id);
      if (action === 'collection-open') openCollection(target.dataset.id);
      if (action === 'collection-new') openCollectionForm();
      if (action === 'song-new') openSongForm();
    });

    $('#modal-root').addEventListener('click', (event) => {
      if (event.target.matches('[data-modal-close]') || event.target.classList.contains('modal-backdrop')) {
        closeModal();
      }
    });

    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') closeModal();
    });

    $('[data-action="home"]')?.addEventListener('click', (event) => {
      event.preventDefault();
      switchTab('explorar');
    });
  }

  async function init() {
    bindLogin();
    bindAppEvents();
    await loadGoogleConfig();
    if (state.access) {
      try {
        state.user = await api('/auth/me/');
        enterApp();
      } catch (error) {
        clearSession();
      }
    } else {
      clearSession();
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
