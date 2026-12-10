import { ICONS } from './avatars.js';

function formatTime(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return '0:00';
  const total = Math.floor(seconds);
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${secs.toString().padStart(2, '0')}`;
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Mounts the fullscreen Netflix-style video player into `container`.
 * Returns a cleanup function that removes listeners and unmounts the player.
 */
export function mountVideoPlayer({
  container,
  seriesTitle,
  episode,
  nextEpisode,
  initialTime = 0,
  onProgress,
  onClose,
  onNextEpisode,
}) {
  const overlay = document.createElement('div');
  overlay.className = 'player-overlay';
  overlay.setAttribute('role', 'dialog');
  overlay.setAttribute('aria-modal', 'true');
  overlay.setAttribute('aria-label', episode.title);

  let idleTimer = null;
  let lastSavedSecond = -1;
  let objectUrl = null;
  let aborted = false;
  const abortController = new AbortController();

  const cleanup = () => {
    aborted = true;
    abortController.abort();
    if (idleTimer) clearTimeout(idleTimer);
    document.removeEventListener('keydown', handleKeyDown);
    if (document.fullscreenElement) {
      document.exitFullscreen().catch(() => {});
    }
    if (objectUrl) {
      URL.revokeObjectURL(objectUrl);
      objectUrl = null;
    }
    overlay.remove();
  };

  const closePlayer = () => {
    cleanup();
    onClose();
  };

  const goNext = () => {
    if (!nextEpisode) return;
    cleanup();
    onNextEpisode(nextEpisode);
  };

  const handleKeyDown = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      closePlayer();
    }
  };

  document.addEventListener('keydown', handleKeyDown);

  if (!episode.videoUrl) {
    overlay.innerHTML = `
      <div class="player-top-bar">
        <button type="button" class="player-back-btn" data-action="close">
          ${ICONS.arrowLeft}
          <span>Volver a la serie</span>
        </button>
        <div class="player-title">${escapeHtml(seriesTitle)} · ${escapeHtml(episode.title)}</div>
      </div>
      <div class="player-placeholder fade-in">
        <div class="player-placeholder__year">${episode.year}</div>
        <h2 class="player-placeholder__title">${escapeHtml(episode.title)}</h2>
        <p class="player-placeholder__text">
          Este capítulo está en preparación. Cuando el video del año ${episode.year} esté listo,
          solo agregá su enlace en <code>data/catalog.js</code> (campo <code>videoUrl</code>) y se reproducirá aquí.
        </p>
        <div class="player-placeholder__actions">
          <button type="button" class="btn btn--primary" data-action="close">
            Volver a capítulos
          </button>
          ${
            nextEpisode
              ? `<button type="button" class="btn btn--secondary" data-action="next">
                   Siguiente capítulo (${nextEpisode.year})
                   ${ICONS.chevronRight}
                 </button>`
              : ''
          }
        </div>
      </div>
    `;

    overlay.querySelectorAll('[data-action="close"]').forEach((btn) => {
      btn.addEventListener('click', closePlayer);
    });
    const nextBtn = overlay.querySelector('[data-action="next"]');
    if (nextBtn) {
      nextBtn.addEventListener('click', goNext);
    }

    container.appendChild(overlay);
    return cleanup;
  }

  overlay.innerHTML = `
    <video class="player-video" playsinline preload="auto"></video>
    <div class="player-loading" id="player-loading">
      <div class="player-spinner"></div>
      <span>Cargando capítulo...</span>
    </div>
    <div class="player-top-bar">
      <button type="button" class="player-back-btn" data-action="close">
        ${ICONS.arrowLeft}
        <span>Volver</span>
      </button>
      <div class="player-title">${escapeHtml(seriesTitle)} · ${escapeHtml(episode.title)}</div>
    </div>
    <div class="player-controls">
      <input
        type="range"
        class="player-scrubber"
        min="0"
        max="100"
        step="0.1"
        value="0"
        aria-label="Progreso del capítulo"
      />
      <div class="player-controls__row">
        <div class="player-controls__group">
          <button type="button" class="player-icon-btn" data-action="toggle-play" aria-label="Reproducir o pausar">
            ${ICONS.pause}
          </button>
          <button type="button" class="player-icon-btn" data-action="back-10" aria-label="Retroceder 10 segundos">
            ${ICONS.skipBack}
          </button>
          <button type="button" class="player-icon-btn" data-action="forward-10" aria-label="Adelantar 10 segundos">
            ${ICONS.skipForward}
          </button>
          <button type="button" class="player-icon-btn" data-action="toggle-mute" aria-label="Silenciar">
            ${ICONS.volume}
          </button>
          <input
            type="range"
            class="player-volume"
            min="0"
            max="1"
            step="0.05"
            value="1"
            aria-label="Volumen"
          />
          <span class="player-time">0:00 / 0:00</span>
        </div>
        <div class="player-controls__group">
          ${
            nextEpisode
              ? `<button type="button" class="player-next-btn" data-action="next">
                   <span>Siguiente capítulo</span>
                   ${ICONS.chevronRight}
                 </button>`
              : ''
          }
          <button type="button" class="player-icon-btn" data-action="fullscreen" aria-label="Pantalla completa">
            ${ICONS.maximize}
          </button>
        </div>
      </div>
    </div>
  `;

  const video = overlay.querySelector('.player-video');
  const loadingEl = overlay.querySelector('#player-loading');
  const scrubber = overlay.querySelector('.player-scrubber');
  const playBtn = overlay.querySelector('[data-action="toggle-play"]');
  const muteBtn = overlay.querySelector('[data-action="toggle-mute"]');
  const volumeSlider = overlay.querySelector('.player-volume');
  const timeLabel = overlay.querySelector('.player-time');

  const scheduleIdle = () => {
    overlay.classList.remove('is-idle');
    if (idleTimer) clearTimeout(idleTimer);
    if (!video.paused) {
      idleTimer = setTimeout(() => {
        overlay.classList.add('is-idle');
      }, 3000);
    }
  };

  const syncPlayIcon = () => {
    playBtn.innerHTML = video.paused ? ICONS.play : ICONS.pause;
    scheduleIdle();
  };

  const syncMuteIcon = () => {
    muteBtn.innerHTML = video.muted || video.volume === 0 ? ICONS.mute : ICONS.volume;
  };

  const syncTime = () => {
    const duration = video.duration || 0;
    const current = video.currentTime || 0;
    const pct = duration > 0 ? (current / duration) * 100 : 0;
    scrubber.value = String(pct);
    scrubber.style.background = `linear-gradient(90deg, var(--nf-red) ${pct}%, rgba(255,255,255,0.28) ${pct}%)`;
    timeLabel.textContent = `${formatTime(current)} / ${formatTime(duration)}`;

    const currentSec = Math.floor(current);
    if (duration > 0 && Math.abs(currentSec - lastSavedSecond) >= 3) {
      lastSavedSecond = currentSec;
      onProgress(episode.id, current, duration);
    }
  };

  const togglePlay = () => {
    if (video.paused) {
      video.play().catch(() => {});
    } else {
      video.pause();
    }
  };

  const toggleMute = () => {
    video.muted = !video.muted;
    syncMuteIcon();
  };

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      overlay.requestFullscreen().catch(() => {});
    } else {
      document.exitFullscreen().catch(() => {});
    }
  };

  video.addEventListener('loadedmetadata', () => {
    if (initialTime > 0 && initialTime < video.duration - 2) {
      video.currentTime = initialTime;
    }
    syncTime();
    video.play().catch(() => {});
  });

  video.addEventListener('play', syncPlayIcon);
  video.addEventListener('pause', () => {
    syncPlayIcon();
    if (video.duration > 0) {
      onProgress(episode.id, video.currentTime, video.duration);
    }
  });
  video.addEventListener('timeupdate', syncTime);
  video.addEventListener('ended', () => {
    if (video.duration > 0) {
      onProgress(episode.id, video.duration, video.duration);
    }
    syncPlayIcon();
  });
  video.addEventListener('click', togglePlay);

  scrubber.addEventListener('input', () => {
    if (!video.duration) return;
    const target = (Number(scrubber.value) / 100) * video.duration;
    video.currentTime = target;
    syncTime();
  });

  volumeSlider.addEventListener('input', () => {
    video.volume = Number(volumeSlider.value);
    video.muted = video.volume === 0;
    syncMuteIcon();
  });

  overlay.addEventListener('mousemove', scheduleIdle);
  overlay.querySelector('[data-action="close"]').addEventListener('click', () => {
    if (video.duration > 0) {
      onProgress(episode.id, video.currentTime, video.duration);
    }
    closePlayer();
  });
  playBtn.addEventListener('click', togglePlay);
  muteBtn.addEventListener('click', toggleMute);
  overlay.querySelector('[data-action="back-10"]').addEventListener('click', () => {
    video.currentTime = Math.max(0, video.currentTime - 10);
    scheduleIdle();
  });
  overlay.querySelector('[data-action="forward-10"]').addEventListener('click', () => {
    if (Number.isFinite(video.duration)) {
      video.currentTime = Math.min(video.duration, video.currentTime + 10);
    }
    scheduleIdle();
  });
  overlay.querySelector('[data-action="fullscreen"]').addEventListener('click', toggleFullscreen);

  const nextBtn = overlay.querySelector('[data-action="next"]');
  if (nextBtn) {
    nextBtn.addEventListener('click', () => {
      if (video.duration > 0) {
        onProgress(episode.id, video.currentTime, video.duration);
      }
      goNext();
    });
  }

  const playerShortcuts = (event) => {
    if (event.key === ' ') {
      event.preventDefault();
      togglePlay();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      video.currentTime = Math.max(0, video.currentTime - 10);
      scheduleIdle();
    } else if (event.key === 'ArrowRight') {
      event.preventDefault();
      if (Number.isFinite(video.duration)) {
        video.currentTime = Math.min(video.duration, video.currentTime + 10);
      }
      scheduleIdle();
    } else if (event.key.toLowerCase() === 'f') {
      toggleFullscreen();
    } else if (event.key.toLowerCase() === 'm') {
      toggleMute();
    }
  };

  document.addEventListener('keydown', playerShortcuts);
  const originalCleanup = cleanup;
  const extendedCleanup = () => {
    document.removeEventListener('keydown', playerShortcuts);
    originalCleanup();
  };

  container.appendChild(overlay);

  // Load MP4 into an in-memory Blob URL so seeking (-10s, +10s, scrubber) works
  // reliably even on static hosts (such as Cloudflare Workers Static Assets)
  // that do not return HTTP 206 Partial Content for Range requests.
  fetch(episode.videoUrl, { credentials: 'same-origin', signal: abortController.signal })
    .then((res) => {
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return res.blob();
    })
    .then((blob) => {
      if (aborted) return;
      objectUrl = URL.createObjectURL(blob);
      video.src = objectUrl;
      loadingEl?.remove();
    })
    .catch((err) => {
      if (aborted || err?.name === 'AbortError') return;
      // Fallback to direct URL if fetch fails
      video.src = episode.videoUrl;
      loadingEl?.remove();
    });

  return extendedCleanup;
}
