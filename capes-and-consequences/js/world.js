// Per-run world tables: what kind of city this is, the hero's secret, their
// day job, the perk pool, challenge modes and achievements.
(function (HC) {
  'use strict';

  // City types re-weight the deck by scene tag and nudge starting approval.
  const CITY_TYPES = [
    { id: 'port', label: 'Mob Port', short: 'the port city', blurb: 'Five crime families split the docks. The police chief owns a boat he couldn’t possibly afford.', weights: { fight: 1.5, mystery: 1.2 }, start: { gov: -6 } },
    { id: 'boom', label: 'Tech Boomtown', short: 'the boomtown', blurb: 'Glass towers, venture money and lab accidents waiting to happen. Rents double every spring.', weights: { mystery: 1.4, disaster: 1.3 }, start: { media: 6 } },
    { id: 'company', label: 'Company Town', short: 'the company town', blurb: 'Halvorsen Industries owns the mill, the paper, the hospital and most of the council.', weights: { crowd: 1.4 }, start: { gov: 6, city: -6 } },
    { id: 'metro', label: 'Media Capital', short: 'the media capital', blurb: 'Nine TV networks, forty newspapers, and a camera on every corner. Everything you do is content.', weights: { crowd: 1.2 }, start: { media: 10, city: -3 } },
    { id: 'rust', label: 'Rust Belt City', short: 'the rust belt', blurb: 'The factories closed, the bridges rust and the fires start easy. People here remember who showed up.', weights: { fire: 1.5, disaster: 1.3, crowd: 1.2 }, start: { city: 6, media: -6 } },
  ];

  const SECRETS = [
    { id: 'illness', label: 'A slow illness', blurb: 'A doctor found something in your bloodwork. It’s slow. It isn’t going away.' },
    { id: 'gambling', label: 'A gambling problem', blurb: 'Cards, horses, anything with odds. You win big on patrol, and you lose big everywhere else.' },
    { id: 'child', label: 'A child you never met', blurb: 'Somewhere out there is a kid with your eyes. You were nineteen and scared, and you left.' },
    { id: 'sibling', label: 'A sibling gone bad', blurb: 'Your twin took the same accident differently. They’re out there, and they’re not a hero.' },
    { id: 'stolen', label: 'A stolen name', blurb: 'The name on your birth certificate belonged to a dead kid. Yours was worse.' },
  ];

  const JOBS = [
    { id: 'reporter', label: 'Reporter', place: 'the newsroom', pay: 2, ranks: ['stringer', 'staff reporter', 'columnist', 'managing editor'], blurb: 'Good cover. Bad when they assign you to cover yourself.' },
    { id: 'doctor', label: 'ER Doctor', place: 'the ER', pay: 4, ranks: ['resident', 'attending', 'chief resident', 'head of emergency medicine'], blurb: 'The best pay and the worst hours. You will patch up people you punched.' },
    { id: 'cop', label: 'Police Officer', place: 'the precinct', pay: 2, ranks: ['patrol officer', 'detective', 'sergeant', 'captain'], blurb: 'Inside information, and a badge that says you shouldn’t be doing the other job.' },
    { id: 'teacher', label: 'Teacher', place: 'the high school', pay: 1, ranks: ['substitute', 'teacher', 'department head', 'principal'], blurb: 'Summers off. Kids who notice everything.' },
    { id: 'grad', label: 'Grad Student', place: 'the lab', pay: 1, ranks: ['first-year', 'PhD candidate', 'postdoc', 'professor'], blurb: 'Poverty, but the lab has equipment you could never afford.' },
    { id: 'none', label: 'Full-time hero', place: 'the hideout', pay: 0, ranks: ['hero'], blurb: 'No cover story and no paycheck. All hero, all the time.' },
  ];

  // Perk mods are read by the engine: check_<stat>, tag_<scene>, move, rival,
  // media, stress, calm, heal, chronic, income, sponsor, bond, *_up.
  const PERKS = [
    { id: 'thick_skin', name: 'Thick Skin', desc: 'Every injury does 30% less damage.' },
    { id: 'second_wind', name: 'Second Wind', desc: 'The first time you flatline, you come back. Guaranteed.' },
    { id: 'iron_will', name: 'Iron Will', desc: 'High stress no longer hurts your odds.' },
    { id: 'ageless', name: 'Ageless', desc: 'Age doesn’t slow you down or sap your power.' },
    { id: 'old_wounds', name: 'Old Wounds', desc: 'Permanent injuries make you meaner. They help Power checks instead of hurting them.' },
    { id: 'adaptive', name: 'Unpredictable', desc: 'Villains can’t learn your tricks. They never get ready for you.' },
    { id: 'media_darling', name: 'Media Darling', desc: 'Good press lands 40% harder. Better Charm odds.', mods: { media: 0.4, check_charm: 0.05 } },
    { id: 'street_smart', name: 'Street Smart', desc: 'Better odds on every Wits check.', mods: { check_wits: 0.07 } },
    { id: 'brawler', name: 'Brawler', desc: 'Better odds on every Power check.', mods: { check_power: 0.07 } },
    { id: 'silver_tongue', name: 'Silver Tongue', desc: 'Better odds on every Charm check.', mods: { check_charm: 0.08 } },
    { id: 'nemesis_hunter', name: 'Nemesis Hunter', desc: 'Better odds against every villain who knows your name.', mods: { rival: 0.08 } },
    { id: 'first_responder', name: 'First Responder', desc: 'Better odds at fires, rescues and disasters.', mods: { tag_fire: 0.1, tag_rescue: 0.1, tag_disaster: 0.08 } },
    { id: 'detective', name: 'World’s Greatest Detective', desc: 'Much better odds on mysteries.', mods: { tag_mystery: 0.15 } },
    { id: 'crowd_whisperer', name: 'Crowd Whisperer', desc: 'Much better odds with riots, rallies and crowds.', mods: { tag_crowd: 0.15 } },
    { id: 'zen', name: 'Zen', desc: 'Stress hits 25% softer and fades faster.', mods: { stress: 0.25, calm: 1.5 } },
    { id: 'field_medic', name: 'Field Medic', desc: 'You heal faster and injuries rarely become permanent.', mods: { heal: 4, chronic: 0.3 } },
    { id: 'merch_king', name: 'Merch King', desc: 'A little money every season, and sponsors pay 30% more.', mods: { income: 2, sponsor: 0.3 } },
    { id: 'family_first', name: 'Family First', desc: 'Every kindness to the people you love counts for more.', mods: { bond: 0.5 } },
    { id: 'signature_style', name: 'Signature Style', desc: 'Your signature power moves are much more reliable.', mods: { move: 0.1 } },
    { id: 'power_surge', name: 'Power Surge', desc: 'A permanent jump in raw Power.', mods: { power_up: 7 } },
    { id: 'quick_study', name: 'Quick Study', desc: 'A permanent jump in Wits.', mods: { wits_up: 7 } },
    { id: 'natural_charm', name: 'Natural Charisma', desc: 'A permanent jump in Charm.', mods: { charm_up: 7 } },
    { id: 'terror', name: 'Terror of the Night', desc: 'Criminals fear you. Better odds in fights and against villains.', mods: { check_power: 0.05, rival: 0.06 }, when: (run) => run.traits.mercy <= -30 },
    { id: 'beacon', name: 'Beacon of Hope', desc: 'People want to believe in you. Better Charm odds, stronger bonds.', mods: { check_charm: 0.06, bond: 0.3 }, when: (run) => run.traits.mercy >= 30 },
    { id: 'ghost', name: 'Ghost', desc: 'Nobody sees you coming. Your identity fades fast and mysteries get easier.', mods: { tag_mystery: 0.1 }, when: (run) => run.traits.spotlight <= -30 },
    { id: 'icon', name: 'Icon', desc: 'You were born for cameras. Press and sponsors love you.', mods: { media: 0.3, sponsor: 0.3 }, when: (run) => run.traits.spotlight >= 30 },
    // One signature perk per power.
    { id: 'p_water', power: 'water', name: 'Tidal Wall', desc: 'Your water moves are unstoppable against fire and disaster.', mods: { move: 0.12, tag_fire: 0.1 } },
    { id: 'p_volt', power: 'volt', name: 'Chain Lightning', desc: 'Your lightning jumps between enemies.', mods: { move: 0.12, tag_fight: 0.08 } },
    { id: 'p_fire', power: 'fire', name: 'Controlled Burn', desc: 'Precision fire. Your moves stop causing collateral damage.', mods: { move: 0.12, tag_crowd: 0.06 } },
    { id: 'p_might', power: 'might', name: 'Unbreakable', desc: 'You heal like a myth.', mods: { move: 0.1, heal: 4 } },
    { id: 'p_speed', power: 'speed', name: 'Second Gear', desc: 'Faster than you knew you could go. Rescues are nearly guaranteed.', mods: { move: 0.12, tag_rescue: 0.12 } },
    { id: 'p_wind', power: 'wind', name: 'Updraft', desc: 'You can lift a crowd out of danger.', mods: { move: 0.12, tag_disaster: 0.1 } },
    { id: 'p_mind', power: 'mind', name: 'Hive Voice', desc: 'You can calm a thousand minds at once.', mods: { move: 0.12, tag_crowd: 0.12 } },
    { id: 'p_tech', power: 'tech', name: 'Mark II Armor', desc: 'New armor. Better in every fight.', mods: { move: 0.1, check_power: 0.06 } },
    { id: 'p_shadow', power: 'shadow', name: 'Night Terror', desc: 'Villains fear the dark now. Better odds against them.', mods: { move: 0.12, rival: 0.08 } },
    { id: 'p_ice', power: 'ice', name: 'Absolute Zero', desc: 'Nothing burns near you.', mods: { move: 0.12, tag_fire: 0.12 } },
    { id: 'p_gravity', power: 'gravity', name: 'Event Horizon', desc: 'You can pin anything to the ground.', mods: { move: 0.12, tag_fight: 0.08 } },
    { id: 'p_sonic', power: 'sonic', name: 'Brown Note', desc: 'One note ends a riot.', mods: { move: 0.12, tag_crowd: 0.1 } },
    { id: 'undying', power: 'necro', name: 'Deathless', desc: 'The first time your body gives out, you simply get back up.' },
    { id: 'p_size', power: 'size', name: 'Colossus', desc: 'At full height, disasters are just weather.', mods: { move: 0.12, tag_disaster: 0.12 } },
  ];

  const MODES = [
    { id: 'nomask', label: 'No Mask', desc: 'Everyone knows who you are from day one.', unlock: 'unmasked' },
    { id: 'broke', label: 'Broke', desc: 'Start $40k in debt. No sponsor will touch you.', unlock: 'broke' },
    { id: 'grim', label: 'Grim Era Only', desc: 'The whole career happens in the Grim ’n’ Gritty age.', unlock: 'grim_end' },
    { id: 'chaos', label: 'Chaos', desc: 'Random time jumps and a deck that reshuffles its odds every issue.', unlock: 'veteran' },
  ];

  const ACHIEVEMENTS = [
    { id: 'legend', name: 'Living Legend', desc: 'Earn an S grade.', test: (r, d) => d.grade === 'S', unlocks: { origins: ['time'] } },
    { id: 'redeemer', name: 'The Redeemer', desc: 'Reform three villains in one career.', test: (r) => r.counters.rivalsReformed >= 3, unlocks: { origins: ['reformed'] } },
    { id: 'short', name: 'Gone Too Soon', desc: 'Die within five years of your first issue.', test: (r) => r.over.fate === 'died' && r.turn < 20, unlocks: { powers: ['necro'] } },
    { id: 'giant', name: 'Ten Thousand', desc: 'Save 10,000 lives in one career.', test: (r) => r.counters.saves >= 10000, unlocks: { powers: ['size'] } },
    { id: 'unmasked', name: 'Face Value', desc: 'Get unmasked.', test: (r) => r.flags.unmasked && !r.mods.includes('nomask'), unlocks: { modes: ['nomask'] } },
    { id: 'broke', name: 'Flat Broke', desc: 'End a career $30k or more in debt.', test: (r) => r.cash <= -30, unlocks: { modes: ['broke'] } },
    { id: 'grim_end', name: 'Darkest Timeline', desc: 'End a career during the Grim ’n’ Gritty era.', test: (r) => HC.engine.eraFor(r).id === 'grim', unlocks: { modes: ['grim'] } },
    { id: 'veteran', name: 'Long Box Collector', desc: 'Finish five careers.', test: (r, d, m) => m.runs >= 5, unlocks: { modes: ['chaos'] } },
    { id: 'mayor', name: 'Mayor Cape', desc: 'Get elected mayor.', test: (r) => r.over.fate === 'mayor' },
    { id: 'heel', name: 'Heel Turn', desc: 'Become the villain.', test: (r) => r.over.fate === 'villain' },
    { id: 'storyteller', name: 'Origin Complete', desc: 'Finish your origin storyline.', test: (r) => r.arc.done },
    { id: 'crossover', name: 'Event Survivor', desc: 'Survive two crossover events in one career.', test: (r) => r.counters.crossovers >= 2 },
    { id: 'untouchable', name: 'Untouchable', desc: 'Twenty years without a broken bone.', test: (r) => r.counters.bones === 0 && r.turn >= 80 },
    { id: 'full_house', name: 'Full House', desc: 'Retire married, with a child and a loyal sidekick.', test: (r) => r.flags.married && r.rels.some((x) => x.role === 'child' && x.status === 'ok') && r.rels.some((x) => x.role === 'sidekick' && x.status === 'ok') },
    { id: 'callbacks', name: 'Everything Comes Back', desc: 'See five of your old choices come back around.', test: (r) => r.counters.callbacks >= 5 },
    { id: 'signature', name: 'Signature Move', desc: 'Use your signature power move ten times.', test: (r) => r.counters.moves >= 10 },
  ];

  HC.world = { CITY_TYPES, SECRETS, JOBS, PERKS, MODES, ACHIEVEMENTS };
})((globalThis.HC = globalThis.HC || {}));
