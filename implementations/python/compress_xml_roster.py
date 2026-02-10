#!/usr/bin/env python3
"""
Example: compress a roster XML into the STC lean format.

Assumptions / limits (example only):
- Input is a roster XML (no namespaces).
- Selection @type values include "unit", "model", "weapon", "upgrade".
- Detachment is inferred by a selection whose name includes "Detachment".
- Enhancements are inferred by a selection whose name includes "Enhancement".
"""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET


def _strip_tag(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _iter_children(element: ET.Element, tag: str):
    for child in element:
        if _strip_tag(child.tag) == tag:
            yield child


def _find_first_child(element: ET.Element, tag: str) -> ET.Element | None:
    for child in _iter_children(element, tag):
        return child
    return None


def _iter_selections(parent: ET.Element):
    for selections_el in _iter_children(parent, "selections"):
        for sel in _iter_children(selections_el, "selection"):
            yield sel


def _get_int_attr(el: ET.Element, name: str, default: int = 0) -> int:
    value = el.get(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _selection_id(sel: ET.Element) -> str:
    return sel.get("entryId") or sel.get("id") or ""


def _selection_name(sel: ET.Element) -> str:
    return sel.get("name") or ""


def _selection_type(sel: ET.Element) -> str:
    return (sel.get("type") or "").lower()


def _is_model(sel: ET.Element) -> bool:
    return _selection_type(sel) == "model"


def _is_unit(sel: ET.Element) -> bool:
    return _selection_type(sel) == "unit"


def _is_weapon(sel: ET.Element) -> bool:
    sel_type = _selection_type(sel)
    if sel_type == "weapon":
        return True
    name = _selection_name(sel).lower()
    return "weapon" in name


def _is_enhancement(sel: ET.Element) -> bool:
    name = _selection_name(sel).lower()
    return "enhancement" in name


def _find_detachment_id(root: ET.Element) -> str:
    forces_el = _find_first_child(root, "forces")
    if forces_el is None:
        return ""
    for force in _iter_children(forces_el, "force"):
        for sel in _iter_selections(force):
            if "detachment" in _selection_name(sel).lower():
                for sub_sel in _iter_selections(sel):
                    return _selection_id(sub_sel)
                return _selection_id(sel)
    return ""


def _build_model(sel: ET.Element) -> dict:
    model_id = _selection_id(sel)
    count = _get_int_attr(sel, "number", 1)
    weapons = []
    enhancement_id = "none"

    for child in _iter_selections(sel):
        if _is_enhancement(child):
            enhancement_id = _selection_id(child) or enhancement_id
            continue
        if _is_weapon(child) or _selection_type(child) == "upgrade":
            weapons.append(
                {
                    "id": _selection_id(child),
                    "count": _get_int_attr(child, "number", 1),
                }
            )

    return {
        "id": model_id,
        "count": count,
        "weapons": weapons,
        "enhancement": {"id": enhancement_id},
    }


def _build_unit(sel: ET.Element) -> dict:
    unit_id = _selection_id(sel)
    count = _get_int_attr(sel, "number", 1)
    models = []

    for child in _iter_selections(sel):
        if _is_model(child):
            models.append(_build_model(child))

    return {
        "id": unit_id,
        "count": count,
        "models": models,
    }


def _cost_limit(root: ET.Element) -> int:
    cost_limits = _find_first_child(root, "costLimits")
    if cost_limits is not None:
        for cost_limit in _iter_children(cost_limits, "costLimit"):
            value = cost_limit.get("value")
            if value:
                try:
                    return int(value)
                except ValueError:
                    pass
    return _get_int_attr(root, "pointsLimit", 0)


def _cost_total(root: ET.Element) -> int:
    return _get_int_attr(root, "points", 0)


def compress_roster(xml_path: str, detachment_id: str | None = None) -> dict:
    tree = ET.parse(xml_path)
    root = tree.getroot()

    detachment = detachment_id if detachment_id is not None else _find_detachment_id(root)

    forces = []
    forces_el = _find_first_child(root, "forces")
    if forces_el is not None:
        for force in _iter_children(forces_el, "force"):
            for sel in _iter_selections(force):
                if _is_unit(sel):
                    forces.append(_build_unit(sel))
                elif _is_model(sel):
                    forces.append(_build_model(sel))
                else:
                    # If it contains models, treat it as a unit for lean output.
                    has_models = any(_is_model(child) for child in _iter_selections(sel))
                    if has_models:
                        forces.append(_build_unit(sel))

    return {
        "costLimit": _cost_limit(root),
        "cost": _cost_total(root),
        "detachment": {"id": detachment or "none"},
        "forces": forces,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Compress roster XML into STC lean list JSON.")
    parser.add_argument("input_xml", help="Path to roster XML.")
    parser.add_argument("output_json", help="Path to write lean list JSON.")
    parser.add_argument("--detachment-id", help="Override detachment id.")
    args = parser.parse_args()

    lean_list = compress_roster(args.input_xml, detachment_id=args.detachment_id)
    with open(args.output_json, "w", encoding="utf-8") as handle:
        json.dump(lean_list, handle, indent=2)


if __name__ == "__main__":
    main()
