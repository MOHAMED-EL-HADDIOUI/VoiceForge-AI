/**
 * AudioStreamPlayer – queues and plays WAV chunks received over WebSocket.
 *
 * Features:
 *   · Gapless playback scheduling via Web Audio API
 *   · Queue draining with back-pressure
 *   · Pause / resume / stop controls
 *   · Volume control
 *   · Playback progress callback
 */
export class AudioStreamPlayer {
    private audioContext: AudioContext | null = null;
    private gainNode: GainNode | null = null;
    private nextStartTime: number = 0;
    private queue: ArrayBuffer[] = [];
    private isProcessing: boolean = false;
    private activeSources: AudioBufferSourceNode[] = [];
    private _volume: number = 1.0;
    private _paused: boolean = false;
    private _totalChunksPlayed: number = 0;
    private onChunkPlayed: ((count: number) => void) | null = null;

    constructor(options?: { volume?: number; onChunkPlayed?: (count: number) => void }) {
        const AudioContextClass =
            window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
        if (AudioContextClass) {
            this.audioContext = new AudioContextClass();
            this.gainNode = this.audioContext.createGain();
            this.gainNode.connect(this.audioContext.destination);
        }
        if (options?.volume !== undefined) this._volume = options.volume;
        if (options?.onChunkPlayed) this.onChunkPlayed = options.onChunkPlayed;
        this.applyVolume();
    }

    /* ── public API ── */

    public async enqueue(chunk: string): Promise<void> {
        if (!this.audioContext) return;

        const binaryString = window.atob(chunk);
        const len = binaryString.length;
        const bytes = new Uint8Array(len);
        for (let i = 0; i < len; i++) {
            bytes[i] = binaryString.charCodeAt(i);
        }
        this.queue.push(bytes.buffer);
        void this.processQueue();
    }

    public get volume(): number {
        return this._volume;
    }

    public set volume(v: number) {
        this._volume = Math.max(0, Math.min(1, v));
        this.applyVolume();
    }

    public get paused(): boolean {
        return this._paused;
    }

    public get chunksPlayed(): number {
        return this._totalChunksPlayed;
    }

    public get isPlaying(): boolean {
        return this.activeSources.length > 0 || this.queue.length > 0;
    }

    public pause(): void {
        if (this.audioContext && this.audioContext.state === "running") {
            void this.audioContext.suspend();
            this._paused = true;
        }
    }

    public resume(): void {
        if (this.audioContext && this.audioContext.state === "suspended") {
            void this.audioContext.resume();
            this._paused = false;
        }
    }

    public stop(): void {
        this.queue = [];
        for (const source of this.activeSources) {
            try {
                source.stop();
            } catch {
                /* already stopped */
            }
        }
        this.activeSources = [];
        this.nextStartTime = 0;
        this._totalChunksPlayed = 0;
        this.isProcessing = false;
    }

    public reset(): void {
        this.stop();
        if (this.audioContext) {
            void this.audioContext.close();
            const AudioContextClass =
                window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
            this.audioContext = new AudioContextClass();
            this.gainNode = this.audioContext.createGain();
            this.gainNode.connect(this.audioContext.destination);
            this.applyVolume();
        }
    }

    /* ── internal ── */

    private applyVolume(): void {
        if (this.gainNode) {
            this.gainNode.gain.value = this._volume;
        }
    }

    private async processQueue(): Promise<void> {
        if (this.isProcessing || this.queue.length === 0 || !this.audioContext || !this.gainNode) return;
        this.isProcessing = true;

        try {
            if (this.audioContext.state === "suspended" && !this._paused) {
                await this.audioContext.resume();
            }

            while (this.queue.length > 0) {
                const buffer = this.queue.shift();
                if (!buffer) break;

                try {
                    const audioBuffer = await this.audioContext.decodeAudioData(buffer);

                    const source = this.audioContext.createBufferSource();
                    source.buffer = audioBuffer;
                    source.connect(this.gainNode);

                    const currentTime = this.audioContext.currentTime;
                    const startTime = Math.max(currentTime, this.nextStartTime);
                    source.start(startTime);
                    this.nextStartTime = startTime + audioBuffer.duration;

                    this.activeSources.push(source);

                    // Clean up finished sources
                    source.onended = () => {
                        this.activeSources = this.activeSources.filter((s) => s !== source);
                        this._totalChunksPlayed++;
                        this.onChunkPlayed?.(this._totalChunksPlayed);
                    };
                } catch (err) {
                    console.error("Error decoding audio chunk:", err);
                }
            }
        } finally {
            this.isProcessing = false;
        }
    }
}
