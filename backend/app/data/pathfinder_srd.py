"""
Hardcoded Pathfinder 1e SRD reference data for MVP.
This will be replaced with database lookups in the future.
"""

SPELLS = [
    {
        "name": "Magic Missile",
        "school": "Evocation",
        "level": 1,
        "class_levels": {"Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 standard action",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "A missile of magical energy darts forth and unerringly strikes its target, dealing 1d4+1 force damage. For every two caster levels beyond 1st, you gain an additional missile (maximum 5 missiles at 9th level)."
    },
    {
        "name": "Cure Light Wounds",
        "school": "Conjuration",
        "level": 1,
        "class_levels": {"Cleric": 1, "Druid": 1, "Paladin": 1, "Ranger": 2},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Heals 1d8 + caster level (max +5) hit points of damage."
    },
    {
        "name": "Shield",
        "school": "Abjuration",
        "level": 1,
        "class_levels": {"Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 standard action",
        "range": "Personal",
        "description": "An invisible barrier forms in front of you, granting +4 shield bonus to AC and immunity to Magic Missile. Lasts 1 min/level."
    },
    {
        "name": "Burning Hands",
        "school": "Evocation",
        "level": 1,
        "class_levels": {"Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 standard action",
        "range": "15 ft. cone",
        "description": "A cone of searing flame shoots from your fingertips, dealing 1d4 fire damage per caster level (max 5d4). Reflex save for half damage."
    },
    {
        "name": "Mage Armor",
        "school": "Conjuration",
        "level": 1,
        "class_levels": {"Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "An invisible field of force surrounds the subject, granting a +4 armor bonus to AC. Lasts 1 hour/level."
    },
    {
        "name": "Sleep",
        "school": "Enchantment",
        "level": 1,
        "class_levels": {"Bard": 1, "Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 round",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "Causes 4 HD of creatures to fall asleep. Affects lowest HD creatures first. Will save negates."
    },
    {
        "name": "Grease",
        "school": "Conjuration",
        "level": 1,
        "class_levels": {"Bard": 1, "Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 standard action",
        "range": "Close (25 ft. + 5 ft./2 levels)",
        "description": "Covers a 10-ft. square with slippery grease. Creatures must make Reflex save or fall prone. Lasts 1 min/level."
    },
    {
        "name": "Bless",
        "school": "Enchantment",
        "level": 1,
        "class_levels": {"Cleric": 1, "Paladin": 1},
        "casting_time": "1 standard action",
        "range": "50 ft.",
        "description": "Allies gain +1 morale bonus on attack rolls and saves vs fear. Lasts 1 min/level."
    },
    {
        "name": "Detect Magic",
        "school": "Divination",
        "level": 0,
        "class_levels": {"Bard": 0, "Cleric": 0, "Druid": 0, "Sorcerer": 0, "Wizard": 0},
        "casting_time": "1 standard action",
        "range": "60 ft.",
        "description": "Detects magical auras within 60 ft. Third round reveals strength and location of each aura."
    },
    {
        "name": "Fireball",
        "school": "Evocation",
        "level": 3,
        "class_levels": {"Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "Long (400 ft. + 40 ft./level)",
        "description": "Explodes dealing 1d6 fire damage per caster level (max 10d6) in 20-ft. radius. Reflex save for half."
    },
    {
        "name": "Lightning Bolt",
        "school": "Evocation",
        "level": 3,
        "class_levels": {"Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "120 ft. line",
        "description": "Deals 1d6 electricity damage per caster level (max 10d6) in 120-ft. line. Reflex save for half."
    },
    {
        "name": "Haste",
        "school": "Transmutation",
        "level": 3,
        "class_levels": {"Bard": 3, "Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "Close (25 ft. + 5 ft./2 levels)",
        "description": "Affected creatures move and act faster: +1 bonus on attack rolls, AC, and Reflex saves, +30 ft. movement, extra attack. Lasts 1 round/level."
    },
    {
        "name": "Dispel Magic",
        "school": "Abjuration",
        "level": 3,
        "class_levels": {"Bard": 3, "Cleric": 3, "Druid": 3, "Paladin": 3, "Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "Cancels one magical spell or effect. Make dispel check (1d20 + caster level) vs DC 11 + target's caster level."
    },
    {
        "name": "Cure Moderate Wounds",
        "school": "Conjuration",
        "level": 2,
        "class_levels": {"Bard": 2, "Cleric": 2, "Druid": 3, "Paladin": 3, "Ranger": 3},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Heals 2d8 + caster level (max +10) hit points of damage."
    },
    {
        "name": "Invisibility",
        "school": "Illusion",
        "level": 2,
        "class_levels": {"Bard": 2, "Sorcerer": 2, "Wizard": 2},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Subject is invisible until it attacks. +20 bonus on Stealth checks, +2 bonus to AC."
    },
    {
        "name": "Web",
        "school": "Conjuration",
        "level": 2,
        "class_levels": {"Sorcerer": 2, "Wizard": 2},
        "casting_time": "1 standard action",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "Creates sticky webs in 20-ft. radius spread. Creatures must make Reflex save or be grappled. Lasts 10 min/level."
    },
    {
        "name": "Mirror Image",
        "school": "Illusion",
        "level": 2,
        "class_levels": {"Bard": 2, "Sorcerer": 2, "Wizard": 2},
        "casting_time": "1 standard action",
        "range": "Personal",
        "description": "Creates 1d4+1 figments of you. Attackers must randomly determine which image they strike. Lasts 1 min/level."
    },
    {
        "name": "Hold Person",
        "school": "Enchantment",
        "level": 2,
        "class_levels": {"Bard": 2, "Cleric": 2, "Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "Paralyzes one humanoid for 1 round/level. Will save negates, new save each round."
    },
    {
        "name": "Summon Monster I",
        "school": "Conjuration",
        "level": 1,
        "class_levels": {"Bard": 1, "Cleric": 1, "Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 round",
        "range": "Close (25 ft. + 5 ft./2 levels)",
        "description": "Summons one 1st-level creature to fight for you. Lasts 1 round/level."
    },
    {
        "name": "Cure Serious Wounds",
        "school": "Conjuration",
        "level": 3,
        "class_levels": {"Bard": 3, "Cleric": 3, "Druid": 4, "Paladin": 4, "Ranger": 4},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Heals 3d8 + caster level (max +15) hit points of damage."
    },
    {
        "name": "Fly",
        "school": "Transmutation",
        "level": 3,
        "class_levels": {"Sorcerer": 3, "Wizard": 3},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Subject flies at speed of 60 ft. with good maneuverability. Lasts 1 min/level."
    },
    {
        "name": "Stoneskin",
        "school": "Abjuration",
        "level": 4,
        "class_levels": {"Druid": 5, "Sorcerer": 4, "Wizard": 4},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Grants DR 10/adamantine, absorbing 10 damage per caster level (max 150). Lasts 10 min/level or until discharged."
    },
    {
        "name": "Dimension Door",
        "school": "Conjuration",
        "level": 4,
        "class_levels": {"Bard": 4, "Sorcerer": 4, "Wizard": 4},
        "casting_time": "1 standard action",
        "range": "Long (400 ft. + 40 ft./level)",
        "description": "Instantly teleports you and up to one willing creature up to maximum range."
    },
    {
        "name": "Cone of Cold",
        "school": "Evocation",
        "level": 5,
        "class_levels": {"Sorcerer": 5, "Wizard": 5},
        "casting_time": "1 standard action",
        "range": "60 ft. cone",
        "description": "Deals 1d6 cold damage per caster level (max 15d6) in 60-ft. cone. Reflex save for half."
    },
    {
        "name": "Teleport",
        "school": "Conjuration",
        "level": 5,
        "class_levels": {"Sorcerer": 5, "Wizard": 5},
        "casting_time": "1 standard action",
        "range": "Personal and touch",
        "description": "Instantly transports you and up to 8 willing creatures to any location within range. Familiarity affects accuracy."
    },
    {
        "name": "Heal",
        "school": "Conjuration",
        "level": 6,
        "class_levels": {"Cleric": 6, "Druid": 7},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Heals 10 hit points per caster level (max 150). Also cures disease, blindness, and other conditions."
    },
    {
        "name": "Disintegrate",
        "school": "Transmutation",
        "level": 6,
        "class_levels": {"Sorcerer": 6, "Wizard": 6},
        "casting_time": "1 standard action",
        "range": "Medium (100 ft. + 10 ft./level)",
        "description": "Ray deals 2d6 damage per caster level (max 40d6). Fortitude save for 5d6 damage instead. Reduces target to dust if killed."
    },
    {
        "name": "Bull's Strength",
        "school": "Transmutation",
        "level": 2,
        "class_levels": {"Cleric": 2, "Druid": 2, "Paladin": 2, "Sorcerer": 2, "Wizard": 2},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Subject gains +4 enhancement bonus to Strength for 1 min/level."
    },
    {
        "name": "Cat's Grace",
        "school": "Transmutation",
        "level": 2,
        "class_levels": {"Bard": 2, "Druid": 2, "Ranger": 2, "Sorcerer": 2, "Wizard": 2},
        "casting_time": "1 standard action",
        "range": "Touch",
        "description": "Subject gains +4 enhancement bonus to Dexterity for 1 min/level."
    },
    {
        "name": "Enlarge Person",
        "school": "Transmutation",
        "level": 1,
        "class_levels": {"Sorcerer": 1, "Wizard": 1},
        "casting_time": "1 round",
        "range": "Close (25 ft. + 5 ft./2 levels)",
        "description": "Humanoid creature doubles in size. Gains +2 size bonus to Strength, -2 penalty to Dexterity, -1 penalty on attack and AC. Lasts 1 min/level."
    }
]

FEATS = [
    {
        "name": "Power Attack",
        "type": "Combat",
        "prerequisites": "Str 13, BAB +1",
        "benefit": "Take -1 penalty on melee attack rolls to gain +2 bonus on melee damage rolls. Increase penalty and bonus by 1 for every +4 BAB (max +5)."
    },
    {
        "name": "Weapon Focus",
        "type": "Combat",
        "prerequisites": "Proficiency with weapon, BAB +1",
        "benefit": "Gain +1 bonus on attack rolls with one type of weapon (longsword, longbow, etc.)."
    },
    {
        "name": "Weapon Finesse",
        "type": "Combat",
        "prerequisites": "None",
        "benefit": "Use Dexterity modifier instead of Strength on attack rolls with light weapons, rapiers, whips, and spiked chains."
    },
    {
        "name": "Point-Blank Shot",
        "type": "Combat",
        "prerequisites": "None",
        "benefit": "Gain +1 bonus on attack and damage rolls with ranged weapons against targets within 30 feet."
    },
    {
        "name": "Precise Shot",
        "type": "Combat",
        "prerequisites": "Point-Blank Shot",
        "benefit": "Can shoot or throw ranged weapons at opponents engaged in melee without the standard -4 penalty."
    },
    {
        "name": "Rapid Shot",
        "type": "Combat",
        "prerequisites": "Dex 13, Point-Blank Shot",
        "benefit": "Make one extra ranged attack per round at highest bonus, but all attacks suffer -2 penalty."
    },
    {
        "name": "Deadly Aim",
        "type": "Combat",
        "prerequisites": "Dex 13, BAB +1",
        "benefit": "Take -1 penalty on ranged attack rolls to gain +2 bonus on ranged damage. Increase penalty and bonus by 1 for every +4 BAB."
    },
    {
        "name": "Cleave",
        "type": "Combat",
        "prerequisites": "Str 13, Power Attack",
        "benefit": "If you deal a creature enough damage to make it drop, you get an immediate extra melee attack against another creature within reach."
    },
    {
        "name": "Great Cleave",
        "type": "Combat",
        "prerequisites": "Str 13, Cleave, Power Attack, BAB +4",
        "benefit": "No limit to the number of times you can use Cleave in a round."
    },
    {
        "name": "Improved Initiative",
        "type": "Combat",
        "prerequisites": "None",
        "benefit": "Gain +4 bonus on initiative checks."
    },
    {
        "name": "Toughness",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Gain +3 hit points, plus 1 per HD beyond 3."
    },
    {
        "name": "Dodge",
        "type": "Combat",
        "prerequisites": "Dex 13",
        "benefit": "Gain +1 dodge bonus to AC against one designated opponent."
    },
    {
        "name": "Mobility",
        "type": "Combat",
        "prerequisites": "Dex 13, Dodge",
        "benefit": "Gain +4 dodge bonus to AC against attacks of opportunity from moving through threatened squares."
    },
    {
        "name": "Spring Attack",
        "type": "Combat",
        "prerequisites": "Dex 13, Dodge, Mobility, BAB +4",
        "benefit": "Move before and after a melee attack without provoking attacks of opportunity from the target."
    },
    {
        "name": "Combat Reflexes",
        "type": "Combat",
        "prerequisites": "None",
        "benefit": "Make a number of attacks of opportunity per round equal to 1 + Dex modifier (minimum 1). Can make AoOs while flat-footed."
    },
    {
        "name": "Iron Will",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Gain +2 bonus on Will saving throws."
    },
    {
        "name": "Lightning Reflexes",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Gain +2 bonus on Reflex saving throws."
    },
    {
        "name": "Great Fortitude",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Gain +2 bonus on Fortitude saving throws."
    },
    {
        "name": "Spell Focus",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Add +1 to DC for all saving throws against spells from one school of magic (Evocation, Necromancy, etc.)."
    },
    {
        "name": "Greater Spell Focus",
        "type": "General",
        "prerequisites": "Spell Focus",
        "benefit": "Add additional +1 to DC for saves against spells from chosen school (stacks with Spell Focus for +2 total)."
    },
    {
        "name": "Empower Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "All variable, numeric effects of empowered spell increase by half. Uses spell slot 2 levels higher."
    },
    {
        "name": "Maximize Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "All variable, numeric effects of spell are maximized. Uses spell slot 3 levels higher."
    },
    {
        "name": "Quicken Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "Cast spell as swift action. Uses spell slot 4 levels higher."
    },
    {
        "name": "Silent Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "Cast spell without verbal components. Uses spell slot 1 level higher."
    },
    {
        "name": "Still Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "Cast spell without somatic components. Uses spell slot 1 level higher."
    },
    {
        "name": "Extend Spell",
        "type": "Metamagic",
        "prerequisites": "None",
        "benefit": "Spell with duration lasts twice as long. Uses spell slot 1 level higher."
    },
    {
        "name": "Spell Penetration",
        "type": "General",
        "prerequisites": "None",
        "benefit": "Gain +2 bonus on caster level checks to overcome spell resistance."
    },
    {
        "name": "Greater Spell Penetration",
        "type": "General",
        "prerequisites": "Spell Penetration",
        "benefit": "Gain additional +2 bonus on caster level checks to overcome spell resistance (stacks with Spell Penetration for +4 total)."
    },
    {
        "name": "Two-Weapon Fighting",
        "type": "Combat",
        "prerequisites": "Dex 15",
        "benefit": "Reduce penalties for fighting with two weapons. Primary hand -2, off-hand -2 (instead of -6/-10)."
    },
    {
        "name": "Improved Two-Weapon Fighting",
        "type": "Combat",
        "prerequisites": "Dex 17, Two-Weapon Fighting, BAB +6",
        "benefit": "Gain second attack with off-hand weapon at -5 penalty."
    }
]

EQUIPMENT = [
    {
        "name": "Longsword",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "15 gp",
        "weight": "4 lbs",
        "description": "Damage: 1d8 (slashing). Critical: 19-20/x2. One-handed weapon."
    },
    {
        "name": "Greatsword",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "50 gp",
        "weight": "8 lbs",
        "description": "Damage: 2d6 (slashing). Critical: 19-20/x2. Two-handed weapon."
    },
    {
        "name": "Rapier",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "20 gp",
        "weight": "2 lbs",
        "description": "Damage: 1d6 (piercing). Critical: 18-20/x2. One-handed weapon. Can use Weapon Finesse."
    },
    {
        "name": "Dagger",
        "category": "Weapon",
        "subcategory": "Simple Melee",
        "cost": "2 gp",
        "weight": "1 lb",
        "description": "Damage: 1d4 (piercing or slashing). Critical: 19-20/x2. Light weapon. Range: 10 ft."
    },
    {
        "name": "Shortsword",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "10 gp",
        "weight": "2 lbs",
        "description": "Damage: 1d6 (piercing). Critical: 19-20/x2. Light weapon."
    },
    {
        "name": "Battleaxe",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "10 gp",
        "weight": "6 lbs",
        "description": "Damage: 1d8 (slashing). Critical: x3. One-handed weapon."
    },
    {
        "name": "Greataxe",
        "category": "Weapon",
        "subcategory": "Martial Melee",
        "cost": "20 gp",
        "weight": "12 lbs",
        "description": "Damage: 1d12 (slashing). Critical: x3. Two-handed weapon."
    },
    {
        "name": "Longbow",
        "category": "Weapon",
        "subcategory": "Martial Ranged",
        "cost": "75 gp",
        "weight": "3 lbs",
        "description": "Damage: 1d8 (piercing). Critical: x3. Range: 100 ft. Requires two hands."
    },
    {
        "name": "Composite Longbow",
        "category": "Weapon",
        "subcategory": "Martial Ranged",
        "cost": "100 gp",
        "weight": "3 lbs",
        "description": "Damage: 1d8 (piercing). Critical: x3. Range: 110 ft. Can add Str bonus to damage. Requires two hands."
    },
    {
        "name": "Shortbow",
        "category": "Weapon",
        "subcategory": "Martial Ranged",
        "cost": "30 gp",
        "weight": "2 lbs",
        "description": "Damage: 1d6 (piercing). Critical: x3. Range: 60 ft. Requires two hands."
    },
    {
        "name": "Light Crossbow",
        "category": "Weapon",
        "subcategory": "Simple Ranged",
        "cost": "35 gp",
        "weight": "4 lbs",
        "description": "Damage: 1d8 (piercing). Critical: 19-20/x2. Range: 80 ft. Reload: move action."
    },
    {
        "name": "Heavy Crossbow",
        "category": "Weapon",
        "subcategory": "Simple Ranged",
        "cost": "50 gp",
        "weight": "8 lbs",
        "description": "Damage: 1d10 (piercing). Critical: 19-20/x2. Range: 120 ft. Reload: full-round action."
    },
    {
        "name": "Chain Shirt",
        "category": "Armor",
        "subcategory": "Light",
        "cost": "100 gp",
        "weight": "25 lbs",
        "description": "AC Bonus: +4. Max Dex: +4. Armor Check Penalty: -2. Spell Failure: 20%."
    },
    {
        "name": "Leather Armor",
        "category": "Armor",
        "subcategory": "Light",
        "cost": "10 gp",
        "weight": "15 lbs",
        "description": "AC Bonus: +2. Max Dex: +6. Armor Check Penalty: 0. Spell Failure: 10%."
    },
    {
        "name": "Studded Leather",
        "category": "Armor",
        "subcategory": "Light",
        "cost": "25 gp",
        "weight": "20 lbs",
        "description": "AC Bonus: +3. Max Dex: +5. Armor Check Penalty: -1. Spell Failure: 15%."
    },
    {
        "name": "Breastplate",
        "category": "Armor",
        "subcategory": "Medium",
        "cost": "200 gp",
        "weight": "30 lbs",
        "description": "AC Bonus: +5. Max Dex: +3. Armor Check Penalty: -4. Spell Failure: 25%."
    },
    {
        "name": "Scale Mail",
        "category": "Armor",
        "subcategory": "Medium",
        "cost": "50 gp",
        "weight": "30 lbs",
        "description": "AC Bonus: +4. Max Dex: +3. Armor Check Penalty: -4. Spell Failure: 25%."
    },
    {
        "name": "Full Plate",
        "category": "Armor",
        "subcategory": "Heavy",
        "cost": "1500 gp",
        "weight": "50 lbs",
        "description": "AC Bonus: +9. Max Dex: +1. Armor Check Penalty: -6. Spell Failure: 35%."
    },
    {
        "name": "Half-Plate",
        "category": "Armor",
        "subcategory": "Heavy",
        "cost": "600 gp",
        "weight": "50 lbs",
        "description": "AC Bonus: +8. Max Dex: +0. Armor Check Penalty: -7. Spell Failure: 40%."
    },
    {
        "name": "Shield, Heavy Wooden",
        "category": "Shield",
        "subcategory": "Shield",
        "cost": "7 gp",
        "weight": "10 lbs",
        "description": "AC Bonus: +2. Armor Check Penalty: -2. Spell Failure: 15%."
    },
    {
        "name": "Shield, Heavy Steel",
        "category": "Shield",
        "subcategory": "Shield",
        "cost": "20 gp",
        "weight": "15 lbs",
        "description": "AC Bonus: +2. Armor Check Penalty: -2. Spell Failure: 15%."
    },
    {
        "name": "Backpack",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "2 gp",
        "weight": "2 lbs",
        "description": "Can hold 2 cubic feet or 30 lbs of equipment."
    },
    {
        "name": "Rope, Hemp (50 ft.)",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "1 gp",
        "weight": "10 lbs",
        "description": "DC 20 Strength check to burst. 2 hit points."
    },
    {
        "name": "Rope, Silk (50 ft.)",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "10 gp",
        "weight": "5 lbs",
        "description": "DC 24 Strength check to burst. 4 hit points. +2 bonus on Use Rope checks."
    },
    {
        "name": "Torch",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "1 cp",
        "weight": "1 lb",
        "description": "Burns for 1 hour, 20-ft. radius bright light, 20-ft. additional dim light. Can be used as improvised weapon (1d3 fire damage)."
    },
    {
        "name": "Potion of Cure Light Wounds",
        "category": "Gear",
        "subcategory": "Potion",
        "cost": "50 gp",
        "weight": "0 lbs",
        "description": "Heals 1d8+1 hit points when consumed."
    },
    {
        "name": "Potion of Cure Moderate Wounds",
        "category": "Gear",
        "subcategory": "Potion",
        "cost": "300 gp",
        "weight": "0 lbs",
        "description": "Heals 2d8+3 hit points when consumed."
    },
    {
        "name": "Bedroll",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "1 sp",
        "weight": "5 lbs",
        "description": "Provides comfortable sleeping arrangement."
    },
    {
        "name": "Rations, Trail (per day)",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "5 sp",
        "weight": "1 lb",
        "description": "Dried food sufficient for one day."
    },
    {
        "name": "Waterskin",
        "category": "Gear",
        "subcategory": "Adventuring",
        "cost": "1 gp",
        "weight": "4 lbs",
        "description": "Holds 1 gallon of liquid (8 lbs when full)."
    }
]

MONSTERS = [
    {
        "name": "Goblin",
        "cr": 0.33,
        "type": "Humanoid",
        "size": "Small",
        "hp": 6,
        "ac": 16,
        "attacks": "Shortsword +2 (1d4/19-20)",
        "special_abilities": "Darkvision 60 ft., +4 Stealth",
        "description": "Small, cruel humanoids that live in dark places."
    },
    {
        "name": "Kobold",
        "cr": 0.25,
        "type": "Humanoid",
        "size": "Small",
        "hp": 5,
        "ac": 15,
        "attacks": "Spear +1 (1d6-1)",
        "special_abilities": "Darkvision 60 ft., Light Sensitivity, +2 Craft (trapmaking)",
        "description": "Cowardly reptilian humanoids that often set traps."
    },
    {
        "name": "Skeleton",
        "cr": 0.33,
        "type": "Undead",
        "size": "Medium",
        "hp": 4,
        "ac": 16,
        "attacks": "Scimitar +0 (1d6) or claw +0 (1d4+1)",
        "special_abilities": "Darkvision 60 ft., DR 5/bludgeoning, immune to cold",
        "description": "Animated bones of the dead, often guarding tombs."
    },
    {
        "name": "Zombie",
        "cr": 0.5,
        "type": "Undead",
        "size": "Medium",
        "hp": 12,
        "ac": 12,
        "attacks": "Slam +2 (1d6+1)",
        "special_abilities": "Darkvision 60 ft., DR 5/slashing, staggered",
        "description": "Shambling undead corpses raised to serve."
    },
    {
        "name": "Orc",
        "cr": 0.33,
        "type": "Humanoid",
        "size": "Medium",
        "hp": 6,
        "ac": 13,
        "attacks": "Falchion +5 (2d4+4/18-20)",
        "special_abilities": "Darkvision 60 ft., Ferocity, Light Sensitivity",
        "description": "Savage raiders who worship strength and battle."
    },
    {
        "name": "Wolf",
        "cr": 1,
        "type": "Animal",
        "size": "Medium",
        "hp": 13,
        "ac": 14,
        "attacks": "Bite +2 (1d6+1 plus trip)",
        "special_abilities": "Low-light vision, Scent, Trip on bite",
        "description": "Pack hunters that roam forests and plains."
    },
    {
        "name": "Giant Rat",
        "cr": 0.33,
        "type": "Animal",
        "size": "Small",
        "hp": 5,
        "ac": 14,
        "attacks": "Bite +1 (1d4 plus disease)",
        "special_abilities": "Low-light vision, Scent, Disease (filth fever)",
        "description": "Oversized rodents found in sewers and dungeons."
    },
    {
        "name": "Giant Spider",
        "cr": 1,
        "type": "Vermin",
        "size": "Medium",
        "hp": 16,
        "ac": 14,
        "attacks": "Bite +2 (1d6 plus poison)",
        "special_abilities": "Darkvision 60 ft., Web, Poison (DC 14, 1d3 Str)",
        "description": "Eight-legged hunters that trap prey in webs."
    },
    {
        "name": "Dire Rat",
        "cr": 0.33,
        "type": "Animal",
        "size": "Small",
        "hp": 5,
        "ac": 15,
        "attacks": "Bite +4 (1d4 plus disease)",
        "special_abilities": "Low-light vision, Scent, Disease (filth fever)",
        "description": "Larger, more aggressive version of giant rats."
    },
    {
        "name": "Ogre",
        "cr": 3,
        "type": "Humanoid",
        "size": "Large",
        "hp": 30,
        "ac": 17,
        "attacks": "Greatclub +7 (2d8+7)",
        "special_abilities": "Darkvision 60 ft., Low-light vision",
        "description": "Brutish giants who delight in murder and mayhem."
    },
    {
        "name": "Troll",
        "cr": 5,
        "type": "Humanoid",
        "size": "Large",
        "hp": 63,
        "ac": 16,
        "attacks": "Bite +9 (1d8+5), 2 claws +9 (1d6+5)",
        "special_abilities": "Darkvision 60 ft., Regeneration 5 (fire/acid), Rend (2d6+7)",
        "description": "Regenerating monsters vulnerable to fire and acid."
    },
    {
        "name": "Owlbear",
        "cr": 4,
        "type": "Magical Beast",
        "size": "Large",
        "hp": 47,
        "ac": 15,
        "attacks": "2 claws +9 (1d6+4), bite +9 (1d6+4)",
        "special_abilities": "Darkvision 60 ft., Low-light vision, Scent",
        "description": "Fearsome cross between giant owl and bear."
    },
    {
        "name": "Gelatinous Cube",
        "cr": 3,
        "type": "Ooze",
        "size": "Large",
        "hp": 50,
        "ac": 4,
        "attacks": "Slam +1 (1d6 plus 1d6 acid)",
        "special_abilities": "Blind, Engulf, Paralysis (DC 13), Transparent",
        "description": "Nearly invisible cube of acidic ooze that fills corridors."
    },
    {
        "name": "Minotaur",
        "cr": 4,
        "type": "Monstrous Humanoid",
        "size": "Large",
        "hp": 45,
        "ac": 14,
        "attacks": "Greataxe +9 (3d6+6/x3) and gore +4 (1d6+2)",
        "special_abilities": "Darkvision 60 ft., Natural Cunning, Powerful Charge",
        "description": "Bull-headed humanoid that hunts in labyrinths."
    },
    {
        "name": "Wight",
        "cr": 3,
        "type": "Undead",
        "size": "Medium",
        "hp": 26,
        "ac": 15,
        "attacks": "Slam +3 (1d4+1 plus energy drain)",
        "special_abilities": "Darkvision 60 ft., Energy Drain, Create Spawn",
        "description": "Undead that drain life energy and create more of their kind."
    },
    {
        "name": "Mummy",
        "cr": 5,
        "type": "Undead",
        "size": "Medium",
        "hp": 60,
        "ac": 20,
        "attacks": "Slam +8 (1d8+7 plus mummy rot)",
        "special_abilities": "Darkvision 60 ft., DR 5/-, Despair, Mummy Rot",
        "description": "Preserved corpses wrapped in ancient bandages."
    },
    {
        "name": "Wraith",
        "cr": 5,
        "type": "Undead",
        "size": "Medium",
        "hp": 47,
        "ac": 15,
        "attacks": "Incorporeal touch +5 (1d6 plus 1d6 Con drain)",
        "special_abilities": "Darkvision 60 ft., Incorporeal, Create Spawn, Sunlight Powerlessness",
        "description": "Incorporeal undead that drain Constitution."
    },
    {
        "name": "Imp",
        "cr": 2,
        "type": "Outsider",
        "size": "Tiny",
        "hp": 16,
        "ac": 17,
        "attacks": "Sting +8 (1d4 plus poison)",
        "special_abilities": "Darkvision 60 ft., Fast Healing 2, Poison, Alternate Form",
        "description": "Small devil often serving as a wizard's familiar."
    },
    {
        "name": "Rust Monster",
        "cr": 3,
        "type": "Aberration",
        "size": "Medium",
        "hp": 27,
        "ac": 18,
        "attacks": "Bite +5 (1d3), touch +0 (rust)",
        "special_abilities": "Darkvision 60 ft., Rust, Scent",
        "description": "Creature that corrodes metal on contact."
    },
    {
        "name": "Gargoyle",
        "cr": 4,
        "type": "Monstrous Humanoid",
        "size": "Medium",
        "hp": 42,
        "ac": 16,
        "attacks": "2 claws +6 (1d4+2), bite +6 (1d4+2), gore +6 (1d4+2)",
        "special_abilities": "Darkvision 60 ft., DR 10/magic, Freeze",
        "description": "Stone-like creatures that animate to attack intruders."
    }
]
