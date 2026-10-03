"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onPaste: (text: string) => void;
}

export function PasteTextDialog({ open, onOpenChange, onPaste }: Props) {
  const [text, setText] = useState("");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>Paste your paper</DialogTitle>
          <DialogDescription>Plain text works best with headings on their own lines. Your words are never rewritten.</DialogDescription>
        </DialogHeader>
        <Textarea
          autoFocus
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder={"Title\n\nAbstract: …\n\n1 Introduction\n…"}
          className="h-72 resize-none font-mono text-xs"
        />
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>Cancel</Button>
          <Button
            disabled={!text.trim()}
            onClick={() => {
              onPaste(text);
              setText("");
              onOpenChange(false);
            }}
          >
            Attach text
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
