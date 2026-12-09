"""history.json remembers what was published, so topics never repeat and niches rotate."""
import datetime as dt
import json

import config
from src.niches import ORDER


def today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()


class History:
    def __init__(self, path=config.HISTORY_FILE):
        self.path = path
        self.data = json.loads(path.read_text()) if path.exists() else {"entries": []}

    @property
    def entries(self):
        return self.data["entries"]

    def done_today(self):
        return any(e["date"] == today() and e.get("long_id") for e in self.entries)

    def next_niche(self):
        last = {}
        for i, e in enumerate(self.entries):
            last[e["niche"]] = i
        return min(ORDER, key=lambda k: (last.get(k, -1), ORDER.index(k)))

    def recent_titles(self, niche=None):
        return [f"{e['topic']} ({e['niche']})" for e in self.entries
                if niche is None or e["niche"] == niche]

    def add(self, entry):
        self.entries.append({"date": today(), **entry})
        self.path.write_text(json.dumps(self.data, indent=1, ensure_ascii=False))
