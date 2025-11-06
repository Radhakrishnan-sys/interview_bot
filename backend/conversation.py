import asyncio
from typing import Dict, List, Optional, Callable
import time
# from .text_generation import InterviewerAI
# from .voice_synthesis import VoiceSynthesizer
from .speech_recognition import SpeechRecognizer
from .vad import VoiceActivityDetector
from .utils import InterviewTimer, encode_audio_to_base64
from config.config import config
from .gpt_sdk_flow import InterviewerAI
import os


class ConversationManager:
    """Manage the interview conversation flow."""
    
    def __init__(self, candidate_info: Dict, resume_data: Dict):
        """
        Initialize conversation manager.
        # ... (initialization is unchanged)
        """
        self.candidate_name = candidate_info.get("name", "Candidate")
        self.role = candidate_info.get("role", "the position")
        self.resume_data = resume_data
        
        # Initialize components
        self.ai_interviewer = InterviewerAI(
            llm_key=config.AZURE_OPENAI_LLM_API_KEY,
            llm_endpoint=config.AZURE_OPENAI_LLM_ENDPOINT,
            llm_api_version=config.AZURE_OPENAI_LLM_API_VERSION,
            llm_deployment=config.AZURE_OPENAI_LLM_DEPLOYMENT,
            tts_key=config.AZURE_OPENAI_TTS_API_KEY,
            tts_endpoint=config.AZURE_OPENAI_TTS_ENDPOINT,
            tts_api_version=config.AZURE_OPENAI_TTS_API_VERSION,
            tts_deployment=config.AZURE_OPENAI_TTS_DEPLOYMENT,
            tts_voice="alloy"
        )
        self.speech_recognizer = SpeechRecognizer(config.DEEPGRAM_API_KEY)
        self.vad = VoiceActivityDetector(
            sample_rate=config.SAMPLE_RATE,
            frame_duration_ms=config.FRAME_DURATION_MS,
            silence_threshold_seconds=config.SILENCE_THRESHOLD_SECONDS,
            vad_mode=config.VAD_MODE
        )
        
        # State tracking
        self.conversation_history: List[Dict] = []
        self.current_user_speech = ""
        self.is_ai_speaking = False
        self.interview_active = False
        self.timer = InterviewTimer(config.INTERVIEW_DURATION_MINUTES)
        self.response_in_progress = False  # Debounce/deduplication flag
        
        # WebSocket for sending messages
        self.websocket = None

        # Buffer for audio chunking to feed VAD with exact frame sizes
        self.audio_buffer = b""

        # Set up VAD callback
        self.vad.set_silence_callback(self._on_silence_detected)
    
    async def start_interview(self, websocket) -> Dict:
        import time
        start_time = time.perf_counter()
        self._log_time = time.perf_counter
        print(f"[ConversationManager] start_interview: Generating greeting at {self._log_time():.6f}")
        print(f"[ConversationManager] start_interview: Greeting generated at {self._log_time():.6f}")
        synth_start = self._log_time()
        """
        print(f"[ConversationManager] start_interview: Greeting audio synthesized at {self._log_time():.6f} (duration: {self._log_time()-synth_start:.3f}s)")
        Start the interview and generate initial greeting.
        # ...
        """
        self.websocket = websocket
        self.interview_active = True
        print(f"[ConversationManager] start_interview: Starting speech recognition at {self._log_time():.6f}")
        self.timer.start()
        print(f"[ConversationManager] start_interview: Speech recognition started at {self._log_time():.6f}")
        
        print(f"[ConversationManager] start_interview: Completed at {self._log_time():.6f} (total duration: {self._log_time()-start_time:.3f}s)")
        # Generate greeting
        greeting_text = self.ai_interviewer.start_interview(
            self.candidate_name,
            self.role,
            self.resume_data
        )
        
        # Synthesize greeting audio
        greeting_audio = self.ai_interviewer.synthesize(greeting_text)
        greeting_audio_base64 = encode_audio_to_base64(greeting_audio)
        
        # Add to history
        self.conversation_history.append({
            "role": "interviewer",
            "text": greeting_text
        })
        
        # Start speech recognition
        await self.speech_recognizer.start_streaming(self._on_transcript_received)
        
        # 🌟 FIX 1a: Set AI speaking state for initial greeting
        self.is_ai_speaking = True
        
        return {
            "type": "ai_response",
            "text": greeting_text,
            "audio": greeting_audio_base64
        }
    
    async def process_audio_chunk(self, audio_data: bytes):
        """Process incoming audio chunk from candidate with optimized flow."""
        if not self.interview_active:
            return
        
        # Check if interview time expired
        if self.timer.is_expired():
            await self._end_interview()
            return
        
        # 🚀 OPTIMIZATION: Always send to Deepgram for speech recognition (for interruption detection)
        # This is non-blocking and allows immediate interruption
        await self.speech_recognizer.send_audio(audio_data)
        
        # 🔇 Skip VAD processing if AI is speaking (no need to detect silence during AI speech)
        if self.is_ai_speaking:
            return
        
        # 🎯 VAD processing for silence detection (only when AI is NOT speaking)
        self.audio_buffer += audio_data
        frame_size = self.vad.frame_size
        
        # Process complete frames efficiently
        while len(self.audio_buffer) >= frame_size:
            frame = self.audio_buffer[:frame_size]
            self.audio_buffer = self.audio_buffer[frame_size:]
            self.vad.process_frame(frame)
    
    
    async def handle_websocket_message(self, message: dict):
        msg_type = message.get("type")
        if msg_type == "stop":
            await self.stop()
        elif msg_type == "ai_audio_completed":
            # The frontend signals the AI audio has finished playing
            self.is_ai_speaking = False
            print("AI audio completed, resuming VAD listening")
        else:
            # Handle other messages
            pass

    def _on_transcript_received(self, transcript: str):
        """Callback when transcript is received from Deepgram."""
        if transcript:
            # For debugging, always print transcripts
            print(f"[Transcript] Received: '{transcript}' | AI Speaking: {self.is_ai_speaking}")

            if self.is_ai_speaking:
                # 🔥 IMMEDIATE INTERRUPTION: Stop TTS as soon as ANY speech is detected
                print("[INTERRUPT] User speech detected during AI speaking! Stopping TTS immediately.")
                # Use create_task to avoid blocking the Deepgram message thread
                asyncio.create_task(self._handle_interruption(transcript))
            
            else:
                # Normal accumulation when AI is not speaking
                self.current_user_speech += " " + transcript
                print(f"[Transcript] Accumulated speech: '{self.current_user_speech}'")

    async def _handle_interruption(self, first_transcript: str):
        """Handles user interruption during AI speech - IMMEDIATE STOP."""
        
        # 1. Stop AI speaking state FIRST - this is critical
        self.is_ai_speaking = False
        print(f"[INTERRUPT] AI speaking flag cleared at {time.perf_counter():.6f}")

        # 2. IMMEDIATELY tell the frontend to stop the current audio playback
        if self.websocket:
            try:
                await self.websocket.send_json({"type": "stop_ai_audio"})
                print(f"[INTERRUPT] 'stop_ai_audio' signal sent to client at {time.perf_counter():.6f}")
            except Exception as e:
                print(f"[INTERRUPT] Error sending stop signal: {e}")
            
        # 3. Reset VAD state to treat ongoing speech as a new utterance
        self.vad.reset()

        # 4. Start capturing the user's speech from the interrupting transcript
        self.current_user_speech = first_transcript.strip()
        print(f"[INTERRUPT] Ready to capture user speech. Started with: '{self.current_user_speech}'")


    def _on_silence_detected(self):
        """Callback triggered when silence is detected after user speech."""
        user_speech = self.current_user_speech.strip()
        
        # Only process if there's actual speech and conditions are met
        if user_speech and not self.is_ai_speaking and not self.response_in_progress:
            print(f"[Silence] Detected. Processing user input: '{user_speech[:50]}...'")
            # Create task to generate response asynchronously
            asyncio.create_task(self._generate_and_send_response())
        else:
            # Log why we're skipping
            if not user_speech:
                print(f"[Silence] Skipped - no speech accumulated")
            elif self.is_ai_speaking:
                print(f"[Silence] Skipped - AI is speaking")
            elif self.response_in_progress:
                print(f"[Silence] Skipped - response already in progress")
    
    async def _generate_and_send_response(self):
        """Generate AI response with optimized latency."""
        if self.response_in_progress:
            print("[ConversationManager] WARNING: Response already in progress, skipping.")
            return
        
        self.response_in_progress = True
        self.is_ai_speaking = True  # Set this EARLY to block VAD processing
        
        try:
            user_text = self.current_user_speech.strip()
            print(f"[AI Response] Processing user input: '{user_text}'")
            
            # Clear immediately to prevent duplication
            self.current_user_speech = ""
            self.vad.reset()

            # Add to history
            self.conversation_history.append({
                "role": "candidate",
                "text": user_text
            })
            
            # 🚀 LATENCY OPTIMIZATION: Run LLM and TTS in executor to avoid blocking
            loop = asyncio.get_event_loop()
            
            # Start timer
            t_start = time.perf_counter()
            
            # LLM call (offloaded to thread pool)
            print(f"[AI Response] LLM call starting at {t_start:.3f}s")
            ai_response_text = await loop.run_in_executor(
                None, 
                self.ai_interviewer.generate_response, 
                user_text
            )
            t_llm = time.perf_counter()
            print(f"[AI Response] LLM completed in {t_llm - t_start:.3f}s: '{ai_response_text[:50]}...'")
            
            # Add to history
            self.conversation_history.append({
                "role": "interviewer", 
                "text": ai_response_text
            })
            
            # TTS call (offloaded to thread pool)
            print(f"[AI Response] TTS call starting at {t_llm:.3f}s")
            ai_audio = await loop.run_in_executor(
                None, 
                self.ai_interviewer.synthesize, 
                ai_response_text
            )
            t_tts = time.perf_counter()
            print(f"[AI Response] TTS completed in {t_tts - t_llm:.3f}s, audio size: {len(ai_audio) if ai_audio else 0} bytes")
            
            # Encode audio
            ai_audio_base64 = encode_audio_to_base64(ai_audio) if ai_audio else ""
            
            # Send to client
            if self.websocket:
                await self.websocket.send_json({
                    "type": "ai_response",
                    "text": ai_response_text,
                    "audio": ai_audio_base64
                })
                t_send = time.perf_counter()
                print(f"[AI Response] Response sent to client at {t_send:.3f}s")
                print(f"[AI Response] Total latency: {t_send - t_start:.3f}s (LLM: {t_llm-t_start:.3f}s, TTS: {t_tts-t_llm:.3f}s, Send: {t_send-t_tts:.3f}s)")
                
        except Exception as e:
            print(f"[AI Response] Error during generation: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self.response_in_progress = False

    async def _end_interview(self):
        """End the interview gracefully."""
        if not self.interview_active:
            return
        
        self.interview_active = False
        
        # Generate closing message
        closing_text = self.ai_interviewer.generate_closing(self.candidate_name)
        
        # Synthesize audio
        closing_audio = self.ai_interviewer.synthesize(closing_text)
        closing_audio_base64 = encode_audio_to_base64(closing_audio)
        
        # Send to client
        if self.websocket:
            await self.websocket.send_json({
                "type": "interview_end",
                "text": closing_text,
                "audio": closing_audio_base64
            })
        
        # Close speech recognition
        await self.speech_recognizer.close()
    
    async def stop(self):
        """Stop the conversation and cleanup."""
        self.interview_active = False
        await self.speech_recognizer.close()
    
    async def test_silence_task(self):
        print("Testing silence trigger task...")
        await self._generate_and_send_response()

