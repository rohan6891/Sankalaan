"use client";

import { useState } from "react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import type { Session } from "@/types/api";

export function RenameSessionDialog({
  session, onClose, onSave,
}: { session: Session | null; onClose: () => void; onSave: (title: string) => Promise<void> }) {
  return (
    <Dialog open={session !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Rename paper</DialogTitle></DialogHeader>
        {session && <RenameForm key={session.id} initial={session.title} onCancel={onClose} onSave={onSave} />}
      </DialogContent>
    </Dialog>
  );
}

function RenameForm({ initial, onCancel, onSave }: { initial: string; onCancel: () => void; onSave: (title: string) => Promise<void> }) {
  const [title, setTitle] = useState(initial);
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        if (title.trim()) await onSave(title.trim());
      }}
      className="space-y-4"
    >
      <Input autoFocus value={title} onChange={(event) => setTitle(event.target.value)} />
      <DialogFooter>
        <Button type="button" variant="ghost" onClick={onCancel}>Cancel</Button>
        <Button type="submit" disabled={!title.trim()}>Save</Button>
      </DialogFooter>
    </form>
  );
}

export function DeleteSessionDialog({
  session, onClose, onConfirm,
}: { session: Session | null; onClose: () => void; onConfirm: () => Promise<void> }) {
  return (
    <AlertDialog open={session !== null} onOpenChange={(open) => !open && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete “{session?.title}”?</AlertDialogTitle>
          <AlertDialogDescription>
            The conversation, every version and all stored files (PDF, LaTeX, the original upload) are deleted permanently.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={onConfirm}>Delete</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
