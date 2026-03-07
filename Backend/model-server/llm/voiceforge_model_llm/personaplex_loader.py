"""
PersonaPlex-7B Model Loader
Real AI model integration for conversation generation
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig

LOGGER = logging.getLogger("voiceforge.model.personaplex")


class PersonaPlexModel:
    """PersonaPlex-7B model for conversational AI"""
    
    def __init__(
        self,
        model_path: str | Path,
        device: str = "auto",
        load_in_8bit: bool = False,
        load_in_4bit: bool = False,
        max_memory: dict[int, str] | None = None,
    ):
        """
        Initialize PersonaPlex-7B model
        
        Args:
            model_path: Path to model directory
            device: Device to load model on ("cuda", "cpu", "auto")
            load_in_8bit: Load model in 8-bit precision
            load_in_4bit: Load model in 4-bit precision
            max_memory: Maximum memory per device
        """
        self.model_path = Path(model_path)
        self.device = device
        self.load_in_8bit = load_in_8bit
        self.load_in_4bit = load_in_4bit
        self.max_memory = max_memory
        
        self.model: Optional[AutoModelForCausalLM] = None
        self.tokenizer: Optional[AutoTokenizer] = None
        self.generation_config: Optional[GenerationConfig] = None
        
        self._is_loaded = False
        self._load_lock = asyncio.Lock()
    
    async def load(self) -> None:
        """Load model and tokenizer"""
        async with self._load_lock:
            if self._is_loaded:
                LOGGER.info("model_already_loaded")
                return
            
            LOGGER.info(f"loading_personaplex_model from {self.model_path}")
            
            try:
                # Load tokenizer
                self.tokenizer = AutoTokenizer.from_pretrained(
                    str(self.model_path),
                    trust_remote_code=True,
                )
                
                # Determine device and dtype
                if self.device == "auto":
                    device_map = "auto"
                    torch_dtype = torch.float16 if torch.cuda.is_available() else torch.float32
                else:
                    device_map = None
                    torch_dtype = torch.float32
                
                # Load model with optimizations
                load_kwargs = {
                    "pretrained_model_name_or_path": str(self.model_path),
                    "torch_dtype": torch_dtype,
                    "trust_remote_code": True,
                }
                
                if device_map:
                    load_kwargs["device_map"] = device_map
                
                if self.max_memory:
                    load_kwargs["max_memory"] = self.max_memory
                
                if self.load_in_8bit:
                    load_kwargs["load_in_8bit"] = True
                elif self.load_in_4bit:
                    load_kwargs["load_in_4bit"] = True
                
                self.model = AutoModelForCausalLM.from_pretrained(**load_kwargs)
                
                # Set generation config
                self.generation_config = GenerationConfig(
                    max_new_tokens=512,
                    temperature=0.7,
                    top_p=0.9,
                    top_k=50,
                    repetition_penalty=1.1,
                    do_sample=True,
                    pad_token_id=self.tokenizer.pad_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                )
                
                self._is_loaded = True
                LOGGER.info("personaplex_model_loaded_successfully")
                
            except Exception as exc:
                LOGGER.error(f"failed_to_load_model: {exc}")
                raise
    
    async def generate(
        self,
        prompt: str,
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        top_k: int = 50,
        repetition_penalty: float = 1.1,
        stop_sequences: list[str] | None = None,
    ) -> str:
        """
        Generate text from prompt
        
        Args:
            prompt: Input prompt
            max_new_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter
            top_k: Top-k sampling parameter
            repetition_penalty: Penalty for repetition
            stop_sequences: Sequences to stop generation
            
        Returns:
            Generated text
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            # Tokenize input
            inputs = self.tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=2048,
            )
            
            # Move to device
            if self.device != "auto" and self.device != "cpu":
                inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Update generation config
            gen_config = GenerationConfig(
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
                top_k=top_k,
                repetition_penalty=repetition_penalty,
                do_sample=True,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id,
            )
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    generation_config=gen_config,
                )
            
            # Decode
            generated_text = self.tokenizer.decode(
                outputs[0],
                skip_special_tokens=True,
            )
            
            # Remove prompt from output
            if generated_text.startswith(prompt):
                generated_text = generated_text[len(prompt):].strip()
            
            # Apply stop sequences
            if stop_sequences:
                for stop_seq in stop_sequences:
                    if stop_seq in generated_text:
                        generated_text = generated_text.split(stop_seq)[0]
            
            return generated_text
            
        except Exception as exc:
            LOGGER.error(f"generation_failed: {exc}")
            raise
    
    async def generate_batch(
        self,
        prompts: list[str],
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs,
    ) -> list[str]:
        """
        Generate text for multiple prompts (batch processing)
        
        Args:
            prompts: List of input prompts
            max_new_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            top_p: Nucleus sampling parameter
            **kwargs: Additional generation parameters
            
        Returns:
            List of generated texts
        """
        if not self._is_loaded:
            await self.load()
        
        try:
            # Tokenize inputs
            inputs = self.tokenizer(
                prompts,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=2048,
            )
            
            # Move to device
            if self.device != "auto" and self.device != "cpu":
                inputs = {k: v.to(self.device) for k, v in inputs.items()}
            
            # Update generation config
            gen_config = GenerationConfig(
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
                do_sample=True,
                pad_token_id=self.tokenizer.pad_token_id,
                eos_token_id=self.tokenizer.eos_token_id,
            )
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    **inputs,
                    generation_config=gen_config,
                )
            
            # Decode all outputs
            generated_texts = self.tokenizer.batch_decode(
                outputs,
                skip_special_tokens=True,
            )
            
            # Remove prompts from outputs
            results = []
            for prompt, generated in zip(prompts, generated_texts):
                if generated.startswith(prompt):
                    generated = generated[len(prompt):].strip()
                results.append(generated)
            
            return results
            
        except Exception as exc:
            LOGGER.error(f"batch_generation_failed: {exc}")
            raise
    
    def unload(self) -> None:
        """Unload model from memory"""
        if self._is_loaded:
            LOGGER.info("unloading_personaplex_model")
            del self.model
            del self.tokenizer
            self.model = None
            self.tokenizer = None
            self._is_loaded = False
            
            # Clear CUDA cache if available
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            
            LOGGER.info("model_unloaded")
    
    @property
    def is_loaded(self) -> bool:
        """Check if model is loaded"""
        return self._is_loaded
    
    def get_model_info(self) -> dict[str, Any]:
        """Get model information"""
        return {
            "model_path": str(self.model_path),
            "device": self.device,
            "is_loaded": self._is_loaded,
            "load_in_8bit": self.load_in_8bit,
            "load_in_4bit": self.load_in_4bit,
            "model_type": "PersonaPlex-7B",
        }


# Singleton instance
_personaplex_instance: Optional[PersonaPlexModel] = None


def get_personaplex_model(
    model_path: str | Path = "models/personaplex-7b-v1",
    **kwargs,
) -> PersonaPlexModel:
    """
    Get or create PersonaPlex model instance (singleton)
    
    Args:
        model_path: Path to model directory
        **kwargs: Additional model initialization parameters
        
    Returns:
        PersonaPlexModel instance
    """
    global _personaplex_instance
    
    if _personaplex_instance is None:
        _personaplex_instance = PersonaPlexModel(model_path, **kwargs)
    
    return _personaplex_instance
