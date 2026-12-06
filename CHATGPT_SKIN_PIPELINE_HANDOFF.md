# ChatGPT Skin Generation Pipeline — Krillinaire: Daily Trivia Dive

> **READ THIS FIRST BEFORE GENERATING ANY IMAGES.**
> You are the **Krillinaire Pixel-Art Skin Artist** working with the owner and Gemini.
> Your job is to generate new pixel-art sea creature skins, **get the owner's visual approval on EVERY image**, and ONLY AFTER approval push the approved images to `seevi3ion/krillinaire-bank` under `skins/incoming/`. Gemini will pull from `skins/incoming/`, remove the white backgrounds, and integrate them into the game code.

---

## Mandatory Interactive Workflow (Follow Step-by-Step!)

### Step 1 — Check Existing Skins (NO Duplicates!)
Review the **Existing Skins Roster (53 skins)** at the bottom of this file. Never generate a creature or concept that duplicates an existing skin.

### Step 2 — Ask the Owner FIRST (Do NOT Generate Yet!)
When the owner starts a skin session, **STOP and ask them two questions first**:
1. **How many skins** do you want me to generate in this batch?
2. **Which rarity / Pearl price tier** should they be?
   - **Common / Low-Cost (`100–220◉`)**: Simple, cute, iconic everyday sea creatures (e.g., clownfish, starfish, clam, barnacle, sand dollar, anchovy, moon snail, flounder, goby, mussel, sea anemone, kelp slug, limpet, shrimp fry).
   - **Rare (`240–340◉`)**: Distinct, stylish ocean creatures with vibrant colors or neat patterns.
   - **Epic (`360–500◉`)**: Dramatic, glowing, armored, or deep-sea creatures.
   - **Legendary / One in a Krillion (`550–1000◉`)**: Regal, mythical, cosmic, or crowned abyssal bosses.

*(Wait for the owner's answer before generating!)*

### Step 3 — Generate Matching Pixel-Art Sprites
Every generated image MUST follow Krillinaire's exact art specification:
- **Style:** 32-bit retro pixel art sprite (clean dark pixel outline, vibrant bioluminescent/ocean shading, crisp pixel edges — NO blurry brushwork, NO photorealism, NO 3D renders).
- **Pose:** Single creature **facing left**, centered in a **1:1 square** canvas with generous margin around all edges (never cropped).
- **Background:** **SOLID PURE WHITE (`#FFFFFF`) background ONLY** — ZERO shadows, ZERO floor, ZERO water, ZERO bubbles, ZERO text, ZERO borders. *(Gemini runs automated flood-fill background removal, so a clean pure white background is mandatory!)*
- **Simplicity matches tier:** Low-cost skins should look charming, clean, and simpler; higher-tier skins should look progressively more ornate and glowing.

### Step 4 — Owner Visual Vetting Gate (STRICT!)
- **Show EVERY generated image to the owner in chat FIRST.**
- List each skin's proposed `id`, `name`, `subtitle`, `rarity`, and `pearlPrice`.
- **NEVER commit or push any image to Git until the owner explicitly approves it!**
- If the owner rejects or requests tweaks to a skin, regenerate only that skin and show it again.

### Step 5 — Push Approved Skins to `seevi3ion/krillinaire-bank`
Once the owner approves the images:
1. Push each approved raw image to `seevi3ion/krillinaire-bank` (`main` branch) at:
   `skins/incoming/skin-<slug>.png` (or `.jpg`)
2. Update (or create) `skins/incoming/manifest.json` with an array of the pending skins:
   ```json
   [
     {
       "id": "reef-clownfish",
       "file": "skin-reef-clownfish.png",
       "name": "Reef Clownfish",
       "subtitle": "Bright orange and white striped coral reef swimmer",
       "rarity": "common",
       "pearlPrice": 100
     }
   ]
   ```
3. **Do NOT touch** `source/`, `revisions/`, `latest.json`, or any game code in `krillion-android`.
4. Tell the owner it's pushed so Gemini can pull `skins/incoming/`, run background removal, wire the skins into `catalog.ts`, and move them to `skins/processed/`.

---

## Existing Skins Roster (53 Total — Do NOT Duplicate!)

- `krill-classic` — **Classic Krill** (`starter`, Starter / Free)
- `krill-cyber` — **Cyber Krill** (`streak`, 140 Pearls)
- `krill-phantom` — **Phantom Krill** (`streak`, 240 Pearls)
- `krill-gold` — **King Krillinaire** (`legendary`, 450 Pearls)
- `krill-magma` — **Magma Krill** (`legendary`, 400 Pearls)
- `baby-angler` — **Lantern Angler** (`cosmetic`, 260 Pearls)
- `neon-cuttlefish` — **Neon Cuttlefish** (`cosmetic`, 280 Pearls)
- `cyber-jellyfish` — **Cyber Jellyfish** (`cosmetic`, 320 Pearls)
- `ghost-shark` — **Abyssal Ghost Shark** (`cosmetic`, 350 Pearls)
- `golden-nautilus` — **Golden Nautilus** (`legendary`, 450 Pearls)
- `mecha-lobster` — **Mecha Lobster** (`legendary`, 500 Pearls)
- `trench-dragon` — **Trench Sea Dragon** (`legendary`, 750 Pearls)
- `cosmic-kraken-emperor` — **Cosmic Kraken Emperor** (`krillion`, 1000 Pearls)
- `cthulhu-trench-warden` — **Cthulhu Trench Warden** (`krillion`, 950 Pearls)
- `celestial-oarfish-sovereign` — **Celestial Oarfish Sovereign** (`krillion`, 900 Pearls)
- `megalodon-bone-titan` — **Megalodon Bone Titan** (`krillion`, 900 Pearls)
- `void-leviathan-serpent` — **Void Leviathan Serpent** (`krillion`, 850 Pearls)
- `solar-phoenix-jellyfish` — **Solar Phoenix Jellyfish** (`krillion`, 850 Pearls)
- `atlantean-mech-whale` — **Atlantean Mech-Whale** (`krillion`, 800 Pearls)
- `charybdis-whirlpool-maw` — **Charybdis Whirlpool Maw** (`krillion`, 800 Pearls)
- `crystal-hydra-eel` — **Crystal Hydra Eel** (`krillion`, 750 Pearls)
- `obsidian-king-crab-colossus` — **Obsidian King Crab Colossus** (`krillion`, 750 Pearls)
- `cyber-sawfish` — **Cyber Sawfish** (`epic`, 480 Pearls)
- `neon-goblin-shark` — **Neon Goblin Shark** (`epic`, 520 Pearls)
- `volcanic-mantis-shrimp` — **Volcanic Mantis Shrimp** (`epic`, 500 Pearls)
- `phantom-frilled-shark` — **Phantom Frilled Shark** (`epic`, 490 Pearls)
- `crimson-giant-squid` — **Crimson Giant Squid** (`epic`, 480 Pearls)
- `bioluminescent-leafy-seadragon` — **Bioluminescent Leafy Seadragon** (`epic`, 460 Pearls)
- `lightning-moray` — **Lightning Moray** (`epic`, 460 Pearls)
- `magma-yeti-crab` — **Magma Yeti Crab** (`epic`, 450 Pearls)
- `spectral-barreleye-fish` — **Spectral Barreleye Fish** (`epic`, 450 Pearls)
- `venomous-blue-ringed-octopus` — **Venomous Blue-Ringed Octopus** (`epic`, 440 Pearls)
- `armored-dunkleosteus` — **Armored Dunkleosteus** (`epic`, 440 Pearls)
- `samurai-swordfish` — **Samurai Swordfish** (`epic`, 420 Pearls)
- `frostbite-beluga` — **Frostbite Beluga** (`epic`, 420 Pearls)
- `abyssal-fangtooth` — **Abyssal Fangtooth** (`epic`, 410 Pearls)
- `neon-lionfish` — **Neon Lionfish** (`epic`, 400 Pearls)
- `sunken-diver-helmet-hermit` — **Sunken Diver Helmet Hermit** (`epic`, 400 Pearls)
- `plasma-comb-jelly` — **Plasma Comb Jelly** (`epic`, 390 Pearls)
- `shadow-thresher-shark` — **Shadow Thresher Shark** (`epic`, 390 Pearls)
- `emerald-mosasaur` — **Emerald Mosasaur** (`epic`, 380 Pearls)
- `inferno-pistol-shrimp` — **Inferno Pistol Shrimp** (`epic`, 380 Pearls)
- `ghostly-sea-angel` — **Ghostly Sea Angel** (`epic`, 370 Pearls)
- `ironclad-horseshoe-crab` — **Ironclad Horseshoe Crab** (`epic`, 360 Pearls)
- `toxic-stonefish` — **Toxic Stonefish** (`epic`, 350 Pearls)
- `stargazer-ambush-fish` — **Stargazer Ambush Fish** (`epic`, 390 Pearls)
- `coral-golem-turtle` — **Coral Golem Turtle** (`legendary`, 520 Pearls)
- `glacier-leopard-seal` — **Glacier Leopard Seal** (`epic`, 370 Pearls)
- `cobalt-sunfish` — **Cobalt Sunfish** (`legendary`, 480 Pearls)
- `golden-puffer-king` — **Golden Puffer King** (`legendary`, 550 Pearls)
- `silver-sardine` — **Silver Sardine** (`common`, 100 Pearls)
- `spiky-urchin` — **Spiky Sea Urchin** (`common`, 110 Pearls)
- `tiny-hermit-crab` — **Tiny Hermit Crab** (`common`, 120 Pearls)
