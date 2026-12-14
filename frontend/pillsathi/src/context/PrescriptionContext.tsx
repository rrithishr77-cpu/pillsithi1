import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from 'react';
import {
  CaregiverPatientRecord,
  HealthCheckResponse,
  LanguageCode,
  PrescriptionRecord,
} from '@/src/types/prescription';
import {
  DEMO_SYNTHETIC_PRESCRIPTION,
  INITIAL_CAREGIVER_PATIENTS,
  INITIAL_PRESCRIPTIONS,
} from '@/src/data/mockPrescriptions';
import {
  DEMO_CONFIG,
  isRuntimeDemoModeEnabled,
  setRuntimeDemoMode,
} from '@/src/config/demoConfig';
import {
  checkHealth,
  fetchCaregiverOverview,
  updatePrescriptionLanguage,
} from '@/src/services/api';
import { parseApiError } from '@/src/lib/validation';

interface PrescriptionContextValue {
  prescriptions: PrescriptionRecord[];
  patients: CaregiverPatientRecord[];
  activePrescriptionId: string;
  setActivePrescriptionId: (id: string) => void;
  getPrescriptionById: (id?: string) => PrescriptionRecord | undefined;
  addOrUpdatePrescription: (record: PrescriptionRecord) => void;
  updateLanguagePreference: (
    id: string,
    lang: LanguageCode
  ) => Promise<PrescriptionRecord | void>;
  resetDemoPrescription: () => PrescriptionRecord;
  isDemoMode: boolean;
  isEnvDemoForced: boolean;
  toggleDemoMode: (enabled: boolean) => void;
  isLoadingOverview: boolean;
  overviewError: string | null;
  refreshOverview: () => Promise<void>;
  healthStatus: HealthCheckResponse | null;
  healthError: string | null;
  isCheckingHealth: boolean;
  recheckHealth: () => Promise<void>;
}

const PrescriptionContext = createContext<PrescriptionContextValue | null>(null);

export function PrescriptionProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [isDemoMode, setIsDemoMode] = useState<boolean>(() =>
    isRuntimeDemoModeEnabled()
  );
  const [prescriptions, setPrescriptions] = useState<PrescriptionRecord[]>(() =>
    isRuntimeDemoModeEnabled()
      ? [
          ...structuredClone(INITIAL_PRESCRIPTIONS),
          structuredClone(DEMO_SYNTHETIC_PRESCRIPTION),
        ]
      : []
  );
  const [patients, setPatients] = useState<CaregiverPatientRecord[]>(() =>
    isRuntimeDemoModeEnabled() ? structuredClone(INITIAL_CAREGIVER_PATIENTS) : []
  );
  const [activePrescriptionId, setActivePrescriptionId] = useState<string>(() =>
    isRuntimeDemoModeEnabled() ? 'rx-ramesh-02' : ''
  );

  const [isLoadingOverview, setIsLoadingOverview] = useState<boolean>(
    () => !isRuntimeDemoModeEnabled()
  );
  const [overviewError, setOverviewError] = useState<string | null>(null);

  const [healthStatus, setHealthStatus] = useState<HealthCheckResponse | null>(
    null
  );
  const [healthError, setHealthError] = useState<string | null>(null);
  const [isCheckingHealth, setIsCheckingHealth] = useState<boolean>(true);

  const recheckHealth = useCallback(async () => {
    setIsCheckingHealth(true);
    setHealthError(null);
    try {
      const status = await checkHealth();
      setHealthStatus(status);
    } catch (err) {
      setHealthStatus(null);
      setHealthError(parseApiError(err).message);
    } finally {
      setIsCheckingHealth(false);
    }
  }, []);

  const refreshOverview = useCallback(async () => {
    if (isRuntimeDemoModeEnabled()) {
      setIsLoadingOverview(false);
      setOverviewError(null);
      setPrescriptions([
        ...structuredClone(INITIAL_PRESCRIPTIONS),
        structuredClone(DEMO_SYNTHETIC_PRESCRIPTION),
      ]);
      setPatients(structuredClone(INITIAL_CAREGIVER_PATIENTS));
      setActivePrescriptionId((prev) => prev || 'rx-ramesh-02');
      return;
    }

    setIsLoadingOverview(true);
    setOverviewError(null);
    try {
      const overview = await fetchCaregiverOverview();
      setPrescriptions(overview.prescriptions);
      setPatients(overview.patients);
      setActivePrescriptionId((prev) => {
        if (prev && overview.prescriptions.some((rx) => rx.id === prev)) {
          return prev;
        }
        const pending = overview.prescriptions.find((rx) => !rx.verified);
        return pending?.id || overview.prescriptions[0]?.id || '';
      });
    } catch (err) {
      setOverviewError(parseApiError(err).message);
    } finally {
      setIsLoadingOverview(false);
    }
  }, []);

  useEffect(() => {
    recheckHealth();
    refreshOverview();
  }, [isDemoMode, recheckHealth, refreshOverview]);

  const toggleDemoMode = useCallback((enabled: boolean) => {
    if (DEMO_CONFIG.isEnvDemoForced && !enabled) {
      return;
    }
    setRuntimeDemoMode(enabled);
    setIsDemoMode(enabled);
  }, []);

  const getPrescriptionById = useCallback(
    (id?: string) => {
      const targetId = id || activePrescriptionId;
      return prescriptions.find((rx) => rx.id === targetId);
    },
    [prescriptions, activePrescriptionId]
  );

  const addOrUpdatePrescription = useCallback((record: PrescriptionRecord) => {
    setPrescriptions((prev) => {
      const exists = prev.some((item) => item.id === record.id);
      if (exists) {
        return prev.map((item) => (item.id === record.id ? record : item));
      }
      return [record, ...prev];
    });

    setPatients((prev) => {
      const hasRx = prev.some((p) => p.prescriptionIds.includes(record.id));
      if (hasRx) {
        return prev.map((p) =>
          p.prescriptionIds.includes(record.id)
            ? {
                ...p,
                name: record.patientName || p.name,
                preferredLanguage: record.preferredLanguage,
              }
            : p
        );
      }

      const existingPatient = prev.find((p) => p.id === record.patientId);
      if (existingPatient) {
        return prev.map((p) =>
          p.id === record.patientId
            ? {
                ...p,
                preferredLanguage: record.preferredLanguage,
                prescriptionIds: [record.id, ...p.prescriptionIds],
              }
            : p
        );
      }

      return [
        {
          id: record.patientId || `pat-${record.id}`,
          name: record.patientName,
          age: record.patientAge,
          relationLabel: record.isDemo
            ? 'Synthetic Demo Patient'
            : 'Uploaded Prescription',
          preferredLanguage: record.preferredLanguage,
          caregiverName: 'Assigned Caregiver',
          prescriptionIds: [record.id],
          lastVisitDate: record.prescriptionDate,
        },
        ...prev,
      ];
    });

    setActivePrescriptionId(record.id);
  }, []);

  const updateLanguagePreference = useCallback(
    async (id: string, lang: LanguageCode): Promise<PrescriptionRecord | void> => {
      if (!isRuntimeDemoModeEnabled()) {
        const updated = await updatePrescriptionLanguage(id, lang);
        addOrUpdatePrescription(updated);
        return updated;
      }

      setPrescriptions((prev) =>
        prev.map((rx) =>
          rx.id === id ? { ...rx, preferredLanguage: lang } : rx
        )
      );
      setPatients((prev) =>
        prev.map((p) =>
          p.prescriptionIds.includes(id) ? { ...p, preferredLanguage: lang } : p
        )
      );
    },
    [addOrUpdatePrescription]
  );

  const resetDemoPrescription = useCallback(() => {
    const freshDemo = structuredClone(DEMO_SYNTHETIC_PRESCRIPTION);
    setPrescriptions((prev) => {
      const exists = prev.some((rx) => rx.id === freshDemo.id);
      if (!exists) return prev;
      return prev.map((rx) => (rx.id === freshDemo.id ? freshDemo : rx));
    });
    return freshDemo;
  }, []);

  return (
    <PrescriptionContext.Provider
      value={{
        prescriptions,
        patients,
        activePrescriptionId,
        setActivePrescriptionId,
        getPrescriptionById,
        addOrUpdatePrescription,
        updateLanguagePreference,
        resetDemoPrescription,
        isDemoMode,
        isEnvDemoForced: DEMO_CONFIG.isEnvDemoForced,
        toggleDemoMode,
        isLoadingOverview,
        overviewError,
        refreshOverview,
        healthStatus,
        healthError,
        isCheckingHealth,
        recheckHealth,
      }}
    >
      {children}
    </PrescriptionContext.Provider>
  );
}

export function usePrescriptions(): PrescriptionContextValue {
  const ctx = useContext(PrescriptionContext);
  if (!ctx) {
    throw new Error(
      'usePrescriptions must be used inside PrescriptionProvider'
    );
  }
  return ctx;
}
