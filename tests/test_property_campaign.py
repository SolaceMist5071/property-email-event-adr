import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from src.property_campaign import event_status


def test_open_event_wins_for_the_campaign_view():
    events = [{"status": "delivered"}, {"type": "open"}]
    assert event_status(events) == "opened"


def test_bounce_is_visible_when_no_open_exists():
    assert event_status([{"event": "bounce"}]) == "bounced"
