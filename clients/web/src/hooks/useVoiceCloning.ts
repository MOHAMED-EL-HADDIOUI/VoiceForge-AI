/**
 * Voice Cloning Hook
 * React hook for voice cloning and synthesis
 */

import { useState, useEffect, useCallback } from 'react';
import {
  voiceCloningAPI,
  ClonedVoice,
  CloneVoiceRequest,
  SynthesizeRequest,
} from '@/services/api/index';

export function useVoiceCloning(owner?: string) {
  const [voices, setVoices] = useState<ClonedVoice[]>([]);
  const [selectedVoice, setSelectedVoice] = useState<ClonedVoice | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Load voices
  const loadVoices = useCallback(async (ownerFilter?: string) => {
    try {
      setLoading(true);
      setError(null);
      const data = await voiceCloningAPI.listVoices(ownerFilter);
      setVoices(data);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Get specific voice
  const getVoice = useCallback(async (voiceId: string) => {
    try {
      setLoading(true);
      setError(null);
      const data = await voiceCloningAPI.getVoice(voiceId);
      setSelectedVoice(data);
      return data;
    } catch (err) {
      setError(err as Error);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  // Clone voice
  const cloneVoice = useCallback(
    async (request: CloneVoiceRequest): Promise<ClonedVoice | null> => {
      try {
        setLoading(true);
        setError(null);
        const data = await voiceCloningAPI.cloneVoice(request);
        // Reload voices
        await loadVoices(owner);
        return data;
      } catch (err) {
        setError(err as Error);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [loadVoices, owner]
  );

  // Delete voice
  const deleteVoice = useCallback(
    async (voiceId: string, voiceOwner: string): Promise<boolean> => {
      try {
        setLoading(true);
        setError(null);
        await voiceCloningAPI.deleteVoice(voiceId, voiceOwner);
        // Reload voices
        await loadVoices(owner);
        return true;
      } catch (err) {
        setError(err as Error);
        return false;
      } finally {
        setLoading(false);
      }
    },
    [loadVoices, owner]
  );

  // Synthesize speech
  const synthesize = useCallback(
    async (voiceId: string, request: SynthesizeRequest): Promise<Blob | null> => {
      try {
        setLoading(true);
        setError(null);
        const data = await voiceCloningAPI.synthesize(voiceId, request);
        return data;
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
    return voiceCloningAPI.audioToBase64(file);
  }, []);

  // Load voices on mount
  useEffect(() => {
    loadVoices(owner);
  }, [loadVoices, owner]);

  return {
    voices,
    selectedVoice,
    loading,
    error,
    loadVoices,
    getVoice,
    cloneVoice,
    deleteVoice,
    synthesize,
    audioToBase64,
    setSelectedVoice,
  };
}
