"""
Coqui TTS Model Loader
Real text-to-speech model integration
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

import numpy as np
import torch
from TTS.api import TTS

LOGGER = logging.getLogger("voiceforge.model.coqui")


class CoquiTTSModel:
    """Coqui TTS model for text-to-speech synthesis"""
    
    def __init__(
        self,
        model_name: str = "tts_models/en/ljspeech/tacotron2-DDC",
        device: str = "auto",
        use_cuda: bool = True,
    ):
        """
        Initialize Coqui TTS model
        
        Args:
            model_name: Model name or path
            device: Device to load model on ("cuda", "cpu", "auto")
            use_cuda: Use CUDA if available
        """
        self.model_name = model_name
        self.use_cuda = use_cuda and torch.cuda.is_available()
        
        if device == "auto":
            self.device = "cuda" if self.use_cuda else "cpu"
        else:
            self.device = device
        
        self.model: Optional[TTS] = None
        self._is_loaded = False
        self._load_lock = asyncio.Lock()
    
    async def load(self) -> None:
        """Load Coqui TTS model"""
        async with self._load_lock:
            if self._is_loaded:
                LOGGER.info("coqui_model_already_loaded")
                return
            
            LOGGER.info(f"loading_coqui_tts_model model={self.model_name} device={self.device}")
            
            try:
                # Load model
                self.model = TTS(
                    model_name=self.model_name,
                    gpu=self.use_cuda,
                )
                
                self._is_loaded = True
                LOGGER.info("coqui_tts_model_loaded_successfully")
                
            except Exception as exc:
                LOGGER.error(f"failed_to_load_coqui_model: {exc}")
                raise
    
    async def synthesize(
        self,
        text: str,
        speaker: str | None = None,
        language: str | None = None,
        speaker_wav: str | Path | None = None,
        emotion: str | None = None,
        speed: float = 1.0,
    ) -> np.ndarray:
        """
        Synthesize speech from text
        
        Args:
            text: Input text to synthesize
            speaker: Speaker name (for multi-speaker models)
            language: Language code (for multi-lingual models)
            speaker_wav: Reference audio for voice cloning
            emotion: Emotion style (if supported)
            speed: Speech speed multiplier
            
        Returns:
            Audio waveform as numpy array
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            # Prepare synthesis parameters
            tts_kwargs = {"text": text}
            
            if speaker:
                tts_kwargs["speaker"] = speaker
            
            if language:
                tts_kwargs["language"] = language
            
            if speaker_wav:
                tts_kwargs["speaker_wav"] = str(speaker_wav)
            
            if speed != 1.0:
                tts_kwargs["speed"] = speed
            
            # Synthesize
            wav = self.model.tts(**tts_kwargs)
            
            # Convert to numpy array if needed
            if isinstance(wav, list):
                wav = np.array(wav, dtype=np.float32)
            
            return wav
            
        except Exception as exc:
            LOGGER.error(f"synthesis_failed: {exc}")
            raise
    
    async def synthesize_to_file(
        self,
        text: str,
        output_path: str | Path,
        **kwargs,
    ) -> Path:
        """
        Synthesize speech and save to file
        
        Args:
            text: Input text
            output_path: Output file path
            **kwargs: Additional synthesis parameters
            
        Returns:
            Path to output file
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            output_path = Path(output_path)
            
            # Synthesize
            self.model.tts_to_file(
                text=text,
                file_path=str(output_path),
                **kwargs,
            )
            
            return output_path
            
        except Exception as exc:
            LOGGER.error(f"synthesis_to_file_failed: {exc}")
            raise
    
    async def synthesize_batch(
        self,
        texts: list[str],
        **kwargs,
    ) -> list[np.ndarray]:
        """
        Synthesize multiple texts
        
        Args:
            texts: List of input texts
            **kwargs: Additional synthesis parameters
            
        Returns:
            List of audio waveforms
        """
        if not self._is_loaded:
            await self.load()
        
        results = []
        for text in texts:
            try:
                wav = await self.synthesize(text, **kwargs)
                results.append(wav)
            except Exception as exc:
                LOGGER.error(f"failed_to_synthesize '{text[:50]}...': {exc}")
                # Return silence on error
                results.append(np.zeros(16000, dtype=np.float32))
        
        return results
    
    def list_speakers(self) -> list[str]:
        """
        List available speakers (for multi-speaker models)
        
        Returns:
            List of speaker names
        """
        if not self._is_loaded or not self.model:
            return []
        
        try:
            if hasattr(self.model, "speakers") and self.model.speakers:
                return self.model.speakers
            return []
        except Exception:
            return []
    
    def list_languages(self) -> list[str]:
        """
        List available languages (for multi-lingual models)
        
        Returns:
            List of language codes
        """
        if not self._is_loaded or not self.model:
            return []
        
        try:
            if hasattr(self.model, "languages") and self.model.languages:
                return self.model.languages
            return []
        except Exception:
            return []
    
    def unload(self) -> None:
        """Unload model from memory"""
        if self._is_loaded:
            LOGGER.info("unloading_coqui_tts_model")
            del self.model
            self.model = None
            self._is_loaded = False
            
            # Clear CUDA cache if available
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            LOGGER.info("coqui_model_unloaded")
    
    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self._is_loaded
    
    @property
    def sample_rate(self) -> int:
        """Get model sample rate"""
        if self._is_loaded and self.model:
            try:
                return self.model.synthesizer.output_sample_rate
            except Exception:
                return 22050  # Default
        return 22050
    
    def get_model_info(self) -> dict[str, Any]:
        """Get model information"""
        return {
            "model_name": self.model_name,
            "device": self.device,
            "is_loaded": self._is_loaded,
            "use_cuda": self.use_cuda,
            "model_type": "Coqui TTS",
            "sample_rate": self.sample_rate if self._is_loaded else 22050,
            "speakers": self.list_speakers(),
            "languages": self.list_languages(),
        }


# Singleton instance
_coqui_instance: Optional[CoquiTTSModel] = None


def get_coqui_model(
    model_name: str = "tts_models/en/ljspeech/tacotron2-DDC",
    **kwargs,
) -> CoquiTTSModel:
    """
    Get or create Coqui TTS model instance (singleton)
    
    Args:
        model_name: Model name or path
        **kwargs: Additional model initialization parameters
        
    Returns:
        CoquiTTSModel instance
    """
    global _coqui_instance
    
    if _coqui_instance is None:
        _coqui_instance = CoquiTTSModel(model_name, **kwargs)
    
    return _coqui_instance
