import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  CheckCircle2,
  FileCheck2,
  Languages,
  ShieldCheck,
  Upload,
  Volume2,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent } from '@/src/components/ui/card';
import { SafeImage } from '@/src/components/shared/SafeImage';
import { HERO_IMAGE, CAREGIVER_CLINIC_IMAGE } from '@/src/data/mockPrescriptions';
import { SUPPORTED_LANGUAGES } from '@/src/data/translations';

export function LandingPage() {
  const navigate = useNavigate();

  return (
    <div className="bg-[#FAF9F6] text-[#0F2744]">
      {/* Hero Section */}
      <section className="border-b border-[#E2DDD3]">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 sm:py-16 lg:px-8 lg:py-20">
          <div className="grid items-stretch gap-10 lg:grid-cols-12 lg:gap-12">
            <div className="flex flex-col justify-center lg:col-span-6">
              <p className="text-sm font-semibold tracking-wide text-[#0D7377]">
                Medication Accessibility · Human-Verified Guidance
              </p>

              <h1
                className="mt-4 font-display font-bold tracking-tight text-[#0F2744] text-balance"
                style={{ fontSize: 'clamp(2.25rem, 4vw, 3.5rem)', lineHeight: 1.1 }}
              >
                Clear visual and spoken medicine instructions for every patient.
              </h1>

              <p className="mt-5 max-w-xl text-base leading-relaxed text-[#475569] sm:text-lg">
                PillSathi converts complex handwritten and printed prescriptions
                into simple visual schedules and spoken audio in the patient&apos;s
                own language—always verified by a clinician or caregiver before
                use.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Button
                  variant="teal"
                  size="lg"
                  onClick={() => navigate('/upload')}
                >
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  Upload Prescription
                </Button>
                <Button
                  variant="outline"
                  size="lg"
                  onClick={() => navigate('/demo')}
                >
                  Try Interactive Demo
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </div>

              <div className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-[#475569]">
                <span>5 Regional Languages</span>
                <span aria-hidden="true">·</span>
                <span>Clinician Review Required</span>
                <span aria-hidden="true">·</span>
                <span>Zero Unverified Plans</span>
              </div>
            </div>

            <div className="lg:col-span-6">
              <div className="h-full min-h-[300px] overflow-hidden rounded-2xl border border-[#E2DDD3] bg-[#F2EFE9]">
                <SafeImage
                  src={HERO_IMAGE}
                  alt="Caregiver reviewing a clear visual medication chart with an older patient at a sunlit table"
                  fallbackTitle="Patient and Caregiver Medication Review"
                  className="h-full w-full object-cover"
                />
              </div>
            </div>
          </div>

          {/* 4-column summary strip directly below hero split */}
          <div className="mt-12 grid gap-4 border-t border-[#E2DDD3] pt-8 sm:grid-cols-2 lg:grid-cols-4">
            <div className="space-y-1">
              <p className="font-mono-tabular text-2xl font-bold text-[#0F2744]">
                5 Languages
              </p>
              <p className="text-sm text-[#475569]">
                Tamil, Hindi, Bengali, Telugu, and plain English
              </p>
            </div>
            <div className="space-y-1">
              <p className="font-mono-tabular text-2xl font-bold text-[#0F2744]">
                100% Reviewed
              </p>
              <p className="text-sm text-[#475569]">
                Every extraction stays pending until human approval
              </p>
            </div>
            <div className="space-y-1">
              <p className="font-mono-tabular text-2xl font-bold text-[#0F2744]">
                Visual + Voice
              </p>
              <p className="text-sm text-[#475569]">
                Morning, afternoon, night pictograms with spoken playback
              </p>
            </div>
            <div className="space-y-1">
              <p className="font-mono-tabular text-2xl font-bold text-[#0F2744]">
                Zero Guessing
              </p>
              <p className="text-sm text-[#475569]">
                Unclear dosages or durations are flagged, never invented
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="border-b border-[#E2DDD3] bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
          <div className="max-w-2xl">
            <p className="text-sm font-semibold text-[#0D7377]">How PillSathi Works</p>
            <h2 className="mt-2 font-display text-3xl font-bold tracking-tight text-[#0F2744] text-balance">
              Three guarded steps from paper prescription to safe daily routine.
            </h2>
          </div>

          <div className="mt-10 grid gap-6 lg:grid-cols-3">
            <Card className="bg-[#FAF9F6]">
              <CardContent className="p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tabular text-sm font-semibold text-[#0D7377]">
                    01. Upload &amp; Extract
                  </span>
                  <Upload className="h-5 w-5 text-[#0F2744]" aria-hidden="true" />
                </div>
                <h3 className="font-display text-xl font-semibold text-[#0F2744]">
                  Capture the prescription
                </h3>
                <p className="text-sm leading-relaxed text-[#475569]">
                  Upload a photo of a handwritten or printed prescription and
                  select the patient&apos;s preferred language. PillSathi structures
                  medicines, strengths, and timings while marking uncertainty.
                </p>
                <div className="pt-2">
                  <Link
                    to="/upload"
                    className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0D7377] hover:underline"
                  >
                    Go to Upload
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </CardContent>
            </Card>

            <Card className="bg-[#FAF9F6]">
              <CardContent className="p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tabular text-sm font-semibold text-[#0D7377]">
                    02. Human Verification
                  </span>
                  <FileCheck2 className="h-5 w-5 text-[#0F2744]" aria-hidden="true" />
                </div>
                <h3 className="font-display text-xl font-semibold text-[#0F2744]">
                  Verify beside the original
                </h3>
                <p className="text-sm leading-relaxed text-[#475569]">
                  A pharmacist, nurse, or caregiver compares every extracted field
                  against the original prescription image, resolves flagged
                  uncertainties, and signs off before publishing.
                </p>
                <div className="pt-2">
                  <Link
                    to="/verify"
                    className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0D7377] hover:underline"
                  >
                    Open Verification Dashboard
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </CardContent>
            </Card>

            <Card className="bg-[#FAF9F6]">
              <CardContent className="p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <span className="font-mono-tabular text-sm font-semibold text-[#0D7377]">
                    03. Visual &amp; Spoken Plan
                  </span>
                  <Volume2 className="h-5 w-5 text-[#0F2744]" aria-hidden="true" />
                </div>
                <h3 className="font-display text-xl font-semibold text-[#0F2744]">
                  Listen and follow easily
                </h3>
                <p className="text-sm leading-relaxed text-[#475569]">
                  Patients see high-contrast morning, afternoon, and night
                  pictograms, pill counts, food timing symbols, and a large
                  one-tap spoken audio button in their native language.
                </p>
                <div className="pt-2">
                  <Link
                    to="/plan/rx-lakshmi-01"
                    className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#0D7377] hover:underline"
                  >
                    View Sample Patient Plan
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* Language Support Section */}
      <section className="border-b border-[#E2DDD3] bg-[#FAF9F6]">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
          <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
            <div className="lg:col-span-4 space-y-4">
              <div className="inline-flex items-center gap-2 text-sm font-semibold text-[#0D7377]">
                <Languages className="h-4 w-4" aria-hidden="true" />
                Multilingual Accessibility
              </div>
              <h2 className="font-display text-3xl font-bold tracking-tight text-[#0F2744] text-balance">
                Spoken and visual clarity in familiar regional scripts.
              </h2>
              <p className="text-sm leading-relaxed text-[#475569]">
                Patients with limited literacy or eyesight challenges should not
                have to decode English medical abbreviations like &ldquo;1-0-1
                PC&rdquo;. PillSathi delivers plain, spoken guidance in the
                household&apos;s everyday language.
              </p>
              <Button
                variant="outline"
                onClick={() => navigate('/demo')}
                className="mt-2"
              >
                Hear Tamil Demo Sample
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-8">
              {SUPPORTED_LANGUAGES.map((lang) => (
                <Card key={lang.code} className="bg-white">
                  <CardContent className="p-5 space-y-2">
                    <div className="flex items-baseline justify-between gap-2">
                      <span className="font-display text-lg font-bold text-[#0F2744]">
                        {lang.nativeName}
                      </span>
                      <span className="text-xs font-medium text-[#64748B]">
                        {lang.name} · {lang.regionLabel}
                      </span>
                    </div>
                    <p className="rounded-lg bg-[#FAF9F6] px-3.5 py-2.5 text-sm font-medium text-[#0F2744] border border-[#E7E2D8]">
                      &ldquo;{lang.samplePhrase}&rdquo;
                    </p>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Privacy & Clinical Safety Section */}
      <section className="bg-white">
        <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
          <div className="grid items-stretch gap-10 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <div className="h-full min-h-[260px] overflow-hidden rounded-2xl border border-[#E2DDD3] bg-[#F2EFE9]">
                <SafeImage
                  src={CAREGIVER_CLINIC_IMAGE}
                  alt="Pharmacist verifying blister pack medication instructions with a patient"
                  fallbackTitle="Pharmacist Verification"
                  className="h-full w-full object-cover"
                />
              </div>
            </div>

            <div className="flex flex-col justify-center lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 text-sm font-semibold text-[#15803D]">
                <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                Safety-First Clinical Architecture
              </div>
              <h2 className="font-display text-3xl font-bold tracking-tight text-[#0F2744] text-balance">
                Automated extraction is a draft—never a prescription approval.
              </h2>
              <p className="text-base leading-relaxed text-[#475569]">
                Healthcare accessibility fails if speed compromises accuracy.
                PillSathi separates OCR extraction from approved patient
                guidance with strict verification guardrails.
              </p>

              <ul className="space-y-3 text-sm text-[#0F2744]">
                <li className="flex items-start gap-3">
                  <CheckCircle2
                    className="mt-0.5 h-5 w-5 shrink-0 text-[#15803D]"
                    aria-hidden="true"
                  />
                  <span>
                    <strong>Pending by default:</strong> Newly extracted
                    prescriptions can never be viewed as a Patient Medication
                    Plan until verified by a human reviewer.
                  </span>
                </li>
                <li className="flex items-start gap-3">
                  <CheckCircle2
                    className="mt-0.5 h-5 w-5 shrink-0 text-[#15803D]"
                    aria-hidden="true"
                  />
                  <span>
                    <strong>Explicit uncertainty flagging:</strong> Unclear
                    handwriting, PRN frequencies, or missing durations are
                    highlighted for inspection rather than guessed.
                  </span>
                </li>
                <li className="flex items-start gap-3">
                  <CheckCircle2
                    className="mt-0.5 h-5 w-5 shrink-0 text-[#15803D]"
                    aria-hidden="true"
                  />
                  <span>
                    <strong>Caregiver continuity:</strong> Authorized family
                    caregivers and clinic staff can track verification status
                    and language preferences in one place.
                  </span>
                </li>
              </ul>

              <div className="pt-2 flex flex-wrap gap-3">
                <Button
                  variant="default"
                  onClick={() => navigate('/caregiver')}
                >
                  Explore Caregiver Dashboard
                </Button>
                <Button
                  variant="outline"
                  onClick={() => navigate('/verify')}
                >
                  Inspect Verification Flow
                </Button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
