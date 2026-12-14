/**
 * Explicit Demo / Mock Configuration
 *
 * Mock mode is active ONLY when explicitly enabled via VITE_DEMO_MODE="true"
 * (or in standalone sandbox previews where neither VITE_API_BASE_URL nor
 * VITE_DEMO_MODE="false" is set).
 *
 * When real API integration is active (VITE_API_BASE_URL is configured and
 * VITE_DEMO_MODE !== "true"), failed backend requests never fall back to mock data.
 */
const rawDemoFlag = import.meta.env.VITE_DEMO_MODE;
const rawApiBaseUrl = (import.meta.env.VITE_API_BASE_URL || '').trim();

export const DEMO_CONFIG = {
  isExplicitDemoEnabled:
    rawDemoFlag === 'true' || (!rawApiBaseUrl && rawDemoFlag !== 'false'),
  apiBaseUrl: rawApiBaseUrl,
} as const;
