import React, { createContext, useContext, useState, useCallback } from 'react';
import {
  CaregiverPatientRecord,
  LanguageCode,
  PrescriptionRecord,
} from '@/src/types/prescription';
import {
  DEMO_SYNTHETIC_PRESCRIPTION,
  INITIAL_CAREGIVER_PATIENTS,
  INITIAL_PRESCRIPTIONS,
} from '@/src/data/mockPrescriptions';

interface PrescriptionContextValue {
  prescriptions: PrescriptionRecord[];
  patients: CaregiverPatientRecord[];
  activePrescriptionId: string;
  setActivePrescriptionId: (id: string) => void;
  getPrescriptionById: (id?: string) => PrescriptionRecord | undefined;
  addOrUpdatePrescription: (record: PrescriptionRecord) => void;
  updateLanguagePreference: (id: string, lang: LanguageCode) => void;
  resetDemoPrescription: () => PrescriptionRecord;
}

const PrescriptionContext = createContext<PrescriptionContextValue | null>(null);

export function PrescriptionProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [prescriptions, setPrescriptions] = useState<PrescriptionRecord[]>(() => [
    ...INITIAL_PRESCRIPTIONS,
    structuredClone(DEMO_SYNTHETIC_PRESCRIPTION),
  ]);
  const [patients, setPatients] = useState<CaregiverPatientRecord[]>(
    INITIAL_CAREGIVER_PATIENTS
  );
  const [activePrescriptionId, setActivePrescriptionId] = useState<string>(
    'rx-ramesh-02'
  );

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

    if (record.patientId === 'pat-new') {
      setPatients((prev) => {
        const exists = prev.some((p) =>
          p.prescriptionIds.includes(record.id)
        );
        if (exists) return prev;
        return [
          {
            id: `pat-${record.id}`,
            name: record.patientName,
            age: record.patientAge,
            relationLabel: 'Uploaded Prescription',
            preferredLanguage: record.preferredLanguage,
            caregiverName: 'Assigned Caregiver',
            prescriptionIds: [record.id],
            lastVisitDate: record.prescriptionDate,
          },
          ...prev,
        ];
      });
    }

    setActivePrescriptionId(record.id);
  }, []);

  const updateLanguagePreference = useCallback(
    (id: string, lang: LanguageCode) => {
      setPrescriptions((prev) =>
        prev.map((rx) =>
          rx.id === id ? { ...rx, preferredLanguage: lang } : rx
        )
      );
    },
    []
  );

  const resetDemoPrescription = useCallback(() => {
    const freshDemo = structuredClone(DEMO_SYNTHETIC_PRESCRIPTION);
    setPrescriptions((prev) =>
      prev.map((rx) => (rx.id === freshDemo.id ? freshDemo : rx))
    );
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
