import { Pause, Play, Square, Volume2, VolumeX } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import type { AudioStreamPlayer } from "@/services/audio/audio-stream-player";

interface AudioPlaybackBarProps {
    player: AudioStreamPlayer | null;
    visible: boolean;
}

export function AudioPlaybackBar({ player, visible }: AudioPlaybackBarProps): JSX.Element | null {
    const [isPaused, setIsPaused] = useState(false);
    const [volume, setVolume] = useState(1);
    const [chunksPlayed, setChunksPlayed] = useState(0);
    const animFrameRef = useRef<number>(0);

    // Sync state from player
    useEffect(() => {
        if (!player || !visible) return;

        const tick = () => {
            setIsPaused(player.paused);
            setVolume(player.volume);
            setChunksPlayed(player.chunksPlayed);
            animFrameRef.current = requestAnimationFrame(tick);
        };
        animFrameRef.current = requestAnimationFrame(tick);

        return () => cancelAnimationFrame(animFrameRef.current);
    }, [player, visible]);

    const handleTogglePause = useCallback(() => {
        if (!player) return;
        if (player.paused) {
            player.resume();
        } else {
            player.pause();
        }
        setIsPaused(!isPaused);
    }, [player, isPaused]);

    const handleStop = useCallback(() => {
        player?.stop();
        setChunksPlayed(0);
    }, [player]);

    const handleVolumeChange = useCallback(
        (e: React.ChangeEvent<HTMLInputElement>) => {
            const v = parseFloat(e.target.value);
            if (player) player.volume = v;
            setVolume(v);
        },
        [player],
    );

    if (!visible || !player) return null;

    return (
        <div className="mx-auto flex w-full max-w-3xl items-center gap-3 rounded-lg border border-brand/20 bg-brand/5 px-4 py-2 dark:border-brand/30 dark:bg-brand/10">
            {/* Animated audio icon */}
            <div className="flex items-end gap-[2px]">
                {[0, 1, 2, 3].map((i) => (
                    <div
                        key={i}
                        className={[
                            "w-[3px] rounded-full bg-brand transition-all",
                            isPaused ? "h-2" : "animate-pulse",
                        ].join(" ")}
                        style={{
                            height: isPaused ? "8px" : `${8 + Math.sin(Date.now() * 0.005 + i) * 8}px`,
                            animationDelay: `${i * 100}ms`,
                        }}
                    />
                ))}
            </div>

            <span className="text-xs font-medium text-brand">
                {isPaused ? "Paused" : "Playing audio"}
            </span>

            <span className="text-xs text-zinc-500 dark:text-zinc-400">
                {chunksPlayed} chunk{chunksPlayed !== 1 ? "s" : ""} played
            </span>

            <div className="flex-1" />

            {/* Controls */}
            <Button variant="ghost" size="sm" onClick={handleTogglePause} className="h-7 w-7 p-0">
                {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            </Button>
            <Button variant="ghost" size="sm" onClick={handleStop} className="h-7 w-7 p-0">
                <Square className="h-3.5 w-3.5" />
            </Button>

            {/* Volume */}
            <div className="flex items-center gap-1">
                {volume === 0 ? (
                    <VolumeX className="h-3.5 w-3.5 text-zinc-400" />
                ) : (
                    <Volume2 className="h-3.5 w-3.5 text-zinc-400" />
                )}
                <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.05"
                    value={volume}
                    onChange={handleVolumeChange}
                    className="h-1 w-16 accent-brand"
                />
            </div>
        </div>
    );
}
