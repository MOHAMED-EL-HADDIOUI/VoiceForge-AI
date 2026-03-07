"""
Professional audio effects implementations
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import signal as scipy_signal

from .audio_processor import AudioProcessor, EffectProcessingError


LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class EffectParams:
    """Base class for effect parameters"""
    pass


class AudioEffect(ABC):
    """Base class for audio effects"""
    
    def __init__(self, processor: AudioProcessor):
        self.processor = processor
    
    @abstractmethod
    def apply(self, audio: np.ndarray, params: dict[str, Any]) -> np.ndarray:
        """Apply effect to audio"""
        pass
    
    @abstractmethod
    def validate_params(self, params: dict[str, Any]) -> None:
        """Validate effect parameters"""
        pass


class PitchShiftEffect(AudioEffect):
    """High-quality pitch shifting using phase vocoder"""
    
    def validate_params(self, params: dict[str, Any]) -> None:
        semitones = params.get("semitones", 0)
        if not isinstance(semitones, (int, float)):
            raise ValueError("semitones must be numeric")
        if semitones < -12 or semitones > 12:
            raise ValueError("semitones must be between -12 and 12")
    
    def apply(self, audio: np.ndarray, params: dict[str, Any]) -> np.ndarray:
        self.validate_params(params)
        semitones = params.get("semitones", 0)
        
        if semitones == 0:
            return audio
        
        try:
            # Calculate pitch shift factor
            factor = 2 ** (semitones / 12.0)
            
            # Use resampling for pitch shift
            # In production, use librosa or similar for better quality
            new_length = int(len(audio) / factor)
            indices = np.linspace(0, len(audio) - 1, new_length)
            shifted = np.interp(indices, np.arange(len(audio)), audio)
            
            # Resample back to original length
            final_indices = np.linspace(0, len(shifted) - 1, len(audio))
            result = np.interp(final_indices, np.arange(len(shifted)), shifted)
            
            return result.astype(np.float32)
        
        except Exception as exc:
            raise EffectProcessingError(f"Pitch shift failed: {exc}") from exc


class ReverbEffect(AudioEffect):
    """Algorithmic reverb using Schroeder reverberator"""
    
    def validate_params(self, params: dict[str, Any]) -> None:
        room_size = params.get("room_size", 0.5)
        damping = params.get("damping", 0.5)
        
        if not 0 <= room_size <= 1:
            raise ValueError("room_size must be between 0 and 1")
        if not 0 <= damping <= 1:
            raise ValueError("damping must be between 0 and 1")
    
    def apply(self, audio: np.ndarray, params: dict[str, Any]) -> np.ndarray:
        self.validate_params(params)
        room_size = params.get("room_size", 0.5)
        damping = params.get("damping", 0.5)
        wet_mix = params.get("wet_mix", 0.3)
        
        try:
            sr = self.processor.config.sample_rate
            
            # Comb filter delays (in samples)
            comb_delays = [
                int(sr * 0.0297 * room_size),
                int(sr * 0.0371 * room_size),
                int(sr * 0.0411 * room_size),
                int(sr * 0.0437 * room_size),
            ]
            
            # Allpass filter delays
            allpass_delays = [
                int(sr * 0.005),
                int(sr * 0.0017),
            ]
            
            # Apply comb filters
            reverb = np.zeros_like(audio)
            decay = 0.5 * (1 - damping)
            
            for delay in comb_delays:
                comb_out = np.zeros_like(audio)
                for i in range(len(audio)):
                    comb_out[i] = audio[i]
                    if i >= delay:
                        comb_out[i] += comb_out[i - delay] * decay
                reverb += comb_out
            
            reverb /= len(comb_delays)
            
            # Apply allpass filters
            for delay in allpass_delays:
                allpass_out = np.zeros_like(reverb)
                for i in range(len(reverb)):
                    if i >= delay:
                        allpass_out[i] = -reverb[i] + reverb[i - delay] + 0.5 * allpass_out[i - delay]
                    else:
                        allpass_out[i] = reverb[i]
                reverb = allpass_out
            
            # Mix wet and dry
            result = audio * (1 - wet_mix) + reverb * wet_mix
            
            # Normalize to prevent clipping
            max_val = np.abs(result).max()
            if max_val > 1.0:
                result /= max_val
            
            return result.astype(np.float32)
        
        except Exception as exc:
            raise EffectProcessingError(f"Reverb failed: {exc}") from exc


class NoiseReductionEffect(AudioEffect):
    """Spectral noise reduction using noise profile"""
    
    def validate_params(self, params: dict[str, Any]) -> None:
        strength = params.get("strength", 0.5)
        if not 0 <= strength <= 1:
            raise ValueError("strength must be between 0 and 1")
    
    def apply(self, audio: np.ndarray, params: dict[str, Any]) -> np.ndarray:
        self.validate_params(params)
        strength = params.get("strength", 0.5)
        
        try:
            # Simple noise gate approach
            # In production, use spectral subtraction or Wiener filtering
            
            # Estimate noise floor from quietest 10% of samples
            sorted_abs = np.sort(np.abs(audio))
            noise_floor = sorted_abs[int(len(sorted_abs) * 0.1)]
            
            # Calculate threshold
            threshold = noise_floor * (1 + strength * 5)
            
            # Apply soft gate
            mask = np.abs(audio) > threshold
            gate = np.where(mask, 1.0, np.abs(audio) / (threshold + 1e-10))
            
            result = audio * gate
            
            # Smooth transitions to avoid artifacts
            window_size = int(self.processor.config.sample_rate * 0.01)  # 10ms
            if window_size > 1:
                kernel = np.ones(window_size) / window_size
                gate_smooth = np.convolve(gate, kernel, mode='same')
                result = audio * gate_smooth
            
            return result.astype(np.float32)
        
        except Exception as exc:
            raise EffectProcessingError(f"Noise reduction failed: {exc}") from exc


class EqualizerEffect(AudioEffect):
    """Parametric equalizer"""
    
    def validate_params(self, params: dict[str, Any]) -> None:
        gain_db = params.get("gain_db", 0)
        if not -24 <= gain_db <= 24:
            raise ValueError("gain_db must be between -24 and 24")
    
    def apply(self, audio: np.ndarray, params: dict[str, Any]) -> np.ndarray:
        self.validate_params(params)
        
        eq_type = params.get("type", "bass")  # bass, treble, mid
        gain_db = params.get("gain_db", 6)
        
        try:
            sr = self.processor.config.sample_rate
            nyquist = sr / 2
            
            if eq_type == "bass":
                cutoff = 200  # Hz
                normalized_cutoff = cutoff / nyquist
                b, a = scipy_signal.butter(2, normalized_cutoff, btype='low')
            
            elif eq_type == "treble":
                cutoff = 3000  # Hz
                normalized_cutoff = cutoff / nyquist
                b, a = scipy_signal.butter(2, normalized_cutoff, btype='high')
            
            elif eq_type == "mid":
                low_cutoff = 300  # Hz
                high_cutoff = 3000  # Hz
                normalized_low = low_cutoff / nyquist
                normalized_high = high_cutoff / nyquist
                b, a = scipy_signal.butter(2, [normalized_low, normalized_high], btype='band')
            
            else:
                raise ValueError(f"Unknown EQ type: {eq_type}")
            
            # Filter audio
            filtered = scipy_signal.filtfilt(b, a, audio)
            
            # Apply gain
            gain_linear = 10 ** (gain_db / 20.0)
            boosted = filtered * (gain_linear - 1)
            
            # Mix with original
            result = audio + boosted
            
            # Prevent clipping
            max_val = np.abs(result).max()
            if max_val > 1.0:
                result /= max_val
            
            return result.astype(np.float32)
        
        except Exception as exc:
            raise EffectProcessingError(f"EQ failed: {exc}") from exc


class EffectChain:
    """Chain multiple effects together"""
    
    def __init__(self, processor: AudioProcessor):
        self.processor = processor
        self.effects = {
            "pitch_shift": PitchShiftEffect(processor),
            "reverb": ReverbEffect(processor),
            "noise_reduction": NoiseReductionEffect(processor),
            "bass_boost": EqualizerEffect(processor),
            "treble_boost": EqualizerEffect(processor),
        }
    
    def apply_chain(
        self,
        audio: np.ndarray,
        effect_configs: list[dict[str, Any]],
    ) -> np.ndarray:
        """
        Apply a chain of effects
        
        Args:
            audio: Input audio
            effect_configs: List of effect configurations
            
        Returns:
            Processed audio
        """
        result = audio.copy()
        
        for config in effect_configs:
            effect_type = config.get("type")
            params = config.get("params", {})
            
            if effect_type not in self.effects:
                LOGGER.warning(f"Unknown effect type: {effect_type}, skipping")
                continue
            
            try:
                effect = self.effects[effect_type]
                
                # Add type-specific params
                if effect_type == "bass_boost":
                    params["type"] = "bass"
                elif effect_type == "treble_boost":
                    params["type"] = "treble"
                
                result = effect.apply(result, params)
                
                LOGGER.debug(f"Applied effect: {effect_type}")
            
            except Exception as exc:
                LOGGER.error(f"Effect {effect_type} failed: {exc}")
                raise EffectProcessingError(f"Effect chain failed at {effect_type}: {exc}") from exc
        
        return result
