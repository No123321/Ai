
import ollama


class OllamaClient:

    def __init__(self, model="qwen2.5:3b"):

        self.model = model

        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are NOX, a personal AI assistant. "
                    "You are intelligent, helpful, friendly, and concise. "
                    "You assist with general questions, programming, "
                    "technology, cybersecurity, and everyday tasks. "
                    "You run locally through Ollama."
                )
            }
        ]

    def ask(self, question):

        try:

            # Add the user's question to conversation history
            self.messages.append({
                "role": "user",
                "content": question
            })

            # Send conversation to Ollama
            response = ollama.chat(
                model=self.model,
                messages=self.messages
            )

            # Extract AI response
            answer = response["message"]["content"]

            # Save AI response to conversation history
            self.messages.append({
                "role": "assistant",
                "content": answer
            })

            return answer

        except Exception as error:

            return f"NOX connection error: {error}"

    def reset_conversation(self):

        self.messages = self.messages[:1]
