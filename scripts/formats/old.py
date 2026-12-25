# -*- coding: utf-8 -*-

"""
'Old' format - like vrsl.withdevon.xyz's format
"""

import datetime
from zoneinfo import ZoneInfo

from definitions import EventLane

OLD_DISPLAY_TIMEZONES = [
    {"alpha2": "US", "alpha3": "USA", "territory": "United States", "iana": "America/Los_Angeles"},
    {"alpha2": "US", "alpha3": "USA", "territory": "United States", "iana": "America/Chicago"},
    {"alpha2": "US", "alpha3": "USA", "territory": "United States", "iana": "America/New_York"},
    {"alpha2": "GB", "alpha3": "GBR", "territory": "United Kingdom", "iana": "Europe/London"},
    {"alpha2": "FR", "alpha3": "FRA", "territory": "France", "iana": "Europe/Paris"},
    {"alpha2": "RU", "alpha3": "RUS", "territory": "Russia", "iana": "Europe/Moscow"},
    {"alpha2": "AU", "alpha3": "AUS", "territory": "Australia", "iana": "Australia/Perth"},
    {"alpha2": "KR", "alpha3": "KOR", "territory": "Republic of Korea", "iana": "Asia/Seoul"},
]

for OLD_TZ in OLD_DISPLAY_TIMEZONES:
    OLD_TZ["tz"] = ZoneInfo(OLD_TZ["iana"])


def generate_old_format(event_lanes: list[EventLane]) -> dict:
    now = datetime.datetime.now(datetime.UTC)
    manifest = []

    for event_lane in event_lanes:
        for event in event_lane.events:
            next_occurrence = event.next_occurrence_after(now)

            if next_occurrence is None:
                continue
            
            if event.is_cancelled_at(next_occurrence):
                continue

            manifest.append({
                "id": event.id,
                "language": event_lane.meta['languages'][event.get_tag_group('language') or 'asl']['abbreviation'],
                "event_name": event.name,
                "presenter": event.host,
                "location": "unknown",
                "timestamp": str(int(next_occurrence.timestamp() * 1000)),
                "time_until": str(int((next_occurrence - now).total_seconds() * 1000)),
                "root_timezone": event.timezone,
                "timezones": [
                    {
                        "iana": display_tz['iana'],
                        "alpha2": display_tz['alpha2'],
                        "alpha3": display_tz['alpha3'],
                        "territory": display_tz['territory'],
                        "text": f"{next_occurrence.astimezone(display_tz['tz']).strftime('%A %I:%M %p')} {next_occurrence.astimezone(display_tz['tz']).tzname()}"
                    }
                    for display_tz in OLD_DISPLAY_TIMEZONES
                ]
            })

    manifest.sort(key=lambda event: int(event['time_until']))

    return manifest
