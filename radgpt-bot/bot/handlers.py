import os
import time
import logging
from collections import defaultdict

from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import CommandStart, Command

from services.dr7 import analyze_all

logger = logging.getLogger(__name__)

router = Router()

# Whitelist: comma-separated user IDs in .env
ALLOWED_USERS = set()
_raw = os.getenv("ALLOWED_USERS", "")
if _raw:
    ALLOWED_USERS = {int(uid.strip()) for uid in _raw.split(",") if uid.strip()}

_limits = defaultdict(lambda: {"count": 0, "last": 0.0, "day": ""})
MAX_PER_DAY = 10
COOLDOWN = 30

_last_results = {}


def _is_allowed(user_id: int) -> bool:
    if not ALLOWED_USERS:
        return True  # no whitelist = open (fallback)
    return user_id in ALLOWED_USERS


def _check_rate(user_id: int) -> str | None:
    now = time.time()
    today = time.strftime("%Y-%m-%d")
    entry = _limits[user_id]

    if entry["day"] != today:
        entry["count"] = 0
        entry["day"] = today

    if now - entry["last"] < COOLDOWN:
        wait = int(COOLDOWN - (now - entry["last"]))
        return f"Please wait {wait}s before sending another image."

    if entry["count"] >= MAX_PER_DAY:
        return f"Daily limit reached ({MAX_PER_DAY} images/day). Try again tomorrow."

    return None


def _summarize(text: str, limit: int = 250) -> str:
    sentences = []
    current = 0
    for i, ch in enumerate(text):
        if ch in ".!?" and i + 1 < len(text) and text[i + 1] in " \n":
            sentences.append(text[current:i + 1].strip())
            current = i + 2
            if len(" ".join(sentences)) >= limit or len(sentences) >= 3:
                break
    result = " ".join(sentences) if sentences else text[:limit]
    if len(result) > limit:
        result = result[:limit] + "..."
    return result


def _format_concise(results):
    lines = ["RadGPT Analysis\n"]
    for name, subtitle, content, error in results:
        lines.append(f"-- {name} ({subtitle}) --")
        if error:
            lines.append(f"[{error}]\n")
        else:
            lines.append(f"{_summarize(content)}\n")
    lines.append("Send /details for full analysis.")
    return "\n".join(lines)


def _format_full(results):
    parts = []
    for name, subtitle, content, error in results:
        header = f"-- {name} ({subtitle}) --"
        if error:
            parts.append(f"{header}\n[{error}]")
        else:
            parts.append(f"{header}\n{content}")
    return parts


WELCOME = (
    "RadGPT Bot\n\n"
    "Send me a medical image and I will analyze it with up to 3 AI models:\n"
    "- CheXagent (chest X-rays only)\n"
    "- MedGemma 4B (general medical imaging)\n"
    "- LLaVA-Med (multimodal medical)\n\n"
    "Commands:\n"
    "/details -- full analysis from last image\n"
    "/help -- instructions"
)

DENIED = "This bot is private. Access denied."


@router.message(CommandStart())
async def cmd_start(message: Message):
    if not _is_allowed(message.from_user.id):
        await message.answer(DENIED)
        return
    await message.answer(WELCOME)


@router.message(Command("help"))
async def cmd_help(message: Message):
    if not _is_allowed(message.from_user.id):
        await message.answer(DENIED)
        return
    await message.answer(
        "Send any medical image as a photo.\n"
        "You get a brief summary from each model.\n"
        "Use /details for the full output.\n\n"
        f"Limits: {MAX_PER_DAY} images/day, {COOLDOWN}s cooldown."
    )


@router.message(Command("details"))
async def cmd_details(message: Message):
    if not _is_allowed(message.from_user.id):
        await message.answer(DENIED)
        return

    user_id = message.from_user.id
    results = _last_results.get(user_id)

    if not results:
        await message.answer("No previous analysis. Send an image first.")
        return

    parts = _format_full(results)
    for part in parts:
        if len(part) > 4096:
            for i in range(0, len(part), 4096):
                await message.answer(part[i:i + 4096])
        else:
            await message.answer(part)


@router.message(F.photo)
async def handle_photo(message: Message, dr7_api_key: str):
    if not _is_allowed(message.from_user.id):
        await message.answer(DENIED)
        return

    user_id = message.from_user.id

    error = _check_rate(user_id)
    if error:
        await message.answer(error)
        return

    processing = await message.answer("Analyzing...")

    try:
        photo = message.photo[-1]
        file = await message.bot.download(photo)
        image_bytes = file.read()

        results = await analyze_all(image_bytes, dr7_api_key)

        _limits[user_id]["count"] += 1
        _limits[user_id]["last"] = time.time()
        _last_results[user_id] = results

        text = _format_concise(results)
        await processing.edit_text(text)

    except Exception as e:
        logger.exception("Analysis failed")
        await processing.edit_text(
            f"Analysis failed: {e}\n\nPlease try again."
        )


@router.message()
async def handle_other(message: Message):
    if not _is_allowed(message.from_user.id):
        await message.answer(DENIED)
        return
    await message.answer("Send a medical image as a photo, or type /help.")
