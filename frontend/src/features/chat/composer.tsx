"use client";

import { ArrowUp, ClipboardPaste, FileText, Paperclip, Upload, X } from "lucide-react";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";

import { IconButton } from "@/components/common/icon-button";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { appConfig } from "@/config/app.config";
import { useSystem } from "@/hooks/use-catalog";
import { cn } from "@/lib/utils";
import { PasteTextDialog } from "@/features/chat/paste-text-dialog";
import { attachmentLabel, type Attachment, type Submission } from "@/features/chat/types";

interface Props {
  onSubmit: (submission: Submission) => Promise<void> | void;
  /** Left side of the toolbar (e.g. the journal picker). */
  toolbar?: ReactNode;
  placeholder: string;
  /** The first message must bring the paper. */
  requirePaper?: boolean;
  disabled?: boolean;
  busy?: boolean;
}

export function Composer({ onSubmit, toolbar, placeholder, requirePaper, disabled, busy }: Props) {
  const [instructions, setInstructions] = useState("");
  const [attachment, setAttachment] = useState<Attachment | null>(null);
  const [pasting, setPasting] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const { data: system } = useSystem();
  const accept = (system?.upload_formats ?? appConfig.ui.fallbackUploadFormats).join(",");

  const canSend = !disabled && !busy && (!requirePaper || attachment !== null);

  async function send() {
    if (!canSend) return;
    const submission = { instructions: instructions.trim(), attachment };
    setInstructions("");
    setAttachment(null);
    await onSubmit(submission);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void send();
    }
  }

  return (
    <div
      className={cn("rounded-2xl border bg-card shadow-sm transition-colors focus-within:border-ring", disabled && "opacity-60")}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        const file = event.dataTransfer.files[0];
        if (file && !disabled) setAttachment({ kind: "file", file });
      }}
    >
      {attachment && (
        <div className="flex px-3 pt-3">
          <span className="flex max-w-full items-center gap-2 rounded-lg border bg-muted px-2.5 py-1.5 text-xs">
            <FileText className="size-3.5 shrink-0" />
            <span className="truncate">{attachmentLabel(attachment)}</span>
            <button type="button" aria-label="Remove attachment" onClick={() => setAttachment(null)} className="opacity-60 hover:opacity-100">
              <X className="size-3.5" />
            </button>
          </span>
        </div>
      )}
      <textarea
        value={instructions}
        onChange={(event) => setInstructions(event.target.value)}
        onKeyDown={onKeyDown}
        disabled={disabled}
        rows={1}
        placeholder={placeholder}
        className="field-sizing-content block max-h-48 min-h-12 w-full resize-none bg-transparent px-4 pt-3 pb-1 text-sm outline-none placeholder:text-muted-foreground"
      />
      <div className="flex items-center justify-between gap-2 px-2 pb-2">
        <div className="flex min-w-0 items-center gap-1">
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label="Attach paper" disabled={disabled} />}>
              <Paperclip />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" side="top">
              <DropdownMenuItem onClick={() => fileInput.current?.click()}><Upload /> Upload paper ({accept.replaceAll(",", " ")})</DropdownMenuItem>
              <DropdownMenuItem onClick={() => setPasting(true)}><ClipboardPaste /> Paste text</DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          {toolbar}
        </div>
        <IconButton label="Send (Enter)" variant="default" size="icon-sm" side="top" className="shrink-0" disabled={!canSend} onClick={() => void send()}>
          <ArrowUp />
        </IconButton>
      </div>

      <input
        ref={fileInput}
        type="file"
        accept={accept}
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          if (file) setAttachment({ kind: "file", file });
          event.target.value = "";
        }}
      />
      <PasteTextDialog open={pasting} onOpenChange={setPasting} onPaste={(text) => setAttachment({ kind: "text", text })} />
    </div>
  );
}
