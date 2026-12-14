import React, { useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  FileImage,
  FileText,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/src/components/ui/card';
import { Input } from '@/src/components/ui/input';
import { Label } from '@/src/components/ui/label';
import { Progress } from '@/src/components/ui/progress';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/src/components/ui/select';
import { SafeImage } from '@/src/components/shared/SafeImage';
import { SUPPORTED_LANGUAGES } from '@/src/data/translations';
import {
  SAMPLE_RX_IMAGE_DISCHARGE,
  SAMPLE_RX_IMAGE_HANDWRITTEN,
} from '@/src/data/mockPrescriptions';
import { extractPrescription, uploadPrescription } from '@/src/services/api';
import { usePrescriptions } from '@/src/context/PrescriptionContext';
import { parseApiError, validatePrescriptionFile } from '@/src/lib/validation';
import { LanguageCode } from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

const ACCEPTED_MIME_TYPES = [
  'image/jpeg',
  'image/png',
  'image/webp',
  'image/jpg',
];
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB

interface SelectedFileState {
  file?: File;
  name: string;
  sizeBytes: number;
  previewUrl: string;
  isObjectUrl?: boolean;
  sampleKey?: 'rx_handwritten' | 'rx_discharge';
}

export function UploadPage() {
  const navigate = useNavigate();
  const { addOrUpdatePrescription } = usePrescriptions();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [selectedFile, setSelectedFile] = useState<SelectedFileState | null>(null);
  const [patientName, setPatientName] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState<LanguageCode>('ta');
  const [validationError, setValidationError] = useState<string | null>(null);
  const [uploadedPrescriptionId, setUploadedPrescriptionId] = useState<string | null>(null);
  const [isExtracting, setIsExtracting] = useState(false);
  const [stageLabel, setStageLabel] = useState<'uploading' | 'extracting'>('uploading');
  const [progress, setProgress] = useState(0);

  const handleFileValidation = (file: File) => {
    setValidationError(null);
    setUploadedPrescriptionId(null);

    const validation = validatePrescriptionFile(file);
    if (!validation.valid) {
      setValidationError(validation.error || 'Invalid prescription image.');
      return;
    }

    if (selectedFile?.isObjectUrl) {
      URL.revokeObjectURL(selectedFile.previewUrl);
    }

    const objectUrl = URL.createObjectURL(file);
    setSelectedFile({
      file,
      name: file.name,
      sizeBytes: file.size,
      previewUrl: objectUrl,
      isObjectUrl: true,
    });
  };

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) {
      handleFileValidation(file);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      handleFileValidation(file);
    }
  };

  const loadSamplePrescription = (sampleType: 'rx_handwritten' | 'rx_discharge') => {
    setValidationError(null);
    setUploadedPrescriptionId(null);
    if (sampleType === 'rx_handwritten') {
      setSelectedFile({
        name: 'Oakwood_Clinic_Handwritten_Rx.jpg',
        sizeBytes: 642000,
        previewUrl: SAMPLE_RX_IMAGE_HANDWRITTEN,
        sampleKey: 'rx_handwritten',
      });
      if (!patientName) setPatientName('Meenakshi Sundaram');
    } else {
      setSelectedFile({
        name: 'Cityside_Outpatient_Discharge_Rx.jpg',
        sizeBytes: 518000,
        previewUrl: SAMPLE_RX_IMAGE_DISCHARGE,
        sampleKey: 'rx_discharge',
      });
      if (!patientName) setPatientName('Ramesh Verma');
    }
  };

  const clearSelectedFile = () => {
    if (selectedFile?.isObjectUrl) {
      URL.revokeObjectURL(selectedFile.previewUrl);
    }
    setSelectedFile(null);
    setUploadedPrescriptionId(null);
    setValidationError(null);
    setProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleExtractPrescription = async () => {
    if (!selectedFile) {
      setValidationError(
        'Please upload a prescription image or load a sample prescription first.'
      );
      return;
    }

    setValidationError(null);
    setIsExtracting(true);
    setStageLabel(uploadedPrescriptionId ? 'extracting' : 'uploading');
    setProgress(uploadedPrescriptionId ? 65 : 10);

    try {
      let targetId = uploadedPrescriptionId;
      if (!targetId) {
        const uploaded = await uploadPrescription(
          {
            file: selectedFile.file,
            fileName: selectedFile.name,
            fileSizeBytes: selectedFile.sizeBytes,
            previewUrl: selectedFile.previewUrl,
            preferredLanguage,
            patientName,
            sampleKey: selectedFile.sampleKey,
          },
          (pct) => setProgress(Math.min(60, Math.round(pct * 0.6)))
        );
        targetId = uploaded.id;
        setUploadedPrescriptionId(targetId);
      }

      setStageLabel('extracting');
      setProgress(75);

      const extracted = await extractPrescription(targetId);
      setProgress(100);

      addOrUpdatePrescription(extracted);
      navigate(`/verify/${extracted.id}`);
    } catch (err) {
      const apiErr = parseApiError(err);
      setValidationError(apiErr.message);
      setIsExtracting(false);
      setProgress(0);
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="mb-8 space-y-2">
        <p className="text-sm font-semibold text-[#0D7377]">
          Step 1 of 3 · Prescription Intake
        </p>
        <h1 className="font-display text-3xl font-bold tracking-tight text-[#0F2744]">
          Upload Prescription for Extraction
        </h1>
        <p className="max-w-2xl text-base text-[#475569]">
          Upload a clear photograph of a handwritten or printed prescription.
          Extracted fields always start in Pending Verification for clinician
          or caregiver review.
        </p>
      </div>

      <div className="grid gap-8 lg:grid-cols-12">
        {/* Left: Dropzone & Preview */}
        <div className="lg:col-span-7 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Prescription Image</CardTitle>
              <CardDescription>
                Accepted formats: JPG, PNG, WebP up to 10 MB. Ensure medicine
                names and dosages are clearly framed.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              {!selectedFile ? (
                <div
                  role="region"
                  aria-label="Prescription file dropzone"
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDragging(true);
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                  className={cn(
                    'flex min-h-[290px] flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors',
                    isDragging
                      ? 'border-[#0D7377] bg-[#F0FDFA]'
                      : 'border-[#CBD5E1] bg-[#FAF9F6] hover:border-[#0D7377]/60'
                  )}
                >
                  <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-xl border border-[#E2DDD3] bg-white">
                    <UploadCloud className="h-7 w-7 text-[#0D7377]" aria-hidden="true" />
                  </div>
                  <p className="font-display text-base font-semibold text-[#0F2744]">
                    Drag and drop your prescription photo here
                  </p>
                  <p className="mt-1 text-sm text-[#475569]">
                    or browse directly from your device
                  </p>

                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                    onChange={handleFileInputChange}
                    className="sr-only"
                    id="prescription-file-input"
                  />

                  <Button
                    type="button"
                    variant="outline"
                    className="mt-5"
                    onClick={() => fileInputRef.current?.click()}
                  >
                    <FileImage className="h-4 w-4" aria-hidden="true" />
                    Browse Files
                  </Button>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="overflow-hidden rounded-xl border border-[#E2DDD3] bg-[#F2EFE9]">
                    <SafeImage
                      src={selectedFile.previewUrl}
                      alt={`Preview of ${selectedFile.name}`}
                      fallbackTitle={selectedFile.name}
                      className="max-h-[420px] w-full object-contain bg-[#F2EFE9]"
                    />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] px-4 py-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <FileText className="h-5 w-5 shrink-0 text-[#0D7377]" aria-hidden="true" />
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-[#0F2744]">
                          {selectedFile.name}
                        </p>
                        <p className="font-mono-tabular text-xs text-[#475569]">
                          {formatBytes(selectedFile.sizeBytes)} · Validated image
                        </p>
                      </div>
                    </div>

                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={clearSelectedFile}
                      disabled={isExtracting}
                      className="text-[#B91C1C] hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                      Remove
                    </Button>
                  </div>
                </div>
              )}

              {validationError && (
                <div
                  role="alert"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-sm text-[#B91C1C]"
                >
                  <div className="flex items-start gap-3 min-w-0 flex-1">
                    <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                    <span>{validationError}</span>
                  </div>
                  {selectedFile && !isExtracting && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={handleExtractPrescription}
                      className="border-[#FECACA] bg-white text-[#B91C1C] hover:bg-[#FEF2F2]"
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      {uploadedPrescriptionId ? 'Retry Extraction' : 'Retry'}
                    </Button>
                  )}
                </div>
              )}

              {/* Sample prescription demo buttons */}
              <div className="border-t border-[#E2DDD3] pt-5">
                <p className="text-xs font-semibold text-[#475569]">
                  No prescription photo handy? Load a synthetic sample:
                </p>
                <div className="mt-3 flex flex-wrap gap-3">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={isExtracting}
                    onClick={() => loadSamplePrescription('rx_handwritten')}
                  >
                    Load Sample Clinic Rx (Handwritten)
                  </Button>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={isExtracting}
                    onClick={() => loadSamplePrescription('rx_discharge')}
                  >
                    Load Sample Pharmacy Sheet (Printed)
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Right: Settings, Language, Extract CTA */}
        <div className="lg:col-span-5 space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Patient &amp; Language Settings</CardTitle>
              <CardDescription>
                Choose the spoken and visual language for the patient&apos;s
                verified medication plan.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-5">
              <div className="space-y-2">
                <Label htmlFor="patient-name-input">
                  Patient Name <span className="font-normal text-[#64748B]">(Optional)</span>
                </Label>
                <Input
                  id="patient-name-input"
                  value={patientName}
                  onChange={(e) => setPatientName(e.target.value)}
                  placeholder="e.g. Meenakshi Sundaram"
                  disabled={isExtracting}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="preferred-language-select">
                  Preferred Patient Language
                </Label>
                <Select
                  value={preferredLanguage}
                  onValueChange={(val) => setPreferredLanguage(val as LanguageCode)}
                  disabled={isExtracting}
                >
                  <SelectTrigger id="preferred-language-select">
                    <SelectValue placeholder="Select language" />
                  </SelectTrigger>
                  <SelectContent>
                    {SUPPORTED_LANGUAGES.map((lang) => (
                      <SelectItem key={lang.code} value={lang.code}>
                        {lang.nativeName} ({lang.name})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              {isExtracting && (
                <div className="space-y-2.5 rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4">
                  <div className="flex items-center justify-between text-xs font-semibold text-[#0F2744]">
                    <span className="flex items-center gap-2">
                      <Loader2 className="h-4 w-4 animate-spin text-[#0D7377]" aria-hidden="true" />
                      {stageLabel === 'uploading' && 'Uploading prescription image...'}
                      {stageLabel === 'extracting' && 'Extracting medicines and flagging uncertainties...'}
                    </span>
                    <span className="font-mono-tabular">{progress}%</span>
                  </div>
                  <Progress value={progress} />
                </div>
              )}

              <Button
                type="button"
                variant="teal"
                size="lg"
                className="w-full"
                disabled={!selectedFile || isExtracting}
                onClick={handleExtractPrescription}
              >
                {isExtracting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    Extracting Prescription...
                  </>
                ) : (
                  <>
                    Extract Prescription for Verification
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </>
                )}
              </Button>
            </CardContent>
          </Card>

          <Card className="bg-[#FFFBEB] border-[#FDE68A]">
            <CardContent className="p-5 flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[#B45309]" aria-hidden="true" />
              <div className="space-y-1 text-sm text-[#0F2744]">
                <p className="font-semibold text-[#B45309]">
                  Mandatory Human Verification Gate
                </p>
                <p className="leading-relaxed text-[#475569]">
                  Extracted prescriptions are never marked verified automatically.
                  You will review every medicine, strength, timing, and food rule
                  next before generating the patient&apos;s plan.
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
