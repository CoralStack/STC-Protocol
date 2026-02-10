# STC-Protocol ⚙️
**Standard Template Construct for Warhammer 40,000 Data Interchange**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview
The **STC-Protocol** is a formal, schema-driven initiative to standardize communication between Warhammer 40,000 tools and services. 

While the community maintains rich data libraries (such as the [BSData](https://github.com/BSData) ecosystem) for game rules and descriptions, transporting that full dataset between services (e.g., from a list-builder to a tournament pairing app) is often inefficient. 

This repository defines a **"Lean-List"** format using **OpenAPI 3.0.3**. It reduces a roster to its essentials (IDs, counts, and selection path/type data) so services can fully reconstruct the original XML structure using their local data sources.

## Credits

**Python Implementation**: The initial Python implementation for converting BattleScribe XML rosters to the lean format and back was created by [@bmerrill17](https://github.com/bmerrill17).

---

## Schema Architecture
The protocol is built on a recursive, ID-first hierarchy. By inheriting from base "Identifiable" objects, the schema ensures every element can be mapped back to a source of truth (like a `.cat` file).

### Key Components
* **Roster:** The root container, documenting `cost`, `costLimit`, the `detachment` object, `forces`, and `forceUpgrades`.
* **Forces:** A polymorphic array using `oneOf`. Items might be **Models** or **Units**.
* **Unit:** A collection of models and upgrades sharing a parent ID and count.
* **Model:** The granular level, documenting `weapons`, `enhancement`, and `upgrades`.
* **Upgrade:** A recursive selection node used for nested upgrade trees.
* **Selection Pathing:** `entryGroupId` and `type` on selections enable 1:1 XML reconstruction for app-generated XML.

## Repository Structure
* `/schemas`
    * `stc-lean-list.yaml`: The primary OpenAPI specification.
* `/implementations`
    * `/python`: Python implementation with compression and reconstruction tools
    * `/data`: Sample input roster files

## Implementations

The following tools implement or support the STC-Protocol format:

* **[ListForge](https://listforge.club/)**: An intuitive, comprehensive army-building and reference app for Warhammer 40,000 with support for the lean list format. (Soon™)

## Usage

### Python Implementation

The Python implementation includes tools to convert BattleScribe XML rosters to the lean format and back. *Initial implementation by [@bmerrill17](https://github.com/bmerrill17).* To use these tools, you'll need:

1. **BSData Directory**: Clone the [BSData wh40k-10e repository](https://github.com/BSData/wh40k-10e) locally. This contains the `.cat` and `.gst` files needed to build name maps for reconstruction.

2. **Example Command**: Convert a roster XML to lean format and save the output:

```bash
python3 implementations/python/test_roundtrip_xml.py \
  implementations/data/input.ros \
  --bsdata-dir /path/to/wh40k-10e \
  --output implementations/python/lean_output.json
```

This command will:
- Convert the input XML roster (`implementations/data/input.ros`) to lean format
- Save the lean JSON output to `implementations/python/lean_output.json`
- Perform a roundtrip test (XML → lean → XML → lean) to verify data integrity
- Compare the original and roundtrip lean outputs

**Note**: Replace `/path/to/wh40k-10e` with the actual path to your local BSData wh40k-10e repository clone.

### Generating Types (Example: TypeScript)
Since this is a standard OpenAPI spec, you can generate client/server boilerplate in seconds:

```bash
npx @openapitools/openapi-generator-cli generate \
  -i schemas/stc-schema.yaml \
  -g typescript-axios \
  -o ./generated