import { cn } from "@/lib/utils";

/** The agent's avatar in the chat: a manuscript page in a two-column journal layout. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={cn("size-6 shrink-0", className)}>
      <rect width="64" height="64" rx="14" className="fill-foreground" />
      <path d="M17 9h21l10 10v36H17z" className="fill-background" />
      <path d="M38 9v10h10z" className="fill-muted-foreground" />
      <rect x="21" y="23" width="20" height="3.2" rx="1.6" className="fill-foreground" />
      <g className="fill-foreground">
        {[30, 35, 40].map((y) => (
          <g key={y}>
            <rect x="21" y={y} width="10" height="2" rx="1" />
            <rect x="34" y={y} width="10" height="2" rx="1" />
          </g>
        ))}
        <rect x="21" y="45" width="7" height="2" rx="1" />
        <rect x="34" y="45" width="5" height="2" rx="1" />
      </g>
    </svg>
  );
}
