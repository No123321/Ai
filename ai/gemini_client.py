
import os

from google import genai
from google.genai import types


class GeminiClient:

    def __init__(self):

        self.api_key = os.getenv("GEMINI_API_KEY")

        self.model = "gemini-3.8-flash"

        self.system_instruction = (
            "You are NOX, a helpful personal AI assistant. "
            "You assist with general questions, programming, "
            "technology, cybersecurity and everyday tasks. "
            "Give accurate, clear and useful answers. "
            "When information is uncertain, say so."
        )

        self.client = None
        self.chat = None

        if not self.api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is missing."
            )

        self.client = genai.Client(
            api_key=self.api_key
        )

        self.reset_conversation()

    def ask(self, question):

        try:

            response = self.chat.send_message(question)

            answer = response.text

            if not answer:
                return "Gemini returned an empty response."

            return answer.strip()

        except Exception as error:
            return f"Gemini connection error: {error}"

    def reset_conversation(self):

        self.chat = self.client.chats.create(
            model=self.model,
            config=types.GenerateContentConfig(
                system_instruction=self.system_instruction,
                temperature=0.5
            )
        )
