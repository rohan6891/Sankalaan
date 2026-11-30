/** types.ts — What the composer hands to the chat when the user sends. */

export type Attachment = { kind: "file"; file: File } | { kind: "text"; text: string };

export interface Submission {
  instructions: string;
  attachment: Attachment | null;
}

export function attachmentLabel(attachment: Attachment): string {
  if (attachment.kind === "file") return attachment.file.name;
  const words = attachment.text.trim().split(/\s+/).length;
  return `Pasted text · ${words} words`;
}
