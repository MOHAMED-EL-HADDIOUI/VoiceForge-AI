/**
 * Collaboration Hook
 * React hook for real-time collaboration with WebSocket
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import {
  collaborationAPI,
  CollaborationRoom,
  Participant,
  EventHandler,
} from '@/services/api/index';

export function useCollaboration(
  roomId: string | null,
  userId: string,
  displayName: string
) {
  const [room, setRoom] = useState<CollaborationRoom | null>(null);
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [connected, setConnected] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const unsubscribersRef = useRef<Array<() => void>>([]);

  // Load room details
  const loadRoom = useCallback(async (id: string) => {
    try {
      setLoading(true);
      setError(null);
      const data = await collaborationAPI.getRoom(id);
      setRoom(data);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  // Load participants
  const loadParticipants = useCallback(async (id: string) => {
    try {
      const data = await collaborationAPI.getParticipants(id);
      setParticipants(data);
    } catch (err) {
      console.error('Failed to load participants:', err);
    }
  }, []);

  // Connect to room
  const connect = useCallback(async () => {
    if (!roomId) return;

    try {
      setLoading(true);
      setError(null);
      await collaborationAPI.connectToRoom(roomId, userId, displayName);
      setConnected(true);

      // Load initial data
      await Promise.all([loadRoom(roomId), loadParticipants(roomId)]);

      // Subscribe to events
      const unsubUserJoined = collaborationAPI.on('user_joined', () => {
        loadParticipants(roomId);
      });

      const unsubUserLeft = collaborationAPI.on('user_left', () => {
        loadParticipants(roomId);
      });

      unsubscribersRef.current.push(unsubUserJoined, unsubUserLeft);
    } catch (err) {
      setError(err as Error);
      setConnected(false);
    } finally {
      setLoading(false);
    }
  }, [roomId, userId, displayName, loadRoom, loadParticipants]);

  // Disconnect from room
  const disconnect = useCallback(() => {
    collaborationAPI.disconnect();
    setConnected(false);

    // Unsubscribe from all events
    unsubscribersRef.current.forEach((unsub) => unsub());
    unsubscribersRef.current = [];
  }, []);

  // Send event
  const sendEvent = useCallback(
    (eventType: string, payload: Record<string, unknown>) => {
      if (!connected) {
        console.warn('Not connected to room');
        return;
      }
      collaborationAPI.sendEvent(eventType, payload);
    },
    [connected]
  );

  // Subscribe to event
  const on = useCallback((eventType: string, handler: EventHandler) => {
    const unsubscribe = collaborationAPI.on(eventType, handler);
    unsubscribersRef.current.push(unsubscribe);
    return unsubscribe;
  }, []);

  // Connect on mount if roomId is provided
  useEffect(() => {
    connect();

    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return {
    room,
    participants,
    connected,
    loading,
    error,
    connect,
    disconnect,
    sendEvent,
    on,
    loadParticipants,
  };
}
