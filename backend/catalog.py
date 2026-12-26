"""The schemes, documents and states, read once from catalog.json."""

import json
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).with_name("catalog.json")


@lru_cache(maxsize=None)
def load():
    with PATH.open(encoding="utf-8") as file:
        return json.load(file)


def state_ids():
    return {state["id"] for state in load()["states"]}
