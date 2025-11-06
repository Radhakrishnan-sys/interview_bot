from openai import AzureOpenAI
from typing import List, Dict
import os, base64

class InterviewerAI:
    """AI Interviewer using separate Azure OpenAI endpoints for chat and TTS."""

    def __init__(
        self,
        llm_key: str,
        llm_endpoint: str,
        llm_api_version: str,
        llm_deployment: str,
        tts_key: str,
        tts_endpoint: str,
        tts_api_version: str,
        tts_deployment: str,
        tts_voice: str = "alloy"
    ):
        # --- Two independent clients ---
        self.chat_client = AzureOpenAI(
            api_key=llm_key,
            azure_endpoint=llm_endpoint,
            api_version=llm_api_version
        )

        self.tts_client = AzureOpenAI(
            api_key=tts_key,
            azure_endpoint=tts_endpoint,
            api_version=tts_api_version
        )

        # Store deployments
        self.chat_deployment = llm_deployment
        self.tts_deployment = tts_deployment
        self.tts_voice = tts_voice
        self.messages: List[Dict[str, str]] = []

    # --- Chat Methods --- #
    def start_interview(self, candidate_name: str, role: str, resume_data: Dict) -> str:
        skills_text = ", ".join(resume_data.get("skills", [])) or "various skills"
        projects_text = "\n".join(resume_data.get("projects", [])[:2]) or "interesting projects"

        system_prompt = f"""You are Nikki, a friendly AI interviewer conducting a {role} interview...
        """

        self.messages = [{"role": "system", "content": system_prompt}]
        greeting_prompt = f"Introduce yourself as Nikki and ask {candidate_name} if they're ready to begin."

        self.messages.append({"role": "user", "content": greeting_prompt})

        response = self.chat_client.chat.completions.create(
            model=self.chat_deployment,
            messages=self.messages
        )

        assistant_message = response.choices[0].message.content
        print(f"start_interview: {assistant_message}\n")
        self.messages.append({"role": "assistant", "content": assistant_message})

        # Generate TTS
        self.speak(assistant_message)
        return assistant_message

    def generate_response(self, user_text: str) -> str:
        """Generate response with minimal latency."""
        try:
            self.messages.append({"role": "user", "content": user_text})
            
            # Use shorter max_tokens for faster response times if needed
            response = self.chat_client.chat.completions.create(
                model=self.chat_deployment,
                messages=self.messages,
                max_tokens=150,  # Limit response length for faster generation
                temperature=0.7  # Slightly lower for more consistent responses
            )
            
            msg = response.choices[0].message.content
            print(f"[LLM] Response: {msg[:100]}...")
            self.messages.append({"role": "assistant", "content": msg})
            
            return msg
            
        except Exception as e:
            print(f"[LLM] Error generating response: {e}")
            return "I'm sorry, could you please clarify?"

    def generate_closing(self, candidate_name: str) -> str:
        closing_prompt = f"The interview is over. Thank {candidate_name} warmly."
        try:
            self.messages.append({"role": "user", "content": closing_prompt})
            response = self.chat_client.chat.completions.create(
                model=self.chat_deployment,
                messages=self.messages
            )
            msg = response.choices[0].message.content
            print(f"Closing: {msg}")
            self.speak(msg)
            return msg
        except Exception as e:
            print(f"Error generating closing: {e}")
            return f"Thank you {candidate_name}, we'll contact you soon."

    # --- TTS --- #
    def synthesize(self, text: str):
        """Generate TTS audio as efficiently as possible."""
        try:
            result = self.tts_client.audio.speech.create(
                model=self.tts_deployment,
                voice=self.tts_voice,
                input=text,
                response_format="mp3",  # MP3 is smaller and faster than other formats
                speed=1.0  # Normal speed
            )
            return result.read()
            
        except Exception as e:
            print(f"[TTS] Error generating audio: {e}")
            return None

    def speak(self, text: str):
        audio_bytes = self.synthesize(text)
        if audio_bytes:
            os.makedirs("outputs", exist_ok=True)
            with open("outputs/last_response.mp3", "wb") as f:
                f.write(audio_bytes)





# from openai import AzureOpenAI
# from typing import List, Dict
# import os
# import base64

# class InterviewerAI:
#     """AI Interviewer using Azure OpenAI for both text generation and TTS."""

#     def __init__(self, api_key: str, endpoint: str, api_version: str = "2024-10-01-preview", 
#                  chat_deployment: str = "gpt-4o", tts_deployment: str = "gpt-4o-mini-tts", tts_voice: str = "alloy"):
#         """
#         Initialize Azure OpenAI client for chat and TTS.
        
#         Args:
#             api_key: Azure OpenAI API key
#             endpoint: Azure endpoint URL (e.g. https://web-ai-poc.openai.azure.com/)
#             api_version: API version for Azure OpenAI
#             chat_deployment: Deployment name for the chat model
#             tts_deployment: Deployment name for TTS model
#             tts_voice: Voice name for TTS (default: "alloy")
#         """
#         self.client = AzureOpenAI(
#             api_key=api_key,
#             azure_endpoint=endpoint,
#             api_version=api_version
#         )
#         self.chat_deployment = chat_deployment
#         self.tts_deployment = tts_deployment
#         self.tts_voice = tts_voice
#         self.messages: List[Dict[str, str]] = []

#     # -------------------- Chat / LLM Functions -------------------- #
#     def start_interview(self, candidate_name: str, role: str, resume_data: Dict) -> str:
#         skills_text = ", ".join(resume_data.get("skills", [])) or "various skills"
#         projects_text = "\n".join(resume_data.get("projects", [])[:2]) or "interesting projects"

#         system_prompt = f"""You are Nikki, a professional and friendly AI interviewer conducting a {role} interview. 
# Candidate Information:
# - Name: {candidate_name}
# - Role: {role}
# - Skills: {skills_text}
# - Notable Projects: {projects_text}
# Interview Guidelines:
# - Be conversational, friendly, and professional
# - Ask relevant technical and behavioral questions based on their resume
# - Follow up on their answers with deeper questions
# - Keep responses concise (2-3 sentences max)
# - When the user responds with simple answers like "yes" or "ok", ask the same question again to ensure understanding
# - Adapt questions based on their experience level
# - Cover both technical skills and soft skills
# - End gracefully after 10 minutes
# Start with a warm greeting introducing yourself, and always avoid generating ** or other symbols in the text. Keep it human-readable."""

#         self.messages = [{"role": "system", "content": system_prompt}]

#         greeting_prompt = f"Introduce yourself as Nikki and ask {candidate_name} if they're ready to begin the {role} interview. Keep it brief and friendly."
#         self.messages.append({"role": "user", "content": greeting_prompt})

#         response = self.client.chat.completions.create(
#             model=self.chat_deployment,
#             messages=self.messages
#         )
#         assistant_message = response.choices[0].message.content
#         print(f"start_interview: assistant_message:\n{assistant_message}\n")
#         self.messages.append({"role": "assistant", "content": assistant_message})

#         # Generate TTS automatically
#         self.speak(assistant_message)

#         return assistant_message

#     def generate_response(self, user_transcript: str) -> str:
#         try:
#             self.messages.append({"role": "user", "content": user_transcript})
#             print(f"generate_response: user_transcript:\n{user_transcript}\n")

#             response = self.client.chat.completions.create(
#                 model=self.chat_deployment,
#                 messages=self.messages
#             )
#             assistant_message = response.choices[0].message.content
#             print(f"generate_response: Nikki response:\n{assistant_message}\n")
#             self.messages.append({"role": "assistant", "content": assistant_message})

#             # Generate TTS automatically
#             self.speak(assistant_message)

#             return assistant_message

#         except Exception as e:
#             print(f"Error generating response: {e}")
#             return "I see. Could you tell me more about that?"

#     def generate_closing(self, candidate_name: str) -> str:
#         closing_prompt = f"The 10-minute interview with {candidate_name} is now complete. Thank them warmly and professionally, and let them know what to expect next. Keep it brief."
#         try:
#             self.messages.append({"role": "user", "content": closing_prompt})
#             print(f"generate_closing: closing_prompt:\n{closing_prompt}\n")

#             response = self.client.chat.completions.create(
#                 model=self.chat_deployment,
#                 messages=self.messages
#             )
#             assistant_message = response.choices[0].message.content
#             print(f"generate_closing: Nikki closing response:\n{assistant_message}\n")
#             self.messages.append({"role": "assistant", "content": assistant_message})

#             # Generate TTS automatically
#             self.speak(assistant_message)

#             return assistant_message

#         except Exception as e:
#             print(f"Error generating closing: {e}")
#             return f"Thank you so much for your time today, {candidate_name}. We'll be in touch soon!"

#     # -------------------- TTS Function -------------------- #
#     def synthesize(self, text: str):
#         """Generate TTS using Azure OpenAI."""
#         try:
#             audio_resp = self.client.audio.speech.create(
#                 model=self.tts_deployment,
#                 voice=self.tts_voice,
#                 input=text
#             )

#             return audio_resp.audio

#         except Exception as e:
#             print(f"Error generating TTS: {e}")

#     def synthesize_base64(self, text: str) -> str:
#         return base64.b64encode(self.synthesize(text)).decode("utf-8")

#     def speak(self, text: str):
#         """Helper to generate and save speech automatically."""
#         audio_bytes = self.synthesize(text)
#         if audio_bytes:
#             os.makedirs("outputs", exist_ok=True)
#             with open("outputs/last_response.mp3", "wb") as f:
#                 f.write(audio_bytes)

