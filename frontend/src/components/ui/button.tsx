import * as React from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

type Variant = "primary" | "secondary" | "ghost" | "outline" | "danger";
type Size = "sm" | "md" | "lg" | "icon";

const variants: Record<Variant, string> = {
  primary:
    "bg-gradient-to-r from-violet-600 via-purple-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 text-white shadow-[0_2px_14px_rgba(139,92,246,0.3)] hover:shadow-[0_4px_22px_rgba(139,92,246,0.4)] border border-violet-400/20 active:scale-[0.98]",
  secondary:
    "bg-foreground text-background hover:opacity-90 shadow-sm active:scale-[0.98]",
  outline:
    "border border-border/80 bg-card/60 backdrop-blur-sm text-foreground hover:bg-muted/80 hover:border-border active:scale-[0.98]",
  ghost:
    "bg-transparent hover:bg-muted/70 text-muted-foreground hover:text-foreground active:scale-[0.98]",
  danger:
    "border border-red-500/30 text-red-500 hover:bg-red-500/10 active:scale-[0.98]",
};
const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-xs gap-1.5 rounded-lg",
  md: "h-9 px-4 text-xs sm:text-sm gap-2 rounded-xl",
  lg: "h-11 px-5 text-sm gap-2.5 rounded-xl font-medium",
  icon: "h-8 w-8 p-0 rounded-lg",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", loading, disabled, children, ...props }, ref) => (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap font-medium transition-all duration-200 disabled:pointer-events-none disabled:opacity-50",
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  ),
);
Button.displayName = "Button";

export function LinkButton({ href, children, variant = "outline", size = "sm", className, download }: {
  href: string; children: React.ReactNode; variant?: Variant; size?: Size; className?: string; download?: boolean;
}) {
  return (
    <a
      href={href}
      download={download}
      className={cn(
        "inline-flex items-center justify-center whitespace-nowrap font-medium transition-all duration-200",
        variants[variant],
        sizes[size],
        className,
      )}
    >
      {children}
    </a>
  );
}
