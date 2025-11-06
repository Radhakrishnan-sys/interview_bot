import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    OPENAI_API_KEY=os.getenv("OPENAI_API_KEY")
    ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY")
    ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "21m00Tcm4TlvDq8ikWAM")
    
    # Interview settings
    INTERVIEW_DURATION_MINUTES = 10
    SILENCE_THRESHOLD_SECONDS = 0.8  # Reduced from 1.0 for faster response
    
    # Audio settings
    SAMPLE_RATE = 16000
    FRAME_DURATION_MS = 30
    VAD_MODE = 3  # Aggressiveness (0-3, 3 is most aggressive for faster detection)

    # Chat
    AZURE_OPENAI_LLM_API_KEY = os.getenv("AZURE_OPENAI_LLM_API_KEY")
    AZURE_OPENAI_LLM_ENDPOINT = os.getenv("AZURE_OPENAI_LLM_ENDPOINT")
    AZURE_OPENAI_LLM_DEPLOYMENT = os.getenv("AZURE_OPENAI_LLM_DEPLOYMENT")
    AZURE_OPENAI_LLM_API_VERSION = os.getenv("AZURE_OPENAI_LLM_API_VERSION")

    # TTS
    AZURE_OPENAI_TTS_API_KEY = os.getenv("AZURE_OPENAI_TTS_API_KEY")
    AZURE_OPENAI_TTS_ENDPOINT = os.getenv("AZURE_OPENAI_TTS_ENDPOINT")
    AZURE_OPENAI_TTS_DEPLOYMENT = os.getenv("AZURE_OPENAI_TTS_DEPLOYMENT")
    AZURE_OPENAI_TTS_API_VERSION = os.getenv("AZURE_OPENAI_TTS_API_VERSION")

config = Config()
