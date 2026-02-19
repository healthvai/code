import asyncio
import logging
import os
import sys

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    token = os.getenv("TELEGRAM_TOKEN")
    dr7_key = os.getenv("DR7_API_KEY")

    if not token or not dr7_key:
        raise RuntimeError("TELEGRAM_TOKEN and DR7_API_KEY must be set in .env")

    bot = Bot(token=token)
    dp = Dispatcher()

    from bot.handlers import router
    dp.include_router(router)

    logger.info("RadGPT Bot starting...")
    await dp.start_polling(bot, dr7_api_key=dr7_key)


if __name__ == "__main__":
    asyncio.run(main())
