"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export type VoicePermission = "unknown" | "granted" | "denied";

export type VoiceState = {
  sttSupported: boolean;
  ttsSupported: boolean;
  listening: boolean;
  transcript: string;
  interim: string;
  permission: VoicePermission;
  error: string | null;
  muted: boolean;
  speaking: boolean;
  paused: boolean;
  voices: SpeechSynthesisVoice[];
  selectedVoice: string | null;
};

type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  continuous: boolean;
  start: () => void;
  stop: () => void;
  onresult: ((event: unknown) => void) | null;
  onerror: ((event: unknown) => void) | null;
  onend: (() => void) | null;
};

declare global {
  interface Window {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  }
}

const SECRET_PATTERN =
  /(api[_-]?key|token|password|secret|env(?:ironment)?|credential|bearer|sk-[a-z0-9])/i;

function isSafeToSpeak(text: string): boolean {
  if (!text.trim()) return false;
  if (SECRET_PATTERN.test(text)) return false;
  return true;
}

export function useVoice() {
  const [state, setState] = useState<VoiceState>({
    sttSupported: false,
    ttsSupported: false,
    listening: false,
    transcript: "",
    interim: "",
    permission: "unknown",
    error: null,
    muted: false,
    speaking: false,
    paused: false,
    voices: [],
    selectedVoice: null,
  });

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const queueRef = useRef<string[]>([]);
  const queueSetRef = useRef<Set<string>>(new Set());
  const processingRef = useRef(false);
  const mutedRef = useRef(false);
  const announcedRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    mutedRef.current = state.muted;
  }, [state.muted]);

  useEffect(() => {
    const sttSupported = Boolean(window.SpeechRecognition || window.webkitSpeechRecognition);
    const ttsSupported = typeof window !== "undefined" && "speechSynthesis" in window;
    setState((prev) => ({ ...prev, sttSupported, ttsSupported }));

    if (ttsSupported) {
      const loadVoices = () => {
        const voices = window.speechSynthesis.getVoices();
        setState((prev) => ({
          ...prev,
          voices,
          selectedVoice:
            prev.selectedVoice ??
            voices.find((v) => v.lang.startsWith("en"))?.name ??
            voices[0]?.name ??
            null,
        }));
      };
      loadVoices();
      window.speechSynthesis.onvoiceschanged = loadVoices;
    }

    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  const processQueue = useCallback(() => {
    if (mutedRef.current) return;
    if (processingRef.current) return;
    if (queueRef.current.length === 0) return;
    const text = queueRef.current.shift() as string;
    queueSetRef.current.delete(text);
    const safe = isSafeToSpeak(text) ? text.slice(0, 300) : "";
    if (!safe) {
      processQueue();
      return;
    }
    if (!window.speechSynthesis) return;
    processingRef.current = true;
    const utterance = new SpeechSynthesisUtterance(safe);
    utterance.rate = 1.0;
    utterance.pitch = 1.0;
    const voiceName = state.selectedVoice;
    if (voiceName) {
      const voice = window.speechSynthesis.getVoices().find((v) => v.name === voiceName);
      if (voice) utterance.voice = voice;
    }
    utterance.onstart = () => setState((prev) => ({ ...prev, speaking: true, paused: false }));
    utterance.onend = () => {
      processingRef.current = false;
      setState((prev) => ({ ...prev, speaking: false }));
      processQueue();
    };
    utterance.onerror = () => {
      processingRef.current = false;
      setState((prev) => ({ ...prev, speaking: false }));
      processQueue();
    };
    window.speechSynthesis.speak(utterance);
  }, [state.selectedVoice]);

  const enqueueAnnouncement = useCallback(
    (text: string) => {
      const trimmed = text.trim();
      if (!trimmed) return;
      if (mutedRef.current) return;
      if (queueSetRef.current.has(trimmed)) return;
      queueSetRef.current.add(trimmed);
      queueRef.current.push(trimmed);
      processQueue();
    },
    [processQueue],
  );

  const startListening = useCallback(async () => {
    if (!state.sttSupported) {
      setState((prev) => ({
        ...prev,
        error: "Speech recognition is not supported in this browser.",
      }));
      return;
    }
    setState((prev) => ({ ...prev, error: null }));
    // Request microphone permission only when needed.
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        stream.getTracks().forEach((t) => t.stop());
      }
      setState((prev) => ({ ...prev, permission: "granted" }));
    } catch {
      setState((prev) => ({
        ...prev,
        permission: "denied",
        error: "Microphone permission denied.",
      }));
      return;
    }

    const Ctor = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Ctor) return;
    const rec = new Ctor();
    rec.lang = "en-US";
    rec.interimResults = true;
    rec.maxAlternatives = 1;
    rec.continuous = false;
    rec.onresult = (event: unknown) => {
      const e = event as {
        resultIndex: number;
        results: { length: number; [i: number]: { isFinal: boolean; 0: { transcript: string } } };
      };
      let finalText = "";
      let interimText = "";
      for (let i = e.resultIndex; i < e.results.length; i += 1) {
        const result = e.results[i] as { isFinal: boolean; 0: { transcript: string } };
        const transcript = result[0].transcript as string;
        if (result.isFinal) finalText += `${transcript} `;
        else interimText += transcript;
      }
      if (finalText.trim()) {
        setState((prev) => ({
          ...prev,
          transcript: prev.transcript ? `${prev.transcript} ${finalText.trim()}` : finalText.trim(),
        }));
      }
      setState((prev) => ({ ...prev, interim: interimText.trim() }));
    };
    rec.onerror = (event: unknown) => {
      const e = event as { error: string };
      setState((prev) => ({ ...prev, listening: false, error: `Recognition error: ${e.error}` }));
    };
    rec.onend = () => {
      setState((prev) => ({ ...prev, listening: false, interim: "" }));
    };
    recognitionRef.current = rec;
    try {
      rec.start();
      setState((prev) => ({ ...prev, listening: true, transcript: "", interim: "" }));
    } catch (err) {
      setState((prev) => ({
        ...prev,
        listening: false,
        error: err instanceof Error ? err.message : "Failed to start recognition.",
      }));
    }
  }, [state.sttSupported]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    setState((prev) => ({ ...prev, listening: false, interim: "" }));
  }, []);

  const setTranscript = useCallback((value: string) => {
    setState((prev) => ({ ...prev, transcript: value }));
  }, []);

  const cancelSpeech = useCallback(() => {
    queueRef.current = [];
    queueSetRef.current.clear();
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    processingRef.current = false;
    setState((prev) => ({ ...prev, speaking: false, paused: false }));
  }, []);

  const pauseSpeech = useCallback(() => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.pause();
      setState((prev) => ({ ...prev, paused: true }));
    }
  }, []);

  const resumeSpeech = useCallback(() => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.resume();
      setState((prev) => ({ ...prev, paused: false }));
    }
  }, []);

  const setMuted = useCallback(
    (value: boolean) => {
      setState((prev) => ({ ...prev, muted: value }));
      mutedRef.current = value;
      if (value) cancelSpeech();
    },
    [cancelSpeech],
  );

  const setSelectedVoice = useCallback((name: string | null) => {
    setState((prev) => ({ ...prev, selectedVoice: name }));
  }, []);

  const announceMessages = useCallback(
    (messages: { id: string; type: string; text: string }[]) => {
      const important = new Set(["completion", "error", "approval", "warning", "finding"]);
      for (const msg of messages) {
        if (!important.has(msg.type)) continue;
        if (announcedRef.current.has(msg.id)) continue;
        announcedRef.current.add(msg.id);
        enqueueAnnouncement(msg.text);
      }
    },
    [enqueueAnnouncement],
  );

  return {
    state,
    startListening,
    stopListening,
    setTranscript,
    enqueueAnnouncement,
    cancelSpeech,
    pauseSpeech,
    resumeSpeech,
    setMuted,
    setSelectedVoice,
    announceMessages,
  };
}
