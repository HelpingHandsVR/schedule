
import asyncio
import dataclasses
import datetime
import itertools
import json
import os
import pathlib
import re
import textwrap
from zoneinfo import ZoneInfo

import discord
from yaml import safe_dump

SCRIPTS_FOLDER = pathlib.Path(__file__).parent
ROOT = SCRIPTS_FOLDER.parent
EVENTS_FOLDER = ROOT / 'events'
EVENTS_FILE = EVENTS_FOLDER / 'events.yaml'

assert EVENTS_FILE.is_file(), "Events file doesn't exist"

TOKEN = os.getenv("INTEGRATION_BOT_TOKEN")

if TOKEN is None:
    raise ValueError("No bot token set")

GUILD_ID = os.getenv("INTEGRATION_GUILD_ID")

if GUILD_ID is None:
    raise ValueError("No guild ID set")


@dataclasses.dataclass
class Event:
    id: str
    host: str
    name: str
    description: str
    tags: list[tuple[str, str]]
    timezone: str
    scheduled_time: str
    interval: int
    not_before: str | None
    not_after: str | None
    cancellations: list[str]
    extra_data: dict[str, str]
    
    @property
    def utc_time(self):
        parsed_time = datetime.datetime.fromisoformat(self.scheduled_time)
        utc_time = parsed_time.astimezone(datetime.UTC)
        return utc_time
    
    @property
    def local_time(self):
        timezone = ZoneInfo(self.timezone)
        local_time = self.utc_time.astimezone(timezone)
        
        return local_time
    
    def to_yaml(self):
        local_time = self.local_time
        
        schedule_dto = {
            'timezone': self.timezone,
            'basis': local_time.strftime("%Y-%m-%d"),
            'day': local_time.strftime("%A"),
            'interval': self.interval,
            'hour': local_time.hour,
            'minute': local_time.minute,
        }
        
        if self.not_before:
            schedule_dto["not_before"] = self.not_before
            
        if self.not_after:
            schedule_dto["not_after"] = self.not_after
        
        dto = {
            'id': self.id,
            'host': self.host,
            'name': self.name,
            'tags': [f"{a}:{b}" for a, b in self.tags],
            'schedule': schedule_dto
        }
        
        if self.cancellations:
            dto["cancellations"] = self.cancellations
        
        if self.extra_data:
            dto["extra_data"] = self.extra_data
        
        return safe_dump(dto, indent=2)
        
TITLE_RE = re.compile(r"(.+) (?:with|by) (.+?)(?: \(.+\))?")
TAG_RE = re.compile(r"\[([a-zA-Z_]+):([a-zA-Z_/]+)\]")

async def main():
    client = discord.Client(intents=discord.Intents.none())
    
    async with client:
        await client.login(TOKEN)
        
        raw_events = await client.http.get_scheduled_events(guild_id=int(GUILD_ID), with_user_count=True)
        
        print(f"Received {len(raw_events)} raw events from the API")
        
    events: list[Event] = []
    
    for raw_event in raw_events:
        host = raw_event["creator"]["global_name"]
        name = raw_event["name"]
        timezone = "America/New_York"
        extra_data: dict[str, str] = {}
        
        title_match = TITLE_RE.fullmatch(name)
        if title_match:
            host = title_match.group(2)
            name = title_match.group(1)
            
        tags: list[tuple[str, str]] = []
        
        def tag_match(match: re.Match):
            tag = (match.group(1), match.group(2))
            
            tags.append(tag)
            
        description_lines = []
        
        for line in raw_event["description"].strip().splitlines():
            if line.startswith("Tags for smol devon"):
                continue
            
            filtered_line = TAG_RE.sub(tag_match, line).strip()
            
            if not filtered_line:
                continue
            
            description_lines.append(filtered_line)
            
        description = "\n".join(description_lines).strip()
        
        for tag_group, tag in tags:
            if tag_group == "tz":
                timezone = tag
                
        real_timezone = ZoneInfo(timezone)
                
        tags = [
            tag for tag in tags if tag[0] != "tz"
        ]
        
        maybe_image = raw_event.get("image", None)
        
        if maybe_image:
            extra_data["banner_image"] = f"https://cdn.discordapp.com/guild-events/{raw_event['id']}/{maybe_image}?size=2048"
            
        cancellations: list[str] = []
            
        if raw_event.get("guild_scheduled_event_exceptions", []):
            for exception in raw_event["guild_scheduled_event_exceptions"]:
                if not exception.get("is_canceled", None):
                    continue
                cancellations.append(
                    discord.utils.snowflake_time(int(exception["event_exception_id"])).astimezone(real_timezone).strftime("%Y-%m-%d")
                )
                
        interval: int = 0
        not_before: str | None = None
        not_after: str | None = None
        
        if raw_event.get("recurrence_rule", None):
            rule = raw_event["recurrence_rule"]
            
            if rule.get("start", None):
                not_before = datetime.datetime.fromisoformat(rule["start"]).astimezone(real_timezone).strftime("%Y-%m-%d")
                
            if rule.get("end", None):
                not_after = datetime.datetime.fromisoformat(rule["end"]).astimezone(real_timezone).strftime("%Y-%m-%d")
            
            try:
                # month handling sucks here but it's probs good enough
                interval = [365, 31, 7, 1][rule["frequency"]] * rule["interval"]
            except Exception as exception:
                # idk sorry lol
                print(f"Couldn't figure out how to handle this recurrence rule for '{name}' ({raw_event['id']}); {type(exception).__name__}: {exception}:\n{json.dumps(rule)}")
            
        event = Event(
            id="discord:{}".format(raw_event["id"]),
            host=host,
            name=name,
            description=description,
            tags=tags,
            timezone=timezone,
            scheduled_time=raw_event["scheduled_start_time"],
            interval=interval,
            not_before=not_before,
            not_after=not_after,
            cancellations=cancellations,
            extra_data=extra_data,
        )
        
        events.append(event)
        
    events.sort(key=lambda e: (e.utc_time.weekday(), e.utc_time.hour, e.utc_time.minute, e.id))
            
    with open(EVENTS_FILE, 'w', encoding='utf-8') as fp:
        fp.write("# yaml-language-server: $schema=../schema/template_events.schema.json\n\nevents:\n")
        
        weekday_names = [
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday"
        ]
        
        for group, items in itertools.groupby(events, key=lambda e: e.utc_time.weekday()):
            weekday = weekday_names[group]
            
            fp.write(f"  # {weekday}\n")
            
            for event in items:
                as_yaml = "  - " + textwrap.indent(event.to_yaml(), "    ")[4:]
                
                fp.write(f"{as_yaml}\n")
            
            fp.write("\n")

asyncio.run(main())
