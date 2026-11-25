import { useEffect, useState } from "react";
import { api } from "../api";
import { SavedAudioPlayer, type AudioEnhancement } from "../SavedAudioPlayer";

type AudioStatus = AudioEnhancement & { microphone: boolean };

export function MicrophonePlayback({
  sessionId,
  segmentId,
  dirty,
  revision,
}: {
  sessionId: string;
  segmentId: string;
  dirty: boolean;
  revision: string;
}) {
  const [status, setStatus] = useState<AudioStatus | null>(null);
  useEffect(() => {
    let cancelled = false;
    setStatus(null);
    const poll = async () => {
      try {
        const value = await api<AudioStatus>(
          `/segments/${segmentId}/audio-status`,
        );
        if (!cancelled) setStatus(value);
      } catch {
        if (!cancelled) setStatus(null);
      }
    };
    void poll();
    const timer = setInterval(() => void poll(), 2000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [sessionId, segmentId, revision]);
  if (!status?.microphone) return null;
  return (
    <div className="chart-panel">
      <h3>Recorded microphone · selected activity</h3>
      <p>
        Uses the saved activity boundaries. Save timeline edits to update the
        audio cut. Only retained session audio is available after permanent
        deletions.
      </p>
      <div className="button-row">
        {!dirty && (
          <SavedAudioPlayer
            key={`${segmentId}:${revision}`}
            label="Recorded microphone"
            revision={revision}
            url={`/api/segments/${segmentId}/microphone`}
            enhanced_url={status.enhanced_url}
            enhancement_pending={status.enhancement_pending}
            downloadLabel="Download activity FLAC"
          />
        )}
        <a
          className="button secondary"
          href={`/api/sessions/${sessionId}/microphone`}
          download
        >
          Download retained session audio
        </a>
      </div>
    </div>
  );
}
