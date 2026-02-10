#!/usr/bin/env python3
"""
Example: reconstruct a minimal roster XML from STC lean JSON.

This is a minimal example that does not resolve IDs against .cat files.
If you have a mapping from ID -> display name, pass a JSON file via --name-map.
"""

from __future__ import annotations

import argparse
import json
import uuid
import xml.etree.ElementTree as ET


def _make_element(tag: str, **attrs) -> ET.Element:
    el = ET.Element(tag)
    for key, value in attrs.items():
        if value is None:
            continue
        el.set(key, str(value))
    return el


def _name_for_id(name_map: dict, entry_id: str) -> str:
    return name_map.get(entry_id) or entry_id


def _append_selection(parent: ET.Element, entry_id: str, name: str, count: int, sel_type: str) -> ET.Element:
    sel = _make_element(
        "selection",
        id=entry_id,
        name=name,
        entryId=entry_id,
        number=count,
        type=sel_type,
    )
    parent.append(sel)
    return sel


def _append_model(selections_el: ET.Element, model: dict, name_map: dict) -> None:
    model_id = model.get("id", "")
    model_name = _name_for_id(name_map, model_id)
    model_sel = _append_selection(
        selections_el,
        entry_id=model_id,
        name=model_name,
        count=int(model.get("count", 1)),
        sel_type="model",
    )
    model_selections = _make_element("selections")
    model_sel.append(model_selections)

    for weapon in model.get("weapons", []):
        weapon_id = weapon.get("id", "")
        weapon_name = _name_for_id(name_map, weapon_id)
        _append_selection(
            model_selections,
            entry_id=weapon_id,
            name=weapon_name,
            count=int(weapon.get("count", 1)),
            sel_type="weapon",
        )

    enhancement = model.get("enhancement", {})
    enhancement_id = enhancement.get("id", "")
    if enhancement_id and enhancement_id != "none":
        enhancement_name = _name_for_id(name_map, enhancement_id)
        _append_selection(
            model_selections,
            entry_id=enhancement_id,
            name=enhancement_name,
            count=1,
            sel_type="upgrade",
        )


def _append_unit(selections_el: ET.Element, unit: dict, name_map: dict) -> None:
    unit_id = unit.get("id", "")
    unit_name = _name_for_id(name_map, unit_id)
    unit_sel = _append_selection(
        selections_el,
        entry_id=unit_id,
        name=unit_name,
        count=int(unit.get("count", 1)),
        sel_type="unit",
    )
    unit_selections = _make_element("selections")
    unit_sel.append(unit_selections)
    for model in unit.get("models", []):
        _append_model(unit_selections, model, name_map)


def _append_detachment(selections_el: ET.Element, detachment: dict, name_map: dict) -> None:
    detachment_id = detachment.get("id", "")
    if not detachment_id or detachment_id == "none":
        return

    detachment_sel = _append_selection(
        selections_el,
        entry_id="detachment",
        name="Detachment",
        count=1,
        sel_type="upgrade",
    )
    detachment_selections = _make_element("selections")
    detachment_sel.append(detachment_selections)

    detachment_name = _name_for_id(name_map, detachment_id)
    _append_selection(
        detachment_selections,
        entry_id=detachment_id,
        name=detachment_name,
        count=1,
        sel_type="upgrade",
    )


def reconstruct_roster(lean_path: str, name_map_path: str | None) -> ET.ElementTree:
    with open(lean_path, "r", encoding="utf-8") as handle:
        lean = json.load(handle)

    name_map = {}
    if name_map_path:
        with open(name_map_path, "r", encoding="utf-8") as handle:
            name_map = json.load(handle)

    roster_id = str(uuid.uuid4())
    roster_name = _name_for_id(name_map, "Roster")

    roster = _make_element(
        "roster",
        id=roster_id,
        name=roster_name,
        points=lean.get("cost", 0),
        gameSystemId="game-system-id",
        gameSystemName="game-system",
        gameSystemRevision="1.0",
        battleScribeVersion="2.03",
        catalogue="catalogue-id",
    )

    forces_el = _make_element("forces")
    roster.append(forces_el)

    force_el = _make_element(
        "force",
        id=str(uuid.uuid4()),
        name="Main Force",
        catalogueId="catalogue-id",
        catalogueName="catalogue-name",
        catalogueRevision="1.0",
    )
    forces_el.append(force_el)

    selections_el = _make_element("selections")
    force_el.append(selections_el)

    _append_detachment(selections_el, lean.get("detachment", {}), name_map)

    for item in lean.get("forces", []):
        if "models" in item:
            _append_unit(selections_el, item, name_map)
        else:
            _append_model(selections_el, item, name_map)

    cost_limits_el = _make_element("costLimits")
    roster.append(cost_limits_el)
    cost_limits_el.append(
        _make_element("costLimit", id="pts", name="pts", value=lean.get("costLimit", 0))
    )

    return ET.ElementTree(roster)


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconstruct a minimal .ros XML from STC lean JSON.")
    parser.add_argument("input_json", help="Path to lean list JSON.")
    parser.add_argument("output_xml", help="Path to write .ros XML.")
    parser.add_argument("--name-map", help="Optional JSON mapping from id -> display name.")
    args = parser.parse_args()

    tree = reconstruct_roster(args.input_json, args.name_map)
    tree.write(args.output_xml, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    main()
