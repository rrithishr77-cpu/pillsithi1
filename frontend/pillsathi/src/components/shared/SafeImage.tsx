import React, { useEffect, useState } from 'react';
import { FileText } from 'lucide-react';
import { cn } from '@/src/lib/utils';

interface SafeImageProps extends React.ImgHTMLAttributes<HTMLImageElement> {
  fallbackTitle?: string;
}

export function SafeImage({
  src,
  alt,
  className,
  fallbackTitle = 'Document Preview',
  ...props
}: SafeImageProps) {
  const [hasError, setHasError] = useState(false);

  useEffect(() => {
    setHasError(false);
  }, [src]);

  if (!src || hasError) {
    return (
      <div
        role="img"
        aria-label={alt || fallbackTitle}
        className={cn(
          'flex flex-col items-center justify-center gap-3 bg-gradient-to-br from-[#F2EFE9] to-[#E6E1D6] p-6 text-center text-[#0F2744]',
          className
        )}
      >
        <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[#D5CFC2] bg-white">
          <FileText className="h-6 w-6 text-[#0D7377]" aria-hidden="true" />
        </div>
        <p className="text-sm font-medium text-[#475569]">{fallbackTitle}</p>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      onError={() => setHasError(true)}
      className={className}
      {...props}
    />
  );
}
