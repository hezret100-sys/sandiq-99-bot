import asyncio
import hashlib
import logging
import os
from collections import deque
from typing import Deque, Set

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from TikTokLive import TikTokLiveClient
from TikTokLive.client.errors import UserOfflineError
from TikTokLive.events import (
    ConnectEvent,
    DisconnectEvent,
    EnvelopeEvent,
    SuperFanBoxEvent,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
)
logger = logging.getLogger("sandiq-99-bot")


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


class BotState:
    def __init__(self) -> None:
        self.connected = False
        self.last_error = "Starting"
        self.notifications_sent = 0
        self.seen_event_ids: Set[str] = set()
        self.pending_event_ids: Set[str] = set()
        self.seen_order: Deque[str] = deque(maxlen=2000)

    def reserve_event(self, event_id: str) -> bool:
        if event_id in self.seen_event_ids or event_id in self.pending_event_ids:
            return True
        self.pending_event_ids.add(event_id)
        return False

    def finish_event(self, event_id: str, sent: bool) -> None:
        self.pending_event_ids.discard(event_id)
        if not sent:
            return

        if len(self.seen_order) >= self.seen_order.maxlen:
            oldest = self.seen_order.popleft()
            self.seen_event_ids.discard(oldest)
        self.seen_event_ids.add(event_id)
        self.seen_order.append(event_id)


def envelope_event_id(event: EnvelopeEvent) -> str:
    envelope_info = getattr(event, "envelope_info", None)
    envelope_id = getattr(envelope_info, "envelope_id", "") if envelope_info else ""
    if envelope_id:
        return str(envelope_id)

    payload = repr(event).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(
            "Sandiq_99_Bot is running.\n"
            "Use /status for connection details or /help for instructions."
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(
            "Monitors one configured TikTok LIVE account for EnvelopeEvent notifications.\n\n"
            "/start - Start message\n"
            "/help - Show this help\n"
            "/status - Show TikTok connection status"
        )


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    state: BotState = context.application.bot_data["state"]
    username: str = context.application.bot_data["username"]
    connection = "connected" if state.connected else "not connected"
    if update.effective_message:
        await update.effective_message.reply_text(
            f"Status: {connection}\n"
            f"TikTok account: @{username}\n"
            f"Envelope notifications sent: {state.notifications_sent}\n"
            f"Details: {state.last_error}"
        )


async def monitor_tiktok(
    application: Application,
    username: str,
    chat_id: int,
    poll_interval: int,
    state: BotState,
) -> None:
    live_url = f"https://www.tiktok.com/@{username}/live"
    client = TikTokLiveClient(unique_id=f"@{username}")

    @client.on(ConnectEvent)
    async def on_connect(_: ConnectEvent) -> None:
        state.connected = True
        state.last_error = "Connected"
        logger.info("Connected to TikTok LIVE: @%s", username)

    @client.on(DisconnectEvent)
    async def on_disconnect(_: DisconnectEvent) -> None:
        state.connected = False
        state.last_error = "Disconnected"

    @client.on(EnvelopeEvent)
    async def on_envelope(event: EnvelopeEvent) -> None:
        event_id = envelope_event_id(event)
        if state.reserve_event(event_id):
            logger.info("Ignored duplicate EnvelopeEvent: %s", event_id)
            return

        envelope_info = getattr(event, "envelope_info", None)
        diamond_count = getattr(envelope_info, "diamond_count", None) if envelope_info else None
        details = f"Diamond count: {diamond_count}\n" if diamond_count is not None else ""

        message = (
            "TikTok LIVE envelope detected\n"
            f"TikTok account: @{username}\n"
            f"{details}"
            f"LIVE: {live_url}"
        )
        sent = False
        try:
            await application.bot.send_message(chat_id=chat_id, text=message)
            sent = True
        finally:
            state.finish_event(event_id, sent=sent)

        if sent:
            state.notifications_sent += 1
            logger.info("Sent EnvelopeEvent notification for @%s", username)

    # TikTokLive dispatches this subclass by its own event name rather than
    # dispatching it as EnvelopeEvent, so register both event types.
    client.add_listener(SuperFanBoxEvent, on_envelope)

    try:
        while True:
            try:
                task = await client.start(fetch_live_check=True)
                await task
                state.connected = False
                state.last_error = "Disconnected"
            except UserOfflineError:
                state.connected = False
                state.last_error = "User is offline"
                logger.info("TikTok account @%s is offline", username)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                state.connected = False
                state.last_error = f"Error: {type(exc).__name__}"
                logger.error("TikTok monitor error (%s)", type(exc).__name__)

            await asyncio.sleep(poll_interval)
    finally:
        state.connected = False
        await client.disconnect(close_client=True)


async def async_main() -> None:
    token = required_env("TELEGRAM_BOT_TOKEN")
    chat_id_text = required_env("TELEGRAM_CHAT_ID")
    username = required_env("TIKTOK_USERNAME").lstrip("@").strip()
    if not username:
        raise RuntimeError("TIKTOK_USERNAME must not be empty")

    try:
        chat_id = int(chat_id_text)
    except ValueError as exc:
        raise RuntimeError("TELEGRAM_CHAT_ID must be an integer chat ID") from exc

    poll_interval = int(os.getenv("POLL_INTERVAL_SECONDS", "30"))
    if poll_interval < 5:
        raise RuntimeError("POLL_INTERVAL_SECONDS must be at least 5")

    state = BotState()
    application = Application.builder().token(token).build()
    application.bot_data["state"] = state
    application.bot_data["username"] = username

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("status", status_command))

    await application.initialize()
    try:
        await application.start()
        if application.updater is None:
            raise RuntimeError("Telegram updater could not be initialized")
        await application.updater.start_polling(drop_pending_updates=True)
        await monitor_tiktok(application, username, chat_id, poll_interval, state)
    finally:
        if application.updater and application.updater.running:
            await application.updater.stop()
        if application.running:
            await application.stop()
        await application.shutdown()


if __name__ == "__main__":
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        logger.info("Bot stopped")
