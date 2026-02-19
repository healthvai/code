# RadGPT Bot

A Telegram bot that analyzes medical images using multiple AI models via the [Dr7.ai](https://dr7.ai) API.

## How It Works

Send any medical image — X-rays, skin rashes, MRIs, CT scans, pathology slides — and the bot automatically routes it to the right models:

- **CheXagent** — chest X-ray specialist (auto-detected, only activates for chest X-rays)
- **MedGemma 4B** — general medical imaging
- **LLaVA-Med** — multimodal medical analysis

Every image is classified on intake. Chest X-rays get all 3 models including the specialist; everything else (rashes, dermatology, other scans) gets analyzed by MedGemma and LLaVA-Med. You get a concise summary by default, with `/details` for the full output.

## Architecture

```
radgpt-bot/
├── main.py              # Entry point, bot initialization
├── bot/
│   └── handlers.py      # Telegram command & photo handlers
├── services/
│   └── dr7.py           # Dr7.ai API client, model orchestration
├── utils/
│   └── disclaimer.py    # Medical disclaimer text
├── requirements.txt
└── .env.example
```

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Copy the example env file and add your API keys:
```bash
cp .env.example .env
```

3. Edit `.env` with your credentials:
   - **`TELEGRAM_TOKEN`** — Create a bot via [@BotFather](https://t.me/BotFather) on Telegram and copy the token
   - **`DR7_API_KEY`** — Sign up at [dr7.ai](https://dr7.ai) and get an API key (Pro plan required for all 3 models)
   - **`ALLOWED_USERS`** — Comma-separated Telegram user IDs to whitelist (leave empty for open access). You can find your user ID by messaging [@userinfobot](https://t.me/userinfobot)

4. Run:
```bash
python main.py
```

## Features

- **Auto-routing** — classifies the image and picks the right model combination
- **Rate limiting**: 10 images/day per user, 30s cooldown between requests
- **User whitelist** via `ALLOWED_USERS` env var (leave empty for open access)
- **Concise/detailed modes**: summary by default, `/details` for full model output

## Disclaimer

This is an AI-assisted educational tool, not a medical diagnostic system. Always consult a qualified healthcare provider for medical advice.
