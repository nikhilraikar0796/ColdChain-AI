
from app.core.config import get_settings
from langchain_groq import ChatGroq


def main() -> None:
    settings = get_settings()

    api_key = settings.groq_api_key.get_secret_value()

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing from .env")

    print("Connecting to Groq...")
    print(f"Model: {settings.groq_model}")

    llm = ChatGroq(
        api_key=api_key,
        model=settings.groq_model,
        temperature=settings.groq_temperature,
        timeout=30,
        max_retries=2,
    )

    response = llm.invoke(
        "Reply with exactly this text: ColdChain-AI Groq connection successful."
    )

    print("\n========== GROQ RESPONSE ==========")
    print(response.content)
    print("\nGroq connection test: PASS")


if __name__ == "__main__":
    main()
