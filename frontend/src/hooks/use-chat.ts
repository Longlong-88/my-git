import { useState, useCallback, useRef } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { chatApi } from "@/services/api";
import type { ChatAskResponse } from "@/types/api";

export function useChatSessions() {
  return useQuery({
    queryKey: ["chatSessions"],
    queryFn: () => chatApi.listSessions(),
  });
}

export function useChatSession(sessionId: number) {
  return useQuery({
    queryKey: ["chatSession", sessionId],
    queryFn: () => chatApi.getSession(sessionId),
    enabled: !!sessionId,
  });
}
export function useDeleteChatSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (sessionId: number) => chatApi.deleteSession(sessionId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["chatSessions"] });
    },
  });
}

export function useChatSuggestions() {
  return useQuery({
    queryKey: ["chatSuggestions"],
    queryFn: () => chatApi.suggestions(),
  });
}

export function useDiagnosis() {
  return useQuery({
    queryKey: ["chatDiagnosis"],
    queryFn: () => chatApi.diagnosis(),
    staleTime: 5 * 60 * 1000, // 5 分钟内不重复请求
  });
}

interface StreamState {
  isStreaming: boolean;
  streamingText: string;
  statusMessage: string;
  result: ChatAskResponse | null;
}

export function useAskChatStream() {
  const [state, setState] = useState<StreamState>({
    isStreaming: false,
    streamingText: "",
    statusMessage: "",
    result: null,
  });
  const abortRef = useRef<AbortController | null>(null);

  const askStream = useCallback(
    (body: { question: string; session_id?: number }) => {
      const controller = new AbortController();
      abortRef.current = controller;

      setState({
        isStreaming: true,
        streamingText: "",
        statusMessage: "正在分析...",
        result: null,
      });

      chatApi.askStream(
        body,
        {
          onToken: (text) =>
            setState((prev) => ({ ...prev, streamingText: prev.streamingText + text })),
          onStatus: (_stage, message) =>
            setState((prev) => ({ ...prev, statusMessage: message })),
          onResult: (result) =>
            setState((prev) => ({ ...prev, result, isStreaming: false })),
          onError: (message) =>
            setState((prev) => ({
              ...prev,
              streamingText: prev.streamingText || "错误: " + message,
              isStreaming: false,
            })),
          onDone: () =>
            setState((prev) => ({ ...prev, isStreaming: false })),
        },
        controller.signal,
      ).catch(() => {
        // 被 AbortController 取消或网络异常
        setState((prev) => ({ ...prev, isStreaming: false }));
      });

      return controller;
    },
    [],
  );

  const cancelStream = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  return { ...state, askStream, cancelStream };
}
