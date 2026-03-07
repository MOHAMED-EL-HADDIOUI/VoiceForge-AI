/**
 * Translation Hook
 * React hook for multi-language translation
 */

import { useState, useEffect, useCallback } from 'react';
import {
  translationAPI,
  TranslateRequest,
  TranslateResponse,
  DetectLanguageRequest,
  DetectLanguageResponse,
  SupportedLanguages,
} from '@/services/api/index';

export function useTranslation() {
  const [languages, setLanguages] = useState<SupportedLanguages>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Load supported languages
  const loadLanguages = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await translationAPI.getSupportedLanguages();
      setLanguages(data);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Translate text
  const translate = useCallback(
    async (request: TranslateRequest): Promise<TranslateResponse | null> => {
      try {
        setLoading(true);
        setError(null);
        const data = await translationAPI.translate(request);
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

  // Detect language
  const detectLanguage = useCallback(
    async (request: DetectLanguageRequest): Promise<DetectLanguageResponse | null> => {
      try {
        setLoading(true);
        setError(null);
        const data = await translationAPI.detectLanguage(request);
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

  // Load languages on mount
  useEffect(() => {
    loadLanguages();
  }, [loadLanguages]);

  return {
    languages,
    loading,
    error,
    translate,
    detectLanguage,
    loadLanguages,
  };
}
