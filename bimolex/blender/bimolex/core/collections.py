"""Collection hierarchy helpers for imported BIMCraft projects."""

import re

import bpy


def sanitize_name(text):
    cleaned = re.sub(r"[^a-zA-Z0-9 _-]+", "_", str(text or "")).strip(" _")
    return cleaned or "Project"


def ensure_collection(name, parent=None, props=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target_parent = parent if parent is not None else bpy.context.scene.collection
        target_parent.children.link(col)
    elif parent is not None and col.name not in parent.children:
        try:
            parent.children.link(col)
        except Exception:
            pass
    if props:
        for k, v in props.items():
            col[k] = v
    return col


def remove_collection_tree(col, remove_objects=True):
    """Remove a collection, its child collections, and optionally all objects inside."""
    if col is None:
        return 0
    removed = 0
    for child in list(col.children):
        removed += remove_collection_tree(child, remove_objects=remove_objects)
    if remove_objects:
        for obj in list(col.objects):
            try:
                bpy.data.objects.remove(obj, do_unlink=True)
                removed += 1
            except Exception:
                pass
    try:
        bpy.data.collections.remove(col)
    except Exception:
        pass
    return removed


def move_object_to_collection(obj, target_col):
    """Ensure obj belongs exclusively to target_col."""
    if target_col.name not in [c.name for c in obj.users_collection]:
        target_col.objects.link(obj)
    for col in list(obj.users_collection):
        if col != target_col:
            col.objects.unlink(obj)


def collection_chain(obj):
    """Return every collection containing obj and their ancestor collections."""
    out = []
    seen = set()
    stack = list(obj.users_collection)
    while stack:
        c = stack.pop()
        if c.name in seen:
            continue
        seen.add(c.name)
        out.append(c)
        for parent in bpy.data.collections:
            if c.name in parent.children and parent.name not in seen:
                stack.append(parent)
    return out


def setup_project_collections(project_name, levels):
    """Create/reuse Bimolex_<Project>, per-story collections, Roof_Tiles, and Site."""
    root_name = "Bimolex_" + sanitize_name(project_name)
    root = ensure_collection(root_name, props={
        "bmx_type": "building",
        "bmx_project": str(project_name),
    })

    story_colls = {}
    for idx, lv in enumerate(levels):
        sname = "%02d_%s" % (idx, sanitize_name(lv["name"]))
        scol = ensure_collection(sname, parent=root, props={
            "bmx_type": "story",
            "bmx_story_index": int(idx),
            "bmx_story_name": str(lv["name"]),
            "bmx_level_guid": str(lv["guid"]),
        })
        story_colls[lv["guid"]] = scol

    roof_tiles = ensure_collection("Roof_Tiles", parent=root, props={
        "bmx_type": "roof_tiles",
    })
    site = ensure_collection("Site", parent=root, props={
        "bmx_type": "site",
    })
    return {
        "root": root,
        "stories": story_colls,
        "roof_tiles": roof_tiles,
        "site": site,
    }
