"""
This file is the one place in the project that creates the Gemini model, using
LangChain's Google integration (ChatGoogleGenerativeAI). Any other file that
needs a model, such as the assistant agent or, later, the ingestion agent,
simply calls get_model() instead of setting up Gemini itself. The model name is
read from the GEMINI_MODEL setting in your .env file, with a default as a
fallback, and the API key is read automatically from GEMINI_API_KEY, which
load_dotenv() loads from the same .env file.

We need this because it keeps every Gemini setting in one spot. We use gemini-3.5-flash-lite by default because
gemini-3.8-flash did not reply in testing. Model names
change often, so if one stops working or you want a cheaper or smarter model,
you edit a single line in .env and the whole project follows. Agent 2's second
read uses a separate model (GEMINI_VERIFY_MODEL, default gemini-3.5-flash), so
that the two reads of a page are as independent as possible. Running the file
directly, with python -m backend.llm, sends a short test message to Gemini so
you can confirm your key, your model name and the LangChain connection all work
before we build anything on top of them.
"""

import os

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

DEFAULT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_VERIFY_MODEL = "gemini-3.5-flash"


# Creates the main Gemini model (GEMINI_MODEL in .env, or the default). A
# model name can be passed to use another model for one task.
def get_model(model=None, **kwargs):
    return ChatGoogleGenerativeAI(
        model=model or os.environ.get("GEMINI_MODEL", DEFAULT_MODEL),
        **kwargs,
    )


# Creates the model Agent 2 uses for its independent second read:
# GEMINI_VERIFY_MODEL in .env, or a different (stronger) model than the main
# one by default. Using a different model makes the second read more
# independent, so the two reads are less likely to make the same mistake.
def get_verify_model(**kwargs):
    return get_model(os.environ.get("GEMINI_VERIFY_MODEL", DEFAULT_VERIFY_MODEL), **kwargs)


if __name__ == "__main__":
    reply = get_model().invoke("Say hello in five words.")
    print(reply.text)
