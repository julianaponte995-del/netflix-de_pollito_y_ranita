import { SERIES_CONFIG, EPISODES, UPCOMING_EPISODES } from '../data/catalog.js';
import { getProfileAvatarSvg, ICONS } from './avatars.js';
import { mountVideoPlayer } from './player.js';
import {
  getSavedProfileId,
  setSavedProfileId,
  loadWatchProgress,
  saveEpisodeProgress,
  loadReminders,
  toggleReminder,
} from './storage.js';

const appRoot = document.getElementById('app');

const state = {
  activeProfile: null,
  pendingProfile: null,
  pinError: '',
  infoModalOpen: false,
  activePlayerCleanup: null,
  progressMap: {},
  remindersMap: {},
};

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function getResumeEpisode() {
  for (const ep of EPISODES) {
    const entry = state.progressMap[ep.id];
    if (entry && !entry.completed && entry.currentTime > 0) {
      return ep;
    }
  }
  return EPISODES[0];
}

function selectProfile(profile) {
  if (SERIES_CONFIG.pin.enabled) {
    state.pendingProfile = profile;
    state.pinError = '';
    render();
    const input = document.getElementById('pin-input');
    if (input) input.focus();
    return;
  }
  enterProfile(profile);
}

function enterProfile(profile) {
  state.activeProfile = profile;
  state.pendingProfile = null;
  state.pinError = '';
  setSavedProfileId(profile.id);
  state.progressMap = loadWatchProgress(profile.id);
  state.remindersMap = loadReminders(profile.id);
  render();
  window.scrollTo({ top: 0, behavior: 'instant' });
}

function openEpisode(episode) {
  if (state.activePlayerCleanup) {
    state.activePlayerCleanup();
    state.activePlayerCleanup = null;
  }

  const currentIndex = EPISODES.findIndex((item) => item.id === episode.id);
  const nextEpisode =
    currentIndex >= 0 && currentIndex + 1 < EPISODES.length ? EPISODES[currentIndex + 1] : null;
  const saved = state.progressMap[episode.id];

  state.activePlayerCleanup = mountVideoPlayer({
    container: document.body,
    seriesTitle: SERIES_CONFIG.title,
    episode,
    nextEpisode,
    initialTime: saved ? saved.currentTime : 0,
    onProgress: (epId, currentTime, duration) => {
      if (!state.activeProfile) return;
      saveEpisodeProgress(state.activeProfile.id, epId, currentTime, duration);
      state.progressMap = loadWatchProgress(state.activeProfile.id);
    },
    onClose: () => {
      state.activePlayerCleanup = null;
      render();
    },
    onNextEpisode: (nextEp) => {
      state.activePlayerCleanup = null;
      openEpisode(nextEp);
    },
  });
}

function renderProfileGate() {
  const cardsHtml = SERIES_CONFIG.profiles
    .map(
      (profile) => `
      <button type="button" class="profile-card" data-profile-id="${escapeHtml(profile.id)}">
        <div class="profile-card__avatar">${getProfileAvatarSvg(profile.id)}</div>
        <span class="profile-card__name">${escapeHtml(profile.name)}</span>
      </button>
    `
    )
    .join('');

  const pinModalHtml = state.pendingProfile
    ? `
      <div class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="pin-title">
        <form class="pin-dialog fade-in" id="pin-form">
          <button type="button" class="modal-close-btn" id="pin-cancel" aria-label="Cerrar">
            ${ICONS.x}
          </button>
          <div class="pin-dialog__icon">${ICONS.lock}</div>
          <h2 class="pin-dialog__title" id="pin-title">
            Perfil de ${escapeHtml(state.pendingProfile.name)}
          </h2>
          <p class="pin-dialog__hint">
            Ingresa el PIN para continuar (${escapeHtml(SERIES_CONFIG.pin.hint)})
          </p>
          <input
            id="pin-input"
            class="pin-input ${state.pinError ? 'shake' : ''}"
            type="password"
            inputmode="numeric"
            maxlength="8"
            autocomplete="off"
            placeholder="••••"
            required
          />
          <div class="pin-error">${escapeHtml(state.pinError)}</div>
          <button type="submit" class="pin-submit-btn">Entrar</button>
        </form>
      </div>
    `
    : '';

  appRoot.innerHTML = `
    <main class="profile-gate fade-in">
      <div class="profile-gate__brand">
        <span class="brand-n">N</span>
        <span class="brand-wordmark">${escapeHtml(SERIES_CONFIG.title.toUpperCase())}</span>
      </div>
      <h1 class="profile-gate__title">¿Quién está viendo?</h1>
      <p class="profile-gate__subtitle">Elige tu perfil para ver nuestra historia</p>
      <div class="profile-grid">${cardsHtml}</div>
    </main>
    ${pinModalHtml}
  `;

  appRoot.querySelectorAll('[data-profile-id]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const profile = SERIES_CONFIG.profiles.find((p) => p.id === btn.dataset.profileId);
      if (profile) selectProfile(profile);
    });
  });

  if (state.pendingProfile) {
    const pinForm = document.getElementById('pin-form');
    const pinCancel = document.getElementById('pin-cancel');
    const pinInput = document.getElementById('pin-input');

    pinCancel?.addEventListener('click', () => {
      state.pendingProfile = null;
      state.pinError = '';
      render();
    });

    pinForm?.addEventListener('submit', (event) => {
      event.preventDefault();
      const entered = (pinInput?.value || '').trim();
      if (entered === SERIES_CONFIG.pin.code) {
        enterProfile(state.pendingProfile);
      } else {
        state.pinError = 'PIN incorrecto. Inténtalo de nuevo.';
        render();
        const nextInput = document.getElementById('pin-input');
        if (nextInput) nextInput.focus();
      }
    });
  }
}

function renderEpisodeRow(ep) {
  const progress = state.progressMap[ep.id];
  const progressPct =
    progress && progress.duration > 0
      ? Math.min(100, Math.round((progress.currentTime / progress.duration) * 100))
      : 0;

  const thumbnailContent = ep.thumbnailUrl
    ? `<img class="episode-thumb__img" src="${escapeHtml(ep.thumbnailUrl)}" alt="${escapeHtml(ep.title)}" loading="lazy" />`
    : `
      <div class="episode-thumb__poster" style="background: ${escapeHtml(ep.accentGradient)}">
        <span class="episode-thumb__year">${ep.year}</span>
        <span class="episode-thumb__tag">Capítulo ${ep.number}</span>
      </div>
    `;

  const statusChip = ep.videoUrl
    ? `<span class="status-chip is-ready">Disponible</span>`
    : `<span class="status-chip">En preparación</span>`;

  return `
    <button type="button" class="episode-row" data-episode-id="${escapeHtml(ep.id)}">
      <div class="episode-row__number">${ep.number}</div>
      <div class="episode-thumb">
        ${thumbnailContent}
        <div class="episode-thumb__overlay">
          <span class="play-circle">${ICONS.play}</span>
        </div>
        ${
          progressPct > 0
            ? `<div class="episode-progress"><div class="episode-progress__bar" style="width:${progressPct}%"></div></div>`
            : ''
        }
      </div>
      <div class="episode-info">
        <div class="episode-info__top">
          <h3 class="episode-info__title">${escapeHtml(ep.title)}</h3>
          <span class="episode-info__duration">${escapeHtml(ep.duration)}</span>
        </div>
        <p class="episode-info__synopsis">${escapeHtml(ep.synopsis)}</p>
        <div class="episode-info__meta">
          <span class="song-chip">
            ${ICONS.music}
            <span>${escapeHtml(ep.songTitle)}${ep.songArtist ? ` · ${escapeHtml(ep.songArtist)}` : ''}</span>
          </span>
          ${statusChip}
        </div>
      </div>
    </button>
  `;
}

function renderUpcomingCard(item) {
  const isReminded = Boolean(state.remindersMap[item.id]);
  return `
    <article class="upcoming-card">
      <div class="upcoming-card__poster">
        <div class="upcoming-card__year">${item.year}</div>
        <div class="upcoming-card__label">${escapeHtml(item.releaseLabel)}</div>
      </div>
      <div class="upcoming-card__body">
        <span class="meta-pill">PRÓXIMAMENTE</span>
        <h3>${escapeHtml(item.title)}</h3>
        <p>${escapeHtml(item.synopsis)}</p>
        <button
          type="button"
          class="btn btn--outline ${isReminded ? 'is-active' : ''}"
          data-reminder-id="${escapeHtml(item.id)}"
        >
          ${isReminded ? ICONS.check : ICONS.bell}
          <span>${isReminded ? 'Recordatorio activado' : 'Recordarme'}</span>
        </button>
      </div>
    </article>
  `;
}

function renderInfoModal() {
  if (!state.infoModalOpen) return '';
  return `
    <div class="modal-backdrop" id="info-backdrop" role="dialog" aria-modal="true" aria-labelledby="info-title">
      <div class="info-dialog fade-in">
        <button type="button" class="modal-close-btn" id="info-close" aria-label="Cerrar">
          ${ICONS.x}
        </button>
        <div class="info-dialog__hero">
          <div class="hero__badge">
            <span class="brand-n">N</span>
            <span>${escapeHtml(SERIES_CONFIG.badge)}</span>
          </div>
          <h2 class="info-dialog__title" id="info-title">${escapeHtml(SERIES_CONFIG.title)}</h2>
          <div class="hero__meta">
            <span class="meta-match">${escapeHtml(SERIES_CONFIG.matchText)}</span>
            <span>${escapeHtml(SERIES_CONFIG.yearsSpan)}</span>
            <span class="meta-pill">${escapeHtml(SERIES_CONFIG.maturityRating)}</span>
            <span>${escapeHtml(SERIES_CONFIG.seasonsLabel)}</span>
          </div>
        </div>
        <div class="info-dialog__body">
          <p class="hero__synopsis" style="margin:0">${escapeHtml(SERIES_CONFIG.synopsis)}</p>
          <div class="info-dialog__details">
            <div>
              <span class="info-label">Protagonistas: </span>
              <span>${escapeHtml(SERIES_CONFIG.cast.join(', '))}</span>
            </div>
            <div>
              <span class="info-label">Géneros: </span>
              <span>${escapeHtml(SERIES_CONFIG.genres.join(' · '))}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}

function renderBrowseView() {
  const resumeEp = getResumeEpisode();
  const hasStartedResume = Boolean(
    state.progressMap[resumeEp.id] && state.progressMap[resumeEp.id].currentTime > 0
  );

  const heroBgImg = SERIES_CONFIG.heroImageUrl
    ? `<img class="hero__poster-bg" src="${escapeHtml(SERIES_CONFIG.heroImageUrl)}" alt="" />`
    : '';

  const soundtrackCards = EPISODES.map(
    (ep) => `
    <button type="button" class="soundtrack-card" data-episode-id="${escapeHtml(ep.id)}">
      <div class="soundtrack-card__year">${ep.year}</div>
      <div class="soundtrack-card__song">${escapeHtml(ep.songTitle)}</div>
      <div class="soundtrack-card__artist">${escapeHtml(ep.songArtist || `Capítulo ${ep.number}`)}</div>
    </button>
  `
  ).join('');

  appRoot.innerHTML = `
    <header class="navbar" id="main-navbar">
      <div class="navbar__left">
        <a href="#inicio" class="navbar__brand">
          <span class="brand-n">N</span>
          <span class="brand-wordmark">${escapeHtml(SERIES_CONFIG.title.toUpperCase())}</span>
        </a>
        <nav class="navbar__links" aria-label="Navegación principal">
          <a href="#inicio" class="navbar__link">Inicio</a>
          <a href="#capitulos" class="navbar__link">Capítulos</a>
          <a href="#proximamente" class="navbar__link">Próximamente</a>
          <a href="#banda-sonora" class="navbar__link">Banda sonora</a>
        </nav>
      </div>
      <button type="button" class="navbar__profile-btn" id="switch-profile-btn" title="Cambiar perfil">
        <span class="navbar__avatar">${getProfileAvatarSvg(state.activeProfile.id)}</span>
        <span class="navbar__profile-name">${escapeHtml(state.activeProfile.name)}</span>
        <span class="navbar__switch-label">· Cambiar</span>
      </button>
    </header>

    <section class="hero" id="inicio">
      <div class="hero__backdrop">${heroBgImg}</div>
      <div class="hero__content fade-in">
        <div class="hero__badge">
          <span class="brand-n">N</span>
          <span>${escapeHtml(SERIES_CONFIG.badge)}</span>
        </div>
        <h1 class="hero__title">${escapeHtml(SERIES_CONFIG.title)}</h1>
        <div class="hero__meta">
          <span class="meta-match">${escapeHtml(SERIES_CONFIG.matchText)}</span>
          <span>${escapeHtml(SERIES_CONFIG.yearsSpan)}</span>
          <span class="meta-pill">${escapeHtml(SERIES_CONFIG.maturityRating)}</span>
          <span>${EPISODES.length} capítulos</span>
        </div>
        <p class="hero__synopsis">${escapeHtml(SERIES_CONFIG.synopsis)}</p>
        <div class="hero__actions">
          <button type="button" class="btn btn--primary" id="hero-play-btn">
            ${ICONS.play}
            <span>${hasStartedResume ? `Continuar Cap. ${resumeEp.number}` : 'Reproducir'}</span>
          </button>
          <button type="button" class="btn btn--secondary" id="hero-info-btn">
            ${ICONS.info}
            <span>Más información</span>
          </button>
        </div>
      </div>
    </section>

    <main class="main-content">
      <section id="capitulos">
        <div class="section-header">
          <h2 class="section-title">Capítulos · Temporada 1</h2>
          <p class="section-subtitle">Un año en cada episodio (2022 – 2026)</p>
        </div>
        <div class="episode-list">
          ${EPISODES.map(renderEpisodeRow).join('')}
        </div>
      </section>

      <section id="proximamente">
        <div class="section-header">
          <h2 class="section-title">Próximamente</h2>
          <p class="section-subtitle">Nuevos capítulos por estrenar</p>
        </div>
        ${UPCOMING_EPISODES.map(renderUpcomingCard).join('')}
      </section>

      <section id="banda-sonora">
        <div class="section-header">
          <h2 class="section-title">Banda sonora de nuestra historia</h2>
          <p class="section-subtitle">La canción que acompaña cada año</p>
        </div>
        <div class="soundtrack-grid">${soundtrackCards}</div>
      </section>
    </main>

    <footer class="site-footer">
      <span>${escapeHtml(SERIES_CONFIG.title)} · Hecho para Pollito y Ranita</span>
      <span>Desde abril de 2022 y sumando capítulos</span>
    </footer>

    ${renderInfoModal()}
  `;

  const navbar = document.getElementById('main-navbar');
  const onScroll = () => {
    if (!navbar) return;
    navbar.classList.toggle('is-scrolled', window.scrollY > 24);
  };
  onScroll();
  window.onscroll = onScroll;

  document.getElementById('switch-profile-btn')?.addEventListener('click', () => {
    state.activeProfile = null;
    setSavedProfileId(null);
    render();
  });

  document.getElementById('hero-play-btn')?.addEventListener('click', () => {
    openEpisode(resumeEp);
  });

  document.getElementById('hero-info-btn')?.addEventListener('click', () => {
    state.infoModalOpen = true;
    render();
  });

  appRoot.querySelectorAll('[data-episode-id]').forEach((el) => {
    el.addEventListener('click', () => {
      const ep = EPISODES.find((item) => item.id === el.dataset.episodeId);
      if (ep) openEpisode(ep);
    });
  });

  appRoot.querySelectorAll('[data-reminder-id]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!state.activeProfile) return;
      toggleReminder(state.activeProfile.id, btn.dataset.reminderId);
      state.remindersMap = loadReminders(state.activeProfile.id);
      render();
    });
  });

  if (state.infoModalOpen) {
    const closeInfo = () => {
      state.infoModalOpen = false;
      render();
    };
    document.getElementById('info-close')?.addEventListener('click', closeInfo);
    document.getElementById('info-backdrop')?.addEventListener('click', (event) => {
      if (event.target === event.currentTarget) closeInfo();
    });
  }
}

function render() {
  if (!state.activeProfile) {
    window.onscroll = null;
    renderProfileGate();
    return;
  }
  renderBrowseView();
}

// Restore profile session if reloaded
const savedProfileId = getSavedProfileId();
if (savedProfileId) {
  const found = SERIES_CONFIG.profiles.find((p) => p.id === savedProfileId);
  if (found) {
    state.activeProfile = found;
    state.progressMap = loadWatchProgress(found.id);
    state.remindersMap = loadReminders(found.id);
  }
}

render();
