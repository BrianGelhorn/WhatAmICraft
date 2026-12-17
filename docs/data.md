# WhatAmICraft engine data

**Standard is the only active format.** The data package provides game data, clue rules, narration text, and palettes. It does not render scenes, mix audio, or publish videos.

## Files and responsibilities

| File | Responsibility |
| --- | --- |
| `catalog.json` | Curated episode cards: the block ID, answer, theme, and three preselected clues with English captions. A person or an AI can author these cards; the generator reads them but does not write them. |
| `block_catalog.py` | Loads and validates curated cards, resolves clue names to actions and variants, and assigns narration text and colors. Its coverage diagnostic reports possible animations but does not select episode clues. |
| `block_rules.json` | Defines clue rules, narration templates, and supported resources. It is edited in the repo, not regenerated during rendering or Minecraft synchronization. |
| `block_palettes.json` / `block_palettes.py` | Store and load the colors used for themes, wool, and resource artwork. Drawing colors are separate from the lists that determine resource eligibility. |
| `minecraft_data.json` / `minecraft_data.py` | The local Minecraft Java database and tools to extract, query, and update it. It includes blocks, tags, recipes, and ore host rocks. These files were previously named `knowledge.json` and `knowledge.py`. |
| `__init__.py` | Marks the Python package. |

## How clues reach Standard

- **Curated cards:** `catalog.json` chooses the clues. For example, sand uses `gravity`, `cactus`, and `dunes`. The catalog looks up `exceptions.facts.gravity`, checks that it applies to `sand`, and resolves it to the `fall` action. Defining a rule does not automatically add it to a card.
- **Generated cards:** `whatamicraft/engine/planning/composer.py` combines Minecraft data with clue rules and supported animations. It scores combinations of three clues for mixed episodes and uses family templates for ores, resource blocks, and wool. `whatamicraft/engine/planning/difficulty.py` estimates which answers match each clue and how many remain.
- `whatamicraft/engine/generate.py` collects the cards and passes them to the video pipeline. Normal generation reads the local database; it does not contact Mojang or require an AI to select clues.

## Sections in `block_rules.json`

- **`schema`**: version of the file structure, not the Minecraft version.
- **`exceptions.facts`**: clue definitions for curated cards. Each entry specifies eligible blocks, an action, a variant, and Standard narration. **`exceptions.fixed`** enforces the clue order for `daylight_detector` and `note_block`.
- **`tag_clues`** (formerly `layer1_tags`): maps game tags to candidate clues. For example, `supports_cactus` suggests `grow → cactus`. `other` names a block that must exist in the dataset, `caption` is the base wording, `standard` is the narration, and `extra_evidence` adds references.
- **`relations`**: clues defined for specific blocks, such as boats moving faster on blue ice. `roles` maps blocks to their wording, `needs` lists blocks that must exist in the dataset, and `source` records the reference.
- **`gravity_blocks`** (formerly `layer2_physics`): identifies falling blocks for difficulty estimates and diagnostics. A member prefixed with `#` includes every block in that tag. This section does not create a clue on its own. The old layer names referred to diagnostic categories, not Standard pipeline stages.
- **`rocks`**: maps internal ore-generation identifiers to the host rock shown in a clue.
- **`metal`**: defines a special clue for five resource blocks, including emerald and diamond. Each entry contains an action, a variant, wording, and a source.
- **`wool_colors`** and **`supported_resources`**: specify the wool colors and resources eligible for family clues. Wool color order matters because it determines how themes are assigned. The actual color values live in `block_palettes.json`.
- **`copy_templates`** and **`note_source`**: provide fallback English narration and a reference for some instrument clues, respectively.

Rules for glow, blast resistance, and flammability were removed because they only fed the diagnostic. The unused curated `glass` rule for sand was also removed. **The generated glass-smelting clue for Red Sand still works.**

## Querying and updating Minecraft data

Run these commands from the repo root:

```bash
# Query the local database without modifying it
python3 -m whatamicraft.engine.data.minecraft_data --block sand
python3 -m whatamicraft.engine.data.minecraft_data --recipe glass

# Import a local client JAR into a new database without running the game
python3 -m whatamicraft.engine.data.minecraft_data --import-jar /path/to/client.jar --db local/minecraft_data-prueba.json

# Check Mojang for a newer release; this may update the repo database
python3 -m whatamicraft.engine.data.minecraft_data --sync
```

`--sync` compares the local version against the latest stable release in Mojang's official manifest. If a newer release exists, it downloads or reuses a cached client JAR, verifies it against the published SHA-1, extracts the data without running Minecraft, and replaces the database after making a backup. It does not update `block_rules.json` or `catalog.json`.

After syncing the database or editing clue rules, run:

```bash
python3 -m pytest -q tests/engine/test_block_catalog.py tests/engine/test_minecraft_data.py tests/engine/test_difficulty.py
```

## Removed fields

- **`material`**: clue validation now uses the block ID. The renderer derives the visual representation without requiring a second field in the card.
