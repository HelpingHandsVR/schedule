# -*- coding: utf-8 -*-

"""
Webhook, technically not a format, but allows us to send webhook messages
"""

import collections
import datetime
import itertools
import typing
from zoneinfo import ZoneInfo

import discord
from definitions import EventLane, EventLaneEvent

if typing.TYPE_CHECKING:
    from discord.types.embed import Embed as EmbedData


def calculate_notable_date_emojis(year: int) -> dict[tuple[int, int], str]:
    notable_date_emojis = {
        (1,  1):  "🎉",   # New Year's Day
        (2,  14): "❤️",   # Valentine’s Day
        (3,  17): "🍀",   # St. Patrick’s Day
        (4,  1):  "🥳",   # April Fools Day
        (4,  8):  "🎓",   # Anniversary of the founding of Gallaudet University
        (4,  15): "<:aslA:770863405380665345>",  # National ASL Day
        (4,  22): "🌱",   # Earth Day
        (6,  5):  "🌍",   # World Environment Day
        (7,  26): "⚖️",   # Americans with Disabilities Act (ADA) Anniversary
        (9,  21): "🕊️",   # International Day of Peace
        (9,  23): "🤟",   # International Day of Sign Languages
        (10, 10): "<:hhlogo:586607081000271877>",  # Helping Hands Discord Server Anniversary
        (10, 31): "🎃",   # Halloween
        (12, 24): "🎄",   # Christmas Eve
        (12, 25): "🎅",   # Christmas Day
        (12, 26): "📦",   # Boxing Day get it it's a box haha
        (12, 31): "🎆",   # New Year's Eve
    }

    return notable_date_emojis


CLOCK_EMOJIS: list[tuple[float, str]] = [
    (-01.0, "\N{CLOCK FACE ELEVEN OCLOCK}"),
    (-00.5, "\N{CLOCK FACE ELEVEN-THIRTY}"),
    (+00.0, "\N{CLOCK FACE TWELVE OCLOCK}"),
    (+00.5, "\N{CLOCK FACE TWELVE-THIRTY}"),
    (+01.0, "\N{CLOCK FACE ONE OCLOCK}"),
    (+01.5, "\N{CLOCK FACE ONE-THIRTY}"),
    (+02.0, "\N{CLOCK FACE TWO OCLOCK}"),
    (+02.5, "\N{CLOCK FACE TWO-THIRTY}"),
    (+03.0, "\N{CLOCK FACE THREE OCLOCK}"),
    (+03.5, "\N{CLOCK FACE THREE-THIRTY}"),
    (+04.0, "\N{CLOCK FACE FOUR OCLOCK}"),
    (+04.5, "\N{CLOCK FACE FOUR-THIRTY}"),
    (+05.0, "\N{CLOCK FACE FIVE OCLOCK}"),
    (+05.5, "\N{CLOCK FACE FIVE-THIRTY}"),
    (+06.0, "\N{CLOCK FACE SIX OCLOCK}"),
    (+06.5, "\N{CLOCK FACE SIX-THIRTY}"),
    (+07.0, "\N{CLOCK FACE SEVEN OCLOCK}"),
    (+07.5, "\N{CLOCK FACE SEVEN-THIRTY}"),
    (+08.0, "\N{CLOCK FACE EIGHT OCLOCK}"),
    (+08.5, "\N{CLOCK FACE EIGHT-THIRTY}"),
    (+09.0, "\N{CLOCK FACE NINE OCLOCK}"),
    (+09.5, "\N{CLOCK FACE NINE-THIRTY}"),
    (+10.0, "\N{CLOCK FACE TEN OCLOCK}"),
    (+10.5, "\N{CLOCK FACE TEN-THIRTY}"),
    (+11.0, "\N{CLOCK FACE ELEVEN OCLOCK}"),
    (+11.5, "\N{CLOCK FACE ELEVEN-THIRTY}"),
    (+12.0, "\N{CLOCK FACE TWELVE OCLOCK}"),
    (+12.5, "\N{CLOCK FACE TWELVE-THIRTY}"),
    (+13.0, "\N{CLOCK FACE ONE OCLOCK}"),
    (+13.5, "\N{CLOCK FACE ONE-THIRTY}"),
]

TIMEZONE_PAIRS = (
    ("US", ZoneInfo("Pacific/Honolulu")),
    ("US", ZoneInfo("America/Los_Angeles")),
    ("US", ZoneInfo("America/Chicago")),
    ("US", ZoneInfo("America/New_York")),
    ("UN", datetime.UTC),
    ("GB", ZoneInfo("Europe/London")),
    ("FR", ZoneInfo("Europe/Paris")),
    ("AU", ZoneInfo("Australia/Sydney")),
    ("KR", ZoneInfo("Asia/Seoul")),
)

DEFAULT_TAG_HEADING_EMOJI: str = "\N{INFORMATION SOURCE}"

TAG_HEADING_EMOJIS: dict[str, str] = {
    "event": "\N{TEAR-OFF CALENDAR}",
    "platform": "\N{PERSONAL COMPUTER}",
    "audience": "\N{BUSTS IN SILHOUETTE}",
    "language": "\N{WORLD MAP}",
    "vr": "\N{GOGGLES}"
}

TAG_HEADINGS_EN: dict[str, str] = {
    "event": "Event",
    "platform": "Platform",
    "audience": "Audience",
    "language": "Language",
    "vr": "VR",
}

TAG_DESCRIPTIONS_EN: dict[str, str] = {
    "audience:beginners": "Beginners",
    "platform:discord": "Discord",
    "platform:vrchat": "VRChat",
    "vr:pc": "PCVR",
    "vr:quest": "Quest VR",
}


def to_regionals(text: str):
    mapping = 0x1f1e6 - 0x61

    return ''.join(chr(ord(x) + mapping) for x in text.lower())
    
class MessageManifest(typing.TypedDict):
    message_id: int | None
    embeds: list["EmbedData"]
    
class LaneManifest(typing.TypedDict):
    messages: list[MessageManifest]


def send_webhooks(event_lanes: list[EventLane]) -> dict[str, LaneManifest]:
    lane_messages: dict[str, LaneManifest] = {}

    # Calculate for each event lane, as it changes how we calculate what counts as 'today'
    for event_lane in event_lanes:
        # Use New York time at 5am
        event_lane_zone = ZoneInfo("America/New_York")
        now = datetime.datetime.now(event_lane_zone)
        last_monday_5am = (now - datetime.timedelta(days=now.weekday())).replace(hour=5, minute=0, second=0, microsecond=0)

        # If it's, for example, 4am on a Monday, we still don't consider the week turned over yet so use last week
        if last_monday_5am > now:
            last_monday_5am = last_monday_5am - datetime.timedelta(days=7)

        next_monday_5am = last_monday_5am + datetime.timedelta(days=7)

        events_by_day: dict[int, list[tuple[EventLaneEvent, datetime.datetime]]] = collections.defaultdict(list)

        if event_lane.meta.get('use_all_events', False):
            events = list(itertools.chain(*[lane.events for lane in event_lanes]))
        else:
            events = event_lane.events

        for event in events:
            next_occurrence = event.next_occurrence_after(last_monday_5am)

            # If the event has no next occurrence then we don't care about it right now
            if next_occurrence is None:
                continue

            # If this event doesn't next occur within this week then we don't care about it right now
            if next_occurrence < last_monday_5am or next_occurrence >= next_monday_5am:
                continue

            # Add the event and its next time to the list
            events_by_day[next_occurrence.astimezone(event_lane_zone).weekday()].append((event, next_occurrence))

        # One message for each day with possibly multiple embeds
        weekday_embeds: list[discord.Embed] = []

        # If a header exists, make an embed for it
        if event_lane.webhook_info:
            header_text = event_lane.webhook_info.get('header', "")
        else:
            header_text = ""

        if header_text:
            weekday_embeds.append(discord.Embed(
                color=discord.Color.from_rgb(254, 254, 254),
                description=header_text,
            ))

        # Todo: add timezone shift warning

        for weekday_offset in range(7):
            # Calculate the day
            day = last_monday_5am + datetime.timedelta(days=weekday_offset)

            # Sort the events in the list by their next occurrence
            events_by_day[weekday_offset].sort(key=lambda pair: pair[1])

            # Calculate notable date emojis
            notable_date_emojis = calculate_notable_date_emojis(day.year)

            emoji = notable_date_emojis.get((day.month, day.day), None)

            if emoji is None:
                title = f"# \N{SPIRAL CALENDAR PAD} {day:%A (%Y-%m-%d)}"
            else:
                title = f"# {emoji} {day:%A (%Y-%m-%d)}"

            description_parts: list[str] = []

            if events_by_day[weekday_offset]:
                for (event, next_occurrence) in events_by_day[weekday_offset]:
                    hour_time = (next_occurrence.hour + (next_occurrence.minute / 60)) % 12
                    emoji = min(CLOCK_EMOJIS, key=lambda pair: abs(pair[0] - hour_time))[1]
                    
                    cancelled = event.is_cancelled_at(next_occurrence)
                    
                    link = f"https://github.com/HelpingHandsVR/schedule/blob/main/templates/{event.defined_lane}/events.yaml#L{event.defined_line}"
                    masked_link = f"[\N{BRAILLE PATTERN BLANK}](<{link}>)"

                    target_timezones: list[str] = []

                    for flag, target_timezone in TIMEZONE_PAIRS:
                        as_target = next_occurrence.astimezone(target_timezone)
                        flag = to_regionals(flag)

                        if as_target.day != day.day:
                            target_timezones.append(f'\u200b    {flag}  {as_target.strftime("%I:%M %p")} {as_target.tzname()} ({as_target.strftime("%a")})')
                        else:
                            target_timezones.append(f'\u200b    {flag}  {as_target.strftime("%I:%M %p")} {as_target.tzname()}')

                    tags: list[str] = []

                    for tag in event.tags:
                        tag_header, _tag_content = tag.split(":")

                        if tag in TAG_DESCRIPTIONS_EN and tag_header in TAG_HEADINGS_EN:
                            tags.append(f"{TAG_HEADING_EMOJIS.get(tag_header, DEFAULT_TAG_HEADING_EMOJI)} **{TAG_HEADINGS_EN[tag_header]}**: {TAG_DESCRIPTIONS_EN[tag]}")

                    tag_line = "-# " + " \N{KATAKANA MIDDLE DOT} ".join(tags) + "\n" if tags else ""
                    
                    name = f"**{event.name}** with {event.host}"
                    
                    if cancelled:
                        name = f"~~{name}~~"
                        target_timezones = ["-# _This event was cancelled._"]

                    description_parts.append(
                        f"{name}\n"
                        f"{tag_line}"
                        f"\u200b    {emoji} {discord.utils.format_dt(next_occurrence, 'f')} ({discord.utils.format_dt(next_occurrence, 'R')}) {masked_link}\n"
                        + '\n'.join(target_timezones)
                    )
            else:
                description_parts.append("-# -- No events this day. --")
                
            weekday_color = discord.Color.from_hsv(weekday_offset / 7.0, 1.0, 1.0)
            
            embeds_for_this_weekday: list[discord.Embed] = []
            content_for_this_embed: list[str] = []
            
            for description_part in description_parts:
                if len(title + "\n\n") + len("\n\n".join(content_for_this_embed)) + len("\n\n" + description_part) > 1990:
                    # If adding this part would result in too large of embed, finalise the current embed and start a new one
                    embeds_for_this_weekday.append(
                        discord.Embed(
                            color=weekday_color,
                            description="\n\n".join(content_for_this_embed if embeds_for_this_weekday else [title] + content_for_this_embed)
                        )
                    )
                    content_for_this_embed = [description_part]
                else:
                    content_for_this_embed.append(description_part)
                    
            if content_for_this_embed:
                embeds_for_this_weekday.append(
                    discord.Embed(
                        color=weekday_color,
                        description="\n\n".join(content_for_this_embed if embeds_for_this_weekday else [title] + content_for_this_embed)
                    )
                )

            weekday_embeds.extend(embeds_for_this_weekday)
            
        # Organize embeds into messages
        embeds_per_message: list[list[discord.Embed]] = []
        embeds_for_this_message: list[discord.Embed] = []
        
        for weekday_embed in weekday_embeds:
            if sum(len(embed.description or "") for embed in embeds_for_this_message) + len(weekday_embed.description or "") > 5990:
                # If the sum total length of all embeds in the message exceed the limit, make a new message
                embeds_per_message.append(embeds_for_this_message)
                embeds_for_this_message = [weekday_embed]
            else:
                embeds_for_this_message.append(weekday_embed)
                
        if embeds_for_this_message:
            embeds_per_message.append(embeds_for_this_message)

        # If a message exists update it
        messages: list[discord.Message] = []
        
        if event_lane.webhook:
            for message_index, message_embeds in enumerate(embeds_per_message):
                if len(event_lane.webhook_message_ids) > message_index:
                    message = event_lane.webhook.edit_message(
                        message_id=event_lane.webhook_message_ids[message_index],
                        embeds=message_embeds,
                    )
                else:
                    message = event_lane.webhook.send(
                        embeds=message_embeds,
                        wait=True,
                    )
                
                messages.append(message)
                
        if event_lane.webhook and len(event_lane.webhook_message_ids) > len(messages):
            # If we have more reserved messages than we need, edit the leftover messages to just contain an empty embed
            for leftover_ids in range(len(messages), len(event_lane.webhook_message_ids)):
                messages.append(event_lane.webhook.edit_message(
                    message_id=event_lane.webhook_message_ids[leftover_ids],
                    embeds=[discord.Embed()],
                ))

        if messages:
            lane_messages[event_lane.name] = {
                "messages": [{
                    "message_id": message.id,
                    "embeds": [
                        embed.to_dict()
                        for embed in embeds
                    ]
                } for message, embeds in zip(messages, embeds_per_message)],
            }
        else:
            lane_messages[event_lane.name] = {
                "messages": [{
                    "message_id": None,
                    "embeds": [
                        embed.to_dict()
                        for embed in embeds
                    ]
                } for embeds in embeds_per_message],
            }

    return lane_messages
