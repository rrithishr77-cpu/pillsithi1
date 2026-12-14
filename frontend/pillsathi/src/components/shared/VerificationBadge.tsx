import { AlertTriangle, CheckCircle2, Clock } from 'lucide-react';
import { VerificationStatus } from '@/src/types/prescription';
import { cn } from '@/src/lib/utils';

interface VerificationBadgeProps {
  status: VerificationStatus;
  className?: string;
}

export function VerificationBadge({ status, className }: VerificationBadgeProps) {
  if (status === 'verified') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md border border-[#BBF7D0] bg-[#ECFDF5] px-2.5 py-1 text-xs font-semibold text-[#15803D] whitespace-nowrap shrink-0',
          className
        )}
      >
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        Verified Plan
      </span>
    );
  }

  if (status === 'needs_clarification') {
    return (
      <span
        className={cn(
          'inline-flex items-center gap-1.5 rounded-md border border-[#FECACA] bg-[#FEF2F2] px-2.5 py-1 text-xs font-semibold text-[#B91C1C] whitespace-nowrap shrink-0',
          className
        )}
      >
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        Needs Clarification
      </span>
    );
  }

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-md border border-[#FDE68A] bg-[#FFFBEB] px-2.5 py-1 text-xs font-semibold text-[#B45309] whitespace-nowrap shrink-0',
        className
      )}
    >
      <Clock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      Pending Human Verification
    </span>
  );
}
