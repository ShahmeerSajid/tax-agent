/**
 * The Ratios logo: the green square mark and the wordmark, with the
 * "Canadian Tax Intelligence" line under it. LogoMark is the square on its
 * own, used next to assistant answers.
 */

// The green square with the percent-style mark, at any size.
export function LogoMark({ size = 30 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 28 28" aria-hidden="true">
      <rect width="28" height="28" rx="8" fill="#047857" />
      <circle cx="10" cy="10" r="2.6" fill="#FFFFFF" />
      <circle cx="18" cy="18" r="2.6" fill="#FFFFFF" />
      <path d="M19 8 L9 20" stroke="#FFFFFF" strokeWidth="2.2" strokeLinecap="round" />
    </svg>
  );
}

// The full logo: the mark, "Ratios" and the descriptor line.
export function Logo() {
  return (
    <div className="flex items-center gap-3">
      <LogoMark />
      <div className="flex flex-col leading-tight">
        <span className="text-lg font-bold tracking-tight text-ink">Ratios</span>
        <span className="text-xs font-medium text-muted">Canadian Tax Intelligence</span>
      </div>
    </div>
  );
}
