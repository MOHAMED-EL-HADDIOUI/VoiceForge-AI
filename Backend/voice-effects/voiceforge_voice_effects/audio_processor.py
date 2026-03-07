"""
Professional audio processing engine with production-grade error handling
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import signal as scipy_signal


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class AudioConfig:
    """Audio processing configuration"""
    sample_rate: int
    bit_depth: int = 16
    channels: int = 1
    max_duration_seconds: float = 300.0


class AudioProcessingError(Exception):
    """Base exception for audio processing errors"""
    pass


class InvalidAudioFormatError(AudioProcessingError):
    """Raised when audio format is invalid"""
    pass


class AudioTooLargeError(AudioProcessingError):
    """Raised when audio exceeds size limits"""
    pass


class EffectProcessingError(AudioProcessingError):
    """Raised when effect processing fails"""
    pass


class AudioProcessor:
    """
    Production-grade audio processor with comprehensive error handling
    and validation
    """
    
    def __init__(self, config: AudioConfig):
        self.config = config
        self._validate_config()
    
    def _validate_config(self) -> None:
        """Validate audio configuration"""
        if self.config.sample_rate < 8000 or self.config.sample_rate > 192000:
            raise ValueError(f"Invalid sample rate: {self.config.sample_rate}")
        
        if self.config.bit_depth not in (8, 16, 24, 32):
            raise ValueError(f"Invalid bit depth: {self.config.bit_depth}")
        
        if self.config.channels < 1 or self.config.channels > 8:
            raise ValueError(f"Invalid channel count: {self.config.channels}")
    
    def validate_audio(self, audio: np.ndarray) -> None:
        """
        Validate audio data
        
        Args:
            audio: Audio samples as numpy array
            
        Raises:
            InvalidAudioFormatError: If audio format is invalid
            AudioTooLargeError: If audio exceeds size limits
        """
        if not isinstance(audio, np.ndarray):
            raise InvalidAudioFormatError("Audio must be numpy array")
        
        if audio.dtype not in (np.float32, np.float64, np.int16, np.int32):
            raise InvalidAudioFormatError(f"Unsupported audio dtype: {audio.dtype}")
        
        if len(audio.shape) > 2:
            raise InvalidAudioFormatError("Audio must be 1D or 2D array")
        
        duration = len(audio) / self.config.sample_rate
        if duration > self.config.max_duration_seconds:
            raise AudioTooLargeError(
                f"Audio duration {duration:.1f}s exceeds limit {self.config.max_duration_seconds}s"
            )
        
        # Check for NaN or Inf
        if not np.isfinite(audio).all():
            raise InvalidAudioFormatError("Audio contains NaN or Inf values")
    
    def normalize_audio(self, audio: np.ndarray) -> np.ndarray:
        """
        Normalize audio to float32 range [-1.0, 1.0]
        
        Args:
            audio: Input audio samples
            
        Returns:
            Normalized audio as float32
        """
        if audio.dtype == np.float32 or audio.dtype == np.float64:
            # Already float, just ensure range
            max_val = np.abs(audio).max()
            if max_val > 1.0:
                return (audio / max_val).astype(np.float32)
            return audio.astype(np.float32)
        
        elif audio.dtype == np.int16:
            return (audio.astype(np.float32) / 32768.0)
        
        elif audio.dtype == np.int32:
            return (audio.astype(np.float32) / 2147483648.0)
        
        else:
            raise InvalidAudioFormatError(f"Cannot normalize dtype: {audio.dtype}")
    
    def denormalize_audio(self, audio: np.ndarray, target_dtype: np.dtype = np.int16) -> np.ndarray:
        """
        Convert normalized float audio back to integer format
        
        Args:
            audio: Normalized float audio
            target_dtype: Target integer dtype
            
        Returns:
            Audio in target dtype
        """
        if target_dtype == np.int16:
            return (audio * 32767.0).clip(-32768, 32767).astype(np.int16)
        elif target_dtype == np.int32:
            return (audio * 2147483647.0).clip(-2147483648, 2147483647).astype(np.int32)
        else:
            raise ValueError(f"Unsupported target dtype: {target_dtype}")
    
    def apply_fade(
        self,
        audio: np.ndarray,
        fade_in_samples: int = 0,
        fade_out_samples: int = 0,
    ) -> np.ndarray:
        """
        Apply fade in/out to prevent clicks
        
        Args:
            audio: Input audio
            fade_in_samples: Number of samples for fade in
            fade_out_samples: Number of samples for fade out
            
        Returns:
            Audio with fades applied
        """
        result = audio.copy()
        
        if fade_in_samples > 0:
            fade_in = np.linspace(0, 1, min(fade_in_samples, len(audio)))
            result[:len(fade_in)] *= fade_in
        
        if fade_out_samples > 0:
            fade_out = np.linspace(1, 0, min(fade_out_samples, len(audio)))
            result[-len(fade_out):] *= fade_out
        
        return result
    
    def detect_clipping(self, audio: np.ndarray, threshold: float = 0.99) -> dict[str, Any]:
        """
        Detect audio clipping
        
        Args:
            audio: Input audio
            threshold: Clipping threshold (0-1)
            
        Returns:
            Dictionary with clipping statistics
        """
        clipped_samples = np.abs(audio) >= threshold
        clipped_count = np.sum(clipped_samples)
        
        return {
            "has_clipping": clipped_count > 0,
            "clipped_samples": int(clipped_count),
            "clipped_percentage": float(clipped_count / len(audio) * 100),
            "max_amplitude": float(np.abs(audio).max()),
        }
    
    def measure_loudness(self, audio: np.ndarray) -> dict[str, float]:
        """
        Measure audio loudness metrics
        
        Args:
            audio: Input audio
            
        Returns:
            Dictionary with loudness measurements
        """
        rms = np.sqrt(np.mean(audio ** 2))
        peak = np.abs(audio).max()
        
        # Convert to dB
        rms_db = 20 * np.log10(rms + 1e-10)
        peak_db = 20 * np.log10(peak + 1e-10)
        
        return {
            "rms": float(rms),
            "rms_db": float(rms_db),
            "peak": float(peak),
            "peak_db": float(peak_db),
            "crest_factor": float(peak / (rms + 1e-10)),
        }
    
    def apply_limiter(
        self,
        audio: np.ndarray,
        threshold: float = 0.95,
        release_samples: int = 100,
    ) -> np.ndarray:
        """
        Apply soft limiter to prevent clipping
        
        Args:
            audio: Input audio
            threshold: Limiting threshold
            release_samples: Release time in samples
            
        Returns:
            Limited audio
        """
        result = audio.copy()
        envelope = np.abs(result)
        
        # Smooth envelope
        if release_samples > 0:
            envelope = scipy_signal.lfilter([1.0 / release_samples], [1, -1 + 1.0 / release_samples], envelope)
        
        # Apply gain reduction where needed
        gain_reduction = np.ones_like(envelope)
        over_threshold = envelope > threshold
        gain_reduction[over_threshold] = threshold / (envelope[over_threshold] + 1e-10)
        
        return result * gain_reduction
    
    def remove_dc_offset(self, audio: np.ndarray) -> np.ndarray:
        """
        Remove DC offset from audio
        
        Args:
            audio: Input audio
            
        Returns:
            Audio with DC offset removed
        """
        return audio - np.mean(audio)
    
    def apply_highpass_filter(
        self,
        audio: np.ndarray,
        cutoff_hz: float = 20.0,
        order: int = 4,
    ) -> np.ndarray:
        """
        Apply highpass filter to remove low-frequency rumble
        
        Args:
            audio: Input audio
            cutoff_hz: Cutoff frequency in Hz
            order: Filter order
            
        Returns:
            Filtered audio
        """
        nyquist = self.config.sample_rate / 2
        normalized_cutoff = cutoff_hz / nyquist
        
        if normalized_cutoff >= 1.0:
            LOGGER.warning(f"Cutoff {cutoff_hz}Hz exceeds Nyquist, skipping filter")
            return audio
        
        b, a = scipy_signal.butter(order, normalized_cutoff, btype='high')
        return scipy_signal.filtfilt(b, a, audio)
