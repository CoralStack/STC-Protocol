# STC-Protocol ⚙️
**Standard Template Construct for Warhammer 40,000 Data Interchange**

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview
The **STC-Protocol** is a formal, schema-driven initiative to standardize communication between Warhammer 40,000 tools and services. 

While the community maintains rich data libraries (such as the [BSData](https://github.com/BSData) ecosystem) for game rules and descriptions, transporting that full dataset between services (e.g., from a list-builder to a tournament pairing app) is often inefficient. 

This repository defines a **"Lean-List"** format using **OpenAPI 3.0.3**. It reduces a roster to its absolute essentials: unique identifiers and counts. This allows services to communicate with minimal payloads, relying on the receiver to reconstruct descriptions and stats via their own data local source.



---

## Schema Architecture
The protocol is built on a recursive, ID-first hierarchy. By inheriting from base "Identifiable" objects, the schema ensures every element can be mapped back to a source of truth (like a `.cat` file).

### Key Components
* **Roster:** The root container, documenting `cost`, `costLimit`, the `detachment` ID, and the `forces` array.
* **Forces:** A polymorphic array using `oneOf`. Items might be **Models** or **Units**.
* **Unit:** A collection of models sharing a parent ID and count.
* **Model:** The granular level, documenting specific `weapons` and the assigned `enhancement`.
* **IdentifiableObject:** The base primitive requiring only an `id` string (intended for UUIDs or BSData IDs).

## Repository Structure
* `/schemas`
    * `stc-lean-list.yaml`: The primary OpenAPI specification.
* `/examples`
    * `strike-force.json`: A sample 2000pt roster serialized in the lean format.

## Usage
Since this is a standard OpenAPI spec, you can generate client/server boilerplate in seconds.

### Generating Types (Example: TypeScript)
```bash
npx @openapitools/openapi-generator-cli generate \
  -i schemas/stc-schema.yaml \
  -g typescript-axios \
  -o ./generated