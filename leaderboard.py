"""
leaderboard.py
Tiny local high-score board for Drone Defense. Stores the top N runs
(score, wave reached, kills, date) in a JSON file next to the project
so your best runs persist across sessions — no server, no account.
"""

import os
import json
import time

LEADERBOARD_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "leaderboard.json")
MAX_ENTRIES = 5


class Leaderboard:
    def __init__(self, path=LEADERBOARD_PATH, max_entries=MAX_ENTRIES):
        self.path = path
        self.max_entries = max_entries
        self.entries = self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return data
            except (json.JSONDecodeError, OSError):
                pass
        return []

    def _save(self):
        try:
            with open(self.path, "w") as f:
                json.dump(self.entries, f, indent=2)
        except OSError:
            pass  # non-fatal — game keeps running even if disk write fails

    def submit(self, score, wave, kills):
        """Add a run, keep only the top `max_entries` by score, persist to disk.
        Returns (rank, is_new_high_score) — rank is 1-indexed, or None if it
        didn't make the board."""
        entry = {
            "score": score,
            "wave": wave,
            "kills": kills,
            "date": time.strftime("%Y-%m-%d %H:%M"),
        }
        self.entries.append(entry)
        self.entries.sort(key=lambda e: e["score"], reverse=True)
        is_new_high_score = self.entries[0] is entry
        self.entries = self.entries[: self.max_entries]
        self._save()

        if entry in self.entries:
            rank = self.entries.index(entry) + 1
            return rank, is_new_high_score
        return None, False

    def top(self, n=None):
        return self.entries[: n or self.max_entries]

    def best_score(self):
        return self.entries[0]["score"] if self.entries else 0


