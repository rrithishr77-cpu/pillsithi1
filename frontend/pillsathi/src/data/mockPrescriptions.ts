import {
  CaregiverPatientRecord,
  PrescriptionRecord,
} from '@/src/types/prescription';

export const SAMPLE_RX_IMAGE_HANDWRITTEN =
  '/src/assets/images/sample_prescription_rx_1797177782972.jpg';

export const SAMPLE_RX_IMAGE_DISCHARGE =
  '/src/assets/images/sample_prescription_discharge_1797177784550.jpg';

export const HERO_IMAGE =
  '/src/assets/images/hero_pillsathi_care_1797177784609.jpg';

export const CAREGIVER_CLINIC_IMAGE =
  '/src/assets/images/caregiver_clinic_preview_1797177785611.jpg';

export const INITIAL_PRESCRIPTIONS: PrescriptionRecord[] = [
  {
    id: 'rx-lakshmi-01',
    patientId: 'pat-lakshmi',
    patientName: 'Lakshmi Narayanan',
    patientAge: 67,
    preferredLanguage: 'ta',
    prescribedBy: 'Dr. Elizabeth Harper, MD',
    clinicName: 'Oakwood Medical Clinic',
    prescriptionDate: '2026-12-10',
    uploadedAt: '2026-12-10 09:42',
    imageUrl: SAMPLE_RX_IMAGE_HANDWRITTEN,
    imageLabel: 'Handwritten Clinic Prescription',
    verified: true,
    status: 'verified',
    verifiedBy: 'K. Raghavan, Clinical Pharmacist',
    verifiedAt: '2026-12-10 10:05',
    reviewerNotes:
      'All three chronic medications confirmed against clinic sheet. Pantoprazole scheduled strictly before breakfast.',
    medications: [
      {
        id: 'med-metformin-1',
        medicineName: 'Metformin',
        strength: '500 mg',
        dosage: '1 tablet',
        frequency: 'Twice daily',
        timing: 'Morning and Night',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 tablet' },
          afternoon: { enabled: false, pillCount: 0, label: '' },
          night: { enabled: true, pillCount: 1, label: '1 tablet' },
        },
        foodInstruction: 'with_food',
        durationDays: 30,
        specialInstructions:
          'Take with morning and evening meals to reduce stomach upset.',
        pillShape: 'oval',
        pillColor: '#FFFFFF',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {
          en: {
            instructionLine:
              'Take 1 tablet in the morning and 1 tablet at night with meals.',
            foodLabel: 'With food',
            spokenScript:
              'Metformin 500 milligram. Take 1 tablet in the morning with breakfast, and 1 tablet at night with dinner, for 30 days.',
          },
          ta: {
            instructionLine:
              'காலை உணவோடு 1 மாத்திரை, இரவு உணவோடு 1 மாத்திரை எடுத்துக்கொள்ளவும்.',
            foodLabel: 'உணவுடன்',
            spokenScript:
              'மெட்ஃபார்மின் 500 மில்லிகிராம். காலை உணவோடு 1 மாத்திரை மற்றும் இரவு உணவோடு 1 மாத்திரை என 30 நாட்களுக்கு எடுத்துக்கொள்ளவும்.',
          },
          hi: {
            instructionLine: 'सुबह और रात भोजन के साथ 1-1 गोली लें।',
            foodLabel: 'खाने के साथ',
            spokenScript:
              'मेटफॉर्मिन 500 मिलीग्राम। सुबह नाश्ते के साथ 1 गोली और रात के खाने के साथ 1 गोली, 30 दिनों तक लें।',
          },
          bn: {
            instructionLine: 'সকালে ও রাতে খাবারের সাথে ১টি করে ট্যাবলেট খান।',
            foodLabel: 'খাবারের সাথে',
            spokenScript:
              'মেটফরমিন ৫০০ মিলিগ্রাম। সকালে খাবারের সাথে ১টি ট্যাবলেট এবং রাতে খাবারের সাথে ১টি ট্যাবলেট, ৩০ দিন খাবেন।',
          },
          te: {
            instructionLine:
              'ఉదయం మరియు రాత్రి భోజనంతో పాటు 1 మాత్ర వేసుకోండి.',
            foodLabel: 'భోజనంతో పాటు',
            spokenScript:
              'మెట్‌ఫార్మిన్ 500 మిల్లీగ్రాములు. ఉదయం అల్పాహారంతో 1 మాత్ర మరియు రాత్రి భోజనంతో 1 మాత్ర 30 రోజుల పాటు వేసుకోండి.',
          },
        },
      },
      {
        id: 'med-amlodipine-2',
        medicineName: 'Amlodipine',
        strength: '5 mg',
        dosage: '1 tablet',
        frequency: 'Once daily',
        timing: 'Morning',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 tablet' },
          afternoon: { enabled: false, pillCount: 0, label: '' },
          night: { enabled: false, pillCount: 0, label: '' },
        },
        foodInstruction: 'after_food',
        durationDays: 30,
        specialInstructions:
          'For blood pressure. Stand up slowly if feeling dizzy.',
        pillShape: 'round',
        pillColor: '#FDE68A',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {
          en: {
            instructionLine: 'Take 1 tablet every morning after breakfast.',
            foodLabel: 'After food',
            spokenScript:
              'Amlodipine 5 milligram. Take 1 tablet every morning after breakfast for 30 days.',
          },
          ta: {
            instructionLine:
              'தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை எடுத்துக்கொள்ளவும்.',
            foodLabel: 'உணவுக்குப் பின்',
            spokenScript:
              'அம்லோடிபைன் 5 மில்லிகிராம். தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை 30 நாட்களுக்கு எடுத்துக்கொள்ளவும்.',
          },
          hi: {
            instructionLine: 'रोज़ सुबह नाश्ते के बाद 1 गोली लें।',
            foodLabel: 'खाने के बाद',
            spokenScript:
              'एम्लोडिपाइन 5 मिलीग्राम। रोज़ सुबह नाश्ते के बाद 1 गोली 30 दिनों तक लें।',
          },
          bn: {
            instructionLine: 'প্রতিদিন সকালে খাবারের পরে ১টি ট্যাবলেট খান।',
            foodLabel: 'খাবারের পরে',
            spokenScript:
              'অ্যামলোডিপাইন ৫ মিলিগ্রাম। প্রতিদিন সকালে খাবারের পরে ১টি ট্যাবলেট ৩০ দিন খাবেন।',
          },
          te: {
            instructionLine:
              'ప్రతి రోజు ఉదయం అల్పాహారం తర్వాత 1 మాత్ర వేసుకోండి.',
            foodLabel: 'భోజనం తర్వాత',
            spokenScript:
              'ఆమ్లోడిపైన్ 5 మిల్లీగ్రాములు. ప్రతి రోజు ఉదయం అల్పాహారం తర్వాత 1 మాత్ర 30 రోజుల పాటు వేసుకోండి.',
          },
        },
      },
      {
        id: 'med-pantoprazole-3',
        medicineName: 'Pantoprazole',
        strength: '40 mg',
        dosage: '1 capsule',
        frequency: 'Once daily',
        timing: 'Early Morning',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 capsule' },
          afternoon: { enabled: false, pillCount: 0, label: '' },
          night: { enabled: false, pillCount: 0, label: '' },
        },
        foodInstruction: 'before_food',
        durationDays: 30,
        specialInstructions: 'Swallow whole 30 minutes before breakfast.',
        pillShape: 'capsule',
        pillColor: '#BAE6FD',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {
          en: {
            instructionLine: 'Take 1 capsule in the morning before breakfast.',
            foodLabel: 'Before food',
            spokenScript:
              'Pantoprazole 40 milligram. Swallow 1 capsule whole every morning 30 minutes before breakfast for 30 days.',
          },
          ta: {
            instructionLine:
              'காலை உணவுக்கு 30 நிமிடம் முன் 1 கேப்சூல் விழுங்கவும்.',
            foodLabel: 'உணவுக்கு முன்',
            spokenScript:
              'பான்டோபிரசோல் 40 மில்லிகிராம். தினமும் காலை உணவுக்கு 30 நிமிடம் முன் 1 கேப்சூலை முழுதாக விழுங்கவும்.',
          },
          hi: {
            instructionLine: 'सुबह नाश्ते से 30 मिनट पहले 1 कैप्सूल निगलें।',
            foodLabel: 'खाने से पहले',
            spokenScript:
              'पैंटोप्राजोल 40 मिलीग्राम। हर सुबह नाश्ते से 30 मिनट पहले 1 कैप्सूल पानी के साथ निगलें।',
          },
          bn: {
            instructionLine: 'সকালে নাশতার ৩০ মিনিট আগে ১টি ক্যাপসুল খান।',
            foodLabel: 'খাবারের আগে',
            spokenScript:
              'প্যান্টোপ্রাজল ৪০ মিলিগ্রাম। প্রতিদিন সকালে খাবারের ৩০ মিনিট আগে ১টি ক্যাপসুল গিলে খাবেন।',
          },
          te: {
            instructionLine:
              'ఉదయం అల్పాహారానికి 30 నిమిషాల ముందు 1 క్యాప్సూల్ వేసుకోండి.',
            foodLabel: 'భోజనానికి ముందు',
            spokenScript:
              'పాంటోప్రజోల్ 40 మిల్లీగ్రాములు. ప్రతి రోజు ఉదయం అల్పాహారానికి 30 నిమిషాల ముందు 1 క్యాప్సూల్ మింగండి.',
          },
        },
      },
    ],
  },
  {
    id: 'rx-ramesh-02',
    patientId: 'pat-ramesh',
    patientName: 'Ramesh Verma',
    patientAge: 62,
    preferredLanguage: 'hi',
    prescribedBy: 'Dr. Emily R. Hayes',
    clinicName: 'Cityside Community Hospital',
    prescriptionDate: '2026-12-12',
    uploadedAt: '2026-12-12 16:15',
    imageUrl: SAMPLE_RX_IMAGE_DISCHARGE,
    imageLabel: 'Printed Outpatient Pharmacy Sheet',
    verified: false,
    status: 'pending_verification',
    medications: [
      {
        id: 'med-amoxicillin-1',
        medicineName: 'Amoxicillin',
        strength: '500 mg',
        dosage: '1 capsule',
        frequency: 'Every 8 hours (3 times daily)',
        timing: 'Morning, Afternoon, Night',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 capsule' },
          afternoon: { enabled: true, pillCount: 1, label: '1 capsule' },
          night: { enabled: true, pillCount: 1, label: '1 capsule' },
        },
        foodInstruction: 'unspecified',
        durationDays: 7,
        specialInstructions: 'Complete the full 7-day antibiotic course.',
        pillShape: 'capsule',
        pillColor: '#FCA5A5',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: {
            level: 'uncertain',
            note: 'Food timing is not printed on the pharmacy sheet. Confirm with prescriber or pharmacist.',
          },
          durationDays: { level: 'high' },
        },
        localized: {},
      },
      {
        id: 'med-paracetamol-2',
        medicineName: 'Paracetamol',
        strength: '650 mg',
        dosage: '1 tablet',
        frequency: 'Every 4–6 hours as needed',
        timing: 'As needed for fever or pain',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 tablet (if fever)' },
          afternoon: { enabled: true, pillCount: 1, label: '1 tablet (if fever)' },
          night: { enabled: false, pillCount: 0, label: '' },
        },
        foodInstruction: 'after_food',
        durationDays: null,
        specialInstructions:
          'Maximum 4 grams in 24 hours. Do not exceed 6 tablets per day.',
        pillShape: 'oval',
        pillColor: '#FFFFFF',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: {
            level: 'uncertain',
            note: 'PRN (as-needed) schedule detected. Confirm maximum daily limit with caregiver.',
          },
          timing: {
            level: 'uncertain',
            note: 'Confirm whether morning/afternoon/night reminders apply.',
          },
          foodInstruction: { level: 'high' },
          durationDays: {
            level: 'missing',
            note: 'Duration not stated on prescription. Do not guess; verify with clinician.',
          },
        },
        localized: {},
      },
    ],
  },
  {
    id: 'rx-ananya-03',
    patientId: 'pat-ananya',
    patientName: 'Ananya Chatterjee',
    patientAge: 71,
    preferredLanguage: 'bn',
    prescribedBy: 'Dr. S. Mukherjee',
    clinicName: 'Salt Lake Geriatric Clinic',
    prescriptionDate: '2026-12-08',
    uploadedAt: '2026-12-08 11:20',
    imageUrl: SAMPLE_RX_IMAGE_DISCHARGE,
    imageLabel: 'Geriatric Follow-up Prescription',
    verified: true,
    status: 'verified',
    verifiedBy: 'Priya Nair, Care Nurse',
    verifiedAt: '2026-12-08 11:45',
    medications: [
      {
        id: 'med-atorvastatin-1',
        medicineName: 'Atorvastatin',
        strength: '10 mg',
        dosage: '1 tablet',
        frequency: 'Once daily',
        timing: 'Night',
        schedule: {
          morning: { enabled: false, pillCount: 0, label: '' },
          afternoon: { enabled: false, pillCount: 0, label: '' },
          night: { enabled: true, pillCount: 1, label: '1 tablet' },
        },
        foodInstruction: 'after_food',
        durationDays: 30,
        specialInstructions: 'Take after dinner at the same time each night.',
        pillShape: 'round',
        pillColor: '#FFFFFF',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {
          bn: {
            instructionLine: 'প্রতিদিন রাতে খাবারের পরে ১টি ট্যাবলেট খান।',
            foodLabel: 'খাবারের পরে',
            spokenScript:
              'অ্যাটোরভাস্ট্যাটিন ১০ মিলিগ্রাম। প্রতিদিন রাতে খাবারের পরে ১টি ট্যাবলেট ৩০ দিন খাবেন।',
          },
          en: {
            instructionLine: 'Take 1 tablet every night after dinner.',
            foodLabel: 'After food',
            spokenScript:
              'Atorvastatin 10 milligram. Take 1 tablet every night after dinner for 30 days.',
          },
        },
      },
      {
        id: 'med-aspirin-2',
        medicineName: 'Aspirin (Enteric Coated)',
        strength: '75 mg',
        dosage: '1 tablet',
        frequency: 'Once daily',
        timing: 'Afternoon',
        schedule: {
          morning: { enabled: false, pillCount: 0, label: '' },
          afternoon: { enabled: true, pillCount: 1, label: '1 tablet' },
          night: { enabled: false, pillCount: 0, label: '' },
        },
        foodInstruction: 'after_food',
        durationDays: 30,
        specialInstructions: 'Do not crush or chew. Take after lunch.',
        pillShape: 'round',
        pillColor: '#FDE68A',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: { level: 'high' },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {
          bn: {
            instructionLine:
              'প্রতিদিন দুপুরে খাবারের পরে ১টি ট্যাবলেট খান। চিবাবেন না।',
            foodLabel: 'খাবারের পরে',
            spokenScript:
              'অ্যাসপিরিন ৭৫ মিলিগ্রাম। প্রতিদিন দুপুরে খাবারের পরে ১টি ট্যাবলেট পানি দিয়ে গিলে খাবেন।',
          },
          en: {
            instructionLine:
              'Take 1 tablet every afternoon after lunch. Swallow whole.',
            foodLabel: 'After food',
            spokenScript:
              'Aspirin 75 milligram. Swallow 1 tablet whole every afternoon after lunch for 30 days.',
          },
        },
      },
    ],
  },
  {
    id: 'rx-subbarao-04',
    patientId: 'pat-subbarao',
    patientName: 'Venkata Subba Rao',
    patientAge: 58,
    preferredLanguage: 'te',
    prescribedBy: 'Dr. M. Reddy',
    clinicName: 'Jubilee Community Health Center',
    prescriptionDate: '2026-12-13',
    uploadedAt: '2026-12-13 07:50',
    imageUrl: SAMPLE_RX_IMAGE_HANDWRITTEN,
    imageLabel: 'Diabetic Clinic Prescription',
    verified: false,
    status: 'pending_verification',
    medications: [
      {
        id: 'med-glimepiride-1',
        medicineName: 'Glimepiride',
        strength: '1 mg',
        dosage: '1 tablet',
        frequency: 'Once daily',
        timing: 'Morning',
        schedule: {
          morning: { enabled: true, pillCount: 1, label: '1 tablet' },
          afternoon: { enabled: false, pillCount: 0, label: '' },
          night: { enabled: false, pillCount: 0, label: '' },
        },
        foodInstruction: 'before_food',
        durationDays: 30,
        specialInstructions:
          'Take immediately before breakfast; do not skip meal.',
        pillShape: 'oval',
        pillColor: '#A7F3D0',
        uncertainty: {
          medicineName: { level: 'high' },
          strength: {
            level: 'uncertain',
            note: 'Handwriting could read 1 mg or 2 mg. Pharmacist must verify strength on original Rx.',
          },
          dosage: { level: 'high' },
          frequency: { level: 'high' },
          timing: { level: 'high' },
          foodInstruction: { level: 'high' },
          durationDays: { level: 'high' },
        },
        localized: {},
      },
    ],
  },
];

export const INITIAL_CAREGIVER_PATIENTS: CaregiverPatientRecord[] = [
  {
    id: 'pat-lakshmi',
    name: 'Lakshmi Narayanan',
    age: 67,
    relationLabel: 'Mother · Ward 4 Outpatient',
    preferredLanguage: 'ta',
    caregiverName: 'Arjun Narayanan',
    prescriptionIds: ['rx-lakshmi-01'],
    lastVisitDate: '2026-12-10',
  },
  {
    id: 'pat-ramesh',
    name: 'Ramesh Verma',
    age: 62,
    relationLabel: 'Father · Discharge Follow-up',
    preferredLanguage: 'hi',
    caregiverName: 'Neha Verma',
    prescriptionIds: ['rx-ramesh-02'],
    lastVisitDate: '2026-12-12',
  },
  {
    id: 'pat-ananya',
    name: 'Ananya Chatterjee',
    age: 71,
    relationLabel: 'Grandmother · Cardiac Care',
    preferredLanguage: 'bn',
    caregiverName: 'Rohan Chatterjee',
    prescriptionIds: ['rx-ananya-03'],
    lastVisitDate: '2026-12-08',
  },
  {
    id: 'pat-subbarao',
    name: 'Venkata Subba Rao',
    age: 58,
    relationLabel: 'Uncle · Diabetes Clinic',
    preferredLanguage: 'te',
    caregiverName: 'Srinivas Rao',
    prescriptionIds: ['rx-subbarao-04'],
    lastVisitDate: '2026-12-13',
  },
];

export const DEMO_SYNTHETIC_PRESCRIPTION: PrescriptionRecord = {
  id: 'rx-demo-tamil',
  patientId: 'pat-demo',
  patientName: 'Meenakshi Sundaram (Demo Patient)',
  patientAge: 64,
  preferredLanguage: 'ta',
  prescribedBy: 'Dr. Elizabeth Harper, MD',
  clinicName: 'Oakwood Medical Clinic (Synthetic Demo)',
  prescriptionDate: '2026-12-13',
  uploadedAt: '2026-12-13 08:00',
  imageUrl: SAMPLE_RX_IMAGE_HANDWRITTEN,
  imageLabel: 'Synthetic Clinic Prescription Sample',
  verified: false,
  status: 'pending_verification',
  isDemo: true,
  medications: [
    {
      id: 'demo-med-1',
      medicineName: 'Metformin',
      strength: '500 mg',
      dosage: '1 tablet',
      frequency: 'Twice daily (bid)',
      timing: 'Morning and Night',
      schedule: {
        morning: { enabled: true, pillCount: 1, label: '1 tablet' },
        afternoon: { enabled: false, pillCount: 0, label: '' },
        night: { enabled: true, pillCount: 1, label: '1 tablet' },
      },
      foodInstruction: 'with_food',
      durationDays: 30,
      specialInstructions:
        'Take with breakfast and dinner (#60 total tablets).',
      pillShape: 'oval',
      pillColor: '#FFFFFF',
      uncertainty: {
        medicineName: { level: 'high' },
        strength: { level: 'high' },
        dosage: { level: 'high' },
        frequency: {
          level: 'uncertain',
          note: 'Abbreviation "bid" extracted as twice daily — clinician to confirm Morning + Night split.',
        },
        timing: { level: 'high' },
        foodInstruction: { level: 'high' },
        durationDays: { level: 'high' },
      },
      localized: {
        ta: {
          instructionLine:
            'காலை உணவோடு 1 மாத்திரை, இரவு உணவோடு 1 மாத்திரை எடுத்துக்கொள்ளவும்.',
          foodLabel: 'உணவுடன்',
          spokenScript:
            'மெட்ஃபார்மின் 500 மில்லிகிராம். காலை உணவோடு 1 மாத்திரை மற்றும் இரவு உணவோடு 1 மாத்திரை என 30 நாட்களுக்கு எடுத்துக்கொள்ளவும்.',
        },
        en: {
          instructionLine:
            'Take 1 tablet in the morning and 1 tablet at night with food.',
          foodLabel: 'With food',
          spokenScript:
            'Metformin 500 milligram. Take 1 tablet in the morning with breakfast, and 1 tablet at night with dinner, for 30 days.',
        },
      },
    },
    {
      id: 'demo-med-2',
      medicineName: 'Amlodipine',
      strength: '5 mg',
      dosage: '1 tablet',
      frequency: 'Once daily',
      timing: 'Morning (am)',
      schedule: {
        morning: { enabled: true, pillCount: 1, label: '1 tablet' },
        afternoon: { enabled: false, pillCount: 0, label: '' },
        night: { enabled: false, pillCount: 0, label: '' },
      },
      foodInstruction: 'after_food',
      durationDays: 30,
      specialInstructions: 'Take each morning (#30 tablets).',
      pillShape: 'round',
      pillColor: '#FDE68A',
      uncertainty: {
        medicineName: { level: 'high' },
        strength: { level: 'high' },
        dosage: { level: 'high' },
        frequency: { level: 'high' },
        timing: { level: 'high' },
        foodInstruction: {
          level: 'uncertain',
          note: 'Prescription says "daily am" without specifying food. Confirm with pharmacist.',
        },
        durationDays: { level: 'high' },
      },
      localized: {
        ta: {
          instructionLine:
            'தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை எடுத்துக்கொள்ளவும்.',
          foodLabel: 'உணவுக்குப் பின்',
          spokenScript:
            'அம்லோடிபைன் 5 மில்லிகிராம். தினமும் காலை உணவுக்குப் பிறகு 1 மாத்திரை 30 நாட்களுக்கு எடுத்துக்கொள்ளவும்.',
        },
        en: {
          instructionLine: 'Take 1 tablet every morning after breakfast.',
          foodLabel: 'After food',
          spokenScript:
            'Amlodipine 5 milligram. Take 1 tablet every morning after breakfast for 30 days.',
        },
      },
    },
    {
      id: 'demo-med-3',
      medicineName: 'Pantoprazole',
      strength: '40 mg',
      dosage: '1 capsule',
      frequency: 'Once daily',
      timing: 'Before breakfast',
      schedule: {
        morning: { enabled: true, pillCount: 1, label: '1 capsule' },
        afternoon: { enabled: false, pillCount: 0, label: '' },
        night: { enabled: false, pillCount: 0, label: '' },
      },
      foodInstruction: 'before_food',
      durationDays: 30,
      specialInstructions:
        'Take 1 capsule daily before breakfast (#30 capsules).',
      pillShape: 'capsule',
      pillColor: '#BAE6FD',
      uncertainty: {
        medicineName: { level: 'high' },
        strength: { level: 'high' },
        dosage: { level: 'high' },
        frequency: { level: 'high' },
        timing: { level: 'high' },
        foodInstruction: { level: 'high' },
        durationDays: { level: 'high' },
      },
      localized: {
        ta: {
          instructionLine:
            'காலை உணவுக்கு 30 நிமிடம் முன் 1 கேப்சூல் விழுங்கவும்.',
          foodLabel: 'உணவுக்கு முன்',
          spokenScript:
            'பான்டோபிரசோல் 40 மில்லிகிராம். தினமும் காலை உணவுக்கு 30 நிமிடம் முன் 1 கேப்சூலை முழுதாக விழுங்கவும்.',
        },
        en: {
          instructionLine: 'Take 1 capsule every morning before breakfast.',
          foodLabel: 'Before food',
          spokenScript:
            'Pantoprazole 40 milligram. Swallow 1 capsule whole every morning before breakfast for 30 days.',
        },
      },
    },
  ],
};
