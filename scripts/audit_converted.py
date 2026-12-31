"""Highlight and audit [CONV] or unverified imported components in the active model."""
__title__ = "RS Audit Converted [CONV]"

import bimcraft as bc


def _is_converted(comp):
    family = str(comp.get("family") or "")
    params = comp.get("params") or {}
    source = str(params.get("Import_Source") or "")
    if family.startswith("[CONV]"):
        return True
    if source.lower().startswith("converted"):
        return True
    return False


def _is_unverified(comp):
    params = comp.get("params") or {}
    if "Verified" in params:
        return params["Verified"] is False
    return _is_converted(comp)


def main(only_unverified: bool = True, mark_selected_verified: bool = False):
    """Find converted [CONV] objects so you can verify scale, origin, and materials.

    only_unverified: select only objects where Verified is False (or unset on [CONV])
    mark_selected_verified: mark currently selected [CONV] components as Verified = True
    """
    components = bc.query(category="component") or []

    if mark_selected_verified:
        selected = set(bc.selection() or [])
        targets = [c for c in components if c.get("id") in selected and _is_converted(c)]
        if not targets:
            return "No [CONV] components are currently selected."
        ids = [c["id"] for c in targets]
        with bc.batch():
            for cid in ids:
                bc.modify(id=cid, params={"Verified": True})
        bc.select(ids)
        print("Marked Verified=True on IDs:", ", ".join(str(i) for i in ids))
        return "Marked %d converted component(s) as Verified." % len(ids)

    flagged = []
    for comp in components:
        if not _is_converted(comp):
            continue
        if only_unverified and not _is_unverified(comp):
            continue
        flagged.append(comp)

    if not flagged:
        return "No unverified [CONV] components found." if only_unverified else "No [CONV] components found."

    ids = [c["id"] for c in flagged]
    bc.select(ids)

    print("ID       | Family                          | Verified | Import_Source     | Source_URL")
    print("-" * 100)
    for c in flagged:
        params = c.get("params") or {}
        print(
            "%-8s | %-31s | %-8s | %-17s | %s"
            % (
                c.get("id"),
                str(c.get("family") or "")[:31],
                str(params.get("Verified", "False")),
                str(params.get("Import_Source", ""))[:17],
                str(params.get("Source_URL", "")),
            )
        )

    return "Selected %d %s[CONV] component(s). Verify geometry/scale/origin before issuing drawings." % (
        len(ids),
        "unverified " if only_unverified else "",
    )
