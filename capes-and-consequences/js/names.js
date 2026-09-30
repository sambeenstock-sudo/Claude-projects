// Name tables and generators: heroes, villains, civilians, brands, places.
(function (HC) {
  'use strict';

  const FIRST = [
    'Marisol', 'Dev', 'Theo', 'Ada', 'Jonah', 'Priya', 'Luis', 'Wren', 'Kofi', 'Imani', 'Silas',
    'Noor', 'Hana', 'Rafael', 'June', 'Otis', 'Bea', 'Mateo', 'Yuki', 'Cass', 'Tobias', 'Ines',
    'Rory', 'Dalia', 'Felix', 'Nia', 'Arlo', 'Esme', 'Omar', 'Greta', 'Sami', 'Lena', 'Ike',
    'Rosa', 'Caleb', 'Mina', 'Hector', 'Tallulah', 'Jin', 'Vera', 'Bram', 'Zora', 'Emeka', 'Lucia',
  ];
  const LAST = [
    'Vega', 'Okafor', 'Lindqvist', 'Park', 'Mbeki', 'Castellano', 'Hart', 'Nakamura', 'Doyle',
    'Abernathy', 'Quint', 'Reyes', 'Sato', 'Kowalski', 'Adeyemi', 'Brandt', 'Moreau', 'Chen',
    'Halloran', 'Petrov', 'Salazar', 'Achebe', 'Fairweather', 'Ibarra', 'Voss', 'Kaur', 'Blackwood',
    'Oyelaran', 'Duarte', 'Finch', 'Rasmussen', 'Tanaka', 'Mercer', 'Delacroix', 'Nwosu', 'Pike',
  ];

  // Each power has its own words for hero names, SFX and a signature color.
  const POWERS = [
    { id: 'water', label: 'Hydrokinesis', names: ['Riptide', 'Undertow', 'Maelstrom', 'Tidebreaker', 'Squall'], sfx: 'SPLASSH!', color: '#1a9fd8' },
    { id: 'volt', label: 'Electrokinesis', names: ['Arclight', 'Livewire', 'Thunderclap', 'Voltage', 'Spark'], sfx: 'ZZRAKK!', color: '#ffd21f' },
    { id: 'fire', label: 'Pyrokinesis', names: ['Blaze', 'Cinder', 'Firebrand', 'Kindle', 'Solaris'], sfx: 'FWOOSH!', color: '#e4222b' },
    { id: 'might', label: 'Super-strength', names: ['Paragon', 'Bulwark', 'Titan', 'Ironclad', 'Juggernaut'], sfx: 'KRA-KOOM!', color: '#d6307c' },
    { id: 'speed', label: 'Super-speed', names: ['Blur', 'Quickstep', 'Velocity', 'Streak', 'Mach'], sfx: 'VWOOOM!', color: '#ff7a1a' },
    { id: 'wind', label: 'Flight', names: ['Skylark', 'Gale', 'Zephyr', 'Nightjar', 'Condor'], sfx: 'WHOOSH!', color: '#6ec6e8' },
    { id: 'mind', label: 'Telepathy', names: ['Oracle', 'Mindspire', 'Psyche', 'Cerebra', 'Whisper'], sfx: 'MMMMNN!', color: '#b04fd8' },
    { id: 'tech', label: 'Power armor', names: ['Ironwing', 'Cog', 'Gadgeteer', 'Rivet', 'Dynamo'], sfx: 'KLANG!', color: '#8a96a8' },
    { id: 'shadow', label: 'Shadow-walking', names: ['Nocturne', 'Umbra', 'Midnight', 'Gloam', 'Raven'], sfx: 'SHHHK!', color: '#3a3f7a' },
    { id: 'ice', label: 'Cryokinesis', names: ['Frostbite', 'Rime', 'Glacier', 'Hailstone', 'Snowcap'], sfx: 'KRRSSH!', color: '#8fe0f0' },
    { id: 'gravity', label: 'Gravity control', names: ['Graviton', 'Heavyweight', 'Orbit', 'Singularity', 'Anchor'], sfx: 'WHUMMM!', color: '#2fae4d' },
    { id: 'sonic', label: 'Sonic scream', names: ['Siren', 'Echo', 'Banshee', 'Resonance', 'Crescendo'], sfx: 'SKREEEE!', color: '#ff4fa8' },
    { id: 'necro', label: 'Undying', names: ['Revenant', 'Lazarus', 'Grave', 'Deathless', 'Wight'], sfx: 'KRRRK\u2026', color: '#7fae8a', locked: true },
    { id: 'size', label: 'Size-shifting', names: ['Colossus', 'Titanfall', 'Skyscraper', 'Goliath', 'Atlas'], sfx: 'BOOM. BOOM.', color: '#c46b2a', locked: true },
  ];

  const TITLES = ['Captain', 'Doctor', 'Lady', 'Mister', 'The', 'Kid', 'Major', 'Ms.'];

  // Origins set starting stats and flavor. Stats: power, wits, charm (0-100).
  const ORIGINS = [
    { id: 'lab', label: 'Lab Accident', blurb: 'A night-shift intern, a cracked containment vessel, and a flash that rewrote your cells.', power: 58, wits: 55, charm: 40, cash: 4, exposure: 10 },
    { id: 'alien', label: 'Last of a Dying World', blurb: 'Your rocket landed in a cornfield. Earth\'s yellow sun does the rest.', power: 70, wits: 40, charm: 45, cash: 2, exposure: 5 },
    { id: 'rich', label: 'Grieving Heir', blurb: 'Your parents\' fortune buys the gear. Their murder supplies the reason.', power: 40, wits: 70, charm: 50, cash: 60, exposure: 15 },
    { id: 'mutant', label: 'Teenage Mutant', blurb: 'It showed up at sixteen, in the middle of algebra. It never went away.', power: 60, wits: 45, charm: 50, cash: 1, exposure: 20 },
    { id: 'relic', label: 'Cursed Relic', blurb: 'The amulet from the estate sale whispers at night. It also grants you power.', power: 62, wits: 50, charm: 38, cash: 3, exposure: 8 },
    { id: 'military', label: 'Super-Soldier Program', blurb: 'Project LONGBOW made you. The government believes it still owns you.', power: 64, wits: 50, charm: 35, cash: 12, exposure: 25, gov: 65 },
    { id: 'legacy', label: 'Inherited Mantle', blurb: 'Your aunt wore the cape for twenty years. She left it to you in her will.', power: 50, wits: 50, charm: 58, cash: 8, exposure: 12, city: 58 },
    { id: 'cosmic', label: 'Cosmic Rays', blurb: 'The shuttle crossed a radiation storm. Three crew died. You came back glowing.', power: 66, wits: 52, charm: 42, cash: 6, exposure: 30, media: 60 },
    { id: 'time', label: 'Time-Displaced', blurb: 'You were born in 2291. A chrono-accident dropped you here with a head full of history that hasn\u2019t happened yet.', power: 55, wits: 68, charm: 45, cash: 2, exposure: 18, locked: true },
    { id: 'reformed', label: 'Reformed Villain', blurb: 'You spent six years as a supervillain called Nightshade. Now you\u2019re trying to make up for it, and nobody believes you.', power: 62, wits: 58, charm: 40, cash: 10, exposure: 40, city: 35, gov: 30, locked: true },
  ];

  const VILLAIN_PREFIX = ['Doctor', 'Baron', 'Madame', 'Mister', 'Count', 'Professor', 'General', 'Queen', 'The'];
  const VILLAIN_CORE = [
    'Voltmaw', 'Entropy', 'Blackglass', 'Mayhem', 'Carrion', 'Gilded Hand', 'Ruin', 'Hex', 'Vesper',
    'Scrapjaw', 'Chimera', 'Malice', 'Cobalt', 'Mothwing', 'Grimalkin', 'Static', 'Wraithe', 'Dredge',
    'Nullvoid', 'Ashmonger', 'Kingpin', 'Tallyman', 'Leviathan', 'Pallor', 'Skullduggery', 'Jackal',
  ];
  const VILLAIN_STYLES = [
    { id: 'brute', label: 'brute', power: [60, 85], line: 'hits like a freight train' },
    { id: 'tech', label: 'mad scientist', power: [50, 75], line: 'builds doomsday machines in a leased warehouse' },
    { id: 'mystic', label: 'sorcerer', power: [55, 80], line: 'deals in curses and small print' },
    { id: 'mastermind', label: 'crime boss', power: [40, 65], line: 'owns half the council and all the docks' },
    { id: 'monster', label: 'monster', power: [65, 90], line: 'crawled out of the harbor and stayed' },
    { id: 'trickster', label: 'trickster', power: [45, 70], line: 'thinks the whole city is a joke, and wants you to laugh' },
    { id: 'elemental', label: 'living element', power: [60, 88], line: 'stopped being a person a long time ago' },
    { id: 'beast', label: 'animal hybrid', power: [58, 82], line: 'is more animal every time you see them' },
    { id: 'assassin', label: 'assassin', power: [55, 80], line: 'has never missed, and doesn’t intend to start' },
    { id: 'android', label: 'rogue machine', power: [55, 85], line: 'calculated that the world runs better without you' },
    { id: 'zealot', label: 'cult leader', power: [45, 72], line: 'has three thousand followers who would die for them' },
  ];

  // Per-style signatures, so two brutes don't fight the same way.
  const GIMMICKS = {
    brute: ['fists that crack concrete', 'a wrecking-ball chain', 'skin like wet granite', 'a roar that shatters glass', 'a stolen bulldozer blade for a shield'],
    tech: ['a swarm of drone wasps', 'a freeze ray built from a microwave', 'a mech suit with too many arms', 'hijacked traffic lights', 'a shrink cannon that mostly works'],
    mystic: ['cursed playing cards', 'shadows that bite', 'a book that reads you back', 'fog that whispers your secrets', 'puppets made of rope and bad luck'],
    mastermind: ['a city council on the payroll', 'a web of blackmail files', 'hired muscle in matching suits', 'a trick cane and a trick smile', 'an army of lawyers'],
    trickster: ['joy buzzers that stop hearts', 'laughing gas in the ventilation', 'a deck of razor-edged playing cards', 'balloons full of something green', 'a trick flower that sprays acid'],
    elemental: ['a body of living fire', 'skin of cracking ice', 'a storm inside their chest', 'sand that pours through any crack', 'a touch that turns things to glass'],
    beast: ['claws that go through steel', 'a howl that summons the city’s strays', 'a bite with a venom nobody can cure', 'a nose that can track you across the state', 'wings, recently'],
    assassin: ['a blade for every occasion', 'a sniper rifle and infinite patience', 'poisons nobody has catalogued', 'a list with your name at the top', 'the ability to stand perfectly still for days'],
    android: ['a mind that runs a million simulations a second', 'a body they can rebuild overnight', 'control of every traffic light and elevator', 'a copy of your fighting style, improved', 'a face that can be anyone’s'],
    zealot: ['followers in every police precinct', 'sermons broadcast on every channel', 'a relic that makes people believe', 'a prophecy with your name in it', 'a compound nobody who enters ever leaves'],
    monster: ['acid spit', 'tentacles from the storm drains', 'a hide that eats bullets', 'a hunger for copper wire', 'a scream only dogs can hear, and then everyone'],
  };
  const EPITHETS = ['the Undefeated', 'Prime', 'the Unbroken', 'Supreme', 'the Returned', 'Ascendant', 'the Hero-Breaker'];

  const BRANDS = [
    'Hexacorp', 'Zing! Cola', 'Apex Motors', 'Starlite Cereal', 'Kessler Pharma', 'OmniMart',
    'Titan Tires', 'Nova Mobile', 'Bolt Energy Drink', 'Glimmer Cosmetics', 'Pinnacle Bank',
    'Rocket Burger', 'Vantage Watches', 'Sunburst Airlines', 'Meridian Oil', 'Cloudnine Mattresses',
  ];

  const CITIES = ['Harbor City', 'New Carthage', 'Port Meridian', 'Granite Falls', 'Bay Haven', 'Summit City', 'Ashford Heights'];

  const PLACES = [
    'the Harbor Bridge', 'City Hall', 'the elevated monorail', 'the night market', 'the Science Museum',
    'Pier 9', 'the Kessler Dam', 'Midtown Savings & Loan', 'Memorial Stadium', 'the Old Cathedral',
    'the airport', 'the chemical plant', 'the subway tunnels', 'the city zoo', 'Mercy Hospital',
    'the courthouse steps', 'the observatory', 'the shipyards', 'the Grand Hotel', 'Union Station',
  ];

  const SIDEKICK_NAMES = ['Kid Comet', 'Sparrow', 'Pip', 'Jet', 'Scout', 'Firefly', 'Minnow', 'Rook', 'Flicker', 'Bolt Jr.', 'Wisp', 'Lark'];

  function person(rng) {
    return rng.pick(FIRST) + ' ' + rng.pick(LAST);
  }

  function heroName(rng, power) {
    const core = rng.pick(power.names);
    return rng.chance(0.3) ? rng.pick(TITLES) + ' ' + core : core;
  }

  // Names that fit each kind of villain; otherwise the general pool.
  const STYLE_NAMES = {
    brute: ['Bulldozer', 'Slab', 'Ironjaw', 'Rhinoceros', 'Juggernaut Jones', 'Mauler', 'Tonnage'],
    tech: ['Doctor Voltage', 'Gearhead', 'The Tinkerer', 'Professor Null', 'Circuitbreaker', 'Mechanika'],
    mystic: ['The Hexmonger', 'Baron Grimoire', 'Madame Vesper', 'The Hollow Saint', 'Mister Midnight', 'Crowley Crane'],
    mastermind: ['The Chairman', 'Kingpin Kale', 'The Broker', 'Mister Sterling', 'The Accountant', 'Silk'],
    monster: ['Leviathan', 'The Thing in the Harbor', 'Gorgorath', 'Mandible', 'Brackwater', 'The Swarm'],
    trickster: ['The Harlequin', 'Mister Giggles', 'Punchline', 'Jackanapes', 'The Merry Widow', 'Whoopee'],
    elemental: ['Pyre', 'Hoarfrost', 'Maelstrom', 'Sandstorm', 'Cinder', 'Glassblower'],
    beast: ['The Jackal', 'Rat King', 'Komodo', 'Nighthawk', 'Wolfsbane', 'The Mongrel'],
    assassin: ['Silhouette', 'Red Wraith', 'Deadline', 'Nine Lives', 'The Undertaker', 'Quietus'],
    android: ['Unit Zero', 'MANTIS', 'Replicant', 'Omnitron', 'The Perfect Machine', 'Sentinel-7'],
    zealot: ['The Shepherd', 'Father Ember', 'The Prophet', 'Mother Mercy', 'The Hierophant', 'Brother Ash'],
  };
  function villainName(rng, taken, style) {
    const own = STYLE_NAMES[style];
    for (let i = 0; i < 20; i++) {
      if (own && i < 10 && rng.chance(0.65)) {
        const n = rng.pick(own);
        if (!taken || !taken.includes(n)) return n;
        continue;
      }
      const core = rng.pick(VILLAIN_CORE);
      const name = rng.chance(0.45) ? rng.pick(VILLAIN_PREFIX) + ' ' + core : core;
      if (!taken || !taken.includes(name)) return name;
    }
    return 'Nemesis ' + rng.int(2, 9);
  }

  const CLAUSES = [
    { id: 'appearance', label: 'Mandatory appearances', desc: 'Show up to their events when they call.' },
    { id: 'quiet', label: 'Non-disparagement', desc: 'Never criticize the company in public.' },
    { id: 'logo', label: 'Logo on the costume', desc: 'Their logo goes on your chest.' },
    { id: 'exclusive', label: 'Exclusivity', desc: 'No other sponsors while signed.' },
  ];

  function sponsorOffer(rng, run) {
    const taken = run.sponsors.filter((s) => s.active).map((s) => s.brand);
    const brands = BRANDS.filter((b) => !taken.includes(b));
    const era = HC.engine ? HC.engine.eraFor(run) : { payMult: 1 };
    const fame = (run.appr.media + run.appr.city) / 2;
    const base = 3 + Math.round(fame / 12) + rng.int(0, 4);
    return {
      id: 'sp' + rng.int(1000, 9999),
      brand: rng.pick(brands.length ? brands : BRANDS),
      pay: Math.max(2, Math.round(base * era.payMult)),
      seasons: rng.int(6, 12),
      clause: rng.pick(CLAUSES).id,
    };
  }

  HC.data = Object.assign(HC.data || {}, {
    FIRST, LAST, POWERS, ORIGINS, VILLAIN_STYLES, BRANDS, CITIES, PLACES, SIDEKICK_NAMES, CLAUSES, GIMMICKS, EPITHETS,
  });
  HC.names = { person, heroName, villainName, sponsorOffer };
})((globalThis.HC = globalThis.HC || {}));
