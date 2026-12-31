"""
This module provides an interface for querying the NFL schedule from the ESPN API.
"""

from typing import Any, Optional, List

from datetime import datetime, tzinfo
from datetime import timedelta

import pytz

from src.logger import log
from src.parser import espn

# Date and Time formats
TIME_FORMAT      : str    = "%Y-%m-%d %H:%M:%S %Z%z"
DATE_FORMAT      : str    = "%Y-%m-%d"
ESPN_DATE_FORMAT : str    = "%Y%m%d"
TIME_ZONE        : tzinfo = pytz.timezone("US/Eastern")


def time_to_string(time : datetime) -> str:
    """
    Return the given datetime object as a time string formatted
    using the time format constant.
    """
    return time.astimezone(TIME_ZONE).strftime(TIME_FORMAT)


def date_to_string(date : datetime) -> str:
    """
    Return the given datetime object as a date string formatted
    using the date format constant.
    """
    return date.strftime(DATE_FORMAT)


def get_current_time() -> datetime:
    """
    Return the current time localized using the time zone constant.
    """
    current_time : datetime = datetime.now(TIME_ZONE)
    log.verbose("current time: " + time_to_string(current_time))
    return current_time


def get_current_date() -> datetime:
    """
    Return the current date localized using the time zone constant.
    """
    now          : datetime = datetime.now(TIME_ZONE)
    current_date : datetime = now.replace(hour=0, minute=0, second=0, microsecond=0)
    log.verbose("current date: " + date_to_string(current_date))
    return current_date


def get_tomorrow() -> datetime:
    """
    Return the tomorrow's date localized using the time zone constant.
    """
    tomorrow = get_current_date() + timedelta(days=1)
    log.verbose("tomorrow's date: " + date_to_string(tomorrow))
    return tomorrow


def get_morning() -> datetime:
    """
    Return a set time in the morning for the current date. International games kick off
    as early as 9:30 AM Eastern, so this must be earlier than that.
    """
    now     : datetime = datetime.now(TIME_ZONE)
    morning : datetime = now.replace(hour=7, minute=0, second=0, microsecond=0)
    return morning


def get_todays_games() -> Optional[List[str]]:
    """
    Return the list of games for today.
    """
    return get_games_for_date(get_current_date())


def get_games_for_date(date: datetime) -> Optional[List[str]]:
    """
    Return the list of ESPN game IDs for the provided date.
    """
    data : Optional[Any] = espn.get_scoreboard(date.strftime(ESPN_DATE_FORMAT))
    if data is None:
        return None

    try:
        games : List[str] = [str(event["id"]) for event in data.get("events", [])]
    except (KeyError, TypeError):
        return None

    log.verbose("Games on " + date_to_string(date) + ": " + str(games))
    return games


def utc_to_local(value : datetime) -> datetime:
    """
    Convert the UTC time to local time.
    """
    return value.astimezone(tz=TIME_ZONE)
