import asyncio
import base64
import logging

import httpx

logger = logging.getLogger(__name__)

DR7_URL = "https://dr7.ai/api/v1/medical/chat/completions"

PROMPT = (
    "Analyze this medical image. Provide: "
    "1) Overall impression, 2) Specific findings, "
    "3) Areas of concern if any, 4) Recommended follow-up if needed. "
    "Be thorough but concise."
)

CLASSIFY_PROMPT = "Is this a chest X-ray image? Answer only YES or NO."

# CheXagent only runs if image is classified as chest X-ray
MODELS_ALWAYS = [
    ("medgemma-4b-it", "MedGemma 4B", "General Medical Imaging"),
    ("llava-med", "LLaVA-Med", "Multimodal Medical"),
]

CHEXAGENT = ("chexagent", "CheXagent", "Chest X-ray Specialist")


async def _call_model(
    b64_image: str, api_key: str, model: str, prompt: str = PROMPT, max_tokens: int = 1000
) -> str:
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            DR7_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{b64_image}"
                                },
                            },
                            {"type": "text", "text": prompt},
                        ],
                    }
                ],
                "max_tokens": max_tokens,
                "temperature": 0.7,
            },
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]


def _clean_error(err: str) -> str:
    if "401" in err:
        return "Authentication failed"
    elif "402" in err:
        return "Insufficient API credits"
    elif "429" in err:
        return "Rate limited"
    elif "500" in err:
        return "Dr7.ai server error"
    elif len(err) > 80:
        return err[:80]
    return err


async def analyze_all(image_bytes: bytes, api_key: str) -> list[tuple[str, str, str | None, str | None]]:
    """Classify image, then run appropriate models."""
    b64 = base64.b64encode(image_bytes).decode()

    # Phase 1: classify + run general models in parallel
    classify_task = _call_model(b64, api_key, "llava-med", CLASSIFY_PROMPT, max_tokens=10)
    analysis_tasks = [_call_model(b64, api_key, mid, PROMPT) for mid, _, _ in MODELS_ALWAYS]

    all_results = await asyncio.gather(classify_task, *analysis_tasks, return_exceptions=True)

    classify_result = all_results[0]
    model_results = all_results[1:]

    # Check if chest X-ray
    is_chest_xray = (
        isinstance(classify_result, str)
        and "YES" in classify_result.upper()
    )

    output = []

    # Phase 2: run CheXagent if chest X-ray
    if is_chest_xray:
        model_id, name, subtitle = CHEXAGENT
        try:
            chex_result = await _call_model(b64, api_key, model_id, PROMPT)
            output.append((name, subtitle, chex_result, None))
        except Exception as e:
            output.append((name, subtitle, None, _clean_error(str(e))))
    else:
        output.append((CHEXAGENT[1], CHEXAGENT[2], None, "Skipped (not a chest X-ray)"))

    # Add general model results
    for (model_id, name, subtitle), result in zip(MODELS_ALWAYS, model_results):
        if isinstance(result, Exception):
            output.append((name, subtitle, None, _clean_error(str(result))))
        else:
            output.append((name, subtitle, result, None))

    return output
