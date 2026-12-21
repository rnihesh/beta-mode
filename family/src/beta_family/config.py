"""Settings from environment variables. Defaults run fully offline and never touch AWS."""

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = ""):
    return field(default_factory=lambda: os.environ.get(name, default))


def _int(name: str, default: int):
    return field(default_factory=lambda: int(os.environ.get(name, default)))


@dataclass(frozen=True)
class Settings:
    region: str = _env("AWS_REGION", "ap-south-1")
    ears_engine: str = _env("EARS_ENGINE", "scripted")  # scripted | whisper | sarvam | transcribe
    # rules, or any of openai, anthropic, bedrock in order of preference
    brain_engine: str = _env("BRAIN_ENGINE", "rules")
    model_id: str = _env("BEDROCK_MODEL_ID")
    openai_key: str = field(
        default_factory=lambda: os.environ.get("OPENAI_API_KEY", ""), repr=False
    )
    anthropic_key: str = field(
        default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", ""), repr=False
    )
    fast_reader: str = _env("FAST_READER", "none")  # none | prism | jev
    sarvam_key: str = field(
        default_factory=lambda: os.environ.get("SARVAM_API_KEY", ""), repr=False
    )
    typesafe_key: str = field(
        default_factory=lambda: os.environ.get("TYPESAFE_API_KEY", ""), repr=False
    )
    store: str = _env("STORE", "sqlite")  # sqlite | dynamodb
    sqlite_path: str = _env("SQLITE_PATH", "beta-mode.db")
    table: str = _env("TABLE_NAME", "beta-mode")
    workflow: str = _env("WORKFLOW", "local")  # local | stepfunctions
    state_machine_arn: str = _env("STATE_MACHINE_ARN")
    escalate_after: int = _int("ESCALATE_AFTER_SECONDS", 60)
    telegram_token: str = field(
        default_factory=lambda: os.environ.get("TELEGRAM_BOT_TOKEN", ""), repr=False
    )
    telegram_bot: str = _env("TELEGRAM_BOT_NAME")
    telegram_secret: str = _env("TELEGRAM_WEBHOOK_SECRET")
    telegram_poll: bool = field(default_factory=lambda: os.environ.get("TELEGRAM_POLL") == "1")
    email_from: str = _env("EMAIL_FROM")
    # Laptop only: with no EMAIL_FROM, print sign-in codes to the log instead of emailing them.
    login_codes_in_log: bool = field(
        default_factory=lambda: os.environ.get("LOGIN_CODES_IN_LOG") == "1"
    )
    web_url: str = _env("WEB_URL", "http://localhost:4127")
    max_live_calls: int = _int("MAX_LIVE_CALLS", 5)
    max_call_seconds: int = _int("MAX_CALL_SECONDS", 1800)
    max_speech_minutes_per_day: int = _int("MAX_SPEECH_MINUTES_PER_DAY", 60)
    max_agent_calls_per_day: int = _int("MAX_AGENT_CALLS_PER_DAY", 2000)
    keep_days: int = _int("KEEP_DAYS", 30)
