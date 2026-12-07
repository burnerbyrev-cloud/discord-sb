import asyncio
import os
import random
import re
import time
import discord

TARGET_GUILD_ID = int(os.environ.get("TARGET_GUILD_ID", "1411607158197583962"))
TARGET_BOT_ID = int(os.environ.get("TARGET_BOT_ID", "1413012134542966805"))
TARGET_BUTTON_CUSTOM_ID = os.environ.get("TARGET_BUTTON_CUSTOM_ID", "bloxwager_rain_join")
REACTION_EMOJI = os.environ.get("REACTION_EMOJI", "🎉")
DISCORD_TS_RE = re.compile(r"<t:(\d+)(?::[a-zA-Z])?>")


def extract_rain_end_ts(message: discord.Message) -> float | None:
    for embed in message.embeds:
        if embed.description:
            match = DISCORD_TS_RE.search(embed.description)
            if match:
                return float(match.group(1))
        if embed.timestamp is not None:
            return embed.timestamp.timestamp()
    return None


def find_join_button(message: discord.Message) -> discord.Button | None:
    for row in message.components:
        for child in getattr(row, "children", ()):
            if (
                isinstance(child, discord.Button)
                and child.custom_id == TARGET_BUTTON_CUSTOM_ID
                and not child.disabled
            ):
                return child
    return None


def compute_safe_delay(ends_at: float | None) -> float | None:
    if ends_at is None:
        return random.uniform(1.5, 3.0)

    remaining = ends_at - time.time()
    if remaining <= 0.2:
        return None

    safe_max = max(0.2, remaining - 1.5)
    if remaining <= 8.0:
        low = min(safe_max, max(0.6, remaining * 0.22))
        high = min(safe_max, remaining * 0.55)
    else:
        low = min(safe_max, 2.0)
        high = min(safe_max, min(6.0, remaining * 0.4))
    return random.uniform(min(low, high), max(low, high))


class ReactionMirrorClient(discord.Client):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._seen_rain_ids: set[int] = set()

    async def on_ready(self) -> None:
        print(f"Logged in as {self.user} ({self.user.id})", flush=True)

    async def on_message(self, message: discord.Message) -> None:
        if not message.guild or message.guild.id != TARGET_GUILD_ID:
            return
        if message.author.id != TARGET_BOT_ID:
            return
        if message.id in self._seen_rain_ids:
            return

        button = find_join_button(message)
        if button is None:
            return

        self._seen_rain_ids.add(message.id)
        if len(self._seen_rain_ids) > 500:
            self._seen_rain_ids.clear()

        ends_at = extract_rain_end_ts(message)
        delay = compute_safe_delay(ends_at)
        if delay is None:
            print(f"Skipping expired rain {message.id}", flush=True)
            return

        rem_str = f"{ends_at - time.time():.2f}s left" if ends_at else "unknown duration"
        print(f"Detected rain {message.id} ({rem_str}); clicking in {delay:.2f}s", flush=True)
        await asyncio.sleep(delay)

        if ends_at is not None and (ends_at - time.time()) <= 0.1:
            print(f"Rain {message.id} expired during wait", flush=True)
            return

        try:
            await button.click()
            print(f"Clicked '{TARGET_BUTTON_CUSTOM_ID}' on rain {message.id}", flush=True)
        except discord.HTTPException as exc:
            print(f"Failed to click rain {message.id}: {exc}", flush=True)

    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id != TARGET_GUILD_ID:
            return
        if payload.user_id != TARGET_BOT_ID:
            return
        if str(payload.emoji) != REACTION_EMOJI:
            return

        channel = self.get_channel(payload.channel_id)
        if channel is None:
            try:
                channel = await self.fetch_channel(payload.channel_id)
            except discord.HTTPException as exc:
                print(f"Failed to fetch channel {payload.channel_id}: {exc}", flush=True)
                return

        try:
            message = await channel.fetch_message(payload.message_id)
            await message.add_reaction(REACTION_EMOJI)
            print(f"Reacted {REACTION_EMOJI} to message {payload.message_id} in #{channel}", flush=True)
        except discord.HTTPException as exc:
            print(f"Failed to react on message {payload.message_id}: {exc}", flush=True)


async def handle_health(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    await reader.read(1024)
    writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok")
    await writer.drain()
    writer.close()


async def main() -> None:
    token = os.environ["DISCORD_TOKEN"]
    port = int(os.environ.get("PORT", "10000"))
    server = await asyncio.start_server(handle_health, "0.0.0.0", port)
    print(f"Health server listening on 0.0.0.0:{port}", flush=True)
    client = ReactionMirrorClient()
    async with server:
        await asyncio.gather(server.serve_forever(), client.start(token))


if __name__ == "__main__":
    asyncio.run(main())
