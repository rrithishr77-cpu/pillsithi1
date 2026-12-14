# PillSathi Frontend

PillSathi converts handwritten and printed medical prescriptions into clinician-verified visual schedules and spoken medication guidance in Tamil, Hindi, Bengali, Telugu, and English for patients with low literacy.

## Tech Stack

- **Framework:** React 19 + TypeScript + Vite
- **Routing:** React Router (`react-router-dom`)
- **UI & Styling:** Tailwind CSS v4 + shadcn/ui (Radix UI primitives) + Lucide Icons
- **HTTP Client:** Axios (`src/services/api.ts`)

## Frontend Setup

1. **Install dependencies:**
   ```bash
   npm install
   ```

2. **Configure environment variables:**
   Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

   Edit `.env`:
   - **Real FastAPI Integration:**
     ```env
     VITE_API_BASE_URL="http://localhost:8000"
     VITE_DEMO_MODE="false"
     ```
   - **Standalone Explicit Demo Mode (synthetic JSON):**
     ```env
     VITE_API_BASE_URL=""
     VITE_DEMO_MODE="true"
     ```

3. **Run the development server:**
   ```bash
   npm run dev
   ```
   The frontend runs on `http://localhost:3000`.

4. **Type-check and build for production:**
   ```bash
   npm run lint
   npm run build
   ```

---

## Python FastAPI Backend Integration

All HTTP communication lives in a single typed service layer at `src/services/api.ts`, using an Axios instance configured with `VITE_API_BASE_URL`.

### Planned Backend Endpoints

| Operation | Method & Path | Frontend Function |
| :--- | :--- | :--- |
| Health check | `GET /api/health` | `checkHealth()` |
| Prescription upload | `POST /api/prescriptions/upload` | `uploadPrescription(payload, onProgress)` |
| Prescription extraction | `POST /api/prescriptions/{id}/extract` | `extractPrescription(id)` |
| Fetch prescription | `GET /api/prescriptions/{id}` | `fetchPrescription(id)` |
| Save verification | `POST /api/prescriptions/{id}/verify` | `verifyPrescription(id, payload)` |
| Translate instructions | `POST /api/prescriptions/{id}/translate` | `translatePrescription(id, language)` |
| Generate spoken audio | `POST /api/prescriptions/{id}/audio` | `generateAudio(id, payload)` |
| Fetch patient plan | `GET /api/prescriptions/{id}/plan` | `fetchPatientMedicationPlan(id)` |

### Clinical Verification & Safety Contract

- **No Automatic Verification:** Uploaded and extracted prescriptions must return `verified: false` and `status: "pending_verification"`.
- **Patient Plan Gate:** Both the FastAPI backend (`GET /api/prescriptions/{id}/plan`) and the frontend (`isPrescriptionApproved`) enforce `verified === true && status === "verified"` before displaying an approved Patient Medication Plan.
- **No Fake Fallbacks on Error:** When `VITE_DEMO_MODE="false"`, failed backend requests surface real HTTP and FastAPI `422` validation errors (`src/lib/validation.ts`) rather than falling back to mock data.
- **Validation Separation:** Client-side UX checks (`validatePrescriptionFile`, `validateVerificationForm`) live in `src/lib/validation.ts`, separate from server-side schema and clinical validation enforced by FastAPI.
- **API Key Security:** Gemini, Sarvam, ElevenLabs, and any other AI/TTS provider API keys belong strictly in the Python FastAPI server environment—never in frontend `VITE_*` variables or client bundles.
