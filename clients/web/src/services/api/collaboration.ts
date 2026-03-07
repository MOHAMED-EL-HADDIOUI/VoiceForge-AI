/**
 * Collaboration API Client
 * Real-time collaboration with WebSocket support
 */

import axios, { AxiosInstance, AxiosError } from 'axios';
import toast from 'react-hot-toast';

const BASE_URL = import.meta.env.VITE_COLLABORATION_URL || 'http://localhost:8400';
const WS_URL = import.meta.env.VITE_COLLABORATION_WS_URL || 'ws://localhost:8400';

export interface CollaborationRoom {
  room_id: string;
  owner: string;
  conversation_id: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface Participant {
  user_id: string;
  display_name: string;
  metadata: Record<string, unknown>;
  last_seen: string;
}

export interface CreateRoomRequest {
  room_id: string;
  conversation_id?: string;
  owner: string;
  metadata?: Record<string, unknown>;
}

export interface CollaborationEvent {
  event: string;
  room_id: string;
  user_id: string;
  payload: Record<string, unknown>;
  timestamp: string;
  display_name?: string;
}

export type EventHandler = (event: CollaborationEvent) => void;

class CollaborationAPI {
  private client: AxiosInstance;
  private ws: WebSocket | null = null;
  private eventHandlers: Map<string, Set<EventHandler>> = new Map();
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;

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
          toast.error('Room not found');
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
   * Create a collaboration room
   */
  async createRoom(request: CreateRoomRequest): Promise<CollaborationRoom> {
    try {
      const response = await this.client.post<CollaborationRoom>('/v1/rooms', request);
      toast.success('Room created successfully');
      return response.data;
    } catch (error) {
      console.error('Failed to create room:', error);
      throw error;
    }
  }

  /**
   * Get room details
   */
  async getRoom(roomId: string): Promise<CollaborationRoom> {
    try {
      const response = await this.client.get<CollaborationRoom>(`/v1/rooms/${roomId}`);
      return response.data;
    } catch (error) {
      console.error('Failed to get room:', error);
      throw error;
    }
  }

  /**
   * Get room participants
   */
  async getParticipants(roomId: string): Promise<Participant[]> {
    try {
      const response = await this.client.get<{
        room_id: string;
        count: number;
        participants: Participant[];
      }>(`/v1/rooms/${roomId}/participants`);
      return response.data.participants;
    } catch (error) {
      console.error('Failed to get participants:', error);
      throw error;
    }
  }

  /**
   * Connect to a room via WebSocket
   */
  connectToRoom(
    roomId: string,
    userId: string,
    displayName: string
  ): Promise<void> {
    return new Promise((resolve, reject) => {
      try {
        const wsUrl = `${WS_URL}/v1/rooms/${roomId}/ws?user_id=${encodeURIComponent(userId)}&display_name=${encodeURIComponent(displayName)}`;
        this.ws = new WebSocket(wsUrl);

        this.ws.onopen = () => {
          console.log('Connected to collaboration room');
          this.reconnectAttempts = 0;
          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            const data: CollaborationEvent = JSON.parse(event.data);
            this.handleEvent(data);
          } catch (error) {
            console.error('Failed to parse WebSocket message:', error);
          }
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          reject(error);
        };

        this.ws.onclose = () => {
          console.log('Disconnected from room');
          this.attemptReconnect(roomId, userId, displayName);
        };
      } catch (error) {
        reject(error);
      }
    });
  }

  /**
   * Disconnect from room
   */
  disconnect(): void {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.eventHandlers.clear();
    this.reconnectAttempts = 0;
  }

  /**
   * Send event to room
   */
  sendEvent(eventType: string, payload: Record<string, unknown>): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      toast.error('Not connected to room');
      return;
    }

    this.ws.send(
      JSON.stringify({
        event_type: eventType,
        payload,
      })
    );
  }

  /**
   * Register event handler
   */
  on(eventType: string, handler: EventHandler): () => void {
    if (!this.eventHandlers.has(eventType)) {
      this.eventHandlers.set(eventType, new Set());
    }
    this.eventHandlers.get(eventType)!.add(handler);

    // Return unsubscribe function
    return () => {
      const handlers = this.eventHandlers.get(eventType);
      if (handlers) {
        handlers.delete(handler);
      }
    };
  }

  /**
   * Handle incoming event
   */
  private handleEvent(event: CollaborationEvent): void {
    // Call specific event handlers
    const handlers = this.eventHandlers.get(event.event);
    if (handlers) {
      handlers.forEach((handler) => handler(event));
    }

    // Call wildcard handlers
    const wildcardHandlers = this.eventHandlers.get('*');
    if (wildcardHandlers) {
      wildcardHandlers.forEach((handler) => handler(event));
    }
  }

  /**
   * Attempt to reconnect
   */
  private attemptReconnect(
    roomId: string,
    userId: string,
    displayName: string
  ): void {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      toast.error('Failed to reconnect to room');
      return;
    }

    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

    setTimeout(() => {
      console.log(`Reconnecting... (attempt ${this.reconnectAttempts})`);
      this.connectToRoom(roomId, userId, displayName).catch((error) => {
        console.error('Reconnection failed:', error);
      });
    }, delay);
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

export const collaborationAPI = new CollaborationAPI();
