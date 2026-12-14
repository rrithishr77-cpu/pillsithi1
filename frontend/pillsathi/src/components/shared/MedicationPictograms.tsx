import React from 'react';
import {
  Sunrise,
  Sun,
  Moon,
  Utensils,
  HelpCircle,
  CalendarDays,
} from 'lucide-react';
import { FoodInstruction, TimeSlotKey } from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

export function TimeOfDayPictogram({
  slot,
  active,
  label,
  pillCount,
  pillShape,
}: {
  slot: TimeSlotKey;
  active: boolean;
  label: string;
  pillCount: number;
  pillShape: 'round' | 'oval' | 'capsule';
}) {
  const Icon =
    slot === 'morning' ? Sunrise : slot === 'afternoon' ? Sun : Moon;

  const activeStyles =
    slot === 'morning'
      ? 'border-[#F59E0B] bg-[#FFFBEB] text-[#0F2744]'
      : slot === 'afternoon'
      ? 'border-[#0D7377] bg-[#F0FDFA] text-[#0F2744]'
      : 'border-[#1E3A5F] bg-[#EEF2FF] text-[#0F2744]';

  const iconBg =
    slot === 'morning'
      ? 'bg-[#FEF3C7] text-[#B45309]'
      : slot === 'afternoon'
      ? 'bg-[#CCFBF1] text-[#0D7377]'
      : 'bg-[#DBEAFE] text-[#0F2744]';

  return (
    <div
      className={cn(
        'flex flex-col items-center justify-between rounded-xl border-2 p-4 text-center transition-colors',
        active
          ? activeStyles
          : 'border-[#E7E2D8] bg-[#FAF9F6] text-[#94A3B8] opacity-55'
      )}
    >
      <div
        className={cn(
          'mb-2 flex h-12 w-12 items-center justify-center rounded-full',
          active ? iconBg : 'bg-[#EFECE5] text-[#94A3B8]'
        )}
      >
        <Icon className="h-6 w-6" aria-hidden="true" />
      </div>

      <span className="text-base font-bold leading-tight">{label}</span>

      <div className="mt-3 flex min-h-[34px] items-center justify-center gap-1.5">
        {active && pillCount > 0 ? (
          <PillVisualCount count={pillCount} shape={pillShape} />
        ) : (
          <span className="text-sm font-medium text-[#94A3B8]">—</span>
        )}
      </div>
    </div>
  );
}

export function PillVisualCount({
  count,
  shape,
}: {
  count: number;
  shape: 'round' | 'oval' | 'capsule';
}) {
  const safeCount = Math.min(Math.max(count, 1), 4);
  return (
    <div className="flex items-center gap-1.5" aria-label={`${count} doses`}>
      {Array.from({ length: safeCount }).map((_, idx) => {
        if (shape === 'capsule') {
          return (
            <svg
              key={idx}
              viewBox="0 0 28 16"
              className="h-5 w-7"
              aria-hidden="true"
            >
              <rect
                x="1"
                y="1"
                width="26"
                height="14"
                rx="7"
                fill="#0D7377"
                stroke="#0F2744"
                strokeWidth="1.5"
              />
              <rect x="14" y="1.75" width="12.25" height="12.5" rx="6" fill="#FFFFFF" />
            </svg>
          );
        }
        if (shape === 'oval') {
          return (
            <svg
              key={idx}
              viewBox="0 0 26 16"
              className="h-5 w-7"
              aria-hidden="true"
            >
              <rect
                x="1.5"
                y="1.5"
                width="23"
                height="13"
                rx="6.5"
                fill="#FFFFFF"
                stroke="#0F2744"
                strokeWidth="2"
              />
              <line
                x1="13"
                y1="2.5"
                x2="13"
                y2="13.5"
                stroke="#0D7377"
                strokeWidth="1.5"
              />
            </svg>
          );
        }
        return (
          <svg
            key={idx}
            viewBox="0 0 20 20"
            className="h-5 w-5"
            aria-hidden="true"
          >
            <circle
              cx="10"
              cy="10"
              r="8.5"
              fill="#FEF3C7"
              stroke="#0F2744"
              strokeWidth="2"
            />
            <line
              x1="5"
              y1="10"
              x2="15"
              y2="10"
              stroke="#0F2744"
              strokeWidth="1.5"
            />
          </svg>
        );
      })}
      <span className="ml-1 font-mono-tabular text-base font-bold text-[#0F2744]">
        {count}
      </span>
    </div>
  );
}

export function FoodTimingPictogram({
  instruction,
  label,
}: {
  instruction: FoodInstruction;
  label: string;
}) {
  const isBefore =
    instruction === 'before_food' || instruction === 'empty_stomach';
  const isUnclear = instruction === 'unspecified';

  return (
    <div
      className={cn(
        'flex items-center gap-3 rounded-xl border px-4 py-3',
        isUnclear
          ? 'border-[#FDE68A] bg-[#FFFBEB] text-[#B45309]'
          : 'border-[#E2DDD3] bg-[#FAF9F6] text-[#0F2744]'
      )}
    >
      <div
        className={cn(
          'flex h-10 w-10 shrink-0 items-center justify-center rounded-lg',
          isBefore
            ? 'bg-[#E0F2FE] text-[#0369A1]'
            : isUnclear
            ? 'bg-[#FEF3C7] text-[#B45309]'
            : 'bg-[#DCFCE7] text-[#15803D]'
        )}
      >
        {isUnclear ? (
          <HelpCircle className="h-5 w-5" aria-hidden="true" />
        ) : (
          <Utensils className="h-5 w-5" aria-hidden="true" />
        )}
      </div>
      <div className="min-w-0">
        <p className="text-base font-bold leading-snug">{label}</p>
        <p className="text-xs font-medium text-[#475569]">
          {instruction === 'before_food' && '30 min before meal'}
          {instruction === 'empty_stomach' && 'Before any food'}
          {instruction === 'after_food' && 'Right after eating'}
          {instruction === 'with_food' && 'During your meal'}
          {instruction === 'any_time' && 'Morning or evening'}
          {instruction === 'unspecified' && 'Confirm with pharmacist'}
        </p>
      </div>
    </div>
  );
}

export function DurationCalendarStrip({
  durationDays,
  daysWord,
  unclearText,
  title,
}: {
  durationDays: number | null;
  daysWord: string;
  unclearText: string;
  title: string;
}) {
  const totalBoxes = durationDays ? Math.min(durationDays, 14) : 0;

  return (
    <div className="rounded-xl border border-[#E2DDD3] bg-[#FAF9F6] p-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[#0F2744]">
          <CalendarDays className="h-5 w-5 text-[#0D7377]" aria-hidden="true" />
          <span className="text-sm font-semibold">{title}</span>
        </div>
        <span className="font-mono-tabular text-base font-bold text-[#0F2744]">
          {durationDays ? `${durationDays} ${daysWord}` : unclearText}
        </span>
      </div>

      {durationDays ? (
        <div className="mt-3 grid grid-cols-7 gap-1.5">
          {Array.from({ length: totalBoxes }).map((_, idx) => (
            <div
              key={idx}
              className="flex h-7 items-center justify-center rounded-md border border-[#CBD5E1] bg-white font-mono-tabular text-xs font-semibold text-[#0F2744]"
            >
              {idx + 1}
            </div>
          ))}
          {durationDays > 14 && (
            <div className="col-span-7 mt-1 text-right text-xs font-medium text-[#475569]">
              +{durationDays - 14} more {daysWord}
            </div>
          )}
        </div>
      ) : (
        <p className="mt-2 text-xs text-[#B45309]">
          No fixed day count stated on prescription.
        </p>
      )}
    </div>
  );
}
