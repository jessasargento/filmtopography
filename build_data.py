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

out = HERE / "data.json"
out.write_text(json.dumps(
    {"genres": genre_list, "cats": cat_list, "films": films, "places": places},
    separators=(",", ":"), ensure_ascii=False,
), encoding="utf-8")
print(f"{len(films):,} films, {len(places):,} places -> {out} ({out.stat().st_size / 1e6:.1f} MB)")
