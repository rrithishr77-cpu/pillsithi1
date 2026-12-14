import * as React from 'react';
import { Slot } from '@radix-ui/react-slot';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/src/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap shrink-0 rounded-lg text-sm font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0D7377] focus-visible:ring-offset-2 focus-visible:ring-offset-[#FAF9F6] disabled:pointer-events-none disabled:opacity-50 cursor-pointer',
  {
    variants: {
      variant: {
        default: 'bg-[#0F2744] text-[#FAF9F6] hover:bg-[#173860]',
        teal: 'bg-[#0D7377] text-white hover:bg-[#0A5C60]',
        verified: 'bg-[#15803D] text-white hover:bg-[#166534]',
        destructive: 'bg-[#B91C1C] text-white hover:bg-[#991B1B]',
        outline:
          'border border-[#D5CFC2] bg-white text-[#0F2744] hover:bg-[#F2EFE9]',
        secondary:
          'bg-[#F2EFE9] text-[#0F2744] hover:bg-[#E7E2D8]',
        ghost: 'text-[#0F2744] hover:bg-[#F2EFE9]',
        link: 'text-[#0D7377] underline-offset-4 hover:underline',
      },
      size: {
        default: 'min-h-[42px] px-4 py-2',
        sm: 'min-h-[36px] px-3 py-1.5 text-xs',
        lg: 'min-h-[48px] px-6 py-3 text-base',
        xl: 'min-h-[56px] px-7 py-3.5 text-base',
        icon: 'h-10 w-10',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button';
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = 'Button';

export { Button, buttonVariants };
