"""Telegram bot for offline phone-number metadata, not subscriber identification."""
import getpass
import logging
import os
import re

import phonenumbers as pn
from phonenumbers import carrier, geocoder
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

DEFAULT_REGION = "IN"  # Local-format numbers are interpreted as Indian numbers.
PRIVATE = filters.ChatType.PRIVATE

TYPE_NAMES = {
    pn.PhoneNumberType.FIXED_LINE: "Landline",
    pn.PhoneNumberType.MOBILE: "Mobile",
    pn.PhoneNumberType.FIXED_LINE_OR_MOBILE: "Landline or mobile",
    pn.PhoneNumberType.TOLL_FREE: "Toll-free",
    pn.PhoneNumberType.PREMIUM_RATE: "Premium rate",
    pn.PhoneNumberType.SHARED_COST: "Shared cost",
    pn.PhoneNumberType.VOIP: "VoIP",
    pn.PhoneNumberType.PERSONAL_NUMBER: "Personal numbering service",
    pn.PhoneNumberType.PAGER: "Pager",
    pn.PhoneNumberType.UAN: "Universal access number",
    pn.PhoneNumberType.VOICEMAIL: "Voicemail",
    pn.PhoneNumberType.UNKNOWN: "Unknown",
}

HELP = (
    "Phone Number Check\n\n"
    "Send a phone number or use /num followed by a number. "
    "Indian local-format numbers are supported; for other countries use +country code.\n\n"
    "I check numbering-plan validity, country/region, number type and "
    "original carrier when metadata is available. I cannot identify a subscriber, "
    "confirm active service, or locate a phone.\n\n"
    "Only send numbers you are authorized to check. Telegram handles the chat; "
    "this script does not save lookup history or send numbers to a lookup API."
)


def describe_number(raw: str) -> str:
    raw = raw.strip()
    if not raw or len(raw) > 40 or not re.fullmatch(r"\+?[0-9() .-]+", raw):
        return "Enter a phone number using digits and, optionally, a +country code."
    try:
        number = pn.parse(raw, DEFAULT_REGION)
    except pn.NumberParseException:
        return "Could not parse the number. Include the correct country code."

    possible = pn.is_possible_number(number)
    valid = pn.is_valid_number(number)
    if not valid:
        return (
            f"Possible number length: {'Yes' if possible else 'No'}\n"
            "Valid numbering-plan number: No\n\n"
            "Check the digits and country code. This does not check active service."
        )

    region = pn.region_code_for_number(number)
    if region == "001":
        region = "Non-geographic service"
    region = region or "Unavailable"
    country = geocoder.country_name_for_number(number, "en") or "Unavailable"
    area = geocoder.description_for_number(number, "en") or "Unavailable"
    original_carrier = carrier.name_for_number(number, "en") or "Unavailable"
    number_type = TYPE_NAMES.get(pn.number_type(number), "Unknown")
    return (
        "Phone number metadata\n\n"
        "Valid numbering-plan number: Yes\n"
        f"Country: {country}\n"
        f"Region code: {region}\n"
        f"Calling code: +{number.country_code}\n"
        f"Number type: {number_type}\n"
        f"Numbering area: {area}\n"
        f"Original carrier (if known): {original_carrier}\n\n"
        "Offline metadata only. Carrier may differ after number portability. "
        "Area is not a live location or home address. Validity does not mean active service."
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(HELP)


async def num_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message:
        await update.effective_message.reply_text(
            describe_number(" ".join(context.args or []))
            if context.args else "Usage: /num followed by a phone number."
        )


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.effective_message and update.effective_message.text:
        await update.effective_message.reply_text(describe_number(update.effective_message.text))


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    # Do not log update contents, tokens, or exception strings that may contain URLs.
    print("A Telegram request or handler failed. Check your connection.", flush=True)


def main() -> None:
    # Prevent HTTP client request URLs (which can contain the token) from being logged.
    logging.disable(logging.CRITICAL)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        token = getpass.getpass("Paste your BotFather token (hidden): ").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        print("Invalid token format. Copy the token from BotFather and try again.")
        return
    try:
        app = Application.builder().token(token).build()
        app.add_handler(CommandHandler(["start", "help"], start, filters=PRIVATE))
        app.add_handler(CommandHandler("num", num_cmd, filters=PRIVATE))
        app.add_handler(MessageHandler(PRIVATE & filters.TEXT & ~filters.COMMAND, text_handler))
        app.add_error_handler(on_error)
        print("Starting Telegram bot. Keep this window open; Ctrl+C to stop.", flush=True)
        app.run_polling(allowed_updates=["message"], drop_pending_updates=True)
    except Exception:
        # Avoid printing exception details that might expose credentials.
        print("Bot could not start. Check the token, internet connection, and whether another copy is running.")


if __name__ == "__main__":
    main()
