import { useRef, useState } from "react";

export type AudioEnhancement = {
  enhanced_url?: string;
  enhancement_pending?: boolean;
};

export function SavedAudioPlayer({
  label,
  url,
  enhanced_url,
  enhancement_pending,
  revision,
  downloadLabel = "Download audio",
}: AudioEnhancement & {
  label: string;
  url: string;
  downloadLabel?: string;
  revision?: string;
}) {
  const [variant, setVariant] = useState("original");
  const audio = useRef<HTMLAudioElement>(null);
  const resume = useRef<{ time: number; playing: boolean } | null>(null);
  const source = (variant === "enhanced" && enhanced_url) || url;

  return (
    <>
      {enhanced_url && (
        <select
          aria-label={label + " playback version"}
          value={source === url ? "original" : "enhanced"}
          onChange={(event) => {
            const player = audio.current;
            if (player)
              resume.current = {
                time: player.currentTime,
                playing: !player.paused,
              };
            setVariant(event.target.value);
          }}
        >
          <option value="original">Original</option>
          <option value="enhanced">Enhanced</option>
        </select>
      )}
      {enhancement_pending && <small>Preparing enhanced audio</small>}
      <audio
        ref={audio}
        controls
        preload={resume.current ? "metadata" : "none"}
        src={
          revision
            ? source +
              (source.includes("?") ? "&" : "?") +
              "bounds=" +
              encodeURIComponent(revision)
            : source
        }
        aria-label={label}
        onLoadedMetadata={(event) => {
          const previous = resume.current;
          if (!previous) return;
          resume.current = null;
          const player = event.currentTarget;
          player.currentTime = Math.min(previous.time, player.duration);
          if (previous.playing) void player.play().catch(() => {});
        }}
      />
      <a className="button secondary" href={source} download>
        {downloadLabel}
      </a>
    </>
  );
}
