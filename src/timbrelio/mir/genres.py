"""Map FMA sub-genre tags in Nick's tracks.json to the 8 FMA Small top-level genres.

tracks.json stores each track's genre tags, mostly sub-genres (e.g. "Rap",
"Dubstep"), not FMA's `genre_top`. FMA Small contains only tracks whose tags
all share one root, so each sub-genre maps to one of the 8 roots. The mapping
below follows the FMA genre hierarchy; for every tag that also co-occurs with
an explicit top-level tag in this data, the mapping agrees with the majority
co-occurring root (checked in `check_mapping`).
"""
import collections

TOP = ["Electronic", "Experimental", "Folk", "Hip-Hop",
       "Instrumental", "International", "Pop", "Rock"]

_GROUPS = {
    "Electronic": ["Ambient Electronic", "Bigbeat", "Breakcore - Hard", "Chill-out",
                   "Chip Music", "Chiptune", "Dance", "Downtempo", "Drum & Bass",
                   "Dubstep", "Glitch", "House", "IDM", "Jungle", "Minimal Electronic",
                   "Skweee", "Techno", "Trip-Hop"],
    "Experimental": ["Audio Collage", "Avant-Garde", "Drone", "Electroacoustic",
                     "Field Recordings", "Improv", "Minimalism", "Musique Concrete",
                     "Noise", "Novelty", "Sound Art", "Sound Collage", "Sound Poetry",
                     "Unclassifiable"],
    "Folk": ["British Folk", "Freak-Folk", "Free-Folk", "Psych-Folk", "Singer-Songwriter"],
    "Hip-Hop": ["Abstract Hip-Hop", "Alternative Hip-Hop", "Breakbeat", "Hip-Hop Beats",
                "Nerdcore", "Rap"],
    "Instrumental": ["Ambient", "New Age", "Soundtrack"],
    "International": ["African", "Afrobeat", "Asia-Far East", "Balkan", "Brazilian", "Celtic",
                      "Cumbia", "Europe", "Flamenco", "French", "Indian", "Klezmer", "Latin",
                      "Latin America", "Middle East", "North African", "Polka",
                      "Reggae - Dancehall", "Reggae - Dub", "Romany (Gypsy)", "Salsa",
                      "South Indian Traditional", "Spanish", "Tango", "Turkish"],
    "Pop": ["Experimental Pop", "Synth Pop"],
    "Rock": ["Black-Metal", "Death-Metal", "Electro-Punk", "Garage", "Goth", "Grindcore",
             "Hardcore", "Indie-Rock", "Industrial", "Krautrock", "Lo-Fi", "Loud-Rock",
             "Metal", "New Wave", "No Wave", "Noise-Rock", "Post-Punk", "Post-Rock",
             "Power-Pop", "Progressive", "Psych-Rock", "Punk", "Rock Opera", "Shoegaze",
             "Sludge", "Space-Rock", "Surf", "Thrash"],
}
# Cross-cutting tags that do not identify a root on their own.
NEUTRAL = {"Christmas", "Holiday", "Kid-Friendly", "Compilation"}

PARENT = {t: t for t in TOP}
for root, tags in _GROUPS.items():
    for tag in tags:
        PARENT[tag] = root


def top_genre(tags):
    """Return the single top-level genre for a track's tags, or None if unresolved."""
    roots = {PARENT[t] for t in tags if t in PARENT}
    return roots.pop() if len(roots) == 1 else None


def check_mapping(records):
    """Return tags whose majority co-occurring explicit top-level tag disagrees with PARENT."""
    co = collections.defaultdict(collections.Counter)
    for r in records:
        explicit = [g for g in r["genres"] if g in TOP]
        for g in r["genres"]:
            if g not in TOP:
                co[g].update(explicit)
    return {g: c.most_common(1)[0] for g, c in co.items()
            if c and PARENT.get(g) != c.most_common(1)[0][0]}
