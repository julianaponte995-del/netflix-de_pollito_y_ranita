const PROGRESS_PREFIX = 'ucla_progress_';
const REMINDER_PREFIX = 'ucla_reminders_';
const ACTIVE_PROFILE_KEY = 'ucla_active_profile';

/**
 * Loads watch progress map for a specific profile.
 * @param {string} profileId
 * @returns {Record<string, { currentTime: number, duration: number, completed: boolean }>}
 */
export function loadWatchProgress(profileId) {
  try {
    const raw = localStorage.getItem(`${PROGRESS_PREFIX}${profileId}`);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

/**
 * Persists playback progress for an episode under a profile.
 * @param {string} profileId
 * @param {string} episodeId
 * @param {number} currentTime
 * @param {number} duration
 */
export function saveEpisodeProgress(profileId, episodeId, currentTime, duration) {
  if (!profileId || !episodeId || !Number.isFinite(duration) || duration <= 0) {
    return;
  }
  const map = loadWatchProgress(profileId);
  const completed = currentTime / duration >= 0.92;
  map[episodeId] = {
    currentTime: completed ? 0 : currentTime,
    duration,
    completed,
  };
  try {
    localStorage.setItem(`${PROGRESS_PREFIX}${profileId}`, JSON.stringify(map));
  } catch {
    // Ignore storage quota errors
  }
}

/**
 * Loads reminder toggle map for upcoming episodes.
 * @param {string} profileId
 * @returns {Record<string, boolean>}
 */
export function loadReminders(profileId) {
  try {
    const raw = localStorage.getItem(`${REMINDER_PREFIX}${profileId}`);
    return raw ? JSON.parse(raw) : {};
  } catch {
    return {};
  }
}

/**
 * Toggles reminder state for an upcoming episode.
 * @param {string} profileId
 * @param {string} upcomingId
 * @returns {boolean}
 */
export function toggleReminder(profileId, upcomingId) {
  const map = loadReminders(profileId);
  const nextValue = !map[upcomingId];
  map[upcomingId] = nextValue;
  try {
    localStorage.setItem(`${REMINDER_PREFIX}${profileId}`, JSON.stringify(map));
  } catch {
    // Ignore storage quota errors
  }
  return nextValue;
}

export function getSavedProfileId() {
  try {
    return sessionStorage.getItem(ACTIVE_PROFILE_KEY);
  } catch {
    return null;
  }
}

export function setSavedProfileId(profileId) {
  try {
    if (profileId) {
      sessionStorage.setItem(ACTIVE_PROFILE_KEY, profileId);
    } else {
      sessionStorage.removeItem(ACTIVE_PROFILE_KEY);
    }
  } catch {
    // Ignore sessionStorage errors
  }
}
