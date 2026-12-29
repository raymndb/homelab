#!/usr/bin/env python3
"""Rebuild Spotify playlists in Navidrome from exported CSVs.

python3 import_playlists.py --user ray playlists/*.csv

Only songs already in the library can be added. The rest go to missing-<user>.csv.
Safe to run again after adding music: it fills in the gaps and keeps songs added by hand.
"""
import argparse
import csv
import getpass
import hashlib
import json
import os
import re
import secrets
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

# column names used by the common exporters, compared in lowercase
COLUMNS = {
    "title": ("track name", "title", "name"),
    "artist": ("artist name(s)", "artist name", "artist"),
    "album": ("album name", "album"),
    "isrc": ("isrc",),
    "ms": ("track duration (ms)", "duration (ms)"),
    "uri": ("track uri",),
}
# a live take or remix is a different song, so these have to agree
VERSIONS = {"live", "remix", "acoustic", "instrumental", "demo", "karaoke", "cover", "sped", "slowed"}
FEAT = re.compile(r"\s*[(\[]?\b(?:feat|ft|featuring)\b\.?.*$", re.I)
TAIL = re.compile(r"\s+-\s+.*$|\s*[(\[][^)\]]*[)\]]")


def norm(text):
    raw = " ".join((text or "").lower().split())
    text = unicodedata.normalize("NFKD", text or "").replace("&", " and ")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = re.sub(r"['’`]", "", text)
    return " ".join(re.sub(r"[\W_]+", " ", text).split()) or raw  # some names are all symbols


def base_title(title):
    """'Song - Remastered 2011' and 'Song (feat. X)' both become 'song'."""
    short = norm(TAIL.sub("", FEAT.sub("", title or "")))
    return short or norm(title)


def versions(title):
    extra = " ".join(TAIL.findall(title or ""))
    return set(norm(extra).split()) & VERSIONS


def same_artist(wanted, have):
    """True if one credit contains the other: 'A, B' and 'A' are the same act."""
    a, b = f" {norm(wanted)} ", f" {norm(have)} "
    if not a.strip() or not b.strip():
        return False
    # exportify writes a comma inside a name as "\,"
    first = f" {norm(re.split(r'(?<!\\)[,;]', wanted)[0])} "
    return a in b or b in a or (first.strip() != "" and first in b)


class Library:
    def __init__(self, songs):
        self.by_title, self.by_isrc = defaultdict(list), {}
        for song in songs:
            self.by_title[base_title(song.get("title"))].append(song)
            for code in song.get("isrc") or []:
                self.by_isrc.setdefault(code.upper(), song)

    def find(self, track):
        hit = self.by_isrc.get(track["isrc"].upper()) if track["isrc"] else None
        if hit:
            return hit
        found = [
            s for s in self.by_title.get(base_title(track["title"]), [])
            if same_artist(track["artist"], s.get("artist"))
            and versions(track["title"]) == versions(s.get("title"))
        ]

        def rank(s):
            gap = abs(s.get("duration", 0) - track["ms"] / 1000) if track["ms"] else 0
            return (norm(s.get("album")) != norm(track["album"]), gap)

        return min(found, key=rank, default=None)


class Navidrome:
    def __init__(self, server, user, password):
        self.url, self.user, self.password = server.rstrip("/"), user, password

    def call(self, method, **params):
        salt = secrets.token_hex(8)
        token = hashlib.md5((self.password + salt).encode()).hexdigest()  # the subsonic api's login
        params.update(u=self.user, t=token, s=salt, v="1.16.1", c="import-playlists", f="json")
        body = urllib.parse.urlencode(params, doseq=True).encode()
        with urllib.request.urlopen(f"{self.url}/rest/{method}", data=body, timeout=60) as r:
            reply = json.load(r)["subsonic-response"]
        if reply["status"] != "ok":
            raise RuntimeError(reply["error"]["message"])
        return reply

    def songs(self, page=500):
        out = []
        while True:
            got = self.call("search3", query="", songCount=page, songOffset=len(out),
                            artistCount=0, albumCount=0)["searchResult3"].get("song", [])
            out += got
            if len(got) < page:
                return out

    def playlist(self, name):
        """My playlist with this name. Other people's shared ones don't count."""
        for p in self.call("getPlaylists")["playlists"].get("playlist", []):
            if p["name"] == name and p.get("owner") == self.user:
                return p["id"]
        return None

    def entries(self, playlist_id):
        return [s["id"] for s in self.call("getPlaylist", id=playlist_id)["playlist"].get("entry", [])]


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = csv.DictReader(f)
        heads = {(h or "").strip().lower(): h for h in rows.fieldnames or []}
        cols = {k: next((heads[n] for n in names if n in heads), None) for k, names in COLUMNS.items()}
        if not cols["title"] or not cols["artist"]:
            raise ValueError("no title and artist columns")
        tracks = []
        for row in rows:
            track = {k: (row.get(c) or "").strip() if c else "" for k, c in cols.items()}
            track["ms"] = int(track["ms"]) if track["ms"].isdigit() else 0
            if track["title"] and not track["uri"].startswith("spotify:episode"):  # no podcasts
                tracks.append(track)
        return tracks


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", nargs="+", type=Path)
    ap.add_argument("--user", required=True, help="whose account gets the playlists")
    ap.add_argument("--server", default="http://localhost:4533")
    ap.add_argument("--name", help="playlist name, for a single CSV (default: the file name)")
    ap.add_argument("--dry-run", action="store_true", help="show the matches, change nothing")
    args = ap.parse_args()
    if args.name and len(args.csv) > 1:
        ap.error("--name only works with one CSV")

    password = os.environ.get("ND_PASSWORD") or getpass.getpass(f"Navidrome password for {args.user}: ")
    nd = Navidrome(args.server, args.user, password)
    missing, failed = [], False
    try:
        library = Library(nd.songs())
    except (RuntimeError, urllib.error.URLError) as e:
        sys.exit(f"can't read the library: {e}")

    for path in args.csv:
        name = args.name or path.stem.replace("_", " ").strip() or path.stem
        try:
            tracks = read_csv(path)
            ids = []
            for t in tracks:
                song = library.find(t)
                if song is None:
                    missing.append([name, t["title"], t["artist"], t["album"], t["isrc"]])
                elif song["id"] not in ids:
                    ids.append(song["id"])
            lost = sum(1 for m in missing if m[0] == name)
            print(f"{name}: {len(tracks) - lost} of {len(tracks)} songs in the library")
            if args.dry_run or not ids:
                continue
            old = nd.playlist(name)
            if old:
                ids += [i for i in nd.entries(old) if i not in ids]
                nd.call("createPlaylist", playlistId=old, songId=ids)  # replaces the song list
            else:
                nd.call("createPlaylist", name=name, songId=ids)
        except (OSError, ValueError, RuntimeError) as e:
            failed = True
            print(f"{path}: skipped, {e}", file=sys.stderr)

    if missing:
        out = Path(f"missing-{re.sub(r'[^A-Za-z0-9_.-]', '_', args.user)}.csv")
        with open(out, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["Playlist", "Track Name", "Artist Name(s)", "Album Name", "ISRC"], *missing])
        print(f"{len(missing)} missing, listed in {out}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
