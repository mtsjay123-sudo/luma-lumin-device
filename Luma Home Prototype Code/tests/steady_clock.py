"""A Luma whose day starts at nine in the morning, whatever hour the tests run at.

Tests about alarms and reminders written on Dec 8 read the real clock, so "remind me at 5" was "at 5 PM" by day and
"tomorrow at 5 PM" once five had gone by: six to nine of them failed every evening and passed every morning. The
clock still moves (a question still runs out of time): it starts at 9:00 AM on a fixed Tuesday and runs on from there.
"""
import time
from datetime import datetime

from luma.agent.runtime import Agent


def morning_luma(store, hour=9, **more):
    """An Agent on this store whose clock read 9:00 AM, Tuesday December 8 2026, when it was made."""
    zone = Agent(store=store, use_model=False).zone
    ahead = datetime(2026, 12, 8, hour, 0, tzinfo=zone).timestamp() - time.time()
    return Agent(store=store, use_model=False, now=lambda: time.time() + ahead, **more)
