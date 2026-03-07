/**
 * Voice Effects Hook
 * React hook for voice effects with state management
 */

import { useState, useEffect, useCallback } from 'react';
import { voiceEffectsAPI, VoiceEffect, ApplyEffectsRequest } from '@/services/api/index';

export function useVoiceEffects() {
  const [effects, setEffects] = useState<VoiceEffect[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Load available effects
  const loadEffects = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await voiceEffectsAPI.listEffects();
      setEffects(data);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Apply effects to audio
  const applyEffects = useCallback(
    async (request: ApplyEffectsRequest): Promise<Blob | null> => {
      try {
        setLoading(true);
        setError(null);
        const result = await voiceEffectsAPI.applyEffects(request);
        return result;
      } catch (err) {
        setError(err as Error);
        return null;
      } finally {
        setLoading(false);
      }
    },
    []
  );

  // Convert audio to base64
  const audioToBase64 = useCallback(async (file: File | Blob): Promise<string> => {
    return voiceEffectsAPI.audioToBase64(file);
  }, []);

  // Load effects on mount
  useEffect(() => {
    loadEffects();
  }, [loadEffects]);

  return {
    effects,
    loading,
    error,
    loadEffects,
    applyEffects,
    audioToBase64,
  };
}
