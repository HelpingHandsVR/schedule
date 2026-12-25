# -*- coding: utf-8 -*-

"""
Types, dataclasses, etc.
"""

import dataclasses
import datetime
import typing
from zoneinfo import ZoneInfo

import discord


class EventLaneLanguageInfo(typing.TypedDict):
    abbreviation: str
    native_localization: str
    localized_name: dict[str, str]


class EventLaneWebhookInfo(typing.TypedDict):
    channel: str
    url: str
    message_id: typing.NotRequired[str]
    header: typing.NotRequired[str]


class EventLaneConfig(typing.TypedDict):
    webhook: EventLaneWebhookInfo
    channels: dict[str, int]
    languages: dict[str, EventLaneLanguageInfo]


class EventLaneRawEventSchedule(typing.TypedDict):
    timezone: str
    basis: str
    day: typing.Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    hour: int
    minute: int
    interval: typing.NotRequired[int]
    not_before: typing.NotRequired[str]
    not_after: typing.NotRequired[str]


class EventLaneRawEvent(typing.TypedDict):
    __line__: int
    id: str
    host: str
    name: str
    description: typing.NotRequired[str]
    tags: list[str]
    paused: typing.NotRequired[bool]
    schedule: EventLaneRawEventSchedule
    cancellations: typing.NotRequired[list[str]]
    extra_data: typing.NotRequired[dict[str, str]]


class EventLaneRawEvents(typing.TypedDict):
    events: list[EventLaneRawEvent]


@dataclasses.dataclass(frozen=True)
class EventLaneEvent:
    id: str
    defined_lane: str
    defined_line: int
    host: str
    name: str
    description: str | None
    tags: list[str]
    paused: bool
    basis: datetime.datetime
    timezone: str
    interval: int
    not_before: datetime.date | None
    not_after: datetime.date | None
    cancellations: list[datetime.date]
    extra_data: dict[str, str]

    def get_tag_group(self, tag_group: str) -> str | None:
        for tag in self.tags:
            group, content = tag.split(":")

            if group == tag_group:
                return content

    def next_occurrence_after(self, target: datetime.datetime) -> datetime.datetime | None:
        # If paused, no next occurrence
        if self.paused:
            return None
        
        # If event does not repeat, only return the single instance if it is in the future
        if self.interval < 1:
            if self.basis > target:
                return self.basis
            else:
                return None

        # Calculate the amount of days that have passed since the basis
        days_since_basis = (target - self.basis).days
        # Start search from floored interval from basis
        starting_day_offset = int(days_since_basis / self.interval) * self.interval
        needle = self.basis + datetime.timedelta(days=starting_day_offset)

        while needle < target or (needle.date() < self.not_before if self.not_before else False):
            needle += datetime.timedelta(days=self.interval)

            if self.not_after and needle.date() > self.not_after:
                return None

        if self.not_after and needle.date() > self.not_after:
            return None

        return needle
    
    def is_cancelled_at(self, dt: datetime.datetime) -> bool:
        for cancellation in self.cancellations:
            if dt.astimezone(ZoneInfo(self.timezone)).date() == cancellation:
                return True
            
        return False


@dataclasses.dataclass(frozen=True)
class EventLane:
    name: str
    meta: EventLaneConfig
    events: list[EventLaneEvent]
    webhook: discord.SyncWebhook | None
    webhook_info: EventLaneWebhookInfo | None
    webhook_message_ids: list[int]
