/**
 * Templates Hook
 * React hook for conversation templates with state management
 */

import { useState, useEffect, useCallback } from 'react';
import {
  templatesAPI,
  ConversationTemplate,
  CreateTemplateRequest,
  TemplateCategory,
} from '@/services/api/index';

export function useTemplates(initialCategory?: string) {
  const [templates, setTemplates] = useState<ConversationTemplate[]>([]);
  const [categories, setCategories] = useState<TemplateCategory[]>([]);
  const [selectedTemplate, setSelectedTemplate] = useState<ConversationTemplate | null>(
    null
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  // Load templates
  const loadTemplates = useCallback(
    async (category?: string, owner?: string) => {
      try {
        setLoading(true);
        setError(null);
        const data = await templatesAPI.listTemplates({ category, owner });
        setTemplates(data);
      } catch (err) {
        setError(err as Error);
      } finally {
        setLoading(false);
      }
    },
    []
  );

  // Load categories
  const loadCategories = useCallback(async () => {
    try {
      const data = await templatesAPI.listCategories();
      setCategories(data);
    } catch (err) {
      console.error('Failed to load categories:', err);
    }
  }, []);

  // Get specific template
  const getTemplate = useCallback(async (templateId: string) => {
    try {
      setLoading(true);
      setError(null);
      const data = await templatesAPI.getTemplate(templateId);
      setSelectedTemplate(data);
      return data;
    } catch (err) {
      setError(err as Error);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  // Create template
  const createTemplate = useCallback(
    async (
      request: CreateTemplateRequest,
      owner?: string
    ): Promise<ConversationTemplate | null> => {
      try {
        setLoading(true);
        setError(null);
        const data = await templatesAPI.createTemplate(request, owner);
        // Reload templates
        await loadTemplates(initialCategory);
        return data;
      } catch (err) {
        setError(err as Error);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [loadTemplates, initialCategory]
  );

  // Delete template
  const deleteTemplate = useCallback(
    async (templateId: string, owner: string): Promise<boolean> => {
      try {
        setLoading(true);
        setError(null);
        await templatesAPI.deleteTemplate(templateId, owner);
        // Reload templates
        await loadTemplates(initialCategory);
        return true;
      } catch (err) {
        setError(err as Error);
        return false;
      } finally {
        setLoading(false);
      }
    },
    [loadTemplates, initialCategory]
  );

  // Load templates and categories on mount
  useEffect(() => {
    loadTemplates(initialCategory);
    loadCategories();
  }, [loadTemplates, loadCategories, initialCategory]);

  return {
    templates,
    categories,
    selectedTemplate,
    loading,
    error,
    loadTemplates,
    getTemplate,
    createTemplate,
    deleteTemplate,
    setSelectedTemplate,
  };
}
