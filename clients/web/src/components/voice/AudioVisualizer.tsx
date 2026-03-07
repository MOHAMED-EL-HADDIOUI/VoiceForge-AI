import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

export interface AudioVisualizerProps {
  audioLevel?: number; // 0-1
  isActive?: boolean;
  barCount?: number;
  className?: string;
}

export function AudioVisualizer({
  audioLevel = 0,
  isActive = false,
  barCount = 32,
  className,
}: AudioVisualizerProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const animationFrameRef = useRef<number | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const barWidth = width / barCount;
    const gap = 2;

    const draw = () => {
      // Clear canvas
      ctx.clearRect(0, 0, width, height);

      // Draw bars
      for (let i = 0; i < barCount; i++) {
        // Create wave effect
        const phase = (i / barCount) * Math.PI * 2;
        const wave = Math.sin(phase + Date.now() / 200) * 0.3 + 0.7;

        // Calculate bar height based on audio level and wave
        const baseHeight = isActive ? audioLevel * height * wave : height * 0.1;
        const barHeight = Math.max(4, baseHeight);

        // Position bar vertically centered
        const x = i * barWidth;
        const y = (height - barHeight) / 2;

        // Color gradient based on position and level
        const hue = (i / barCount) * 60 + 200; // Blue to cyan
        const saturation = 70 + audioLevel * 30;
        const lightness = 50 + audioLevel * 20;

        ctx.fillStyle = `hsl(${hue}, ${saturation}%, ${lightness}%)`;
        ctx.fillRect(x, y, barWidth - gap, barHeight);
      }

      if (isActive) {
        animationFrameRef.current = requestAnimationFrame(draw);
      }
    };

    if (isActive) {
      draw();
    } else {
      // Draw static bars when inactive
      ctx.clearRect(0, 0, width, height);
      for (let i = 0; i < barCount; i++) {
        const x = i * barWidth;
        const y = height / 2 - 2;
        ctx.fillStyle = "hsl(220, 20%, 60%)";
        ctx.fillRect(x, y, barWidth - gap, 4);
      }
    }

    return () => {
      if (animationFrameRef.current) {
        cancelAnimationFrame(animationFrameRef.current);
      }
    };
  }, [audioLevel, isActive, barCount]);

  return (
    <canvas
      ref={canvasRef}
      width={800}
      height={100}
      className={cn("w-full h-24 rounded-lg", className)}
      aria-label="Audio visualizer"
    />
  );
}
