"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useVoice } from "@/lib/voice";

export function VoiceControls({
  onCommand,
  messages,
}: {
  onCommand: (text: string) => void;
  messages?: { id: string; type: string; text: string }[];
}) {
  const {
    state,
    startListening,
    stopListening,
    setTranscript,
    cancelSpeech,
    pauseSpeech,
    resumeSpeech,
    setMuted,
    setSelectedVoice,
    announceMessages,
  } = useVoice();

  useEffect(() => {
    if (messages) announceMessages(messages);
  }, [messages, announceMessages]);

  useEffect(() => {
    if (state.transcript && !state.listening) {
      // keep preview; parent can read via onCommand when user sends
    }
  }, [state.transcript, state.listening]);

  return (
    <Card className="border-primary/20 bg-card/80">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm font-medium">Voice interaction</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant={state.listening ? "default" : "outline"}
            onClick={() => (state.listening ? stopListening() : startListening())}
            disabled={!state.sttSupported}
          >
            {state.listening ? "Stop listening" : "Start listening"}
          </Button>
          <Button size="sm" variant="outline" onClick={cancelSpeech} disabled={!state.speaking}>
            Interrupt
          </Button>
          <Button size="sm" variant="outline" onClick={() => setMuted(!state.muted)}>
            {state.muted ? "Unmute" : "Mute"}
          </Button>
          {state.speaking && (
            <Button size="sm" variant="outline" onClick={state.paused ? resumeSpeech : pauseSpeech}>
              {state.paused ? "Resume speech" : "Pause speech"}
            </Button>
          )}
        </div>

        {state.listening && (
          <p className="text-xs text-primary">Listening… {state.interim && `“${state.interim}”`}</p>
        )}
        {state.error && <p className="text-xs text-destructive">{state.error}</p>}
        {state.permission === "denied" && (
          <p className="text-xs text-destructive">
            Microphone access denied. Enable it in browser settings.
          </p>
        )}

        <div className="space-y-2">
          <Input
            value={state.transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Transcription preview (editable)"
            disabled={state.listening}
          />
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={() => {
                if (state.transcript.trim()) onCommand(state.transcript.trim());
                setTranscript("");
              }}
              disabled={!state.transcript.trim()}
            >
              Send transcription
            </Button>
          </div>
        </div>

        {state.ttsSupported && (
          <div className="space-y-2">
            <label className="text-xs text-muted-foreground">Voice</label>
            <select
              className="w-full rounded border border-border bg-card px-2 py-1 text-xs"
              value={state.selectedVoice ?? ""}
              onChange={(e) => setSelectedVoice(e.target.value || null)}
            >
              {state.voices.map((v) => (
                <option key={v.name} value={v.name}>
                  {v.name} ({v.lang})
                </option>
              ))}
            </select>
          </div>
        )}

        {!state.sttSupported && (
          <p className="text-xs text-muted-foreground">
            Speech recognition is not supported in this browser.
          </p>
        )}
        {!state.ttsSupported && (
          <p className="text-xs text-muted-foreground">
            Text-to-speech is not supported in this browser.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
