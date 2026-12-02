
import json
import urllib.request
import urllib.error


class KiloClient:

    def __init__(self):

        self.base_url = "https://ai-gateway.kilo.ai/api/v1"

        self.model = None

        self.messages = [
            {
                "role": "system",
                "content": (
                    "You are NOX, a helpful personal AI assistant. "
                    "You assist with general questions, programming, "
                    "technology, cybersecurity and everyday tasks. "
                    "Give clear and accurate answers."
                )
            }
        ]

    def _request(self, endpoint, data=None):

        url = self.base_url + endpoint

        headers = {
            "Content-Type": "application/json"
        }

        body = None

        if data is not None:
            body = json.dumps(data).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=body,
            headers=headers,
            method="POST" if body else "GET"
        )

        try:

            with urllib.request.urlopen(
                request,
                timeout=60
            ) as response:

                return json.loads(
                    response.read().decode("utf-8")
                )

        except urllib.error.HTTPError as error:

            details = error.read().decode(
                "utf-8",
                errors="replace"
            )

            raise Exception(
                f"Kilo HTTP error {error.code}: {details}"
            )

    def get_free_models(self):

        response = self._request("/models")

        models = response.get("data", [])

        free_models = []

        for model in models:

            model_id = model.get("id", "")

            supported = set(
                model.get("supported_parameters", [])
            )

            if not (
                model.get("isFree", False)
                or model_id.endswith(":free")
            ):
                continue

            if supported and supported.issubset(
                {"tools", "tool_choice"}
            ):
                continue

            if "toolcall" in model_id.lower():
                continue

            free_models.append(model_id)

        if "kilo-auto/free" in free_models:

            free_models.remove("kilo-auto/free")
            free_models.insert(0, "kilo-auto/free")

        return free_models

    def ask(self, question, model=None):

        original_messages = list(self.messages)

        self.messages.append({
            "role": "user",
            "content": question
        })

        try:

            if model:

                models_to_try = [model]

            else:

                models_to_try = self.get_free_models()

            if not models_to_try:

                raise Exception(
                    "No free Kilo models are currently available."
                )

            last_error = None

            for selected_model in models_to_try:

                print(
                    f"NOX: Trying model {selected_model}..."
                )

                try:

                    response = self._request(
                        "/chat/completions",
                        {
                            "model": selected_model,
                            "messages": self.messages,
                            "temperature": 0.7
                        }
                    )

                    answer = response[
                        "choices"
                    ][0]["message"]["content"]

                    if not answer:

                        raise Exception(
                            "The model returned an empty response."
                        )

                    self.messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                    self.model = selected_model

                    print(
                        f"NOX: Connected using {selected_model}"
                    )

                    return answer

                except Exception as error:

                    last_error = error

                    print(
                        f"NOX: Model failed: {error}"
                    )

                    # Try the next available model.

                    continue

            raise Exception(
                f"All available free models failed. "
                f"Last error: {last_error}"
            )

        except Exception as error:

            self.messages = original_messages

            return f"NOX connection error: {error}"

    def reset_conversation(self):

        self.messages = self.messages[:1]
