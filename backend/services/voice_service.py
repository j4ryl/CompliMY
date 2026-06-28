"""
Voice alert service using OpenAI TTS.
Generates spoken audio summaries for high-impact alerts.
"""
import logging
import os

from openai import OpenAI

logger = logging.getLogger(__name__)


def generate_voice_alert(text: str) -> bytes:
    """
    Generate a spoken audio summary using OpenAI TTS.

    Args:
        text: The text to convert to speech (2-3 sentence summary)

    Returns:
        Audio bytes as MP3
    """
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        logger.warning("OPENAI_API_KEY not set — cannot generate voice alert.")
        return b""

    try:
        client = OpenAI(api_key=api_key)

        response = client.audio.speech.create(
            model="tts-1",
            voice="alloy",
            input=text[:500],  # Limit to 500 chars for TTS
        )

        # Return the audio bytes
        return response.content

    except Exception as exc:
        logger.error("OpenAI TTS error: %s", exc)
        return b""
