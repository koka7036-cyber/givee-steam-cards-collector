import asyncio
from dataclasses import dataclass

from givee_collector.discovery import EventCandidate, GiveeDiscovery
from givee_collector.givee_client import GiveeEvent


@dataclass
class FakePage:
    url: str


class FakeClient:
    def __init__(self, events, failures=None, urls=None):
        self.events = events
        self.failures = failures or {}
        self.urls = urls or {}

    async def list_events(self):
        return self.events

    async def open_event(self, event):
        if event.event_id in self.failures:
            raise self.failures[event.event_id]
        return FakePage(self.urls.get(event.event_id, event.url))


def test_discovery_deduplicates_and_marks_available_events():
    event = GiveeEvent("101", "https://givee.club/en/event/101", "One")
    client = FakeClient([event, event])

    candidates = asyncio.run(GiveeDiscovery(client).discover())

    assert candidates == [EventCandidate(event=event, status="AVAILABLE")]


def test_discovery_marks_inaccessible_event():
    event = GiveeEvent("102", "https://givee.club/en/event/102", "Two")
    client = FakeClient([event], failures={"102": TimeoutError("timeout")})

    candidates = asyncio.run(GiveeDiscovery(client).discover())

    assert candidates[0].status == "INACCESSIBLE"
    assert candidates[0].reason == "TimeoutError"


def test_discovery_marks_invalid_event_url():
    event = GiveeEvent("103", "https://givee.club/en/event/103", "Three")
    client = FakeClient(
        [event],
        urls={"103": "https://givee.club/en/account"},
    )

    candidates = asyncio.run(GiveeDiscovery(client).discover())

    assert candidates[0].status == "INVALID"
    assert candidates[0].reason == "unexpected_event_url"
