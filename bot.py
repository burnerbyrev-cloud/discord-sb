import asyncio
import os
import discord

TARGET_GUILD_ID = int(os.environ.get("TARGET_GUILD_ID", "1411607158197583962"))
TARGET_BOT_ID = int(os.environ.get("TARGET_BOT_ID", "1413012134542966805"))
REACTION_EMOJI = os.environ.get("REACTION_EMOJI", "🎉")


class ReactionMirrorClient(discord.Client):
    async def on_ready(self) -> None:
        print(f"Logged in as {self.user} ({self.user.id})", flush=True)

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
