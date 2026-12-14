import { Link } from 'react-router-dom';
import { PillSathiMark } from '@/src/components/layout/Navbar';

export function Footer() {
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

        <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-[#E2DDD3] pt-6 text-xs text-[#64748B] sm:flex-row sm:items-center">
          <p>© 2026 PillSathi Healthcare Accessibility. All synthetic demo data.</p>
          <p>Supports English · தமிழ் · हिन्दी · বাংলা · తెలుగు</p>
        </div>
      </div>
    </footer>
  );
}
