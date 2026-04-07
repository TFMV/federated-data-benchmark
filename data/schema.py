from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class User:
    id: int
    country: str
    signup_date: datetime
    plan: str              # free, pro, enterprise
    age: Optional[int]


@dataclass
class Order:
    id: int
    user_id: int
    amount: float
    created_at: datetime
    status: str            # completed, refunded, pending
    payment_method: str    # card, paypal, crypto


@dataclass
class Event:
    id: int
    user_id: int
    event_type: str
    timestamp: datetime

    # NEW — columnar workload drivers
    device: str            # mobile, desktop, tablet
    os: str                # ios, android, windows, mac
    browser: str           # chrome, safari, firefox

    session_id: str        # precomputed or synthetic
    duration_ms: int       # per-event duration proxy

    page: Optional[str]    # for web events
    referrer: Optional[str]

    # numeric features (important for Arrow)
    scroll_depth: Optional[float]
    interaction_count: int
