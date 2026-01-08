/**
 * Custom hook for voice recording and speech-to-text.
 */
import { useState, useRef, useCallback } from 'react';
import api from '../services/api';

export function useVoiceRecording() {
  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [error, setError] = useState(null);
  const [audioLevel, setAudioLevel] = useState(0);

  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);
  const analyserRef = useRef(null);
  const animationFrameRef = useRef(null);

  // Start recording
  const startRecording = useCallback(async () => {
    setError(null);
    audioChunksRef.current = [];

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          sampleRate: 16000,
        },
      });

      // Set up audio analyzer for level visualization
      const audioContext = new AudioContext();
      const source = audioContext.createMediaStreamSource(stream);
      const analyser = audioContext.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;

      // Start level monitoring
      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const updateLevel = () => {
        if (!analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(dataArray);
        const average = dataArray.reduce((a, b) => a + b) / dataArray.length;
        setAudioLevel(average / 255);
        animationFrameRef.current = requestAnimationFrame(updateLevel);
      };
      updateLevel();

      // Create media recorder
      const mediaRecorder = new MediaRecorder(stream, {
        mimeType: 'audio/webm;codecs=opus',
      });

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorderRef.current = mediaRecorder;
      mediaRecorder.start(100); // Collect data every 100ms
      setIsRecording(true);
    } catch (err) {
      console.error('Failed to start recording:', err);
      setError(err.message || 'Failed to access microphone');
    }
  }, []);

  // Stop recording and transcribe
  const stopRecording = useCallback(async () => {
    if (!mediaRecorderRef.current || !isRecording) {
      return null;
    }

    return new Promise((resolve) => {
      mediaRecorderRef.current.onstop = async () => {
        // Stop level monitoring
        if (animationFrameRef.current) {
          cancelAnimationFrame(animationFrameRef.current);
        }
        setAudioLevel(0);

        // Stop all tracks
        mediaRecorderRef.current.stream.getTracks().forEach((track) => track.stop());

        // Create audio blob
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        audioChunksRef.current = [];

        // Check if we have audio
        if (audioBlob.size < 1000) {
          setError('Recording too short');
          setIsRecording(false);
          resolve(null);
          return;
        }

        // Send to STT endpoint
        setIsProcessing(true);
        try {
          const formData = new FormData();
          formData.append('audio', audioBlob, 'recording.webm');

          const response = await api.post('/voice/stt', formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
          });

          setIsProcessing(false);
          setIsRecording(false);
          resolve(response.data);
        } catch (err) {
          console.error('Transcription failed:', err);
          setError(err.response?.data?.detail || 'Transcription failed');
          setIsProcessing(false);
          setIsRecording(false);
          resolve(null);
        }
      };

      mediaRecorderRef.current.stop();
    });
  }, [isRecording]);

  // Cancel recording
  const cancelRecording = useCallback(() => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stream.getTracks().forEach((track) => track.stop());
      mediaRecorderRef.current = null;
    }
    if (animationFrameRef.current) {
      cancelAnimationFrame(animationFrameRef.current);
    }
    audioChunksRef.current = [];
    setIsRecording(false);
    setAudioLevel(0);
    setError(null);
  }, [isRecording]);

  return {
    isRecording,
    isProcessing,
    error,
    audioLevel,
    startRecording,
    stopRecording,
    cancelRecording,
  };
}

/**
 * Hook for text-to-speech playback with sentence-by-sentence streaming.
 * Splits text into sentences and starts playing immediately while loading the rest.
 */
export function useTextToSpeech() {
  const [isPlaying, setIsPlaying] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  const audioRef = useRef(null);
  const audioQueueRef = useRef([]);
  const isPlayingQueueRef = useRef(false);
  const abortControllerRef = useRef(null);

  // Split text into sentences for streaming playback
  const splitIntoSentences = (text) => {
    // Split on sentence-ending punctuation, keeping the punctuation
    const sentences = text.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [text];
    return sentences.map(s => s.trim()).filter(s => s.length > 0);
  };

  // Play the next audio in the queue
  const playNextInQueue = useCallback(() => {
    if (audioQueueRef.current.length === 0) {
      isPlayingQueueRef.current = false;
      setIsPlaying(false);
      return;
    }

    const nextUrl = audioQueueRef.current.shift();
    const audio = new Audio(nextUrl);
    audioRef.current = audio;

    audio.onloadeddata = () => {
      setIsLoading(false);
      setIsPlaying(true);
      const playPromise = audio.play();
      if (playPromise !== undefined) {
        playPromise.catch((err) => {
          console.warn('Audio autoplay blocked:', err);
          setError('Audio blocked by browser. Click to enable.');
          setIsPlaying(false);
          isPlayingQueueRef.current = false;
        });
      }
    };

    audio.onended = () => {
      // Play next sentence when this one finishes
      playNextInQueue();
    };

    audio.onerror = (e) => {
      console.error('Audio playback error:', e);
      // Try to continue with next sentence on error
      playNextInQueue();
    };
  }, []);

  // Speak text with voice profile support - uses sentence streaming
  const speak = useCallback(async (text, voiceOptions = {}) => {
    if (!text) return;

    // Cancel any previous speech
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (audioRef.current) {
      audioRef.current.pause();
    }
    audioQueueRef.current = [];
    isPlayingQueueRef.current = false;

    setError(null);
    setIsLoading(true);

    // Create new abort controller for this speech
    abortControllerRef.current = new AbortController();

    // Split into sentences for faster first-audio playback
    const sentences = splitIntoSentences(text);

    // If text is short (1-2 sentences), just play it all at once
    if (sentences.length <= 2 || text.length < 100) {
      try {
        const requestBody = typeof voiceOptions === 'string'
          ? { text, voice: voiceOptions }
          : {
              text,
              voice: voiceOptions.voice || 'dm',
              voice_profile_id: voiceOptions.voice_profile_id,
              npc_type: voiceOptions.npc_type
            };

        const response = await api.post('/voice/tts', requestBody);
        const audioUrl = response.data.audio_url;

        const audio = new Audio(audioUrl);
        audioRef.current = audio;

        audio.onloadeddata = () => {
          setIsLoading(false);
          setIsPlaying(true);
          const playPromise = audio.play();
          if (playPromise !== undefined) {
            playPromise.catch((err) => {
              console.warn('Audio autoplay blocked:', err);
              setError('Audio blocked by browser. Click to enable.');
              setIsPlaying(false);
            });
          }
        };

        audio.onended = () => setIsPlaying(false);
        audio.onerror = () => {
          setError('Failed to play audio');
          setIsLoading(false);
          setIsPlaying(false);
        };
      } catch (err) {
        console.error('TTS failed:', err);
        setError(err.response?.data?.detail || 'Speech synthesis failed');
        setIsLoading(false);
      }
      return;
    }

    // For longer text, use sentence-by-sentence streaming
    isPlayingQueueRef.current = true;
    let firstSentenceStarted = false;

    // Request TTS for all sentences in parallel, but play sequentially
    const ttsPromises = sentences.map(async (sentence, index) => {
      try {
        const requestBody = typeof voiceOptions === 'string'
          ? { text: sentence, voice: voiceOptions }
          : {
              text: sentence,
              voice: voiceOptions.voice || 'dm',
              voice_profile_id: voiceOptions.voice_profile_id,
              npc_type: voiceOptions.npc_type
            };

        const response = await api.post('/voice/tts', requestBody);
        return { index, audioUrl: response.data.audio_url };
      } catch (err) {
        console.error(`TTS failed for sentence ${index}:`, err);
        return { index, audioUrl: null };
      }
    });

    // Process results as they come in
    for (const promise of ttsPromises) {
      const result = await promise;

      // Check if we've been cancelled
      if (abortControllerRef.current?.signal.aborted) {
        return;
      }

      if (result.audioUrl) {
        if (!firstSentenceStarted) {
          // Start playing immediately with the first sentence
          firstSentenceStarted = true;
          setIsLoading(false);

          const audio = new Audio(result.audioUrl);
          audioRef.current = audio;

          audio.onloadeddata = () => {
            setIsPlaying(true);
            const playPromise = audio.play();
            if (playPromise !== undefined) {
              playPromise.catch((err) => {
                console.warn('Audio autoplay blocked:', err);
                setError('Audio blocked by browser. Click to enable.');
                setIsPlaying(false);
                isPlayingQueueRef.current = false;
              });
            }
          };

          audio.onended = () => {
            playNextInQueue();
          };

          audio.onerror = () => {
            playNextInQueue();
          };
        } else {
          // Queue subsequent sentences
          audioQueueRef.current.push(result.audioUrl);
        }
      }
    }
  }, [playNextInQueue]);

  // Stop playback
  const stop = useCallback(() => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    audioQueueRef.current = [];
    isPlayingQueueRef.current = false;
    setIsPlaying(false);
    setIsLoading(false);
  }, []);

  return {
    isPlaying,
    isLoading,
    error,
    speak,
    stop,
  };
}

export default useVoiceRecording;
