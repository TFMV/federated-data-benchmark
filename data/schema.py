from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class User:
    id: int
    country: str
    signup_date: datetime


@dataclass
class Order:
    id: int
    user_id: int
    amount: float
    created_at: datetime


@dataclass
class Event:
    id: int
    user_id: int
    event_type: str
    timestamp: datetime