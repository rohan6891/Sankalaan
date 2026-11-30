/**
 * use-agent-run.ts — A live Formatting Agent run for one session.
 * Owns the AgentSocket; exposes the run's events and run/answer actions,
 * and refreshes the session's data whenever the agent reaches a milestone.
 * Runs live on the server: on (re)connecting, the server replays the run in
 * progress, so a reload or a dropped connection picks up where it was.
 */

import { useCallback, useEffect, useRef, useState } from "react";

import { refreshSession } from "@/hooks/use-sessions";
import { AgentSocket } from "@/lib/ws/agent-socket";
import type { Answers, DocumentVersion, WorkspaceEvent } from "@/types/api";

const MILESTONES = new Set(["questions", "version", "done", "error"]);
const RUN_ENDS = new Set(["questions", "done", "error"]);

interface Options {
  onVersion?: (version: DocumentVersion) => void;
}

export function useAgentRun(sessionId: string, { onVersion }: Options = {}) {
  const [events, setEvents] = useState<WorkspaceEvent[]>([]);
  const [running, setRunning] = useState(false);
  const [connected, setConnected] = useState(false);
  const socketRef = useRef<AgentSocket | null>(null);
  const onVersionRef = useRef(onVersion);

  useEffect(() => {
    onVersionRef.current = onVersion;
  }, [onVersion]);

  useEffect(() => {
    const socket = new AgentSocket(sessionId, {
      onConnectionChange: (isConnected) => {
        setConnected(isConnected);
        if (!isConnected) return;
        setEvents([]); // the server replays the run in progress
        void refreshSession(sessionId); // catch up on what happened while disconnected
      },
      onEvent: (event) => {
        setEvents((previous) => [...previous, event]);
        setRunning(!RUN_ENDS.has(event.type));
        if (event.type === "version") onVersionRef.current?.(event.data.version as DocumentVersion);
        if (MILESTONES.has(event.type)) void refreshSession(sessionId);
      },
    });
    socket.connect();
    socketRef.current = socket;
    return () => socket.close();
  }, [sessionId]);

  const start = useCallback(
    (options: { instructions?: string; journalId?: string; articleType?: string } = {}) => {
      setEvents([]);
      setRunning(true);
      socketRef.current?.run(options);
      void refreshSession(sessionId); // shows the user's message + "running" status at once
    },
    [sessionId],
  );

  const answer = useCallback(
    (answers: Answers) => {
      setEvents([]);
      setRunning(true);
      socketRef.current?.answer(answers);
    },
    [],
  );

  return { events, running, connected, start, answer };
}
