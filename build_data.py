"""Turn film_location_reference.csv into a compact data.json for the map.

Usage:  python build_data.py [path/to/film_location_reference.csv]
Output: data.json (next to this script)
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
src = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "film_location_reference.csv"
WIKI = "https://en.wikipedia.org/wiki/"

df = pd.read_csv(src, low_memory=False)
df = df.dropna(subset=["latitude", "longitude"])
df = df[df.latitude.between(-90, 90) & df.longitude.between(-180, 180)]
df["year"] = pd.to_numeric(df["year"], errors="coerce").fillna(0).astype(int)

# One id per film (title + year)
df["fid"] = df.groupby(["film_title", "year"]).ngroup()


def parse_genres(s):
    if not isinstance(s, str):
        return []
    return [g.strip(" '\"") for g in s.strip().strip("[]").split(",") if g.strip(" '\"")]


films_df = df.drop_duplicates("fid").sort_values("fid")
genre_list = sorted({g for s in films_df["genre_names"] for g in parse_genres(s)})
g_idx = {g: i for i, g in enumerate(genre_list)}
cat_list = sorted(df["category_label"].dropna().unique())
c_idx = {c: i for i, c in enumerate(cat_list)}


def short_wiki(u):
    if not isinstance(u, str):
        return ""
    return u[len(WIKI):] if u.startswith(WIKI) else u


films = [
    [r.film_title, int(r.year), [g_idx[g] for g in parse_genres(r.genre_names)], short_wiki(r.wikipedia)]
    for r in films_df.itertuples()
]

places = []
for _, g in df.groupby("location_slug"):
    f = g.iloc[0]
    places.append([
        f["location_name"],
        round(float(f["latitude"]), 5),
        round(float(f["longitude"]), 5),
        f["country"] if isinstance(f["country"], str) else "",
        c_idx.get(f["category_label"], 0),
        sorted(set(int(x) for x in g["fid"])),
    ])

# Merge neighbouring places that should read as one place. Only the main (most-filmed) US place of each
# name is used, so unrelated small places with the same name (other Brooklyns, Burbanks...) stay separate.
# Films are united, so a film shot in several of them is counted once.
MERGES = [
    ("Hollywood/Los Angeles", "Los Angeles", ["Hollywood", "Burbank"]),      # (new label, place whose coordinates are kept, places folded in)
    ("New York City", "New York City", ["Manhattan", "Brooklyn"]),
]


def main_us(name):
    c = [p for p in places if p[0] == name and p[3] == "United States"]
    return max(c, key=lambda p: len(p[5])) if c else None


for label, base, others in MERGES:
    keep = main_us(base)
    if keep is None:
        continue
    fids = set(keep[5])
    for nm in others:
        o = main_us(nm)
        if o is not None and o is not keep:
            fids |= set(o[5])
            places[:] = [p for p in places if p is not o]
    keep[0], keep[5] = label, sorted(fids)

# Shorter country names for display (done after the merges above, which look for "United States")
SHORT = {"United States": "US", "United Kingdom": "UK"}
for p in places:
    p[3] = SHORT.get(p[3], p[3])

out = HERE / "data.json"
out.write_text(json.dumps(
    {"genres": genre_list, "cats": cat_list, "films": films, "places": places},
    separators=(",", ":"), ensure_ascii=False,
), encoding="utf-8")
print(f"{len(films):,} films, {len(places):,} places -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
