import { Link } from 'react-router-dom';
import { Activity, AlertCircle, RefreshCw, Sparkles } from 'lucide-react';
import { PillSathiMark } from '@/src/components/layout/Navbar';
import { usePrescriptions } from '@/src/context/PrescriptionContext';
import { DEMO_CONFIG } from '@/src/config/demoConfig';

export function Footer() {
  const {
    isDemoMode,
    isEnvDemoForced,
    toggleDemoMode,
    healthStatus,
    healthError,
    isCheckingHealth,
    recheckHealth,
  } = usePrescriptions();

  const canUseLiveApi = Boolean(DEMO_CONFIG.apiBaseUrl) && !isEnvDemoForced;

  return (
    <footer className="border-t border-[#E2DDD3] bg-[#F4F1EA]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-8 md:grid-cols-12">
          <div className="md:col-span-5 space-y-3">
            <Link to="/" className="inline-flex items-center gap-2.5 text-[#0F2744]">
              <PillSathiMark className="h-6 w-6" />
              <span className="font-display text-base font-bold tracking-tight">
                PillSathi
              </span>
            </Link>
            <p className="max-w-sm text-sm leading-relaxed text-[#475569]">
              Converting clinical prescriptions into clinician-verified visual
              and spoken medication plans for patients across languages and
              literacy levels.
            </p>
          </div>

          <div className="md:col-span-3 space-y-2.5">
            <p className="text-xs font-semibold tracking-wide text-[#0F2744]">
              Workspace
            </p>
            <ul className="space-y-2 text-sm text-[#475569]">
              <li>
                <Link to="/upload" className="hover:text-[#0F2744] transition-colors">
                  Upload Prescription
                </Link>
              </li>
              <li>
                <Link to="/verify" className="hover:text-[#0F2744] transition-colors">
                  Verification Dashboard
                </Link>
              </li>
              <li>
                <Link to="/plan" className="hover:text-[#0F2744] transition-colors">
                  Patient Medication Plan
                </Link>
              </li>
              <li>
                <Link to="/caregiver" className="hover:text-[#0F2744] transition-colors">
                  Caregiver Directory
                </Link>
              </li>
              <li>
                <Link to="/demo" className="hover:text-[#0F2744] transition-colors">
                  Interactive Demo Mode
                </Link>
              </li>
            </ul>
          </div>

          <div className="md:col-span-4 space-y-2.5">
            <p className="text-xs font-semibold tracking-wide text-[#0F2744]">
              Clinical Safety Notice
            </p>
            <p className="text-sm leading-relaxed text-[#475569]">
              Automated extraction is always marked pending until reviewed and
              confirmed by a qualified caregiver, pharmacist, or clinician. Never
              act on unverified medication guidance.
            </p>
          </div>
        </div>

        {/* Backend Health & Connection Diagnostics Bar */}
        <div
          aria-label="Backend connection diagnostics"
          className="mt-8 flex flex-col gap-3 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] px-4 py-3 text-xs text-[#475569] lg:flex-row lg:items-center lg:justify-between"
        >
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5">
            {isDemoMode ? (
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#B45309]">
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                Explicit Demo Mode (Synthetic Data)
              </span>
            ) : isCheckingHealth ? (
              <span className="inline-flex items-center gap-1.5 font-medium text-[#0F2744]">
                <RefreshCw className="h-3.5 w-3.5 animate-spin text-[#0D7377]" aria-hidden="true" />
                Checking backend connection...
              </span>
            ) : healthError ? (
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#B91C1C]">
                <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />
                Backend Unreachable: {healthError}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 font-semibold text-[#15803D]">
                <Activity className="h-3.5 w-3.5" aria-hidden="true" />
                API {healthStatus?.status === 'ok' ? 'Connected' : 'Degraded'} (
                {DEMO_CONFIG.apiBaseUrl || window.location.origin})
              </span>
            )}

            {healthStatus && !isDemoMode && (
              <>
                <span className="font-mono-tabular">
                  Repo: {healthStatus.repository || (healthStatus.supabaseConfigured ? 'supabase' : 'in_memory')}
                </span>
                {healthStatus.providers && (
                  <span className="font-mono-tabular">
                    Vision: {healthStatus.providers.vision} · Translate: {healthStatus.providers.translation} · Voice: {healthStatus.providers.voice}
                  </span>
                )}
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => recheckHealth()}
              disabled={isCheckingHealth}
              className="inline-flex items-center gap-1 rounded-md border border-[#D5CFC2] bg-white px-2.5 py-1 font-semibold text-[#0F2744] hover:bg-[#EFECE5] cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={isCheckingHealth ? 'h-3 w-3 animate-spin' : 'h-3 w-3'} aria-hidden="true" />
              {healthError ? 'Retry Health Check' : 'Check Health'}
            </button>

            {canUseLiveApi && (
              <button
                type="button"
                onClick={() => toggleDemoMode(!isDemoMode)}
                className="inline-flex items-center gap-1 rounded-md border border-[#D5CFC2] bg-white px-2.5 py-1 font-semibold text-[#0D7377] hover:bg-[#F0FDFA] cursor-pointer"
              >
                {isDemoMode ? 'Switch to Live API' : 'Switch to Demo Mode'}
              </button>
            )}
          </div>
        </div>

        <div className="mt-6 flex flex-col items-start justify-between gap-4 border-t border-[#E2DDD3] pt-6 text-xs text-[#64748B] sm:flex-row sm:items-center">
          <p>© 2026 PillSathi Healthcare Accessibility. All synthetic demo data.</p>
          <p>Supports English · தமிழ் · हिन्दी · বাংলা · తెలుగు</p>
        </div>
      </div>
    </footer>
  );
}
