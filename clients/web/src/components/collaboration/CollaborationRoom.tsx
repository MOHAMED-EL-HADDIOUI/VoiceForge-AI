import { useCallback, useEffect, useRef, useState } from 'react';
import { Users, Mic, MicOff, Video, VideoOff, Settings } from 'lucide-react';

interface Participant {
  user_id: string;
  display_name: string;
  last_seen: string;
  metadata: Record<string, unknown>;
}

interface CollaborationMessage {
  type: 'system' | 'message';
  text: string;
  timestamp: string;
  user_id?: string;
}

interface CollaborationRoomProps {
  roomId: string;
  userId: string;
  displayName: string;
}

export function CollaborationRoom({ roomId, userId, displayName }: CollaborationRoomProps) {
  const [participants, setParticipants] = useState<Participant[]>([]);
  const [messages, setMessages] = useState<CollaborationMessage[]>([]);
  const [isMuted, setIsMuted] = useState(false);
  const [isVideoOff, setIsVideoOff] = useState(false);
  const [messageInput, setMessageInput] = useState('');
  const wsRef = useRef<WebSocket | null>(null);

  const loadParticipants = useCallback(async () => {
    try {
      const response = await fetch(`http://localhost:8400/v1/rooms/${roomId}/participants`);
      const data = await response.json();
      setParticipants(data.participants);
    } catch (error) {
      console.error('Failed to load participants:', error);
    }
  }, [roomId]);

  const connectToRoom = useCallback(() => {
    const ws = new WebSocket(
      `ws://localhost:8400/v1/rooms/${roomId}/ws?user_id=${userId}&display_name=${encodeURIComponent(displayName)}`
    );

    ws.onopen = () => {
      console.log('Connected to collaboration room');
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);
      
      if (data.event === 'user_joined') {
        setMessages(prev => [...prev, {
          type: 'system',
          text: `${data.display_name} joined the room`,
          timestamp: data.timestamp,
        }]);
        loadParticipants();
      } else if (data.event === 'user_left') {
        setMessages(prev => [...prev, {
          type: 'system',
          text: `User left the room`,
          timestamp: data.timestamp,
        }]);
        loadParticipants();
      } else if (data.event === 'message') {
        setMessages(prev => [...prev, {
          type: 'message',
          user_id: data.user_id,
          text: data.payload.text,
          timestamp: data.timestamp,
        }]);
      }
    };

    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
    };

    ws.onclose = () => {
      console.log('Disconnected from room');
    };

    wsRef.current = ws;
  }, [displayName, loadParticipants, roomId, userId]);

  useEffect(() => {
    connectToRoom();
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connectToRoom]);

  const sendMessage = () => {
    if (!messageInput.trim() || !wsRef.current) return;

    wsRef.current.send(JSON.stringify({
      event_type: 'message',
      payload: { text: messageInput },
    }));

    setMessageInput('');
  };

  const toggleMute = () => {
    setIsMuted(!isMuted);
    if (wsRef.current) {
      wsRef.current.send(JSON.stringify({
        event_type: 'audio_state',
        payload: { muted: !isMuted },
      }));
    }
  };

  const toggleVideo = () => {
    setIsVideoOff(!isVideoOff);
    if (wsRef.current) {
      wsRef.current.send(JSON.stringify({
        event_type: 'video_state',
        payload: { video_off: !isVideoOff },
      }));
    }
  };

  return (
    <div className="flex h-screen bg-gray-100 dark:bg-gray-900">
      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <div className="bg-white dark:bg-gray-800 border-b border-gray-200 dark:border-gray-700 p-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
                Collaboration Room
              </h2>
              <p className="text-sm text-gray-600 dark:text-gray-400">
                {participants.length} participant{participants.length !== 1 ? 's' : ''}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={toggleMute}
                className={`p-3 rounded-lg transition-colors ${
                  isMuted
                    ? 'bg-red-500 text-white'
                    : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
                }`}
              >
                {isMuted ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
              </button>
              <button
                onClick={toggleVideo}
                className={`p-3 rounded-lg transition-colors ${
                  isVideoOff
                    ? 'bg-red-500 text-white'
                    : 'bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300'
                }`}
              >
                {isVideoOff ? <VideoOff className="w-5 h-5" /> : <Video className="w-5 h-5" />}
              </button>
              <button className="p-3 rounded-lg bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                <Settings className="w-5 h-5" />
              </button>
            </div>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`${
                msg.type === 'system'
                  ? 'text-center text-sm text-gray-500'
                  : 'bg-white dark:bg-gray-800 rounded-lg p-3 shadow-sm'
              }`}
            >
              {msg.type === 'message' && (
                <>
                  <div className="font-medium text-gray-900 dark:text-white">
                    {msg.user_id === userId ? 'You' : msg.user_id}
                  </div>
                  <div className="text-gray-700 dark:text-gray-300 mt-1">{msg.text}</div>
                  <div className="text-xs text-gray-500 mt-1">
                    {new Date(msg.timestamp).toLocaleTimeString()}
                  </div>
                </>
              )}
              {msg.type === 'system' && msg.text}
            </div>
          ))}
        </div>

        {/* Input */}
        <div className="bg-white dark:bg-gray-800 border-t border-gray-200 dark:border-gray-700 p-4">
          <div className="flex gap-2">
            <input
              type="text"
              value={messageInput}
              onChange={(e) => setMessageInput(e.target.value)}
              onKeyPress={(e) => e.key === 'Enter' && sendMessage()}
              placeholder="Type a message..."
              className="flex-1 px-4 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-700 text-gray-900 dark:text-white focus:ring-2 focus:ring-blue-500"
            />
            <button
              onClick={sendMessage}
              className="px-6 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-medium transition-colors"
            >
              Send
            </button>
          </div>
        </div>
      </div>

      {/* Sidebar */}
      <div className="w-80 bg-white dark:bg-gray-800 border-l border-gray-200 dark:border-gray-700 p-4">
        <div className="flex items-center gap-2 mb-4">
          <Users className="w-5 h-5 text-blue-600" />
          <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
            Participants
          </h3>
        </div>
        <div className="space-y-2">
          {participants.map((participant) => (
            <div
              key={participant.user_id}
              className="flex items-center gap-3 p-3 rounded-lg bg-gray-50 dark:bg-gray-700"
            >
              <div className="w-10 h-10 rounded-full bg-blue-500 flex items-center justify-center text-white font-medium">
                {participant.display_name.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1">
                <div className="font-medium text-gray-900 dark:text-white">
                  {participant.display_name}
                  {participant.user_id === userId && ' (You)'}
                </div>
                <div className="text-xs text-gray-500">
                  {new Date(participant.last_seen).toLocaleTimeString()}
                </div>
              </div>
              <div className="w-2 h-2 rounded-full bg-green-500"></div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
