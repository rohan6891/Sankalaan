"use client";

import { BookOpen, Check, ChevronDown } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { useJournals } from "@/hooks/use-catalog";
import { cn } from "@/lib/utils";
import type { JournalChoice } from "@/types/api";

interface Props {
  value: JournalChoice | null;
  onChange: (choice: JournalChoice) => void;
  disabled?: boolean;
  className?: string;
}

/** Every typed word must appear in the item — cmdk's default fuzzy match lets "ieee" hit "ACM … Conference". */
function matchesAllWords(value: string, search: string): number {
  const haystack = value.toLowerCase();
  return search.toLowerCase().split(/\s+/).every((word) => haystack.includes(word)) ? 1 : 0;
}

/** Journal + article type selector — works like a model picker. */
export function JournalPicker({ value, onChange, disabled, className }: Props) {
  const [open, setOpen] = useState(false);
  const { journals, describe, isBuildable } = useJournals();
  const { journal, articleType } = describe(value);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={
          <Button
            variant="ghost"
            size="sm"
            disabled={disabled}
            title={journal ? `${journal.name} · ${articleType?.label ?? ""}` : undefined}
            className={cn("min-w-0 max-w-80 shrink gap-1.5 text-muted-foreground", className)}
          />
        }
      >
        <BookOpen />
        <span className="shrink-0 text-foreground">{journal ? journal.publisher : "Choose a journal"}</span>
        {articleType && <span className="min-w-0 truncate">· {articleType.label}</span>}
        <ChevronDown className="opacity-60" />
      </PopoverTrigger>
      <PopoverContent align="start" side="top" className="w-96 p-0">
        <Command filter={matchesAllWords}>
          <CommandInput placeholder="Search journals or article types…" />
          <CommandList className="max-h-80">
            <CommandEmpty>No journal found.</CommandEmpty>
            {journals.map((j) => (
              <CommandGroup key={j.id} heading={`${j.name} · ${j.publisher}`}>
                {j.article_types.map((type) => {
                  const selected = value?.journalId === j.id && value?.articleType === type.id;
                  const buildable = isBuildable(type.document_class);
                  return (
                    <CommandItem
                      key={type.id}
                      value={`${j.id} ${j.name} ${j.publisher} ${type.label} ${type.id} ${type.document_class}`}
                      onSelect={() => {
                        onChange({ journalId: j.id, articleType: type.id });
                        setOpen(false);
                      }}
                      className="items-start gap-2"
                    >
                      <Check className={cn("mt-0.5", selected ? "opacity-100" : "opacity-0")} />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="truncate">{type.label}</span>
                          {!buildable && (
                            <span className="rounded border px-1 font-mono text-[10px] text-muted-foreground">not installed</span>
                          )}
                        </div>
                        <p className="line-clamp-2 text-xs text-muted-foreground">{type.description}</p>
                        <p className="font-mono text-[10px] text-muted-foreground">{type.document_class}</p>
                      </div>
                    </CommandItem>
                  );
                })}
              </CommandGroup>
            ))}
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
