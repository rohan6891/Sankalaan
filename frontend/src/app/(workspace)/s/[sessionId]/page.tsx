"use client";

import { use } from "react";

import { ChatView } from "@/features/chat";

export default function SessionPage({ params }: { params: Promise<{ sessionId: string }> }) {
  const { sessionId } = use(params);
  return <ChatView key={sessionId} sessionId={sessionId} />;
}
