import { useCallback, useEffect, useRef, useState } from "react";
import { demoEngine } from "../services/demoEngine";
import { IS_DEMO_MODE, stockpulseApi } from "../services/stockpulseApi";
import type {
  CovariateOverrides,
  DraftPOItem,
  HITLResumeItem,
  RunStateResponse,
  SSEEventPayload,
} from "../types/stockpulse";

export type StreamStatus = "IDLE" | "RUNNING" | "INTERRUPTED" | "COMPLETED" | "ERROR";

export function useLangGraphStream(onCompleted?: () => void) {
  const [threadId, setThreadId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const [status, setStatus] = useState<StreamStatus>("IDLE");
  const [events, setEvents] = useState<SSEEventPayload[]>([]);
  const [escalatedPOs, setEscalatedPOs] = useState<DraftPOItem[]>([]);
  const [allDraftPOs, setAllDraftPOs] = useState<DraftPOItem[]>([]);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [isResuming, setIsResuming] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const esRef = useRef<EventSource | null>(null);

  const closeStream = useCallback(() => {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
  }, []);

  useEffect(() => closeStream, [closeStream]);

  const handleParsedEvent = useCallback(
    (payload: SSEEventPayload) => {
      setEvents((prev) => {
        const key = `${payload.node}-${payload.event_type}-${payload.timestamp}`;
        if (prev.some((e) => `${e.node}-${e.event_type}-${e.timestamp}` === key)) {
          return prev;
        }
        return [...prev, payload];
      });

      if (payload.event_type === "interrupt") {
        setStatus("INTERRUPTED");
        const data = payload.data as {
          escalated_pos?: DraftPOItem[];
          all_draft_pos?: DraftPOItem[];
        };
        setEscalatedPOs(data.escalated_pos ?? []);
        setAllDraftPOs(data.all_draft_pos ?? []);
        setDrawerOpen(true);
      } else if (payload.event_type === "completed") {
        setStatus("COMPLETED");
        const data = payload.data as { committed_pos?: DraftPOItem[] };
        if (data.committed_pos) {
          setAllDraftPOs(data.committed_pos);
        }
        setDrawerOpen(false);
        closeStream();
        onCompleted?.();
      } else if (payload.event_type === "error") {
        setStatus("ERROR");
        setErrorMsg(payload.message);
        closeStream();
      }
    },
    [closeStream, onCompleted]
  );

  const attachEventSource = useCallback(
    (tid: string) => {
      closeStream();
      const es = new EventSource(`/api/v1/runs/${encodeURIComponent(tid)}/stream`);
      esRef.current = es;

      const eventNames: Array<SSEEventPayload["event_type"]> = [
        "node_start",
        "node_complete",
        "interrupt",
        "completed",
        "error",
      ];

      for (const evName of eventNames) {
        es.addEventListener(evName, (msg: MessageEvent) => {
          try {
            const parsed = JSON.parse(msg.data) as SSEEventPayload;
            handleParsedEvent(parsed);
          } catch {
            // ignore malformed heartbeat frames
          }
        });
      }

      es.onerror = () => {
        stockpulseApi
          .getRunState(tid)
          .then((snap: RunStateResponse) => {
            if (snap.status === "INTERRUPTED" && snap.interrupt_payload) {
              setStatus("INTERRUPTED");
              setEscalatedPOs(snap.interrupt_payload.escalated_pos ?? []);
              setAllDraftPOs(snap.interrupt_payload.all_draft_pos ?? []);
              setDrawerOpen(true);
            } else if (snap.status === "COMPLETED") {
              setStatus("COMPLETED");
              setAllDraftPOs(snap.draft_pos);
              closeStream();
              onCompleted?.();
            }
          })
          .catch(() => {
            // keep current status
          });
      };
    },
    [closeStream, handleParsedEvent, onCompleted]
  );

  const startReplenishmentRun = useCallback(
    async (
      targetStores: string[] | null,
      targetSkus: string[] | null,
      covariates: CovariateOverrides
    ) => {
      setErrorMsg(null);
      setEvents([]);
      setEscalatedPOs([]);
      setAllDraftPOs([]);
      setDrawerOpen(false);
      setStatus("RUNNING");

      try {
        if (IS_DEMO_MODE) {
          const res = await demoEngine.startDemoRun(covariates, handleParsedEvent);
          setThreadId(res.thread_id);
          setRunId(res.run_id);
          return;
        }
        const res = await stockpulseApi.startRun(targetStores, targetSkus, covariates);
        setThreadId(res.thread_id);
        setRunId(res.run_id);
        attachEventSource(res.thread_id);
      } catch (err) {
        setStatus("ERROR");
        setErrorMsg(err instanceof Error ? err.message : "Failed to start replenishment run");
      }
    },
    [attachEventSource, handleParsedEvent]
  );

  const submitHITLDecisions = useCallback(
    async (decisions: HITLResumeItem[], reviewer: string) => {
      if (!threadId) return;
      setIsResuming(true);
      setErrorMsg(null);
      try {
        const res = await stockpulseApi.resumeRun(threadId, decisions, reviewer);
        if (IS_DEMO_MODE) {
          handleParsedEvent({
            event_type: "completed",
            thread_id: threadId,
            run_id: res.run_id,
            node: "commit_purchase_orders",
            status: "completed",
            latency_ms: 22,
            message: `Operator decision received from ${reviewer}. Persisted ${res.draft_pos.length} Purchase Order(s).`,
            evidence: [],
            data: { committed_pos: res.draft_pos },
            timestamp: new Date().toISOString(),
          });
        } else {
          setStatus("COMPLETED");
          setAllDraftPOs(res.draft_pos);
          setDrawerOpen(false);
          onCompleted?.();
        }
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to resume HITL workflow");
      } finally {
        setIsResuming(false);
      }
    },
    [handleParsedEvent, onCompleted, threadId]
  );

  return {
    threadId,
    runId,
    status,
    events,
    escalatedPOs,
    allDraftPOs,
    drawerOpen,
    setDrawerOpen,
    isResuming,
    errorMsg,
    startReplenishmentRun,
    submitHITLDecisions,
  };
}
