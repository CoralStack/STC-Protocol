#!/usr/bin/env python3
"""
Example: reconstruct a minimal roster XML from STC lean JSON.

This is a minimal example that does not resolve IDs against .cat files.
If you have a mapping from ID -> display name, pass a JSON file via --name-map.
When present, entryGroupId and entryLinkId are emitted on selections.
Selection type is preserved when provided in the lean input.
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


def _append_selection(
    parent: ET.Element,
    entry_id: str,
    name: str,
    count: int,
    sel_type: str,
    entry_group_id: str | None = None,
    entry_link_id: str | None = None,
) -> ET.Element:
    sel = _make_element(
        "selection",
        id=entry_id,
        name=name,
        entryId=entry_id,
        number=count,
        type=sel_type,
        entryGroupId=entry_group_id,
        entryLinkId=entry_link_id,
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
        sel_type=model.get("type") or "model",
        entry_group_id=model.get("entryGroupId"),
        entry_link_id=model.get("entryLinkId"),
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
            sel_type=weapon.get("type") or "weapon",
            entry_group_id=weapon.get("entryGroupId"),
            entry_link_id=weapon.get("entryLinkId"),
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
            sel_type=enhancement.get("type") or "upgrade",
            entry_group_id=enhancement.get("entryGroupId"),
            entry_link_id=enhancement.get("entryLinkId"),
        )

    for upgrade in model.get("upgrades", []):
        _append_upgrade(model_selections, upgrade, name_map)


def _append_unit(selections_el: ET.Element, unit: dict, name_map: dict) -> None:
    unit_id = unit.get("id", "")
    unit_name = _name_for_id(name_map, unit_id)
    unit_sel = _append_selection(
        selections_el,
        entry_id=unit_id,
        name=unit_name,
        count=int(unit.get("count", 1)),
        sel_type=unit.get("type") or "unit",
        entry_group_id=unit.get("entryGroupId"),
        entry_link_id=unit.get("entryLinkId"),
    )
    unit_selections = _make_element("selections")
    unit_sel.append(unit_selections)
    for model in unit.get("models", []):
        _append_model(unit_selections, model, name_map)
    for upgrade in unit.get("upgrades", []):
        _append_upgrade(unit_selections, upgrade, name_map)


def _append_detachment(selections_el: ET.Element, detachment: dict, name_map: dict) -> None:
    detachment_id = detachment.get("id", "")
    if not detachment_id or detachment_id == "none":
        return
    # Detachment container and option selections are represented in forceUpgrades
    # for full XML reproduction, so skip emitting a separate detachment wrapper.
    return


def _append_upgrade(
    parent: ET.Element,
    upgrade: dict,
    name_map: dict,
    detachment_id: str | None = None,
) -> ET.Element:
    upgrade_id = upgrade.get("id", "")
    upgrade_name = _name_for_id(name_map, upgrade_id)
    if detachment_id and (not upgrade_name or upgrade_name == upgrade_id):
        for child in upgrade.get("upgrades", []):
            if child.get("id") == detachment_id:
                upgrade_name = "Detachment"
                break
    upgrade_sel = _append_selection(
        parent,
        entry_id=upgrade_id,
        name=upgrade_name,
        count=int(upgrade.get("count", 1)),
        sel_type=upgrade.get("type") or "upgrade",
        entry_group_id=upgrade.get("entryGroupId"),
        entry_link_id=upgrade.get("entryLinkId"),
    )

    child_upgrades = upgrade.get("upgrades", [])
    if child_upgrades:
        upgrade_selections = _make_element("selections")
        upgrade_sel.append(upgrade_selections)
        for child in child_upgrades:
            _append_upgrade(upgrade_selections, child, name_map, detachment_id)
    return upgrade_sel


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

    detachment_id = (lean.get("detachment") or {}).get("id")
    for upgrade in lean.get("forceUpgrades", []):
        _append_upgrade(selections_el, upgrade, name_map, detachment_id)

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
