import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  FileCheck2,
  Loader2,
  Lock,
  Plus,
  RefreshCw,
  Search,
  Users,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/src/components/ui/card';
import { Input } from '@/src/components/ui/input';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/src/components/ui/select';
import { VerificationBadge } from '@/src/components/shared/VerificationBadge';
import { usePrescriptions } from '@/src/context/PrescriptionContext';
import { getLanguageOption, SUPPORTED_LANGUAGES } from '@/src/data/translations';
import { parseApiError } from '@/src/lib/validation';
import { LanguageCode, isPrescriptionApproved } from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

type StatusFilter = 'all' | 'verified' | 'pending_verification';

export function CaregiverDashboardPage() {
  const navigate = useNavigate();
  const {
    prescriptions,
    patients,
    updateLanguagePreference,
    isLoadingOverview,
    overviewError,
    refreshOverview,
    isDemoMode,
  } = usePrescriptions();

  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');
  const [updatingLangId, setUpdatingLangId] = useState<string | null>(null);
  const [langError, setLangError] = useState<string | null>(null);

  const handleLanguageSelect = async (rxId: string, lang: LanguageCode) => {
    setLangError(null);
    setUpdatingLangId(rxId);
    try {
      await updateLanguagePreference(rxId, lang);
    } catch (err) {
      setLangError(parseApiError(err).message);
    } finally {
      setUpdatingLangId(null);
    }
  };

  const verifiedCount = prescriptions.filter((p) =>
    isPrescriptionApproved(p)
  ).length;
  const pendingCount = prescriptions.filter(
    (p) => !isPrescriptionApproved(p)
  ).length;

  const filteredPrescriptions = useMemo(() => {
    return prescriptions.filter((rx) => {
      const matchesStatus =
        statusFilter === 'all' ||
        (statusFilter === 'verified'
          ? isPrescriptionApproved(rx)
          : !isPrescriptionApproved(rx));
      const q = searchQuery.trim().toLowerCase();
      const matchesQuery =
        !q ||
        rx.patientName.toLowerCase().includes(q) ||
        rx.clinicName.toLowerCase().includes(q) ||
        rx.medications.some((m) => m.medicineName.toLowerCase().includes(q));
      return matchesStatus && matchesQuery;
    });
  }, [prescriptions, statusFilter, searchQuery]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      {/* Header */}
      <div className="mb-8 flex flex-col gap-4 border-b border-[#E2DDD3] pb-6 sm:flex-row sm:items-end sm:justify-between">
        <div className="space-y-1.5">
          <p className="text-sm font-semibold text-[#0D7377]">
            Caregiver &amp; Clinic Overview
          </p>
          <h1 className="font-display text-3xl font-bold tracking-tight text-[#0F2744]">
            Caregiver Dashboard
          </h1>
          <p className="text-sm text-[#475569]">
            Monitor patient prescriptions, update spoken language preferences,
            and access verified medication plans.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {!isDemoMode && (
            <Button
              variant="outline"
              onClick={() => refreshOverview()}
              disabled={isLoadingOverview}
            >
              <RefreshCw
                className={cn('h-4 w-4', isLoadingOverview && 'animate-spin')}
                aria-hidden="true"
              />
              Refresh
            </Button>
          )}
          <Button variant="teal" onClick={() => navigate('/upload')}>
            <Plus className="h-4 w-4" aria-hidden="true" />
            Upload New Prescription
          </Button>
        </div>
      </div>

      {overviewError && (
        <div
          role="alert"
          className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#B91C1C]"
        >
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <span>{overviewError}</span>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => refreshOverview()}
            className="border-[#FECACA] bg-white text-[#B91C1C] hover:bg-[#FEF2F2]"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Retry
          </Button>
        </div>
      )}

      {langError && (
        <div
          role="alert"
          className="mb-6 flex items-center justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#B91C1C]"
        >
          <span>Could not update language preference: {langError}</span>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setLangError(null)}
            className="text-[#B91C1C]"
          >
            Dismiss
          </Button>
        </div>
      )}

      {isLoadingOverview && prescriptions.length === 0 ? (
        <div className="py-16 flex flex-col items-center gap-3 text-center">
          <Loader2 className="h-8 w-8 animate-spin text-[#0D7377]" aria-hidden="true" />
          <p className="text-base font-medium text-[#0F2744]">
            Loading stored prescriptions and patient records...
          </p>
        </div>
      ) : (
        <>

      {/* Summary Strip */}
      <div className="mb-8 grid gap-4 sm:grid-cols-3">
        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-[#475569]">
                Active Patients
              </p>
              <p className="mt-1 font-mono-tabular text-2xl font-bold text-[#0F2744]">
                {patients.length}
              </p>
            </div>
            <Users className="h-5 w-5 text-[#0D7377]" aria-hidden="true" />
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-[#475569]">
                Verified Patient Plans
              </p>
              <p className="mt-1 font-mono-tabular text-2xl font-bold text-[#15803D]">
                {verifiedCount}
              </p>
            </div>
            <FileCheck2 className="h-5 w-5 text-[#15803D]" aria-hidden="true" />
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-5 flex items-center justify-between">
            <div>
              <p className="text-xs font-medium text-[#475569]">
                Pending Verification
              </p>
              <p className="mt-1 font-mono-tabular text-2xl font-bold text-[#B45309]">
                {pendingCount}
              </p>
            </div>
            <Lock className="h-5 w-5 text-[#B45309]" aria-hidden="true" />
          </CardContent>
        </Card>
      </div>

      {/* Patient Directory Section */}
      <section className="mb-10">
        <h2 className="mb-4 font-display text-xl font-bold text-[#0F2744]">
          Assigned Patients
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {patients.map((patient) => {
            const latestRx = prescriptions.find((rx) =>
              patient.prescriptionIds.includes(rx.id)
            );
            const lang = getLanguageOption(
              latestRx?.preferredLanguage || patient.preferredLanguage
            );

            return (
              <Card key={patient.id}>
                <CardContent className="p-5 space-y-3">
                  <div>
                    <h3 className="font-display text-base font-bold text-[#0F2744]">
                      {patient.name}
                    </h3>
                    <p className="text-xs text-[#475569]">
                      Age {patient.age} · {patient.relationLabel}
                    </p>
                  </div>

                  <div className="text-xs text-[#475569] space-y-1 border-t border-[#E2DDD3] pt-3">
                    <p>
                      Caregiver:{' '}
                      <strong className="text-[#0F2744]">
                        {patient.caregiverName}
                      </strong>
                    </p>
                    <p>
                      Language:{' '}
                      <strong className="text-[#0F2744]">
                        {lang.nativeName} ({lang.name})
                      </strong>
                    </p>
                    <p className="font-mono-tabular">
                      Last visit: {patient.lastVisitDate}
                    </p>
                  </div>

                  {latestRx && (
                    <div className="pt-1 flex items-center justify-between gap-2">
                      <VerificationBadge status={latestRx.status} />
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          navigate(
                            isPrescriptionApproved(latestRx)
                              ? `/plan/${latestRx.id}`
                              : `/verify/${latestRx.id}`
                          )
                        }
                      >
                        {isPrescriptionApproved(latestRx) ? 'Plan' : 'Verify'}
                        <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Prescription History & Status Table */}
      <section>
        <Card>
          <CardHeader className="border-b border-[#E2DDD3]">
            <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
              <CardTitle>Prescription History &amp; Verification Status</CardTitle>

              <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                <div className="relative w-full sm:w-64">
                  <Search
                    className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                    aria-hidden="true"
                  />
                  <Input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search patient or medicine..."
                    aria-label="Search prescription history"
                    className="pl-9"
                  />
                </div>

                {/* Segmented Filter Controls */}
                <div
                  role="group"
                  aria-label="Filter by verification status"
                  className="inline-flex items-center gap-1 rounded-lg bg-[#EFECE5] p-1"
                >
                  {(
                    [
                      { key: 'all', label: 'All' },
                      { key: 'verified', label: 'Verified' },
                      { key: 'pending_verification', label: 'Pending' },
                    ] as { key: StatusFilter; label: string }[]
                  ).map((tab) => (
                    <button
                      key={tab.key}
                      type="button"
                      onClick={() => setStatusFilter(tab.key)}
                      className={cn(
                        'rounded-md px-3 py-1.5 text-xs font-semibold transition-colors whitespace-nowrap shrink-0 cursor-pointer',
                        statusFilter === tab.key
                          ? 'bg-white text-[#0F2744] shadow-sm'
                          : 'text-[#475569] hover:text-[#0F2744]'
                      )}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </CardHeader>

          <CardContent className="p-0">
            {prescriptions.length === 0 ? (
              <div className="p-12 text-center space-y-3">
                <p className="font-display text-base font-semibold text-[#0F2744]">
                  No prescriptions stored yet
                </p>
                <p className="text-sm text-[#475569]">
                  Upload a prescription image to begin AI extraction and
                  clinician verification.
                </p>
                <Button
                  variant="teal"
                  size="sm"
                  onClick={() => navigate('/upload')}
                >
                  Upload Prescription
                </Button>
              </div>
            ) : filteredPrescriptions.length === 0 ? (
              <div className="p-12 text-center space-y-3">
                <p className="font-display text-base font-semibold text-[#0F2744]">
                  No matching prescriptions found
                </p>
                <p className="text-sm text-[#475569]">
                  Try clearing your search query or switching status filters.
                </p>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setSearchQuery('');
                    setStatusFilter('all');
                  }}
                >
                  Reset Filters
                </Button>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[#E2DDD3] bg-[#FAF9F6] text-xs font-semibold text-[#475569]">
                    <tr>
                      <th className="px-6 py-3.5">Patient</th>
                      <th className="px-6 py-3.5">Clinic &amp; Date</th>
                      <th className="px-6 py-3.5">Medicines</th>
                      <th className="px-6 py-3.5">Language Preference</th>
                      <th className="px-6 py-3.5">Status</th>
                      <th className="px-6 py-3.5 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2DDD3]">
                    {filteredPrescriptions.map((rx) => {
                      const isVerified = isPrescriptionApproved(rx);
                      return (
                        <tr
                          key={rx.id}
                          className="hover:bg-[#FAF9F6]/80 transition-colors"
                        >
                          <td className="px-6 py-4">
                            <p className="font-semibold text-[#0F2744]">
                              {rx.patientName}
                            </p>
                            <p className="text-xs text-[#64748B]">
                              Age {rx.patientAge}
                            </p>
                          </td>
                          <td className="px-6 py-4">
                            <p className="text-[#0F2744]">{rx.clinicName}</p>
                            <p className="font-mono-tabular text-xs text-[#64748B]">
                              {rx.prescriptionDate}
                            </p>
                          </td>
                          <td className="px-6 py-4">
                            <p className="font-mono-tabular font-medium text-[#0F2744]">
                              {rx.medications.length} items
                            </p>
                            <p className="max-w-[200px] truncate text-xs text-[#64748B]">
                              {rx.medications
                                .map((m) => m.medicineName)
                                .join(', ')}
                            </p>
                          </td>
                          <td className="px-6 py-4">
                            <div className="w-40">
                              <Select
                                value={rx.preferredLanguage}
                                disabled={updatingLangId === rx.id}
                                onValueChange={(val) =>
                                  handleLanguageSelect(
                                    rx.id,
                                    val as LanguageCode
                                  )
                                }
                              >
                                <SelectTrigger className="h-9 min-h-[36px] text-xs">
                                  <SelectValue />
                                </SelectTrigger>
                                <SelectContent>
                                  {SUPPORTED_LANGUAGES.map((l) => (
                                    <SelectItem key={l.code} value={l.code}>
                                      {l.nativeName} ({l.name})
                                    </SelectItem>
                                  ))}
                                </SelectContent>
                              </Select>
                            </div>
                          </td>
                          <td className="px-6 py-4">
                            <VerificationBadge status={rx.status} />
                          </td>
                          <td className="px-6 py-4 text-right">
                            <div className="inline-flex items-center gap-2">
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => navigate(`/verify/${rx.id}`)}
                              >
                                {isVerified ? 'Review' : 'Verify & Approve'}
                              </Button>
                              {isVerified ? (
                                <Button
                                  variant="verified"
                                  size="sm"
                                  onClick={() => navigate(`/plan/${rx.id}`)}
                                >
                                  Patient Plan
                                </Button>
                              ) : (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  disabled
                                  title="Patient plan is locked until verified"
                                  className="text-[#64748B]"
                                >
                                  <Lock className="h-3.5 w-3.5" aria-hidden="true" />
                                  Locked
                                </Button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </section>
        </>
      )}
    </div>
  );
}
