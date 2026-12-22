#!/usr/bin/env python3
"""Writes groups.json, the pack's download groups, so a player fetches the map being played and not the whole pack,
and listing.json, what a game lists of a map whose document it has not fetched. The groups:

    <map id>        a converted map's document and its world (maps/<id>.json, maps/world/<pack>/)
    <map id>-art    the library sets and models that world draws, from maps/world/.stores/
    stores          all of maps/world/.stores/

    tools/build_groups.py            # rewrite
    tools/build_groups.py --check    # exit 1 if stale

gs-cloud's publisher reads groups.json at the source root and writes each file's groups into the manifest. What no group names
(provides.json, cfg/, the small maps with no world) every client gets when it joins. Playlot asks for a map's own group when that
map is loaded, and for its `-art` only when the map's store slices cannot be had (docs/building.md#the-converted-worlds-art):
the slices are the same art, compressed for the GPU.

listing.json is `{<map id>: {author, tier, source_map}}` for the maps of a group: the name and kind are in provides.json, and
these three (who made it, and the Source map `pg_map gm_fork` knows it by) are only in the document otherwise.
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORES = "maps/world/.stores/"


def worlds(root=ROOT):
    """`[(map id, world folder)]` of the documents that name a world pack, by id."""
    out = []
    for path in sorted(glob.glob(os.path.join(root, "maps", "*.json"))):
        with open(path) as f:
            doc = json.load(f)
        world = doc.get("world") or {}
        if world.get("pack"):
            out.append((os.path.basename(path)[:-len(".json")], "maps/world/" + world["pack"]))
    return out


def art_dirs(root, map_id, world):
    """The store folders, each ending in "/", of the sets and models the world's licence names and this tree holds."""
    with open(os.path.join(root, world, map_id + ".json")) as f:
        licence = json.load(f).get("licence", {})
    dirs = set()
    if licence.get("pbr_store"):
        store = os.path.normpath(os.path.join(world, licence["pbr_store"]))
        for t in licence.get("textures", []):
            if t.get("kind") == "pbr":
                dirs.add("%s/%s/%s/" % (store, os.path.basename(t["file"]), t.get("tier", "1k")))
    if licence.get("model_store"):
        store = os.path.normpath(os.path.join(world, licence["model_store"]))
        for m in licence.get("model_stand_ins", []):
            if m.get("store_file"):
                dirs.add("%s/%s/" % (store, os.path.dirname(m["store_file"])))
    # A pattern that matches nothing is refused at publish.
    return sorted(d for d in dirs if os.path.isdir(os.path.join(root, d)))


def build(root=ROOT):
    groups = {}
    for map_id, world in worlds(root):
        groups[map_id] = ["maps/%s.json" % map_id, world + "/"]
        art = art_dirs(root, map_id, world)
        if art:
            groups[map_id + "-art"] = art
    if os.path.isdir(os.path.join(root, STORES)):
        groups["stores"] = [STORES]
    return groups


def listing(root=ROOT):
    out = {}
    for map_id, _world in worlds(root):
        with open(os.path.join(root, "maps", map_id + ".json")) as f:
            doc = json.load(f)
        out[map_id] = {
            "author": doc.get("author", ""),
            "tier": doc.get("tier", 1),
            "source_map": (doc.get("source_frame") or {}).get("map", ""),
        }
    return out


def main(argv):
    stale = 0
    for name, value in (("groups.json", build()), ("listing.json", listing())):
        path = os.path.join(ROOT, name)
        want = json.dumps(value, indent=1, ensure_ascii=False) + "\n"
        if "--check" in argv:
            have = open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
            if have != want:
                print("build_groups: %s is stale; run tools/build_groups.py" % name)
                stale = 1
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(want)
        print("%s: %d entries" % (name, len(value)))
    return stale


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
