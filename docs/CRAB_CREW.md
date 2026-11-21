# Crab Crew character and art direction

Use the [approved illustrated lineup](reference/SoftShell_Crab_Crew_Approved_Lineup.png) for desktop and promotional art and the [approved terminal cove](reference/SoftShell_Five_Mascot_Cove.png) for Scuttle in Style. The lineup uses expressive inked outlines, cel shading, distinct silhouettes and a warm cream presentation. Preserve the navy title and labels, coral burst and underlines, and equal prominence for all five. Keep details readable at small sizes. Use the asset fallback for missing artwork and preserve each character's identity.

| Character | Approved design and voice | Terminal arrival |
| --- | --- | --- |
| Sebashian, Chief Shell Officer | Burnt-orange crab, charcoal drawstring hoodie, half-lidded eyes, scowl, and a claw visibly gripping an ivory `>_` coffee mug with two wisps of steam. Dry, burned out, wants to teach users enough to retire. | Coffee sip |
| Crabigail, Perfectionist | Purple/burgundy shell, polished blazer, cat-eye glasses, pearls, raised eyebrow and pursed lips. Immaculate and devastatingly polite. “Oh, my pearls.” | `pearl_poise` |
| Shellvis, Rockstar | Pompadour, gold-rimmed sunglasses, flared white/gold costume, cocky smirk and raised claw. Original rockabilly styling without copying a celebrity likeness or costume. “Well, bless my barnacles, baby.” | `encore_flourish` |
| Clawrence, Unix Veteran | Weathered teal, gray walrus mustache, low wire-rim glasses and muted olive/brown cardigan. Grumpy and capable, with old-school Unix advice. | `glasses_adjust` |
| Shelly, Chief Encouragement Officer | Peach-coral hermit crab with turquoise shell, big round glasses, a flower, pastel cardigan and open claws. Genuinely patient and supportive. She finds Sebashian delightful. | `welcome_wave` |

The terminal cove uses palms, faceted rocks, waves, seafoam and sand. Preserve the recognizable pixel silhouettes, planted four-leg gait and character-specific arrivals. Support TrueColor half-blocks and the existing 256-color/static fallbacks. The founder approved the v0.6.8 gait and Sebashian arrival on Ubuntu/Wave. Recheck the recovered build on the actual host.

The recovered tree ships 20 core PNGs (avatar, portrait, full and card for each mascot). Portraits and avatars frame the full silhouette to preserve claws and Sebashian's mug. The Qt companion renders 12 procedural states and can load bespoke PNG overrides. The asset inventory contains 0 of 60 bespoke state illustrations. Tucked-claw bust portraits, separately riggable limbs and faces, and original audio remain production candidates. Founder visual approval of the recovered desktop cutouts remains open. See the [checkpoint](M6_CHECKPOINT_v0.6.11.md) for extraction details and the [acceptance record](M6_RECOVERY_AND_ACCEPTANCE.md) for evidence.

## Personality and lore

The CLI defaults to Sebashian, `crabby`, and profanity off. The Family preset selects Shelly, `sweet_supportive`, and profanity off. See the [README controls](../README.md#the-crab-crew--personality--consent-m64) for the five intensities. Personality output follows the same technical facts and safety policy across all settings. Keep previews side-effect free, serious incidents direct, and any use of history consent-based. The fictional Human Dependency Manager is display-only. Never execute its commands or insert them into editable input. Theatrical overheating must leave assistance available.

The Caffeinated Crustacean preserves the old jitter for 0.1% of eligible animated Sebashian entrances. `softshell entrance preview --blooper` forces a preview without unlocking “Grounds for Concern.” An eligible real occurrence unlocks it. The terminal sitcom is a comedic bit only. Graduation animation, multi-character skits and additional dialogue remain creative material.

Sources. [Art direction](https://app.notion.com/p/41e87759731b81ca82e3dcb6b5a0f4a3), [Character Bible](https://app.notion.com/p/41e87759731b8178a555e3b763c0aec9), [Creative Backlog & Lore](https://app.notion.com/p/41e87759731b8137baa4eb45a6b56039), [entrance source](../src/intentshell/entrance.py), [asset manifest](../src/intentshell/desktop/assets/manifest.json).
