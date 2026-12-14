import { useEffect, useRef, useState } from 'react';
import { Loader2, Square, Volume2 } from 'lucide-react';
import { Button } from '@/src/components/ui/button';
import { AudioGuidanceResponse, LanguageCode } from '@/src/types/prescription';
import { getLanguageOption } from '@/src/data/translations';
import { parseApiError } from '@/src/lib/validation';
import { cn } from '@/src/lib/utils';

interface AudioPlayerButtonProps {
  textToSpeak: string;
  language: LanguageCode;
  playLabel: string;
  stopLabel: string;
  playingLabel: string;
  audioUrl?: string | null;
  onRequestAudio?: () => Promise<AudioGuidanceResponse>;
  size?: 'default' | 'lg' | 'xl';
  variant?: 'teal' | 'default' | 'outline';
  className?: string;
  showTranscriptOnPlay?: boolean;
}

function playGentleChimePlaceholder() {
  if (typeof window === 'undefined') return;
  const AudioCtx =
    window.AudioContext ||
    (window as unknown as { webkitAudioContext?: typeof AudioContext })
      .webkitAudioContext;
  if (!AudioCtx) return;

  try {
    const ctx = new AudioCtx();
    const now = ctx.currentTime;
    const freqs = [523.25, 659.25];

    freqs.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, now + idx * 0.14);
      gain.gain.setValueAtTime(0.001, now + idx * 0.14);
      gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.14 + 0.03);
      gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.14 + 0.28);
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now + idx * 0.14);
      osc.stop(now + idx * 0.14 + 0.3);
    });

    window.setTimeout(() => {
      ctx.close().catch(() => {});
    }, 800);
  } catch {
    // Ignore audio context restrictions if blocked
  }
}

export function AudioPlayerButton({
  textToSpeak,
  language,
  playLabel,
  stopLabel,
  playingLabel,
  audioUrl,
  onRequestAudio,
  size = 'lg',
  variant = 'teal',
  className,
  showTranscriptOnPlay = true,
}: AudioPlayerButtonProps) {
  const [isLoadingAudio, setIsLoadingAudio] = useState(false);
  const [isPlaying, setIsPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [activeTranscript, setActiveTranscript] = useState(textToSpeak);
  const [audioError, setAudioError] = useState<string | null>(null);
  const timerRef = useRef<number | null>(null);
  const audioElRef = useRef<HTMLAudioElement | null>(null);

  const stopPlayback = () => {
    if (audioElRef.current) {
      audioElRef.current.pause();
      audioElRef.current.currentTime = 0;
      audioElRef.current = null;
    }
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setIsPlaying(false);
    setProgress(0);
  };

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) {
        window.clearInterval(timerRef.current);
      }
      if (audioElRef.current) {
        audioElRef.current.pause();
      }
    };
  }, []);

  useEffect(() => {
    stopPlayback();
    setActiveTranscript(textToSpeak);
    setAudioError(null);
  }, [language, textToSpeak, audioUrl]);

  const startUrlPlayback = (url: string) => {
    const audio = new Audio(url);
    audioElRef.current = audio;
    setIsPlaying(true);
    setProgress(5);
    audio.ontimeupdate = () => {
      if (audio.duration) {
        setProgress(Math.round((audio.currentTime / audio.duration) * 100));
      }
    };
    audio.onended = () => stopPlayback();
    audio.onerror = () => {
      stopPlayback();
      setAudioError('Generated audio stream could not be played.');
    };
    audio.play().catch(() => {
      stopPlayback();
      setAudioError('Browser blocked audio playback. Click Listen again.');
    });
  };

  const startPlaceholderSpeechPlayback = (spokenText: string) => {
    setIsPlaying(true);
    setProgress(8);
    playGentleChimePlaceholder();

    const langConfig = getLanguageOption(language);
    let speechStarted = false;

    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
        const utterance = new SpeechSynthesisUtterance(spokenText);
        utterance.lang = langConfig.bcp47;
        utterance.rate = 0.9;

        const voices = window.speechSynthesis.getVoices();
        const matchingVoice = voices.find((v) =>
          v.lang.toLowerCase().startsWith(language.toLowerCase())
        );
        if (matchingVoice) {
          utterance.voice = matchingVoice;
        }

        utterance.onend = () => stopPlayback();
        utterance.onerror = () => {
          // Visual transcript progress continues cleanly as placeholder
        };

        window.speechSynthesis.speak(utterance);
        speechStarted = true;
      } catch {
        speechStarted = false;
      }
    }

    const durationMs = Math.max(3500, Math.min(12000, spokenText.length * 65));
    const startTime = Date.now();

    timerRef.current = window.setInterval(() => {
      const elapsed = Date.now() - startTime;
      const pct = Math.min(100, Math.round((elapsed / durationMs) * 100));
      setProgress(pct);

      if (pct >= 100) {
        if (!speechStarted || !window.speechSynthesis?.speaking) {
          stopPlayback();
        }
      }
    }, 100);
  };

  const handleTogglePlay = async () => {
    setAudioError(null);

    if (isPlaying) {
      stopPlayback();
      return;
    }

    if (audioUrl) {
      startUrlPlayback(audioUrl);
      return;
    }

    if (onRequestAudio) {
      setIsLoadingAudio(true);
      try {
        const res = await onRequestAudio();
        const resolvedTranscript = res.transcript || textToSpeak;
        setActiveTranscript(resolvedTranscript);
        if (res.audioUrl) {
          startUrlPlayback(res.audioUrl);
        } else {
          startPlaceholderSpeechPlayback(resolvedTranscript);
        }
      } catch (err) {
        const apiErr = parseApiError(err);
        setAudioError(apiErr.message);
      } finally {
        setIsLoadingAudio(false);
      }
      return;
    }

    startPlaceholderSpeechPlayback(textToSpeak);
  };

  return (
    <div className={cn('space-y-2', className)}>
      <Button
        type="button"
        variant={isPlaying ? 'default' : variant}
        size={size}
        disabled={isLoadingAudio}
        onClick={handleTogglePlay}
        aria-pressed={isPlaying}
        className="w-full justify-center gap-3 font-semibold"
      >
        {isLoadingAudio ? (
          <>
            <Loader2 className="h-5 w-5 animate-spin shrink-0" aria-hidden="true" />
            <span>Preparing audio...</span>
          </>
        ) : isPlaying ? (
          <>
            <Square className="h-5 w-5 fill-current shrink-0" aria-hidden="true" />
            <span>
              {stopLabel} · {playingLabel}
            </span>
          </>
        ) : (
          <>
            <Volume2 className="h-5 w-5 shrink-0" aria-hidden="true" />
            <span>{playLabel}</span>
          </>
        )}
      </Button>

      {audioError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-[#B91C1C]"
        >
          <span>{audioError}</span>
          <button
            type="button"
            onClick={handleTogglePlay}
            className="underline font-semibold hover:text-[#991B1B] cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {isPlaying && (
        <div
          aria-live="polite"
          className="rounded-lg border border-[#D5CFC2] bg-[#FAF9F6] p-3 text-sm text-[#0F2744]"
        >
          <div className="mb-2 h-1.5 w-full overflow-hidden rounded-full bg-[#E2DDD3]">
            <div
              className="h-full bg-[#0D7377] transition-all duration-150"
              style={{ width: `${progress}%` }}
            />
          </div>
          {showTranscriptOnPlay && (
            <p className="leading-relaxed text-[#0F2744]">{activeTranscript}</p>
          )}
        </div>
      )}
    </div>
  );
}
