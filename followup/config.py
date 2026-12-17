"""Load config.toml into typed settings."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Sender:
    name: str
    company: str
    email: str


@dataclass(frozen=True)
class Product:
    description: str
    facts: tuple[str, ...]
    call_to_action: str
    link: str


@dataclass(frozen=True)
class Rules:
    follow_up_statuses: tuple[str, ...]
    stop_statuses: tuple[str, ...]
    wait_days: tuple[int, ...]
    max_followups: int


@dataclass(frozen=True)
class AISettings:
    tone: str
    max_words: int


@dataclass(frozen=True)
class Config:
    sender: Sender
    product: Product
    rules: Rules
    ai: AISettings


def _lower(items: list[str]) -> tuple[str, ...]:
    return tuple(s.strip().lower() for s in items)


def parse_config(data: dict) -> Config:
    s, p, r, a = data["sender"], data["product"], data["rules"], data.get("ai", {})
    rules = Rules(
        follow_up_statuses=_lower(r["follow_up_statuses"]),
        stop_statuses=_lower(r.get("stop_statuses", [])),
        wait_days=tuple(int(d) for d in r["wait_days"]),
        max_followups=int(r["max_followups"]),
    )
    if len(rules.wait_days) < rules.max_followups:
        raise ValueError("rules.wait_days needs one value per follow-up (max_followups)")
    if any(d < 0 for d in rules.wait_days):
        raise ValueError("rules.wait_days must not be negative")
    return Config(
        sender=Sender(name=s["name"], company=s["company"], email=s["email"]),
        product=Product(
            description=p["description"].strip(),
            facts=tuple(p.get("facts", [])),
            call_to_action=p["call_to_action"],
            link=p.get("link", ""),
        ),
        rules=rules,
        ai=AISettings(tone=a.get("tone", "friendly and concise"), max_words=int(a.get("max_words", 120))),
    )


def load_config(path: Path) -> Config:
    with path.open("rb") as f:
        return parse_config(tomllib.load(f))
