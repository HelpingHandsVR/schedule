# -*- coding: utf-8 -*-

"""
Rafael's website updater, technically not a format, but allows us to keep that site up to date
"""

import datetime
import os
import typing

import requests
from definitions import EventLane


class RafaelEvent(typing.TypedDict):
    externalId: str
    title: str
    titleJa: typing.NotRequired[str]
    titleEn: typing.NotRequired[str]
    titleKo: typing.NotRequired[str]
    organizer: str
    organizerJa: typing.NotRequired[str]
    organizerEn: typing.NotRequired[str]
    organizerKo: typing.NotRequired[str]
    language: str  # e.g. 'JSL'
    level: str
    deafOnly: bool
    voiceOffOk: bool
    joinMethod: str
    joinMethodJa: typing.NotRequired[str]
    joinMethodEn: typing.NotRequired[str]
    joinMethodKo: typing.NotRequired[str]
    description: str
    descriptionJa: typing.NotRequired[str]
    descriptionEn: typing.NotRequired[str]
    descriptionKo: typing.NotRequired[str]
    scheduleType: str
    eventDate: str
    weekdays: list[int]
    startTime: str  # e.g. 20:00
    endTime: str  # e.g. 21:00
    timezone: typing.NotRequired[str]
    discordUrl: typing.NotRequired[str]
    imageUrl: typing.NotRequired[str]
    isOff: typing.NotRequired[bool]
    offDates: list[str]


LANGUAGE_MAPPING = {
    "jsl": "JSL",
    "asl": "ASL",
    "bsl": "BSL",
    "ksl": "KSL",
    "lsf": "LSF",
    "dgs": "DGS",
    "auslan": "Auslan",
    "is": "IS",
}


def send_rafael(event_lanes: list[EventLane]) -> dict[str, list[RafaelEvent]]:
    events: list[RafaelEvent] = []
    now = datetime.datetime.now(datetime.UTC)

    # Calculate for each event lane, as it changes how we calculate what counts as 'today'
    for event_lane in event_lanes:
        for event in event_lane.events:
            if not event.get_tag_group("language") in LANGUAGE_MAPPING:
                continue
            
            next_occurrence = event.next_occurrence_after(now)
            
            if next_occurrence is None:
                continue
            
            dto: RafaelEvent = {
                "externalId": event.id,
                "title": event.name,
                "organizer": f"Helping Hands ({event.host})",
                "language": LANGUAGE_MAPPING.get(event.get_tag_group("language") or "asl", "ASL"),
                "level": ("beginner_ok" if event.get_tag_group("audience") == "beginner" else "all"),
                "deafOnly": False,
                "voiceOffOk": True,
                "joinMethod": "Group Invite",
                "description": event.description or "Join the Discord for more information",
                "scheduleType": "weekly",
                "eventDate": next_occurrence.strftime("%Y-%m-%d"),
                "weekdays": [
                    (next_occurrence.weekday() + 8) % 7
                ],
                "startTime": next_occurrence.strftime("%H:%M"),
                "endTime": (next_occurrence + datetime.timedelta(hours=1)).strftime("%H:%M"),
                "timezone": event.timezone,
                "discordUrl": "https://discord.gg/helpinghands",
                "isOff": event.is_cancelled_at(next_occurrence),
                "offDates": [
                    datetime.datetime.fromisoformat(cancellation).strftime("%Y-%m-%d")
                    for cancellation in
                    event.extra_data.get("cancellations", [])
                ]
            }
            
            if "banner_image" in event.extra_data:
                dto["imageUrl"] = event.extra_data["banner_image"]
            
            events.append(dto)
    
    api_root = os.getenv("RAFAEL_API_ROOT")
    source_id = os.getenv("RAFAEL_SOURCE_ID")
    token = os.getenv("RAFAEL_BEARER_TOKEN")
    
    output = {"events": events}
            
    if token:
        response = requests.post(
            f"{api_root}/sources/{source_id}/sync",
            headers={
              "Authorization": f"Bearer {token}"
            },
            json={
                "events": events
            },
            timeout=10
        )
        
        output["response_code"] = response.status_code
        output["response"] = response.json()

    return output
