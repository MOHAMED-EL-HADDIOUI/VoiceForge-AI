"""
Whisper ASR Model Loader
Real speech-to-text model integration
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

import torch
import whisper
import numpy as np

LOGGER = logging.getLogger("voiceforge.model.whisper")


class WhisperASRModel:
    """Whisper model for automatic speech recognition"""
    
    def __init__(
        self,
        model_size: str = "base",
        device: str = "auto",
        download_root: str | Path | None = None,
    ):
        """
        Initialize Whisper ASR model
        
        Args:
            model_size: Model size ("tiny", "base", "small", "medium", "large")
            device: Device to load model on ("cuda", "cpu", "auto")
            download_root: Directory to download model to
        """
        self.model_size = model_size
        self.device = device if device != "auto" else ("cuda" if torch.cuda.is_available() else "cpu")
        self.download_root = Path(download_root) if download_root else None
        
        self.model: Optional[whisper.Whisper] = None
        self._is_loaded = False
        self._load_lock = asyncio.Lock()
    
    async def load(self) -> None:
        """Load Whisper model"""
        async with self._load_lock:
            if self._is_loaded:
                LOGGER.info("whisper_model_already_loaded")
                return
            
            LOGGER.info(f"loading_whisper_model size={self.model_size} device={self.device}")
            
            try:
                # Load model
                self.model = whisper.load_model(
                    self.model_size,
                    device=self.device,
                    download_root=str(self.download_root) if self.download_root else None,
                )
                
                self._is_loaded = True
                LOGGER.info("whisper_model_loaded_successfully")
                
            except Exception as exc:
                LOGGER.error(f"failed_to_load_whisper_model: {exc}")
                raise
    
    async def transcribe(
        self,
        audio: np.ndarray | bytes | str | Path,
        language: str | None = None,
        task: str = "transcribe",
        temperature: float = 0.0,
        best_of: int = 5,
        beam_size: int = 5,
        word_timestamps: bool = False,
    ) -> dict[str, Any]:
        """
        Transcribe audio to text
        
        Args:
            audio: Audio data (numpy array, bytes, or file path)
            language: Language code (e.g., "en", "es", "fr")
            task: Task type ("transcribe" or "translate")
            temperature: Sampling temperature
            best_of: Number of candidates to consider
            beam_size: Beam size for beam search
            word_timestamps: Include word-level timestamps
            
        Returns:
            Transcription result with text and metadata
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            # Convert audio to appropriate format
            if isinstance(audio, (str, Path)):
                audio_path = str(audio)
            elif isinstance(audio, bytes):
                # Save bytes to temporary file
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(audio)
                    audio_path = f.name
            elif isinstance(audio, np.ndarray):
                # Whisper can handle numpy arrays directly
                audio_path = audio
            else:
                raise ValueError(f"Unsupported audio type: {type(audio)}")
            
            # Transcribe
            result = self.model.transcribe(
                audio_path,
                language=language,
                task=task,
                temperature=temperature,
                best_of=best_of,
                beam_size=beam_size,
                word_timestamps=word_timestamps,
            )
            
            # Clean up temporary file if created
            if isinstance(audio, bytes):
                import os
                os.unlink(audio_path)
            
            return result
            
        except Exception as exc:
            LOGGER.error(f"transcription_failed: {exc}")
            raise
    
    async def transcribe_batch(
        self,
        audio_files: list[str | Path],
        language: str | None = None,
        **kwargs,
    ) -> list[dict[str, Any]]:
        """
        Transcribe multiple audio files
        
        Args:
            audio_files: List of audio file paths
            language: Language code
            **kwargs: Additional transcription parameters
            
        Returns:
            List of transcription results
        """
        if not self._is_loaded:
            await self.load()
        
        results = []
        for audio_file in audio_files:
            try:
                result = await self.transcribe(audio_file, language=language, **kwargs)
                results.append(result)
            except Exception as exc:
                LOGGER.error(f"failed_to_transcribe {audio_file}: {exc}")
                results.append({"error": str(exc), "text": ""})
        
        return results
    
    async def detect_language(self, audio: np.ndarray | str | Path) -> dict[str, Any]:
        """
        Detect language from audio
        
        Args:
            audio: Audio data or file path
            
        Returns:
            Language detection result with probabilities
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            # Load audio
            if isinstance(audio, (str, Path)):
                audio_data = whisper.load_audio(str(audio))
            else:
                audio_data = audio
            
            # Pad/trim to 30 seconds
            audio_data = whisper.pad_or_trim(audio_data)
            
            # Make log-Mel spectrogram
            mel = whisper.log_mel_spectrogram(audio_data).to(self.model.device)
            
            # Detect language
            _, probs = self.model.detect_language(mel)
            
            # Get top languages
            top_langs = sorted(probs.items(), key=lambda x: x[1], reverse=True)[:5]
            
            return {
                "detected_language": top_langs[0][0],
                "confidence": top_langs[0][1],
                "top_languages": dict(top_langs),
            }
            
        except Exception as exc:
            LOGGER.error(f"language_detection_failed: {exc}")
            raise
    
    def unload(self) -> None:
        """Unload model from memory"""
        if self._is_loaded:
            LOGGER.info("unloading_whisper_model")
            del self.model
            self.model = None
            self._is_loaded = False
            
            # Clear CUDA cache if available
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            LOGGER.info("whisper_model_unloaded")
    
    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self._is_loaded
    
    def get_model_info(self) -> dict[str, Any]:
        """Get model information"""
        return {
            "model_size": self.model_size,
            "device": self.device,
            "is_loaded": self._is_loaded,
            "model_type": "Whisper ASR",
            "supported_languages": whisper.tokenizer.LANGUAGES if self._is_loaded else [],
        }


# Singleton instance
_whisper_instance: Optional[WhisperASRModel] = None


def get_whisper_model(
    model_size: str = "base",
    **kwargs,
) -> WhisperASRModel:
    """
    Get or create Whisper model instance (singleton)
    
    Args:
        model_size: Model size
        **kwargs: Additional model initialization parameters
        
    Returns:
        WhisperASRModel instance
    """
    global _whisper_instance
    
    if _whisper_instance is None:
        _whisper_instance = WhisperASRModel(model_size, **kwargs)
    
    return _whisper_instance
