/**
 * Explicit Demo / Mock Configuration
 *
 * Mock mode is active ONLY when explicitly enabled via VITE_DEMO_MODE="true",
 * via the user's explicit in-app Demo Mode toggle, or in standalone sandbox
 * previews where neither VITE_API_BASE_URL nor VITE_DEMO_MODE="false" is set.
 *
 * When real API integration is active (VITE_API_BASE_URL is configured and
 * demo mode is not enabled), failed backend requests never fall back to mock data.
 */
const rawDemoFlag = import.meta.env.VITE_DEMO_MODE;
const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim();
const DEMO_STORAGE_KEY = 'pillsathi_explicit_demo_mode';

const envDemoDefault =
  rawDemoFlag === 'true' || (!rawApiBaseUrl && rawDemoFlag !== 'false');

export function isRuntimeDemoModeEnabled(): boolean {
  if (rawDemoFlag === 'true' || (!rawApiBaseUrl && rawDemoFlag !== 'false')) {
    return true;
  }
  if (typeof window !== 'undefined') {
    try {
      return window.sessionStorage.getItem(DEMO_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  }
  return false;
}

export function setRuntimeDemoMode(enabled: boolean): void {
  if (typeof window === 'undefined') return;
  try {
    if (enabled) {
      window.sessionStorage.setItem(DEMO_STORAGE_KEY, 'true');
    } else {
      window.sessionStorage.removeItem(DEMO_STORAGE_KEY);
    }
  } catch {
    // Ignore storage quota / privacy mode failures
  }
}

export const DEMO_CONFIG = {
  isExplicitDemoEnabled: envDemoDefault,
  isEnvDemoForced: rawDemoFlag === 'true',
  apiBaseUrl: rawApiBaseUrl,
} as const;
