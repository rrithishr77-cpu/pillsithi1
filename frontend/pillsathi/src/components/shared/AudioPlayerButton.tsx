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
  cacheKey?: string;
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

let activePlayerStop: (() => void) | null = null;

function base64ToBlob(base64Raw: string, mimeType: string): Blob {
  const cleaned = base64Raw.replace(/\s+/g, '');
  if (!cleaned) {
    throw new Error('Audio payload is empty.');
  }
  const binary = atob(cleaned);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: mimeType || 'audio/wav' });
  if (blob.size === 0) {
    throw new Error('Decoded audio Blob is empty.');
  }
  return blob;
}

async function resolvePlayableAudioBlob(audioSource: string): Promise<Blob> {
  const trimmed = audioSource.trim();
  if (!trimmed) {
    throw new Error('Audio source is empty.');
  }

  if (trimmed.startsWith('data:')) {
    const commaIdx = trimmed.indexOf(',');
    if (commaIdx === -1) {
      throw new Error('Invalid audio data URI.');
    }
    const header = trimmed.slice(5, commaIdx);
    const mimeType = header.split(';')[0].trim() || 'audio/wav';
    const b64Part = trimmed.slice(commaIdx + 1);
    return base64ToBlob(b64Part, mimeType);
  }

  if (
    trimmed.startsWith('blob:') ||
    trimmed.startsWith('http://') ||
    trimmed.startsWith('https://') ||
    trimmed.startsWith('/')
  ) {
    const resp = await fetch(trimmed);
    if (!resp.ok) {
      throw new Error(`Failed to fetch audio stream (HTTP ${resp.status}).`);
    }
    const contentType = (resp.headers.get('content-type') || '').toLowerCase();
    if (contentType.includes('application/json')) {
      const json = (await resp.json()) as {
        audioUrl?: string;
        audios?: string[];
      };
      const extracted =
        (typeof json.audioUrl === 'string' && json.audioUrl) ||
        (Array.isArray(json.audios) && typeof json.audios[0] === 'string'
          ? json.audios[0]
          : '');
      if (!extracted) {
        throw new Error('JSON audio response did not contain playable audio.');
      }
      return resolvePlayableAudioBlob(extracted);
    }
    const blob = await resp.blob();
    if (!blob.size) {
      throw new Error('Audio stream returned empty audio bytes.');
    }
    return blob;
  }

  return base64ToBlob(trimmed, 'audio/wav');
}

function releaseAudioElement(
  audio: HTMLAudioElement | null,
  blobUrl: string | null
): void {
  if (audio) {
    audio.ontimeupdate = null;
    audio.onended = null;
    audio.onerror = null;
    audio.oncanplay = null;
    audio.pause();
    try {
      audio.currentTime = 0;
    } catch {
      // ignore if media not seekable yet
    }
    audio.removeAttribute('src');
    audio.load();
  }
  if (blobUrl) {
    URL.revokeObjectURL(blobUrl);
  }
}

export function AudioPlayerButton({
  textToSpeak,
  language,
  playLabel,
  stopLabel,
  playingLabel,
  audioUrl,
  cacheKey,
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
  const activeBlobUrlRef = useRef<string | null>(null);
  const inFlightRef = useRef(false);
  const requestSeqRef = useRef(0);
  const cachedPlaybackRef = useRef<{
    key: string;
    blob: Blob;
    transcript: string;
  } | null>(null);
  const stopPlaybackRef = useRef<(invalidateSeq?: boolean) => void>(() => {});
  const stableStopSelfRef = useRef<() => void>(() => {
    stopPlaybackRef.current(true);
  });

  const effectiveCacheKey = cacheKey || `${language}::${textToSpeak}`;

  const stopPlayback = (invalidateSeq = true) => {
    if (invalidateSeq) {
      requestSeqRef.current += 1;
      inFlightRef.current = false;
      setIsLoadingAudio(false);
    }
    const currentAudio = audioElRef.current;
    const currentBlobUrl = activeBlobUrlRef.current;
    audioElRef.current = null;
    activeBlobUrlRef.current = null;
    releaseAudioElement(currentAudio, currentBlobUrl);

    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current);
      timerRef.current = null;
    }
    if (activePlayerStop === stableStopSelfRef.current) {
      activePlayerStop = null;
    }
    setIsPlaying(false);
    setProgress(0);
  };

  stopPlaybackRef.current = stopPlayback;

  useEffect(() => {
    return () => {
      stopPlayback(true);
    };
  }, []);

  useEffect(() => {
    stopPlayback(true);
    setActiveTranscript(textToSpeak);
    setAudioError(null);
    if (cachedPlaybackRef.current?.key !== effectiveCacheKey) {
      cachedPlaybackRef.current = null;
    }
  }, [language, textToSpeak, audioUrl, effectiveCacheKey]);

  const startBlobPlayback = async (blob: Blob, seq: number) => {
    if (!blob || blob.size === 0) {
      setAudioError('Generated audio stream could not be played.');
      return;
    }

    if (activePlayerStop && activePlayerStop !== stableStopSelfRef.current) {
      activePlayerStop();
    }
    stopPlayback(false);
    if (seq !== requestSeqRef.current) {
      return;
    }

    const objectUrl = URL.createObjectURL(blob);
    const audio = new Audio(objectUrl);
    audio.preload = 'auto';
    audioElRef.current = audio;
    activeBlobUrlRef.current = objectUrl;
    activePlayerStop = stableStopSelfRef.current;

    console.info('[PillSathi Audio] Preparing HTMLAudioElement playback', {
      language,
      mimeType: blob.type || 'unknown',
      size: blob.size,
    });

    setIsPlaying(true);
    setProgress(5);

    audio.ontimeupdate = () => {
      if (
        seq === requestSeqRef.current &&
        Number.isFinite(audio.duration) &&
        audio.duration > 0
      ) {
        setProgress(Math.round((audio.currentTime / audio.duration) * 100));
      }
    };

    audio.onended = () => {
      if (seq !== requestSeqRef.current) return;
      console.info('[PillSathi Audio] Playback finished', {
        language,
        mimeType: blob.type || 'unknown',
        size: blob.size,
      });
      stopPlayback(false);
    };

    audio.onerror = () => {
      if (seq !== requestSeqRef.current) return;
      const mediaErr = audio.error;
      console.error('[PillSathi Audio] Playback element error', {
        language,
        code: mediaErr?.code,
        message: mediaErr?.message,
        mimeType: blob.type || 'unknown',
        size: blob.size,
      });
      cachedPlaybackRef.current = null;
      stopPlayback(false);
      setAudioError('Generated audio stream could not be played.');
    };

    try {
      await audio.play();
      if (seq !== requestSeqRef.current) {
        stopPlayback(false);
        return;
      }
      console.info('[PillSathi Audio] Playback started successfully', {
        language,
        mimeType: blob.type || 'unknown',
        size: blob.size,
      });
    } catch (err) {
      if (seq !== requestSeqRef.current) {
        return;
      }
      const errName = err instanceof DOMException ? err.name : '';
      console.error('[PillSathi Audio] audio.play() rejected', {
        language,
        errorName: errName,
        message: err instanceof Error ? err.message : String(err),
        mimeType: blob.type || 'unknown',
        size: blob.size,
      });
      stopPlayback(false);
      if (errName === 'NotAllowedError') {
        setAudioError('Browser blocked audio playback. Click Listen again.');
      } else {
        cachedPlaybackRef.current = null;
        setAudioError('Generated audio stream could not be played.');
      }
    }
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

        utterance.onend = () => stopPlayback(false);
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
          stopPlayback(false);
        }
      }
    }, 100);
  };

  const handleTogglePlay = async () => {
    if (inFlightRef.current || isLoadingAudio) {
      return;
    }

    setAudioError(null);

    if (isPlaying) {
      stopPlayback(true);
      return;
    }

    if (activePlayerStop && activePlayerStop !== stableStopSelfRef.current) {
      activePlayerStop();
    }

    if (audioUrl) {
      const seq = ++requestSeqRef.current;
      activePlayerStop = stableStopSelfRef.current;
      setIsLoadingAudio(true);
      try {
        const blob = await resolvePlayableAudioBlob(audioUrl);
        if (seq !== requestSeqRef.current) return;
        await startBlobPlayback(blob, seq);
      } catch (err) {
        if (seq !== requestSeqRef.current) return;
        console.error('[PillSathi Audio] Failed to resolve audioUrl', {
          language,
          message: err instanceof Error ? err.message : String(err),
        });
        setAudioError('Generated audio stream could not be played.');
      } finally {
        if (seq === requestSeqRef.current) {
          setIsLoadingAudio(false);
        }
      }
      return;
    }

    if (
      cachedPlaybackRef.current &&
      cachedPlaybackRef.current.key === effectiveCacheKey &&
      cachedPlaybackRef.current.blob.size > 0
    ) {
      const seq = ++requestSeqRef.current;
      setActiveTranscript(cachedPlaybackRef.current.transcript);
      await startBlobPlayback(cachedPlaybackRef.current.blob, seq);
      return;
    }

    if (onRequestAudio) {
      const requestSeq = ++requestSeqRef.current;
      inFlightRef.current = true;
      activePlayerStop = stableStopSelfRef.current;
      setIsLoadingAudio(true);
      try {
        const res = await onRequestAudio();
        if (requestSeq !== requestSeqRef.current) {
          return;
        }
        const resolvedTranscript = res.transcript || textToSpeak;
        setActiveTranscript(resolvedTranscript);
        const rawAudioSource = res.audioUrl || res.streamUrl;
        if (rawAudioSource) {
          const blob = await resolvePlayableAudioBlob(rawAudioSource);
          if (requestSeq !== requestSeqRef.current) {
            return;
          }
          cachedPlaybackRef.current = {
            key: effectiveCacheKey,
            blob,
            transcript: resolvedTranscript,
          };
          await startBlobPlayback(blob, requestSeq);
        } else if (res.isPlaceholderAudio) {
          startPlaceholderSpeechPlayback(resolvedTranscript);
        } else {
          setAudioError('Generated audio could not be loaded. Please try again.');
        }
      } catch (err) {
        if (requestSeq !== requestSeqRef.current) {
          return;
        }
        const apiErr = parseApiError(err);
        console.error('[PillSathi Audio] Audio request or decode failed', {
          language,
          message: apiErr.message,
          statusCode: apiErr.statusCode,
        });
        setAudioError(apiErr.message);
      } finally {
        if (requestSeq === requestSeqRef.current) {
          inFlightRef.current = false;
          setIsLoadingAudio(false);
        }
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
            disabled={isLoadingAudio}
            onClick={handleTogglePlay}
            className="underline font-semibold hover:text-[#991B1B] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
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
