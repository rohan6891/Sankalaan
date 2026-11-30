/** upload.ts — Send the composer's attachment to the session (becomes a new ORIGINAL version). */

import { papersApi } from "@/lib/api";
import type { Attachment } from "@/features/chat/types";

export async function uploadAttachment(sessionId: string, attachment: Attachment): Promise<void> {
  if (attachment.kind === "file") await papersApi.uploadFile(sessionId, attachment.file);
  else await papersApi.uploadText(sessionId, attachment.text);
}
