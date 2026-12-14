-- PillSathi Supabase PostgreSQL Schema Alignment Migration (Idempotent)
-- Preserves all existing tables, columns, rows, and foreign-key relationships.
-- Ensures compatibility across patients, prescriptions, medicines,
-- verification_logs, translations, and medication_audio.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Patients table
CREATE TABLE IF NOT EXISTS public.patients (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    display_name text NOT NULL,
    preferred_language text DEFAULT 'ta',
    accessibility_mode text DEFAULT 'both',
    created_at timestamptz DEFAULT now()
);

-- 2. Prescriptions table (stores separated extracted_json and verified_json)
CREATE TABLE IF NOT EXISTS public.prescriptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    patient_id uuid REFERENCES public.patients(id) ON DELETE SET NULL,
    original_file_path text NOT NULL,
    extraction_status text DEFAULT 'pending',
    verification_status text DEFAULT 'pending_verification',
    extracted_json jsonb,
    verified_json jsonb,
    verified_by text,
    verified_at timestamptz,
    created_at timestamptz DEFAULT now()
);

ALTER TABLE public.prescriptions
    ADD COLUMN IF NOT EXISTS patient_id uuid REFERENCES public.patients(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS original_file_path text,
    ADD COLUMN IF NOT EXISTS extraction_status text DEFAULT 'pending',
    ADD COLUMN IF NOT EXISTS verification_status text DEFAULT 'pending_verification',
    ADD COLUMN IF NOT EXISTS extracted_json jsonb,
    ADD COLUMN IF NOT EXISTS verified_json jsonb,
    ADD COLUMN IF NOT EXISTS verified_by text,
    ADD COLUMN IF NOT EXISTS verified_at timestamptz,
    ADD COLUMN IF NOT EXISTS created_at timestamptz DEFAULT now();

CREATE INDEX IF NOT EXISTS idx_prescriptions_patient_id
    ON public.prescriptions(patient_id);
CREATE INDEX IF NOT EXISTS idx_prescriptions_verification_status
    ON public.prescriptions(verification_status);

-- 3. Medicines table (structured extracted & verified medications)
CREATE TABLE IF NOT EXISTS public.medicines (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id uuid REFERENCES public.prescriptions(id) ON DELETE CASCADE,
    name text NOT NULL,
    strength text,
    dosage_form text,
    prescribed_dose text,
    frequency text,
    timing jsonb,
    food_relation text,
    duration text,
    special_instructions text,
    extraction_confidence double precision,
    needs_verification boolean DEFAULT true
);

CREATE INDEX IF NOT EXISTS idx_medicines_prescription_id
    ON public.medicines(prescription_id);

-- 4. Verification Logs (immutable clinician review audit trail)
CREATE TABLE IF NOT EXISTS public.verification_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id uuid REFERENCES public.prescriptions(id) ON DELETE CASCADE,
    reviewer_id text NOT NULL,
    previous_data jsonb,
    corrected_data jsonb,
    verification_status text NOT NULL,
    timestamp timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_verification_logs_prescription_id
    ON public.verification_logs(prescription_id);

-- 5. Translations table (verified localized instructions per medicine & language)
CREATE TABLE IF NOT EXISTS public.translations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id uuid REFERENCES public.prescriptions(id) ON DELETE CASCADE,
    medicine_id uuid REFERENCES public.medicines(id) ON DELETE CASCADE,
    target_language text NOT NULL,
    translated_text text NOT NULL,
    review_status text DEFAULT 'verified',
    created_at timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_translations_prescription_id
    ON public.translations(prescription_id);

-- 6. Medication Audio table (references generated audio objects in private storage)
CREATE TABLE IF NOT EXISTS public.medication_audio (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    prescription_id uuid REFERENCES public.prescriptions(id) ON DELETE CASCADE,
    language text NOT NULL,
    audio_storage_path text NOT NULL,
    generation_status text DEFAULT 'ready',
    created_at timestamptz DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_medication_audio_prescription_id
    ON public.medication_audio(prescription_id);
