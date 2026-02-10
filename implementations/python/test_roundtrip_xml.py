#!/usr/bin/env python3
"""
Roundtrip test: XML -> lean -> XML -> lean, then compare lean outputs.

Uses BSData (.cat/.gst) to build a name map for reconstruction, but the
comparison is based on lean output (IDs + counts), not display names.
Also compares XML selection tuples (entryId/number/type/path) to highlight
structural differences between the original and reconstructed XML.
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from collections import Counter

from compress_xml_roster import compress_roster
from reconstruct_xml_roster import reconstruct_roster


def _iter_elements_with_id_name(xml_path: Path):
    try:
        context = ET.iterparse(xml_path, events=("start",))
    except ET.ParseError:
        return

    for _, elem in context:
        elem_id = elem.get("id")
        name = elem.get("name")
        if elem_id and name:
            yield elem_id, name


def _iter_xml_selections(xml_path: Path):
    try:
        context = ET.iterparse(xml_path, events=("start",))
    except ET.ParseError:
        return

    for _, elem in context:
        if not elem.tag.endswith("selection"):
            continue
        entry_id = elem.get("entryId") or elem.get("id") or ""
        number = elem.get("number") or "1"
        sel_type = elem.get("type") or ""
        entry_group_id = elem.get("entryGroupId") or ""
        entry_link_id = elem.get("entryLinkId") or ""
        yield (entry_id, number, sel_type, entry_group_id, entry_link_id)


def build_name_map(bsdata_dir: Path) -> dict:
    name_map: dict[str, str] = {}
    for path in bsdata_dir.rglob("*"):
        if path.suffix.lower() not in {".cat", ".gst"}:
            continue
        for elem_id, name in _iter_elements_with_id_name(path):
            if elem_id not in name_map:
                name_map[elem_id] = name
            if "::" in elem_id:
                last = elem_id.split("::")[-1]
                if last and last not in name_map:
                    name_map[last] = name
    return name_map


def _normalize_weapons(model: dict) -> tuple:
    weapons = model.get("weapons", [])
    normalized = sorted(
        (
            (
                w.get("id", ""),
                int(w.get("count", 1)),
                w.get("entryGroupId", ""),
                w.get("entryLinkId", ""),
            )
            for w in weapons
        ),
        key=lambda item: (item[0], item[1]),
    )
    return tuple(normalized)

def _normalize_upgrade_tree(upgrade: dict) -> tuple:
    children = upgrade.get("upgrades", [])
    normalized_children = sorted((_normalize_upgrade_tree(child) for child in children))
    return (
        upgrade.get("id", ""),
        int(upgrade.get("count", 1)),
        upgrade.get("type", ""),
        upgrade.get("entryGroupId", ""),
        upgrade.get("entryLinkId", ""),
        tuple(normalized_children),
    )


def _normalize_upgrades(upgrades: list[dict]) -> tuple:
    normalized = sorted((_normalize_upgrade_tree(u) for u in upgrades))
    return tuple(normalized)


def _normalize_model(model: dict) -> tuple:
    return (
        model.get("id", ""),
        int(model.get("count", 1)),
        (model.get("enhancement") or {}).get("id", ""),
        (model.get("enhancement") or {}).get("entryGroupId", ""),
        (model.get("enhancement") or {}).get("entryLinkId", ""),
        model.get("entryGroupId", ""),
        model.get("entryLinkId", ""),
        _normalize_weapons(model),
        _normalize_upgrades(model.get("upgrades", [])),
    )


def _normalize_unit(unit: dict) -> tuple:
    models = unit.get("models", [])
    normalized_models = sorted((_normalize_model(m) for m in models))
    return (
        unit.get("id", ""),
        int(unit.get("count", 1)),
        unit.get("entryGroupId", ""),
        unit.get("entryLinkId", ""),
        tuple(normalized_models),
        _normalize_upgrades(unit.get("upgrades", [])),
    )


def _normalize_forces(lean: dict) -> tuple[Counter, Counter]:
    units = Counter()
    models = Counter()
    for item in lean.get("forces", []):
        if "models" in item:
            units[_normalize_unit(item)] += 1
        else:
            models[_normalize_model(item)] += 1
    return units, models


def _describe_unit(unit: tuple) -> str:
    unit_id, count, group_id, link_id, models, upgrades = unit
    upgrade_desc = ", ".join(f"{u_id}x{u_count}({u_type})" for u_id, u_count, u_type, _, _, _ in upgrades) or "none"
    return (
        f"unit id={unit_id} count={count} group={group_id or 'none'} "
        f"link={link_id or 'none'} models={len(models)} upgrades={upgrade_desc}"
    )


def _describe_model(model: tuple) -> str:
    (
        model_id,
        count,
        enhancement_id,
        enhancement_group,
        enhancement_link,
        group_id,
        link_id,
        weapons,
        upgrades,
    ) = model
    weapon_desc = (
        ", ".join(
            f"{w_id}x{w_count}({w_group or 'none'}/{w_link or 'none'})"
            for w_id, w_count, w_group, w_link in weapons
        )
        or "none"
    )
    upgrade_desc = ", ".join(f"{u_id}x{u_count}({u_type})" for u_id, u_count, u_type, _, _, _ in upgrades) or "none"
    enhancement_desc = enhancement_id or "none"
    enhancement_group_desc = enhancement_group or "none"
    enhancement_link_desc = enhancement_link or "none"
    return (
        f"model id={model_id} count={count} enhancement={enhancement_desc} "
        f"enhGroup={enhancement_group_desc} enhLink={enhancement_link_desc} "
        f"group={group_id or 'none'} link={link_id or 'none'} "
        f"weapons={weapon_desc} upgrades={upgrade_desc}"
    )


def _print_counter_diff(label: str, counter_a: Counter, counter_b: Counter, describer) -> None:
    only_a = counter_a - counter_b
    only_b = counter_b - counter_a

    if not only_a and not only_b:
        return

    print(f"{label}:")
    for item, count in only_a.items():
        print(f"  - missing in roundtrip ({count}x): {describer(item)}")
    for item, count in only_b.items():
        print(f"  - extra in roundtrip ({count}x): {describer(item)}")


def _print_detailed_diff(lean_a: dict, lean_b: dict) -> None:
    if lean_a.get("cost") != lean_b.get("cost"):
        print(f"Cost mismatch: {lean_a.get('cost')} vs {lean_b.get('cost')}")
    if lean_a.get("costLimit") != lean_b.get("costLimit"):
        print(f"Cost limit mismatch: {lean_a.get('costLimit')} vs {lean_b.get('costLimit')}")
    if (lean_a.get("detachment") or {}).get("id") != (lean_b.get("detachment") or {}).get("id"):
        print(
            "Detachment mismatch: "
            f"{(lean_a.get('detachment') or {}).get('id')} vs "
            f"{(lean_b.get('detachment') or {}).get('id')}"
        )

    units_a, models_a = _normalize_forces(lean_a)
    units_b, models_b = _normalize_forces(lean_b)
    _print_counter_diff("Units", units_a, units_b, _describe_unit)
    _print_counter_diff("Models", models_a, models_b, _describe_model)

    upgrades_a = Counter(_normalize_upgrades(lean_a.get("forceUpgrades", [])))
    upgrades_b = Counter(_normalize_upgrades(lean_b.get("forceUpgrades", [])))
    _print_counter_diff(
        "Force upgrades",
        upgrades_a,
        upgrades_b,
        lambda item: f"upgrade id={item[0]} count={item[1]} type={item[2]}",
    )


def _compare_xml(original_xml: Path, reconstructed_xml: Path) -> bool:
    original = Counter(_iter_xml_selections(original_xml))
    reconstructed = Counter(_iter_xml_selections(reconstructed_xml))
    only_original = original - reconstructed
    only_reconstructed = reconstructed - original

    if not only_original and not only_reconstructed:
        print("XML selections match.")
        return True

    print("XML selection mismatch:")
    for item, count in only_original.items():
        entry_id, number, sel_type, group_id, link_id = item
        print(
            f"  - missing in reconstructed ({count}x): "
            f"id={entry_id} number={number} type={sel_type} "
            f"group={group_id or 'none'} link={link_id or 'none'}"
        )
    for item, count in only_reconstructed.items():
        entry_id, number, sel_type, group_id, link_id = item
        print(
            f"  - extra in reconstructed ({count}x): "
            f"id={entry_id} number={number} type={sel_type} "
            f"group={group_id or 'none'} link={link_id or 'none'}"
        )
    return False


def _lean_equal(lean_a: dict, lean_b: dict) -> tuple[bool, str]:
    if lean_a == lean_b:
        return True, "Lean outputs match."

    if lean_a.get("cost") != lean_b.get("cost"):
        return False, "Cost mismatch."
    if lean_a.get("costLimit") != lean_b.get("costLimit"):
        return False, "Cost limit mismatch."

    if (lean_a.get("detachment") or {}).get("id") != (lean_b.get("detachment") or {}).get("id"):
        return False, "Detachment mismatch."

    forces_a = lean_a.get("forces", [])
    forces_b = lean_b.get("forces", [])
    if len(forces_a) != len(forces_b):
        return False, f"Force count mismatch: {len(forces_a)} vs {len(forces_b)}."

    return False, "Lean outputs differ."


def main() -> None:
    parser = argparse.ArgumentParser(description="Roundtrip XML/lean test.")
    parser.add_argument("input_xml", help="Path to source roster XML.")
    parser.add_argument(
        "--bsdata-dir",
        required=True,
        help="Path to BSData game system directory (cats/gst).",
    )
    parser.add_argument("--verbose", action="store_true", help="Print lean JSON outputs.")
    args = parser.parse_args()

    input_xml = Path(args.input_xml)
    bsdata_dir = Path(args.bsdata_dir)

    name_map = build_name_map(bsdata_dir)

    lean_original = compress_roster(str(input_xml))

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        lean_path = temp_dir_path / "lean.json"
        name_map_path = temp_dir_path / "name_map.json"
        reconstructed_path = temp_dir_path / "reconstructed.xml"

        lean_path.write_text(json.dumps(lean_original, indent=2), encoding="utf-8")
        name_map_path.write_text(json.dumps(name_map, indent=2), encoding="utf-8")

        tree = reconstruct_roster(str(lean_path), str(name_map_path))
        tree.write(str(reconstructed_path), encoding="utf-8", xml_declaration=True)

        lean_roundtrip = compress_roster(str(reconstructed_path))

        matches, message = _lean_equal(lean_original, lean_roundtrip)
        print(message)

        if args.verbose:
            print("Original lean:")
            print(json.dumps(lean_original, indent=2))
            print("Roundtrip lean:")
            print(json.dumps(lean_roundtrip, indent=2))

        if not matches:
            _print_detailed_diff(lean_original, lean_roundtrip)
            raise SystemExit(1)

        xml_matches = _compare_xml(input_xml, reconstructed_path)
        if not xml_matches:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
