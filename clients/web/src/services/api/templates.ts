/**
 * Templates API Client
 * Professional-grade API client for conversation templates
 */

import axios, { AxiosInstance, AxiosError } from 'axios';
import toast from 'react-hot-toast';

const BASE_URL = import.meta.env.VITE_TEMPLATES_URL || 'http://localhost:8800';

export interface ConversationTemplate {
  template_id: string;
  name: string;
  description: string;
  category: string;
  system_prompt: string;
  starter_messages: string[];
  suggested_responses: string[];
  voice_settings: Record<string, unknown>;
  model_preferences: Record<string, string>;
  metadata: Record<string, unknown>;
  is_public: boolean;
  owner?: string;
}

export interface CreateTemplateRequest {
  name: string;
  description: string;
  category: string;
  system_prompt: string;
  starter_messages?: string[];
  suggested_responses?: string[];
  voice_settings?: Record<string, unknown>;
  model_preferences?: Record<string, string>;
  metadata?: Record<string, unknown>;
  is_public?: boolean;
}

export interface TemplateCategory {
  id: string;
  name: string;
  icon: string;
}

class TemplatesAPI {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: BASE_URL,
      timeout: 10000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    this.client.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('auth_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError) => {
        this.handleError(error);
        return Promise.reject(error);
      }
    );
  }

  private handleError(error: AxiosError): void {
    if (error.response) {
      const status = error.response.status;
      const detail = (error.response.data as { detail?: string } | undefined)?.detail;
      const message = detail || error.message;

      switch (status) {
        case 404:
          toast.error('Template not found');
          break;
        case 422:
          toast.error(`Validation error: ${message}`);
          break;
        case 500:
          toast.error('Server error. Please try again.');
          break;
        default:
          toast.error(`Error: ${message}`);
      }
    } else if (error.request) {
      toast.error('Network error. Please check your connection.');
    }
  }

  /**
   * List all templates with optional filtering
   */
  async listTemplates(params?: {
    category?: string;
    owner?: string;
  }): Promise<ConversationTemplate[]> {
    try {
      const response = await this.client.get<{
        count: number;
        templates: ConversationTemplate[];
      }>('/v1/templates', { params });
      return response.data.templates;
    } catch (error) {
      console.error('Failed to list templates:', error);
      throw error;
    }
  }

  /**
   * Get a specific template by ID
   */
  async getTemplate(templateId: string): Promise<ConversationTemplate> {
    try {
      const response = await this.client.get<ConversationTemplate>(
        `/v1/templates/${templateId}`
      );
      return response.data;
    } catch (error) {
      console.error('Failed to get template:', error);
      throw error;
    }
  }

  /**
   * Create a new template
   */
  async createTemplate(
    request: CreateTemplateRequest,
    owner?: string
  ): Promise<ConversationTemplate> {
    try {
      const response = await this.client.post<ConversationTemplate>(
        '/v1/templates',
        request,
        { params: { owner } }
      );
      toast.success('Template created successfully');
      return response.data;
    } catch (error) {
      console.error('Failed to create template:', error);
      throw error;
    }
  }

  /**
   * Delete a template
   */
  async deleteTemplate(templateId: string, owner: string): Promise<void> {
    try {
      await this.client.delete(`/v1/templates/${templateId}`, {
        params: { owner },
      });
      toast.success('Template deleted successfully');
    } catch (error) {
      console.error('Failed to delete template:', error);
      throw error;
    }
  }

  /**
   * List template categories
   */
  async listCategories(): Promise<TemplateCategory[]> {
    try {
      const response = await this.client.get<{ categories: TemplateCategory[] }>(
        '/v1/templates/categories'
      );
      return response.data.categories;
    } catch (error) {
      console.error('Failed to list categories:', error);
      throw error;
    }
  }

  /**
   * Health check
   */
  async healthCheck(): Promise<boolean> {
    try {
      const response = await this.client.get('/health/live');
      return response.data.status === 'ok';
    } catch {
      return false;
    }
  }
}

export const templatesAPI = new TemplatesAPI();
