import { Fragment, type ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Renders `**bold**` inline. */
function inline(text: string): ReactNode {
  return text.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
    part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : <Fragment key={i}>{part}</Fragment>,
  );
}

/**
 * The agent's messages use a tiny subset of Markdown: paragraphs, "- " lists
 * and **bold**. Rendered here without a Markdown dependency (and without HTML injection).
 */
export function RichText({ text, className }: { text: string; className?: string }) {
  const blocks = text.split(/\n{2,}/);
  return (
    <div className={cn("space-y-2 text-sm leading-relaxed", className)}>
      {blocks.map((block, b) => {
        const lines = block.split("\n");
        const bullets = lines.filter((line) => line.startsWith("- "));
        const heading = bullets.length && !lines[0].startsWith("- ") ? lines[0] : null;
        if (bullets.length) {
          return (
            <div key={b}>
              {heading && <p className="font-medium">{inline(heading)}</p>}
              <ul className="mt-1 list-disc space-y-0.5 pl-5 marker:text-muted-foreground">
                {bullets.map((line, i) => <li key={i}>{inline(line.slice(2))}</li>)}
              </ul>
            </div>
          );
        }
        return <p key={b}>{lines.map((line, i) => <Fragment key={i}>{i > 0 && <br />}{inline(line)}</Fragment>)}</p>;
      })}
    </div>
  );
}
