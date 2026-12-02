
from ai.kilo_client import KiloClient


client = KiloClient()

print("\nConnecting to Kilo AI...\n")

try:

    models = client.get_free_models()

    print("Available free models:")

    for model in models[:10]:
        print("-", model)

    question = input("\nAsk NOX something: ")

    print("\nNOX is thinking...\n")

    answer = client.ask(question)

    print("NOX:", answer)

except Exception as error:

    print("Test failed:", error)
