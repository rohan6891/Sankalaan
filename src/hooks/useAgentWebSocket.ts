import { useEffect, useRef, useState } from "react";
import { appConfig } from "@/config/app.config";

type WsEvent = {
  type: string;
  message?: string;
  payload?: Record<string, unknown>;
};

export function useAgentWebSocket(sessionId: string) {
  const [isConnected, setIsConnected] = useState(false);
  const [logs, setLogs] = useState<{ type: string; text: string }[]>([]);
  const ws = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!sessionId) return;

    ws.current = new WebSocket(
      `${appConfig.api.wsBaseUrl}${appConfig.api.paths.agentSocket}/${sessionId}`,
    );

    ws.current.onopen = () => setIsConnected(true);
    ws.current.onclose = () => setIsConnected(false);

    ws.current.onmessage = (event) => {
      const data: WsEvent = JSON.parse(event.data);
      if (data.message) {
        setLogs((prev) => [...prev, { type: data.type, text: data.message! }]);
      }
      
      // Dispatch custom event for specific payloads if needed
      if (data.type === "result" && data.payload) {
        window.dispatchEvent(new CustomEvent("agent-result", { detail: data.payload }));
      }
    };

    return () => {
      ws.current?.close();
    };
  }, [sessionId]);

  const triggerFormat = (
    rawText: string,
    journalId?: string,
    articleType?: string,
    instructions?: string,
  ) => {
    if (!ws.current || ws.current.readyState !== WebSocket.OPEN) return;
    setLogs([]); // Clear previous logs
    ws.current.send(
      JSON.stringify({
        command: "format",
        raw_text: rawText,
        journal_id: journalId,
        article_type: articleType,
        instructions,
      })
    );
  };

  return { isConnected, logs, triggerFormat };
}
