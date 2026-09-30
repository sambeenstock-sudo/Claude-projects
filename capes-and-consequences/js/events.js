// The event deck. Each event is data: when it can happen, what it needs
// (a rival, a sidekick, a sponsor...), and what each choice does.
//
// Text tokens like {rival}, {sidekick}, {place} are filled in by engine.fill.
// Effect keys are applied by engine.applyFx:
//   city media gov approval body burnout cash exposure power wits charm saves casualties
//   injury ('minor'|'major'|'severe'|'random')  heal  cureChronic
//   bond (bound relationship)  bondAll  bondRole {role: n}  addRel  relStatus  marry
//   addRival  rival ('jailed'|'reformed'|'dead'|'retired'|'active')  rivalGrudge  encounter win loss
//   sign (bound offer)  breach (bound sponsor)  renew
//   flag unflag queue press cover skip unmask retire die scandal log kind w
(function (HC) {
  'use strict';

  const EVENTS = [
    // ------------------------------------------------------------------ origins
    {
      id: 'origin', forced: true, title: 'Origin', scene: 'red', art: 'hero', sfx: '{sfx}', cover: 'FIRST ISSUE!',
      caption: '{city}, {year}.',
      text: (run) => {
        const o = HC.data.ORIGINS.find((x) => x.id === run.hero.origin);
        return o.blurb + ' {name} is {age}. Tonight, for the first time, {first} puts on the mask and becomes {hero}. Why?';
      },
      choices: [
        { label: 'To protect people who can’t protect themselves', fx: { city: 8, burnout: 5, flag: 'motive_protect', log: 'Swore to protect {city}.', w: 3, trait: { mercy: 20, team: 8 } }, text: 'You pull a family from a burning tenement before dawn. Nobody knows your name yet.' },
        { label: 'To be somebody. Cameras, crowds, the works.', fx: { media: 10, exposure: 5, flag: 'motive_fame', log: 'Debuted in front of every camera in {city}.', w: 3, trait: { spotlight: 25 } }, text: 'You stop a purse-snatcher directly in front of a TV crew. Nobody knows your name yet, but they will.' },
        { label: 'Because the system failed. Someone has to hit back.', fx: { power: 4, gov: -8, city: 3, flag: 'motive_justice', log: 'Began a one-person war on crime.', w: 3, trait: { mercy: -20, team: -10 } }, text: 'Three dealers wake up zip-tied to a lamppost. The police chief calls it vigilantism.' },
      ],
    },
    {
      id: 'successor_origin', forced: true, title: 'A New Mantle', scene: 'yellow', art: 'hero', sfx: '{sfx}', cover: 'NEW HERO!',
      text: '{predecessor} is gone. The costume doesn’t quite fit yet, and the rivals already know the name. {first} steps out as {hero}.',
      choices: [
        { label: 'Honor the old way', fx: { city: 8, gov: 4, log: 'Took up the mantle from {predecessor}.', w: 5 }, text: 'You patrol the old routes. Some of the shopkeepers cry when they see you.' },
        { label: 'Make it yours. New suit, new rules.', fx: { media: 10, power: 3, log: 'Took over from {predecessor} and made the mantle their own.', w: 5 }, text: 'The first photo of the new costume is on every front page.' },
      ],
    },

    // ------------------------------------------------------------------ everyday crises
    {
      id: 'bank_job', tags: ['fight', 'crowd'], title: 'The Midtown Job', scene: 'yellow', art: 'crowd', sfx: 'BLAM!', w: 3, ew: { golden: 1.5 },
      text: ['Four gunmen in rubber masks have hostages inside {place}. Police snipers are setting up across the street.', 'A crew in clown masks just took {place}. They’ve got twelve hostages and a demand for a helicopter.', 'An armored-car heist gone wrong at {place}. The robbers have barricaded themselves in with customers.'],
      say: 'Nobody move and nobody gets hurt!',
      choices: [
        { label: 'Crash through the skylight', check: { stat: 'power', diff: 45 }, fx: { city: 6, media: 5, saves: 14, win: 1, burnout: 4 }, text: 'Glass rains down, four gunmen go down. The hostages walk out cheering.', fail: { fx: { injury: 'major', city: -3, casualties: 1, saves: 10, burnout: 8 }, text: 'A lucky shot catches you mid-leap. You finish the job bleeding.' } },
        { label: 'Talk them down', check: { stat: 'charm', diff: 50 }, fx: { city: 5, gov: 4, saves: 14, charm: 1, seed: 'spared_thug', trait: { mercy: 6 } }, text: 'Forty minutes of talking. They come out with their hands up.', fail: { fx: { city: -4, media: -3, casualties: 2, saves: 12, burnout: 6 }, text: 'Negotiations collapse. The police storm the building. Two hostages don’t make it.' } },
        { label: 'Let the police handle it', fx: { gov: 5, city: -4, media: -2 }, text: 'The SWAT team gets it done. A reporter asks where {hero} was.' },
        { label: 'Go in hard. Nobody walks out on their feet.', when: (run) => run.traits.mercy <= -25, fx: { gov: -6, city: 6, saves: 14, win: 1, trait: { mercy: -8 }, casualties: 1 }, text: 'Four gunmen leave on stretchers. One of them won’t walk again. The hostages don’t care.' },
      ],
    },
    {
      id: 'tenement_fire', tags: ['fire', 'rescue'], title: 'Five-Alarm', scene: 'red', art: 'fire', sfx: 'FWOOOSH!', w: 3,
      text: ['A tenement on the east side is fully engulfed. The fire chief says the top floor can’t be reached. There are kids up there.', 'A fire at the old mattress factory, converted to apartments without permits. Nobody knows how many people live inside.', 'The nursing home on Elm Street is on fire. Most of the residents can’t walk.'],
      choices: [
        { label: 'Go in through the roof', check: { stat: 'power', diff: 50 }, fx: { city: 9, media: 4, saves: 22, burnout: 5, log: 'Pulled 22 people out of a burning tenement.', w: 3 }, text: 'You come out of the smoke with a child under each arm. Then you go back in.', fail: { fx: { injury: 'major', saves: 9, casualties: 3, city: 2, burnout: 12 }, text: 'The floor gives way. You get some of them out. Not all.' } },
        { label: 'Coordinate the firefighters', check: { stat: 'wits', diff: 45 }, fx: { city: 5, gov: 5, saves: 18 }, text: 'You spot the gap in the fire’s path and walk the ladder crew through it.', fail: { fx: { city: -2, saves: 8, casualties: 2, burnout: 6 }, text: 'Your plan was a minute too slow.' } },
        { label: 'Send {sidekick} in', when: (run, q) => q.has('sidekick'), check: { stat: 'wits', diff: 40 }, fx: { city: 5, saves: 18, bondRole: { sidekick: 8 } }, text: '{sidekick} comes out singed, grinning and carrying three kids.', fail: { fx: { city: -3, saves: 6, bondRole: { sidekick: -12 }, burnout: 10 }, text: '{sidekick} is carried out on a stretcher. They’ll live. They won’t look at you.' } },
      ],
    },
    {
      id: 'train_brakes', tags: ['rescue', 'disaster'], title: 'Runaway Express', scene: 'cyan', art: 'city', sfx: 'SKRRREEE!', w: 2,
      text: 'The 5:15 commuter train has no brakes and 300 passengers. It’s heading for the terminal at Union Station.',
      choices: [
        { label: 'Stand on the tracks and stop it', check: { stat: 'power', diff: 62 }, fx: { city: 12, media: 10, saves: 300, burnout: 6, log: 'Stopped a runaway train with 300 aboard.', w: 5, cover: 'STOPPED A TRAIN!' }, text: 'Sparks, screaming steel, and then silence. The train stops a foot from the terminal wall.', fail: { fx: { injury: 'severe', saves: 240, casualties: 11, city: 2, burnout: 15, log: 'Couldn’t stop the 5:15 in time. Eleven died.', w: 5 }, text: 'You slow it down. Not enough.' } },
        { label: 'Evacuate the front cars', check: { stat: 'wits', diff: 48 }, fx: { city: 7, saves: 280, burnout: 4 }, text: 'Cars one through three are empty when they hit. Twelve injuries, no deaths.', fail: { fx: { saves: 200, casualties: 6, city: -3, burnout: 10 }, text: 'You couldn’t move them fast enough.' } },
      ],
    },
    {
      id: 'cat_tree', title: 'Mittens', scene: 'yellow', art: 'crowd', sfx: 'MEOW!', w: 2, ew: { golden: 2.5, grim: 0.4, cinematic: 0.8 }, cd: 20,
      text: 'A seven-year-old named {civ} flags you down. Their cat is stuck up a very tall tree. A reporter happens to be walking by.',
      choices: [
        { label: 'Rescue Mittens', fx: { city: 4, media: 4, burnout: -4, saves: 1, seed: 'mittens_kid' }, text: 'Front page of the Sunday edition: "HERO SAVES KITTY." Your {family} frames it.' },
        { label: 'No time, there’s real crime', fx: { city: -3, media: -3, burnout: 2, seed: 'snubbed_kid' }, text: '"{hero} Snubs Crying Child," reads the evening edition.' },
      ],
    },
    {
      id: 'earthquake', tags: ['disaster', 'rescue'], title: 'Aftershock', scene: 'yellow', art: 'city', sfx: 'RRRUMBLE!', w: 1.5, cd: 24,
      text: 'A 6.8 quake has flattened three blocks. People are trapped under rubble, and aftershocks keep coming.',
      choices: [
        { label: 'Dig for three days straight', fx: { saves: 60, city: 10, gov: 4, burnout: 18, body: -15, log: 'Dug survivors out of the quake rubble for three days.', w: 4 }, text: 'You stop counting at sixty. You sleep for a day and a half after.' },
        { label: 'Hold up the overpass', check: { stat: 'power', diff: 58 }, fx: { saves: 90, city: 12, media: 8, burnout: 8, cover: 'HELD UP A HIGHWAY!', log: 'Held up a collapsing overpass in the quake.', w: 5 }, text: 'You hold up four thousand tons of concrete while the fire department clears the cars underneath.', fail: { fx: { injury: 'severe', saves: 40, casualties: 9, burnout: 15 }, text: 'Your knees buckle. The overpass comes down with you under it.' } },
      ],
    },
    {
      id: 'chem_spill', tags: ['disaster'], title: 'Green Cloud', scene: 'green', art: 'city', sfx: 'HSSSSS!', w: 2,
      text: 'A tanker has overturned at {place}. A green cloud is drifting toward the elementary school.',
      choices: [
        { label: 'Plug the leak yourself', check: { stat: 'power', diff: 50 }, fx: { saves: 40, city: 8, body: -10 }, text: 'You stop the leak with your bare hands. Your skin itches for a week.', fail: { fx: { injury: 'major', saves: 20, casualties: 4, burnout: 8 }, text: 'The fumes knock you flat.' } },
        { label: 'Work out the wind and evacuate', check: { stat: 'wits', diff: 50 }, fx: { saves: 45, city: 6, gov: 5, wits: 1 }, text: 'You clear the school ninety seconds before the cloud arrives.', fail: { fx: { saves: 25, casualties: 3, city: -4 }, text: 'You misread the wind.' } },
      ],
    },
    {
      id: 'mugging', tags: ['fight'], title: 'Dark Alley', scene: 'night', art: 'city', sfx: 'THWAK!', w: 3, cd: 6,
      text: ['On your way home in civilian clothes you hear a scream from an alley. No time to change.', 'Out of costume at the laundromat, you watch two men follow a woman out the door.', 'Grocery shopping as {first}, you see a man pull a knife on the cashier.'],
      choices: [
        { label: 'Handle it as yourself', fx: { saves: 1, exposure: 12, city: 1, seed: 'alley_witness' }, text: 'Two muggers down. The victim stares at you a beat too long.' },
        { label: 'Run and change first', check: { stat: 'wits', diff: 40 }, fx: { saves: 1, city: 2 }, text: 'You get back in time. Barely.', fail: { fx: { casualties: 1, burnout: 8 }, text: 'By the time you get back, it’s over. The victim didn’t make it.' } },
        { label: 'Call it in and keep walking', fx: { burnout: 6 }, text: 'You tell yourself it’s what anyone would do. You don’t sleep well.' },
      ],
    },
    {
      id: 'meteor', tags: ['disaster'], title: 'Falling Star', scene: 'purple', art: 'city', sfx: 'KA-THOOM!', w: 1, cd: 40, ew: { golden: 1.5, cinematic: 1.3 },
      text: 'A meteor the size of a bus is falling toward {city}. Observatory scientists give you nine minutes.',
      choices: [
        { label: 'Fly up and break it', check: { stat: 'power', diff: 70 }, fx: { saves: 2000, city: 15, media: 15, gov: 10, power: 3, cover: 'SAVED THE CITY!', log: 'Shattered a falling meteor above {city}.', w: 8 }, text: 'The sky lights up like the Fourth of July. {city} will talk about it for a generation.', fail: { fx: { injury: 'severe', saves: 1500, casualties: 40, city: 4, burnout: 20, log: 'Deflected a meteor, but fragments killed 40.', w: 7 }, text: 'You break it, but not cleanly. The fragments hit the harbor district.' } },
        { label: 'Calculate a nudge with the observatory', check: { stat: 'wits', diff: 65 }, fx: { saves: 2000, city: 10, gov: 12, wits: 2, log: 'Talked an observatory into saving {city} from a meteor.', w: 7 }, text: 'Six minutes of math and one precise shove, and the meteor falls into the ocean.', fail: { fx: { saves: 1200, casualties: 60, city: -5, burnout: 20 }, text: 'The math was nearly right.' } },
      ],
    },
    {
      id: 'riot', tags: ['crowd'], title: 'Hot Summer', scene: 'red', art: 'crowd', sfx: 'CRASH!', w: 2, ew: { golden: 0.3, grim: 2.2, cinematic: 1 },
      text: 'A police shooting has set off riots on the south side. The mayor wants you to "restore order." The crowd wants justice.',
      choices: [
        { label: 'Stand between the crowd and the police', check: { stat: 'charm', diff: 55 }, fx: { city: 10, gov: -4, media: 4, burnout: 8, log: 'Stood between rioters and riot police.', w: 3, trait: { mercy: 8 }, seed: 'riot_stand' }, text: 'You take a brick to the shoulder and don’t move. By midnight, both sides go home.', fail: { fx: { city: -5, gov: -6, injury: 'minor', burnout: 10 }, text: 'Nobody listens to a costume.' } },
        { label: 'Break it up with force', fx: { gov: 8, city: -10, media: -5, win: 1, scandal: 1, log: 'Broke up the south side riots by force.', w: 3, trait: { mercy: -12 }, seed: 'riot_force' }, text: 'You clear the streets. The photos of you tackling a teenager run for weeks.' },
        { label: 'Refuse to be the mayor’s muscle', fx: { gov: -10, city: 5, media: 2 }, text: 'You spend the night guarding a pharmacy instead. The mayor calls you a coward.' },
      ],
    },
    {
      id: 'serial_case', tags: ['mystery'], title: 'The Harbor Strangler', scene: 'night', art: 'city', sfx: '…', w: 1.5, eras: ['grim', 'cinematic'], cd: 30,
      text: 'A fourth body has been found at the docks. The detectives are out of leads. The killer mailed the newspaper a riddle.',
      choices: [
        { label: 'Solve the riddle', check: { stat: 'wits', diff: 58 }, fx: { city: 10, gov: 6, wits: 3, saves: 5, burnout: 6, log: 'Caught the Harbor Strangler.', w: 5, cover: 'CASE CLOSED!' }, text: 'The riddle points to a lighthouse keeper with a perfect alibi. The alibi doesn’t survive the night.', fail: { fx: { casualties: 1, burnout: 15, media: -5 }, text: 'You follow the wrong lead. A fifth body turns up.' } },
        { label: 'Stake out the docks every night', fx: { burnout: 14, body: -8, saves: 2, city: 4 }, text: 'Three weeks with no sleep. The killings stop. You never find out why.' },
      ],
    },
    {
      id: 'corrupt_cops', tags: ['mystery'], title: 'Blue Wall', scene: 'night', art: 'city', sfx: 'CLICK.', w: 1.2, eras: ['grim', 'cinematic'], cd: 30,
      text: 'You catch two detectives taking an envelope from a cartel lieutenant at {place}.',
      choices: [
        { label: 'Take the photos to the press', fx: { media: 10, city: 6, gov: -12, exposure: 5, log: 'Exposed corrupt detectives on the cartel payroll.', w: 3, trait: { honesty: 10 }, seed: 'cops_exposed' }, text: 'Three officers are indicted. Your friends on the force stop returning calls.' },
        { label: 'Quietly tell the commissioner', fx: { gov: 6, city: 1 }, text: 'The detectives are reassigned. Nothing else happens.' },
        { label: 'Let it go. You need the police.', fx: { gov: 3, burnout: 6, trait: { honesty: -8 } }, text: 'You tell yourself it’s the long game.' },
      ],
    },
    {
      id: 'alien_probe', tags: ['fight'], title: 'They Came From Beyond', scene: 'purple', art: 'city', sfx: 'VWORP!', w: 1, ew: { golden: 2, grim: 0.3, cinematic: 1.4 }, cd: 30,
      text: 'A silver saucer is hovering over {place} and beaming up parked cars. The army is on its way with tanks.',
      choices: [
        { label: 'Punch the saucer', check: { stat: 'power', diff: 60 }, fx: { city: 10, media: 10, saves: 80, win: 1, cover: 'INVADERS!', log: 'Drove off an alien saucer over {city}.', w: 5 }, text: 'The saucer wobbles, spits out forty Buicks and flees into orbit.', fail: { fx: { injury: 'major', saves: 30, gov: 4 }, text: 'A tractor beam throws you into the river. The army takes it from there.' } },
        { label: 'Try to communicate', check: { stat: 'wits', diff: 55 }, fx: { gov: 8, media: 8, wits: 3, flag: 'first_contact', log: 'Made first contact with visitors from space.', w: 6, seed: 'first_contact' }, text: 'After four hours of prime numbers, they apologize and put the cars back.', fail: { fx: { city: -5, media: -4, burnout: 5 }, text: 'Your gestures are taken as a declaration of war. The tanks arrive.' } },
      ],
    },
    {
      id: 'dam_crack', tags: ['disaster'], title: 'The Dam', scene: 'cyan', art: 'city', sfx: 'KRAKKK!', w: 1.2, cd: 30,
      text: 'The Kessler Dam is cracking. The valley below has twelve thousand people and one road out.',
      choices: [
        { label: 'Hold the dam while they evacuate', check: { stat: 'power', diff: 64 }, fx: { saves: 12000, city: 14, gov: 8, burnout: 12, body: -20, cover: 'HOLDING BACK THE FLOOD!', log: 'Held the Kessler Dam together until the valley was evacuated.', w: 8 }, text: 'Six hours. Your arms stop working at hour four. You keep going anyway.', fail: { fx: { injury: 'severe', saves: 10000, casualties: 90, burnout: 25, log: 'The Kessler Dam broke. Ninety died in the valley.', w: 8 }, text: 'The dam breaks at hour five.' } },
        { label: 'Organize the evacuation', check: { stat: 'wits', diff: 55 }, fx: { saves: 11800, city: 8, gov: 10, burnout: 8 }, text: 'Contraflow on the highway and school buses from four counties. It works.', fail: { fx: { saves: 9000, casualties: 150, city: -8, burnout: 20 }, text: 'The road jams.' } },
      ],
    },
    {
      id: 'blackout', tags: ['crowd', 'disaster'], title: 'Lights Out', scene: 'night', art: 'city', sfx: 'BZZT.', w: 1.5, cd: 20,
      text: 'The whole grid goes down in a heat wave. Looting starts within the hour, and Mercy Hospital’s generators are failing.',
      choices: [
        { label: 'Power the hospital yourself', when: (run) => ['volt', 'fire', 'tech'].includes(run.hero.power), fx: { saves: 120, city: 9, media: 6, burnout: 10, log: 'Powered Mercy Hospital with {power} through the blackout.', w: 4 }, text: 'You spend the night as a human generator. Nobody on life support dies.' },
        { label: 'Patrol the looting districts', fx: { city: 4, gov: 5, burnout: 8, saves: 10, win: 1 }, text: 'You don’t stop it all, but you stop the worst of it.' },
        { label: 'Haul generators to the hospital', fx: { saves: 90, city: 6, burnout: 6, body: -5 }, text: 'You carry diesel generators across town by hand.' },
      ],
    },
    {
      id: 'stadium', tags: ['rescue', 'crowd'], title: 'Bottom of the Ninth', scene: 'yellow', art: 'crowd', sfx: 'KRAK!', w: 1.4, cd: 24,
      text: 'The upper deck at Memorial Stadium is sagging with 50,000 fans inside. Nobody else has noticed.',
      choices: [
        { label: 'Brace it and call an evacuation', check: { stat: 'power', diff: 55 }, fx: { saves: 3000, city: 9, media: 8, log: 'Braced a collapsing stadium deck through a full evacuation.', w: 5 }, text: 'Fifty thousand people file out calmly, not knowing you’re holding up the ceiling.', fail: { fx: { saves: 2500, casualties: 14, injury: 'major', burnout: 12 }, text: 'A section falls before the aisles clear.' } },
        { label: 'Quietly warn stadium security', fx: { saves: 2000, casualties: 3, gov: 4 }, text: 'The evacuation is messy, but it mostly works.' },
      ],
    },
    {
      id: 'copycat', title: 'Copycat', scene: 'cyan', art: 'hero', sfx: 'THUD!', w: 1.2, cd: 30,
      text: 'A teenager in a homemade version of your costume got badly hurt trying to stop a robbery. The papers are blaming you.',
      choices: [
        { label: 'Visit the kid in the hospital', fx: { city: 5, burnout: -3, media: 3, exposure: 3 }, text: 'You sit with them for an hour. They make you promise to sign their cast.' },
        { label: 'Public statement: "Leave it to the pros"', fx: { gov: 5, media: 2, city: -2, seed: 'copycat_quit' }, text: 'Sensible advice, and very boring. The kids ignore it.' },
        { label: 'Offer to train them', when: (run, q) => !q.has('sidekick'), fx: { addRel: 'sidekick', city: 3, gov: -3, flag: 'trained_copycat', trait: { team: 8 } }, text: 'Six months later, the kid has a code name and a better costume.' },
      ],
    },

    // ------------------------------------------------------------------ fame, media, government
    {
      id: 'parade', title: 'Ticker Tape', scene: 'yellow', art: 'crowd', sfx: 'HOORAY!', w: 1.5, ew: { golden: 2.5, grim: 0.3 }, cd: 24, when: (run, q) => run.appr.city > 60,
      text: '{city} wants to throw you a parade down Main Street. The mayor wants to ride in the car with you.',
      choices: [
        { label: 'Ride with the mayor', fx: { city: 5, gov: 8, media: 5, burnout: -4 }, text: 'Confetti everywhere. The mayor gets re-elected on your coattails.' },
        { label: 'Ride alone and wave to the kids', fx: { city: 8, media: 4, gov: -3, burnout: -5 }, text: 'You spend the whole parade signing lunchboxes.' },
        { label: 'Skip it. Parades are for politicians.', fx: { city: -3, gov: -2, burnout: -2 }, text: 'You watch it from a rooftop.' },
      ],
    },
    {
      id: 'talk_show', title: 'Tonight Show', scene: 'magenta', art: 'press', sfx: 'APPLAUSE!', w: 2, ew: { cinematic: 1.6 }, cd: 16, when: (run, q) => run.appr.media > 45,
      text: 'The most-watched late-night host in the country wants you on the couch. Live audience, no retakes.',
      choices: [
        { label: 'Be charming', check: { stat: 'charm', diff: 50 }, fx: { media: 10, city: 5, charm: 2, cash: 2 }, text: 'You kill. The clip of you arm-wrestling the bandleader is everywhere.', fail: { fx: { media: -8, city: -2, burnout: 4, log: 'Bombed on late-night TV.', w: 1 }, text: 'You freeze. The host makes a joke about it for a week.' } },
        { label: 'Talk seriously about crime and poverty', check: { stat: 'charm', diff: 58 }, fx: { city: 8, media: 4, gov: -3 }, text: 'The audience goes quiet, then gives you a standing ovation.', fail: { fx: { media: -5 }, text: 'The host cuts to commercial.' } },
        { label: 'Decline', fx: { burnout: -2 }, text: 'You spend the night on patrol instead.' },
      ],
    },
    {
      id: 'viral_clip', title: 'Caught on Camera', scene: 'magenta', art: 'press', sfx: 'CLICK CLICK', w: 2, eras: ['cinematic'], cd: 14,
      text: 'A bystander’s video shows you snapping at a fan who wanted a selfie mid-rescue. It has 40 million views.',
      choices: [
        { label: 'Apologize on camera', fx: { media: 4, city: 3, burnout: 3 }, text: 'Sincere, short, done. The internet moves on by Thursday.' },
        { label: 'Explain that people were dying', check: { stat: 'charm', diff: 55 }, fx: { media: 6, city: 5 }, text: 'Your explanation goes more viral than the clip did.', fail: { fx: { media: -8, scandal: 1 }, text: '"{hero} doubles down." It gets worse.' } },
        { label: 'Ignore it', fx: { media: -6, burnout: -2 }, text: 'The think-pieces write themselves.' },
      ],
    },
    {
      id: 'movie_rights', title: 'Hollywood Calling', scene: 'magenta', art: 'money', sfx: 'KA-CHING!', w: 1.4, eras: ['cinematic', 'grim'], ew: { cinematic: 2 }, once: true, when: (run, q) => run.appr.media > 55,
      text: 'A studio wants the rights to your life story. They’ve already cast a very handsome actor.',
      choices: [
        { label: 'Sign it', fx: { cash: 40, media: 10, exposure: 15, log: 'Sold the movie rights to their life story.', w: 3, cover: 'NOW A MAJOR MOTION PICTURE!' }, text: 'The trailer gets your origin wrong. Nobody cares, and it opens at number one.' },
        { label: 'Sign it, but demand script approval', check: { stat: 'charm', diff: 55 }, fx: { cash: 30, media: 12, exposure: 8 }, text: 'The movie is actually good. You cry at the premiere.', fail: { fx: { cash: 10, media: -2 }, text: 'They walk away and make an "unauthorized" version.' } },
        { label: 'Refuse', fx: { city: 3, media: -2 }, text: 'They make an "inspired by" movie anyway.' },
      ],
    },
    {
      id: 'merch', title: 'Action Figure', scene: 'yellow', art: 'money', sfx: 'KA-CHING!', w: 1.5, ew: { golden: 1.2, cinematic: 1.6 }, once: true, when: (run, q) => run.appr.city > 50,
      text: 'A toy company wants to make a {hero} action figure with kung-fu grip and a light-up chest emblem.',
      choices: [
        { label: 'License it', fx: { cash: 18, media: 5, city: 3, log: 'Became an action figure.', w: 2 }, text: 'It sells out by Christmas. It’s worth ten times as much still in the box.' },
        { label: 'Only if the profits go to orphanages', fx: { cash: 2, city: 10, media: 6 }, text: 'Every kid in the city has one, and every orphanage has a new roof.' },
      ],
    },
    {
      id: 'registration', title: 'The Registration Act', scene: 'paper', art: 'press', sfx: 'BANG! BANG!', w: 2, eras: ['grim', 'cinematic'], once: true, cover: 'CIVIL WAR?',
      text: 'Congress is voting on the Superhuman Registration Act: real names, fingerprints and federal oversight. You’ve been subpoenaed.',
      choices: [
        { label: 'Register publicly', fx: { gov: 20, exposure: 30, city: -3, media: 4, flag: ['registered', 'govSalary'], log: 'Registered with the federal government.', w: 4, seed: 'registered', trait: { team: 6 } }, text: 'You sign in front of the cameras. Half your peers call you a traitor, and the federal stipend helps.' },
        { label: 'Testify against it', check: { stat: 'charm', diff: 60 }, fx: { city: 10, media: 10, gov: -10, log: 'Testified before Congress and helped defeat the Registration Act.', w: 5 }, text: 'Your testimony is replayed on every network. The bill dies in committee.', fail: { fx: { gov: -15, media: -5, flag: 'outlaw', log: 'Defied the Registration Act and became an outlaw.', w: 5 }, text: 'The bill passes anyway. You are now, technically, a fugitive.' } },
        { label: 'Refuse and go underground', fx: { gov: -20, city: 4, exposure: -10, flag: 'outlaw', log: 'Refused to register and went underground.', w: 5, trait: { spotlight: -10, team: -6 } }, text: 'Your face is on a federal wanted poster.' },
      ],
    },
    {
      id: 'outlaw_raid', tags: ['fight'], title: 'Knock at Midnight', scene: 'night', art: 'city', sfx: 'BAM BAM BAM', w: 2, cd: 16, when: (run, q) => q.flag('outlaw'),
      text: 'A federal task force has traced you to a safehouse. There are thirty agents outside.',
      choices: [
        { label: 'Slip out through the sewers', check: { stat: 'wits', diff: 55 }, fx: { gov: -3, burnout: 6 }, text: 'You’re three miles away before they breach the door.', fail: { fx: { injury: 'minor', gov: -5, cash: -8, burnout: 10 }, text: 'You escape, but you lose the safehouse and everything in it.' } },
        { label: 'Surrender and fight it in court', fx: { gov: 8, cash: -20, skip: 1, unflag: 'outlaw', flag: 'registered', exposure: 30, log: 'Turned themself in to fight the Registration Act in court.', w: 4 }, text: 'Six months of hearings. You come out registered, broke and legal.' },
      ],
    },
    {
      id: 'damages_bill', title: 'Property Damage', scene: 'paper', art: 'money', sfx: 'RIIIP.', w: 2, cd: 16, when: (run) => run.counters.fightsWon > 1,
      text: 'The city has sent you a bill for $30,000 in damage to {place} from your last fight.',
      choices: [
        { label: 'Pay it', when: (run) => run.cash >= 10, fx: { cash: -30, gov: 6, city: 3 }, text: 'Your savings take a hit. The comptroller sends a thank-you note.' },
        { label: 'Contest it in court', check: { stat: 'wits', diff: 50 }, fx: { gov: -2, cash: -3 }, text: 'The judge rules that saving lives counts as a public service. Case dismissed.', fail: { fx: { cash: -40, gov: -5 }, text: 'You lose, and pay court costs on top.' } },
        { label: 'Ignore it', fx: { gov: -10, media: -3 }, text: 'A councilman holds a press conference about "costumed freeloaders."' },
      ],
    },
    {
      id: 'politician', title: 'Endorsement', scene: 'paper', art: 'press', sfx: 'VOTE!', w: 1.4, cd: 16, minAge: 24,
      text: 'Both mayoral candidates want your endorsement. One is honest and losing. The other is winning and will fund a Hero Liaison Office.',
      choices: [
        { label: 'Endorse the honest one', fx: { city: 5, gov: -4, charm: 1, trait: { honesty: 6 } }, text: 'She loses by four points. She sends you a lovely letter.' },
        { label: 'Endorse the winner', fx: { gov: 10, city: -4, media: -2, flag: 'govSalary', seed: 'endorsed_winner', trait: { honesty: -4 } }, text: 'The Liaison Office opens and puts you on retainer.' },
        { label: 'Heroes don’t do politics', fx: { gov: -2, media: 2 }, text: 'Both campaigns quietly hate you.' },
      ],
    },
    {
      id: 'charity_gala', title: 'Black Tie', scene: 'magenta', art: 'money', sfx: 'CLINK!', w: 1.5, cd: 12,
      text: 'The Children’s Hospital gala. $5,000 a plate, and your presence alone could double what they raise.',
      choices: [
        { label: 'Go, and donate', when: (run) => run.cash > 10, fx: { cash: -8, city: 7, media: 5, burnout: -2 }, text: 'You win a signed baseball in the silent auction and donate it back.' },
        { label: 'Go, and work the room', check: { stat: 'charm', diff: 45 }, fx: { city: 4, media: 6, cash: 5, charm: 1, seed: 'gala_billionaire' }, text: 'Three billionaires give you their cards.', fail: { fx: { media: -4 }, text: 'You spill red wine on the guest of honor.' } },
        { label: 'Stay on patrol', fx: { saves: 4, burnout: 2 }, text: 'Someone has to.' },
      ],
    },
    {
      id: 'hero_team', title: 'Assemble!', scene: 'red', art: 'hero', sfx: 'SHAZAM!', w: 1.5, once: true, minAge: 24, when: (run, q) => q.appr > 45,
      text: 'The Vanguard Six, the country’s top super-team, has an open seat and wants you. They have a satellite base.',
      choices: [
        { label: 'Join the Vanguard', fx: { flag: 'team', teamName: 'the Vanguard Six', media: 8, city: 3, burnout: -8, power: 3, log: 'Joined the Vanguard Six.', w: 5, cover: 'THE TEAM-UP!', trait: { team: 12 } }, text: 'Your locker is between a talking gorilla and a Norse god.' },
        { label: 'Stay a solo act', fx: { city: 4, media: -2, trait: { team: -10 } }, text: '{city} needs you on the ground, not in orbit.' },
      ],
    },
    {
      id: 'team_drama', title: 'Trouble on the Satellite', scene: 'purple', art: 'hero', sfx: 'SLAM!', w: 2, cd: 20, when: (run, q) => q.flag('team'),
      text: 'Members of {team} are fighting over leadership. They need a swing vote, and they’re both looking at you.',
      choices: [
        { label: 'Back the veteran', fx: { gov: 4, burnout: 3 }, text: 'Stability wins. The losing side sulks for a year.' },
        { label: 'Run for leader yourself', check: { stat: 'charm', diff: 60 }, fx: { media: 8, burnout: 8, flag: 'team_leader', teamMorale: 6, log: 'Elected leader of {team}.', w: 4 }, text: 'You win five to one, with one abstention from the gorilla.', fail: { fx: { burnout: 8, media: -3 }, text: 'You come third out of two.' } },
        { label: 'Quit the team', fx: { unflag: 'team', burnout: -3, media: -4, log: 'Quit {team}.', w: 2 }, text: 'You leave your badge on the conference table.' },
      ],
    },
    {
      id: 'rival_hero', title: 'New Kid in Town', scene: 'cyan', art: 'hero', sfx: 'SHWING!', w: 1.4, ew: { cinematic: 1.8 }, cd: 30,
      text: 'A new hero called Paragon Prime has shown up in {city}. Perfect teeth, a huge social following and a management team.',
      choices: [
        { label: 'Welcome them and team up', fx: { media: 5, burnout: -4, city: 2 }, text: 'You split the city into districts, and it works surprisingly well.' },
        { label: 'Challenge them publicly', check: { stat: 'power', diff: 58 }, fx: { media: 8, power: 2 }, text: 'You beat them in a charity race. They move to Chicago.', fail: { fx: { media: -8, burnout: 6 }, text: 'You lose, badly, on live TV.' } },
        { label: 'Ignore them', fx: { media: -4 }, text: 'Their approval rating passes yours by spring.' },
      ],
    },
    {
      id: 'autobiography', title: 'Memoir', scene: 'paper', art: 'money', sfx: 'THUMP!', w: 1, once: true, minAge: 30,
      text: 'A publisher offers a big advance for your memoir. They want the "real story."',
      choices: [
        { label: 'Tell everything', fx: { cash: 25, media: 8, exposure: 25, log: 'Published a tell-all memoir.', w: 3, trait: { honesty: 10, spotlight: 8 } }, text: 'It’s a bestseller. Several people you wrote about stop speaking to you.' },
        { label: 'Use a ghostwriter and keep it vague', fx: { cash: 12, media: 2 }, text: 'Critics call it "a very long press release."' },
        { label: 'Say no', fx: {}, text: 'Some things aren’t for sale.' },
      ],
    },
    {
      id: 'costume_redesign', title: 'New Look', scene: 'magenta', art: 'hero', sfx: 'TA-DA!', w: 1, cd: 40,
      text: 'Your costume is looking dated. A famous designer offers a sleek redesign, and your fans are split.',
      choices: [
        { label: 'Debut the new look', fx: { media: 8, city: -2 }, text: 'It trends for a week. Old fans hate it and new fans love it.' },
        { label: 'Keep the classic', fx: { city: 3 }, text: 'A retro fan club forms in your honor.' },
      ],
    },
    {
      id: 'kid_hospital', title: 'Room 312', scene: 'yellow', art: 'hospital', sfx: '♥', w: 1.5, cd: 14,
      text: 'A letter arrives from a kid named {civ} in the children’s cancer ward. They have your poster above their bed.',
      choices: [
        { label: 'Visit in costume', fx: { burnout: -10, city: 3, exposure: 2, seed: 'hospital_kid', trait: { mercy: 4 } }, text: 'You spend the afternoon doing card tricks. It’s the best day you’ve had in months.' },
        { label: 'Send a signed photo', fx: { burnout: -1 }, text: 'They tape it next to the poster.' },
      ],
    },
    {
      id: 'press_ambush', title: 'Stakeout', scene: 'magenta', art: 'press', sfx: 'FLASH!', w: 1.4, cd: 12, when: (run) => run.counters.scandals > 0 || run.appr.media < 40,
      text: 'Reporters are camped outside your hideout entrance, shouting questions.',
      choices: [
        { label: 'Hold an impromptu press conference', fx: { press: 'scandal' }, text: 'You step up to the microphones.' },
        { label: 'Slip out the back', fx: { media: -3, exposure: 4 }, text: 'A photographer gets a blurry shot of you climbing a fence.' },
      ],
    },

    // ------------------------------------------------------------------ sponsors
    {
      id: 'sponsor_offer', title: 'The Offer', scene: 'magenta', art: 'money', sfx: 'KA-CHING!', w: (run) => (run.sponsors.filter((s) => s.active).length >= 2 ? 0.3 : 2.2), ew: { golden: 0.7, cinematic: 1.6 }, cd: 6, needs: ['offer'], minAge: 20,
      text: ['{sponsor} wants you. They’re offering {pay} a year for {years} years. The catch is the contract clause: {clause}.', 'A marketing VP from {sponsor} slides a contract across a restaurant table: {pay} a year for {years} years. Clause seven: {clause}.'],
      choices: [
        { label: 'Sign with {sponsor}', fx: { sign: true }, text: 'You sign in a boardroom with a very good view.' },
        { label: 'Negotiate harder', check: { stat: 'charm', diff: 52 }, fx: { sign: true, cash: 6 }, text: 'They add a signing bonus.', fail: { fx: { media: -2 }, text: 'They walk away. It turns out they have other heroes on their list.' } },
        { label: 'Heroes aren’t billboards', fx: { city: 3 }, text: 'You tear up the offer. Your landlord doesn’t appreciate it.' },
      ],
    },
    {
      id: 'sponsor_appearance', title: 'Contractual Obligation', scene: 'magenta', art: 'money', sfx: 'RING RING', w: 12, cd: 8, needs: ['sponsor'], clause: 'appearance',
      text: '{sponsor} needs you at a store opening in an hour. The police scanner says there’s a hostage situation at {place}.',
      choices: [
        { label: 'Go to the hostage situation', check: { stat: 'power', diff: 45 }, fx: { breach: true, saves: 8, city: 6, log: 'Walked out on {sponsor} to save hostages.', w: 3 }, text: 'Hostages saved and contract broken. {sponsor}’s lawyers are already drafting.', fail: { fx: { breach: true, injury: 'minor', saves: 5 }, text: 'You save most of them. {sponsor} sues anyway.' } },
        { label: 'Cut the ribbon, then go', fx: { casualties: 2, city: -8, media: -6, scandal: 1, log: 'Cut a ribbon for {sponsor} while hostages died.', w: 5 }, text: 'You get there twenty minutes late. It’s on the news for a month.' },
        { label: 'Send {sidekick} to the store', when: (run, q) => q.has('sidekick'), fx: { saves: 8, city: 4, bondRole: { sidekick: -5 } }, text: '{sponsor} is annoyed but accepts. {sidekick} hates wearing the promotional hat.' },
      ],
    },
    {
      id: 'sponsor_scandal', title: 'Recall', scene: 'paper', art: 'money', sfx: 'UH-OH', w: 12, cd: 10, needs: ['sponsor'], clause: 'quiet',
      text: '{sponsor} is in the news: a faulty product has hurt children, and they covered it up. Your contract bars you from criticizing them.',
      choices: [
        { label: 'Speak out anyway', fx: { breach: true, city: 10, media: 8, log: 'Publicly condemned their own sponsor, {sponsor}.', w: 4, trait: { honesty: 12 } }, text: 'You hold a press conference on the steps of {sponsor} HQ. They fire you by fax.' },
        { label: 'Stay silent', fx: { city: -10, media: -8, scandal: 1, cash: 3, log: 'Kept silent about the {sponsor} cover-up.', w: 4, trait: { honesty: -10 } }, text: '"{hero}: Bought and Paid For," says the editorial page.' },
      ],
    },
    {
      id: 'sponsor_logo', title: 'Sellout', scene: 'red', art: 'money', sfx: 'BOOO!', w: 10, cd: 12, needs: ['sponsor'], clause: 'logo', ew: { grim: 2, cinematic: 0.6 },
      text: 'Protesters outside City Hall are holding up photos of the {sponsor} logo on your chest. The crowd is chanting "SELLOUT."',
      choices: [
        { label: 'Rip off the logo', fx: { breach: true, city: 8 }, text: 'The crowd cheers. {sponsor}’s lawyers do not.' },
        { label: 'Wear it proudly', fx: { city: -6, media: -2, cash: 3 }, text: 'You smile and wave. Someone throws a tomato.' },
        { label: 'Donate this year’s fee', fx: { cash: -8, city: 5 }, text: 'You announce that all {sponsor} money goes to food banks. That turns it around.' },
      ],
    },
    {
      id: 'sponsor_renewal', title: 'Renewal', scene: 'magenta', art: 'money', sfx: 'KA-CHING!', w: 4, cd: 4, needs: ['expiring'],
      text: 'Your {sponsor} deal is almost up. They’re offering a renewal with a 20% raise.',
      choices: [
        { label: 'Renew', fx: { renew: true }, text: 'Another two years.' },
        { label: 'Let it lapse', fx: { city: 2 }, text: 'You part on good terms.' },
      ],
    },
    {
      id: 'debt', title: 'Overdue', scene: 'paper', art: 'money', sfx: 'KNOCK KNOCK', w: 4, cd: 8, when: (run) => run.cash < -10,
      text: 'The bank is threatening to repossess your hideout. Being a hero doesn’t pay unless you let it.',
      choices: [
        { label: 'Take a day job', fx: { flag: 'dayJob', burnout: 8, cash: 5, exposure: 5 }, text: 'You work night shifts at a newspaper. The irony isn’t lost on you.' },
        { label: 'Auction off old gear', fx: { cash: 25, media: -2 }, text: 'Your first cape sells for more than your car.' },
        { label: 'Borrow from the wrong people', fx: { cash: 40, flag: 'loanShark', burnout: 5 }, text: 'Money in hand. You’ll worry about the interest later.' },
      ],
    },
    {
      id: 'loan_shark', tags: ['fight'], title: 'Collection Day', scene: 'night', art: 'villain', sfx: 'CRACK!', w: 5, cd: 6, when: (run, q) => q.flag('loanShark'),
      text: 'The Delvecchio family wants their money back with interest. Or they’ll take a favor instead: look the other way on a shipment.',
      choices: [
        { label: 'Pay them', when: (run) => run.cash >= 50, fx: { cash: -60, unflag: 'loanShark' }, text: 'You pay it all back. You’ll never do that again.' },
        { label: 'Look the other way', fx: { unflag: 'loanShark', scandal: 1, city: -8, burnout: 10, log: 'Took mob money and looked the other way.', w: 4, seed: 'mob_money', trait: { honesty: -10 } }, text: 'The shipment gets through. Three weeks later, so do the guns.' },
        { label: 'Take down the whole family', check: { stat: 'power', diff: 55 }, fx: { unflag: 'loanShark', city: 10, gov: 6, win: 1, log: 'Took down the Delvecchio crime family.', w: 4 }, text: 'Forty arrests by morning. Your debt dies with their ledgers.', fail: { fx: { injury: 'major', cash: -20 }, text: 'They were ready for you.' } },
      ],
    },

    // ------------------------------------------------------------------ rivals
    {
      id: 'villain_debut', tags: ['fight'], title: 'Enter {villain}', scene: 'purple', art: 'villain', sfx: 'MWAHAHA!', w: (run, q) => (q.rivals === 0 ? 4 : q.rivals === 1 ? 1.2 : 0.3), cd: 8, needs: ['newVillain'], minAge: 19,
      text: ['A new villain calling themself {villain} has hijacked every TV channel. {villain} {villainStyle}, and has announced that {city} belongs to them.', 'Something new is loose in {city}: {villain}, armed with {gimmick}. Three banks in one night.', 'A calling card at {place}, signed {villain}. The cops have never heard the name. The underworld has.'],
      say: 'I’ve been waiting for you, {hero}.',
      choices: [
        { label: 'Confront them at {place}', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, city: 6, media: 6, rivalGrudge: 25 }, text: 'You win round one. {villain} swears revenge on live TV.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major', media: -4, rivalGrudge: 10 }, text: '{villain} throws you through a billboard and leaves laughing.' } },
        { label: 'Investigate first', check: { stat: 'wits', diff: 50 }, fx: { addRival: true, wits: 2, rivalGrudge: 5, gov: 3 }, text: 'You find out who {villain} really is. That will be useful later.', fail: { fx: { addRival: true, city: -4, casualties: 3 }, text: '{villain} strikes while you’re still reading case files.' } },
      ],
    },
    {
      id: 'rival_returns', tags: ['fight'], title: 'Old Business', scene: 'purple', art: 'villain', sfx: 'HEH HEH HEH', w: 3, once: true, needs: ['returning'], cover: 'THE RETURN!',
      text: '{villain} fought {legend} years ago. Now {villain} is back, older and angrier, and says the old debt passes to you.',
      choices: [
        { label: 'Face them', check: { stat: 'power', diff: 'rival' }, fx: { addRival: 'legacy', encounter: 1, win: 1, city: 8, rivalGrudge: 20, log: 'Faced {villain}, the old enemy of {legend}.', w: 4 }, text: 'You win. The old villain looks at you and says you fight like {legend}.', fail: { fx: { addRival: 'legacy', encounter: 1, loss: 1, injury: 'major' }, text: 'They know every trick. They taught {legend} most of them.' } },
        { label: 'Offer to let the past go', check: { stat: 'charm', diff: 60 }, fx: { addRival: 'legacy', rival: 'reformed', city: 6, log: 'Talked {villain}, {legend}’s old enemy, into retirement.', w: 5 }, text: '{villain} lowers their weapon. "{legend} would never have offered that."', fail: { fx: { addRival: 'legacy', rivalGrudge: 30 }, text: '{villain} laughs in your face.' } },
      ],
    },
    {
      id: 'fallen_villain', tags: ['fight'], title: 'Fallen Hero', scene: 'purple', art: 'villain', sfx: 'KRAKOOM!', w: 3, once: true, when: (run) => !!(run.legacy && run.legacy.fallen), needs: ['newVillain'], cover: 'THE FALLEN!',
      text: 'A figure in a scorched version of {fallen}’s old costume is burning down {place}. {fallen} disgraced the name, and whoever this is has decided to destroy it.',
      choices: [
        { label: 'Stop them', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, city: 6, rivalGrudge: 20 }, text: 'They escape, leaving a message scrawled in ash: "Heroes lie."', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'They fight like someone with nothing to lose.' } },
        { label: 'Listen to their story', check: { stat: 'charm', diff: 55 }, fx: { addRival: true, rivalGrudge: -10, city: 3 }, text: '{fallen} ruined their family, and they can prove it. You don’t know what to say.', fail: { fx: { addRival: true, injury: 'minor' }, text: 'They don’t want to talk.' } },
      ],
    },
    {
      id: 'rival_strike', tags: ['fight'], title: '{rival} Strikes!', scene: 'purple', art: 'villain', sfx: 'KRA-KOOM!', w: (run, q) => q.rivals * 2.2, cd: 3, needs: ['rival'],
      text: ['{rival} is tearing up {place} with {gimmick}. Civilians are running, and the police are pinned down.', '{rival} has poisoned the city’s water supply, and the only antidote is at {place}, guarded by them personally.', '{rival} is on the roof of {place}, holding a hostage over the edge by one hand, just to see what you’ll do.', '{rival} has taken {place}, and they brought {gimmick}. They’re asking for you by name.', 'The news helicopter shows {rival} at {place}. Their {gimmick} has already put six cops in the hospital.'],
      say: ['Come out and play, {hero}!', 'Miss me, {hero}?', 'This time, {hero}, I came prepared.', 'You taught me a lot last time, {hero}. Let me show you.'],
      choices: [
        { label: 'Fight', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', city: 6, media: 4, saves: 15, rivalGrudge: 12, burnout: 4 }, text: '{rival} goes down hard and leaves in handcuffs.', fail: { fx: { encounter: 1, loss: 1, injury: 'random', city: -3, casualties: 2, rivalGrudge: 5, burnout: 6 }, text: '{rival} wins this round and vanishes into the smoke.' } },
        { label: 'Outthink them', check: { stat: 'wits', diff: 'rival', mod: -5 }, fx: { encounter: 1, win: 1, rival: 'jailed', city: 4, gov: 5, wits: 1, rivalGrudge: 8 }, text: 'You lure {rival} into a trap you set three days ago.', fail: { fx: { encounter: 1, loss: 1, city: -5, casualties: 4, burnout: 5 }, text: '{rival} saw it coming.' } },
        { label: 'Protect the civilians and let them go', fx: { encounter: 1, saves: 30, city: 3, media: -3, rivalGrudge: -3 }, text: 'Everyone gets out alive. {rival} gets away with the diamonds.' },
      ],
    },
    {
      id: 'rival_kidnap', title: 'Leverage', scene: 'night', art: 'villain', sfx: '!!!', w: (run) => 2 + run.exposure / 25, cd: 20, needs: ['rival', 'loved'], when: (run) => run.exposure > 25, cover: 'KIDNAPPED!',
      text: 'A package arrives with a photo of {relFull}, your {kin}, tied to a chair. The note is signed by {rival}. Come alone.',
      choices: [
        { label: 'Go alone, like they asked', fx: { relStatus: 'kidnapped', queue: 'kidnap_rescue', burnout: 10 }, text: 'You head for the address on the note.' },
        { label: 'Bring the whole cavalry', when: (run, q) => q.flag('team') || q.has('sidekick'), fx: { relStatus: 'kidnapped', queue: 'kidnap_rescue', flag: 'cavalry', burnout: 8 }, text: 'You don’t go alone. You never go alone.' },
      ],
    },
    {
      id: 'kidnap_rescue', tags: ['fight', 'rescue'], chain: true, title: 'The Warehouse', scene: 'night', art: 'villain', sfx: 'CRASH!', needs: ['kidnapped', 'rival'],
      text: '{relFull} is hanging over a vat of something bubbling. {rival} is holding the lever.',
      say: 'Choose, {hero}. Them, or me behind bars.',
      choices: [
        { label: 'Go for {rel}', check: { stat: 'power', diff: 'rival', mod: -10 }, fx: { relStatus: 'ok', bond: 20, city: 4, rivalGrudge: 10, unflag: 'cavalry', log: 'Rescued their {kin} from {rival}.', w: 5 }, text: 'You catch {rel} in midair. {rival} escapes, but that doesn’t matter right now.', fail: { fx: { relStatus: 'dead', burnout: 30, rivalGrudge: 20, unflag: 'cavalry', deathCause: 'died trying to save their {kin}', log: 'Arrived too late to save {relFull} from {rival}.', w: 8 }, text: 'You were half a second too slow.' } },
        { label: 'Go for {rival}', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', win: 1, encounter: 1, relStatus: 'ok', bond: -20, unflag: 'cavalry' }, text: '{rival} goes down, and {rel} gets out alone and shaking. They never quite forgive you for your choice.', fail: { fx: { relStatus: 'dead', loss: 1, burnout: 35, unflag: 'cavalry' }, text: 'You lose both.' } },
        { label: 'Signal {sidekick} to make the grab', when: (run, q) => q.has('sidekick') && run.flags.cavalry, check: { stat: 'wits', diff: 45 }, fx: { relStatus: 'ok', rival: 'jailed', win: 1, bondRole: { sidekick: 15 }, unflag: 'cavalry', log: 'Rescued their {kin} with {sidekick} and jailed {rival}.', w: 5 }, text: 'While you draw {rival}’s eyes, {sidekick} does the rest. It’s textbook.', fail: { fx: { relStatus: 'ok', injury: 'major', bondRole: { sidekick: -10 }, unflag: 'cavalry' }, text: 'Everyone lives. It isn’t pretty.' } },
      ],
    },
    {
      id: 'rival_parley', title: 'Coffee With the Enemy', scene: 'paper', art: 'villain', sfx: 'SIP.', w: 1.2, cd: 20, needs: ['rival'], rivalFilter: (r) => r.encounters >= 2,
      text: ['{rival} sends a note asking to meet at a diner, unarmed. You’ve fought each other enough times to know each other’s tells.', 'You find {rival} on a rooftop, not fighting, just watching the sunrise. They don’t run. “Sit down,” they say. “Just for a minute.”', 'It’s snowing, it’s Christmas Eve, and you and {rival} are the only two people in an all-night laundromat.'],
      choices: [
        { label: 'Offer them a way out', trait: { mercy: 6 }, check: { stat: 'charm', diff: 'rival' }, fx: { rival: 'reformed', city: 6, media: 6, log: 'Convinced {rival} to go straight.', w: 6, cover: 'REDEMPTION!' }, text: '{rival} is quiet for a long time, then asks what community service looks like.', fail: { fx: { rivalGrudge: 10, burnout: 3 }, text: '"You almost had me." {rival} leaves a tip and walks out.' } },
        { label: 'It’s a trap. Ambush them.', check: { stat: 'power', diff: 'rival', mod: -15 }, fx: { rival: 'jailed', win: 1, encounter: 1, media: -3 }, text: 'It was a genuine peace offering. {rival} goes to jail knowing that.', fail: { fx: { injury: 'minor', rivalGrudge: 25 }, text: 'You attack first, and lose anyway.' } },
        { label: 'Just talk', fx: { rivalGrudge: -15, burnout: -3 }, text: 'You talk about everything except the fighting. It’s weirdly nice.' },
      ],
    },
    {
      id: 'rival_showdown', tags: ['fight'], title: 'The Final Confrontation', scene: 'red', art: 'villain', sfx: 'KRA-KA-THOOM!', w: 4, cd: 16, needs: ['rival'], rivalFilter: (r) => r.encounters >= 4 && r.grudge >= 60, cover: 'THE SHOWDOWN!',
      text: ['This has gone on long enough. {rival} has you on the roof of {place} in the rain, and one of you isn’t walking away.', 'Every fight, every scar, every year: it all comes down to tonight. {rival} is waiting at {place}, alone, the way they always said it would end.', '{rival} has sent a single card to every paper in {city}: a time, a place, and your name. The whole city is watching {place}.'],
      choices: [
        { label: 'End it forever', trait: { mercy: -10 }, check: { stat: 'power', diff: 'rival', mod: 5 }, fx: { rival: 'dead', win: 1, city: 4, gov: 2, media: -4, burnout: 20, log: 'Killed {rival} on a rooftop in the rain.', w: 7 }, text: '{rival} falls. You don’t look down, and you’ll never be sure it was right.', fail: { fx: { injury: 'severe', loss: 1, rivalGrudge: 10, deathCause: 'died in a final battle with {rival}' }, text: '{rival} wins.' } },
        { label: 'Beat them, then spare them', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', win: 1, city: 8, media: 8, rivalGrudge: -20, log: 'Defeated {rival} for good and spared their life.', w: 6 }, text: 'You stand over {rival}. "Not like this." The handcuffs close.', fail: { fx: { injury: 'severe', loss: 1, deathCause: 'died in a final battle with {rival}' }, text: 'Mercy leaves you open.' } },
      ],
    },
    {
      id: 'rival_teamup', tags: ['fight'], title: 'Unholy Alliance', scene: 'purple', art: 'villain', sfx: 'KRAK-A-BOOM!', w: (run) => (run.rivals.filter((r) => r.status === 'active').length >= 2 ? 2.5 : 0), cd: 24, needs: ['rival'],
      text: 'Your enemies have compared notes. {rival} and another of your rivals have teamed up and taken the observatory. The city is getting nervous.',
      choices: [
        { label: 'Take them both', check: { stat: 'power', diff: 'rival', mod: 15 }, fx: { rival: 'jailed', win: 1, city: 12, media: 10, power: 2, log: 'Beat two of their greatest enemies at once.', w: 5, cover: 'TWO-ON-ONE!' }, text: 'You win it, somehow.', fail: { fx: { injury: 'severe', loss: 1, casualties: 5 }, text: 'Two on one turns out as badly as you’d expect.' } },
        { label: 'Turn them against each other', check: { stat: 'wits', diff: 'rival' }, fx: { rival: 'jailed', win: 1, wits: 2, city: 6 }, text: 'One carefully forged letter, and they destroy each other.', fail: { fx: { city: -4, rivalGrudge: 15 }, text: 'They see through it.' } },
      ],
    },
    {
      id: 'rival_retire_letter', title: 'A Letter', scene: 'paper', art: 'villain', sfx: '…', w: 2, cd: 30, needs: ['rival'], rivalFilter: (r) => r.age > 55,
      text: 'A handwritten letter from {rival}: "My hands shake now. I think I’m done. Were we ever really enemies?"',
      choices: [
        { label: 'Write back kindly', fx: { rival: 'retired', burnout: -6, log: '{rival} retired after a kind letter from {hero}.', w: 3 }, text: 'Every year after that, you get a Christmas card.' },
        { label: 'Turn the letter over to the police', fx: { rival: 'jailed', gov: 5, burnout: 3 }, text: 'They arrest an old villain in a garden. The photos are sad.' },
      ],
    },
    {
      id: 'jail_visit', title: 'Visiting Hours', scene: 'paper', art: 'villain', sfx: 'BZZZT', w: 1, cd: 24, needs: ['jailedRival'],
      text: 'The warden says {rival} has been asking for you and won’t explain why.',
      choices: [
        { label: 'Visit', check: { stat: 'charm', diff: 50 }, fx: { rivalGrudge: -20, wits: 2, seed: 'jail_tip', trait: { mercy: 4 } }, text: '{rival} warns you about a bigger player. Then they ask about your family, and you realize it wasn’t a threat.', fail: { fx: { rivalGrudge: 10, burnout: 4 }, text: 'It was a game. {rival} wanted to see you flinch.' } },
        { label: 'Don’t go', fx: {}, text: 'Some doors stay closed.' },
      ],
    },

    // ------------------------------------------------------------------ body
    {
      id: 'checkup', title: 'The Doctor Will See You', scene: 'cyan', art: 'hospital', sfx: 'HMMM…', w: (run, q) => (q.chronic ? 3 : run.age > 35 ? 1.2 : 0.4), cd: 8,
      text: (run) => (HC.engine.chronicCount(run) ? 'Your doctor puts the X-rays up on the lightbox. "That ' + run.injuries.find((i) => i.chronic).part + ' is never going to heal on its own."' : 'Your annual physical. The doctor’s eyebrows go up at the scar tissue.'),
      choices: [
        { label: 'Schedule surgery', when: (run, q) => q.chronic > 0, fx: { cash: -15, cureChronic: true, skip: 1, burnout: -8, log: 'Had reconstructive surgery.', w: 2 }, text: 'Three months of rehab. It hurts, and then it doesn’t.' },
        { label: 'Just give me the painkillers', fx: { burnout: -4, body: 10, flag: 'pills' }, text: 'You take one. Then another.' },
        { label: 'Walk it off', fx: { burnout: 2 }, text: 'You’ve walked off worse.' },
      ],
    },
    {
      id: 'pills', title: 'The Orange Bottle', scene: 'night', art: 'home', sfx: 'RATTLE', w: 3, cd: 10, when: (run, q) => q.flag('pills'),
      text: 'The prescription ran out a month ago. You’ve found other ways to get it, and {family} has noticed.',
      choices: [
        { label: 'Go to rehab', fx: { unflag: 'pills', skip: 1, burnout: -15, cash: -8, bondAll: 5, log: 'Checked into rehab for painkiller addiction.', w: 4 }, text: 'Twelve weeks and twelve steps. You come out clearer than you’ve been in years.' },
        { label: 'You can handle it', fx: { burnout: 10, body: 5, bondAll: -8 }, text: 'Your hands are steady on patrol. Everywhere else, less so.' },
        { label: 'Flush them. Cold turkey.', check: { stat: 'power', diff: 50 }, fx: { unflag: 'pills', burnout: 5 }, text: 'Two weeks of hell, and then you’re free.', fail: { fx: { burnout: 15, body: -10 }, text: 'You last four days.' } },
      ],
    },
    {
      id: 'old_injury', title: 'It Gives Out', scene: 'red', art: 'hospital', sfx: 'POP!', w: (run, q) => q.chronic * 1.5, cd: 12,
      text: (run) => 'Mid-leap across a rooftop at {place}, your ' + ((run.injuries.find((i) => i.chronic) || {}).part || 'knee') + ' just stops working.',
      choices: [
        { label: 'Grab the ledge', check: { stat: 'power', diff: 55 }, fx: { burnout: 5 }, text: 'Fingertips. You hang there, laughing and terrified.', fail: { fx: { injury: 'major', burnout: 8 }, text: 'Four stories. Luckily there’s an awning.' } },
        { label: 'Use {power} to break the fall', check: { stat: 'wits', diff: 45 }, fx: { wits: 1 }, text: 'Improvised but graceful. Nobody saw.', fail: { fx: { injury: 'minor', media: -3 }, text: 'Somebody filmed it, and it’s not graceful.' } },
      ],
    },
    {
      id: 'training', title: 'Montage', scene: 'yellow', art: 'hero', sfx: 'HNNNG!', w: 2, cd: 8,
      text: ['A quiet stretch of months. You could spend it getting stronger or getting smarter.', 'A long winter with nothing on the scanner. Time to work on yourself.', 'You lost a fight you should have won. You watch the news footage forty times, then you go back to the gym.', 'An old master in the mountains agrees to teach you, if you can find the monastery. You find it.'],
      choices: [
        { label: 'Train until you drop', fx: { power: 3, burnout: 5, body: -5 }, text: 'You bench-press a cement mixer. Twice.' },
        { label: 'Study criminology and chemistry', fx: { wits: 3, burnout: 2 }, text: 'Your hideout is stacked with library books.' },
        { label: 'Take acting classes', fx: { charm: 3, burnout: 1 }, text: 'Your press conferences improve noticeably.' },
      ],
    },
    {
      id: 'power_surge', title: 'Surge', scene: 'purple', art: 'hero', sfx: '{sfx}', w: 1, cd: 30,
      text: 'Your {power} is flaring out of control. You flattened a car sneezing this morning.',
      choices: [
        { label: 'Push through it and learn control', check: { stat: 'wits', diff: 50 }, fx: { power: 6, log: 'Their powers evolved.', w: 3, cover: 'POWER UP!' }, text: 'Something clicks. You’re stronger than you’ve ever been.', fail: { fx: { injury: 'minor', city: -5, casualties: 1, burnout: 10 }, text: 'You lose control in public. Someone gets hurt.' } },
        { label: 'Go to the government lab', fx: { power: 3, gov: 6, exposure: 15 }, text: 'They stabilize you. They also keep copies of your files.' },
        { label: 'Take time off until it settles', fx: { skip: 1, burnout: -8 }, text: 'You spend a few months in a cabin.' },
      ],
    },
    {
      id: 'slowing_down', title: 'Half a Step', scene: 'cyan', art: 'hero', sfx: 'HUFF HUFF', w: 2, once: true, minAge: 38,
      text: 'A mugger got away today. Ten years ago you would have caught him before he left the curb.',
      choices: [
        { label: 'Train harder than ever', fx: { power: 2, burnout: 8, body: -5 }, text: 'You’re not getting slower. You’re not.' },
        { label: 'Fight smarter, not harder', fx: { wits: 4, burnout: -3 }, text: 'Experience is its own superpower.' },
        { label: 'Start thinking about the end', fx: { flag: 'thinking_retire', burnout: -5 }, text: 'You buy a book about fly-fishing.' },
      ],
    },

    // ------------------------------------------------------------------ mind
    {
      id: 'nightmares', title: 'Three A.M.', scene: 'night', art: 'home', sfx: '…', w: (run) => (run.burnout > 55 ? 3 : 0), cd: 8,
      text: 'You dream about the people you didn’t save. {casualtyLine}',
      choices: [
        { label: 'See a therapist', fx: { burnout: -15, cash: -4, exposure: 3 }, text: 'She doesn’t flinch at the mask. That helps more than you expected.' },
        { label: 'Talk to {family}', when: (run, q) => q.has('family'), fx: { burnout: -10, bondRole: { family: 6 }, exposure: 2 }, text: 'Kitchen table, tea going cold. You say it all out loud.' },
        { label: 'Go on patrol instead', fx: { burnout: 5, saves: 3 }, text: 'Might as well be useful.' },
      ],
    },
    {
      id: 'lash_out', title: 'Snap', scene: 'red', art: 'press', sfx: 'WHAM!', w: (run) => (run.burnout > 70 ? 3 : 0), cd: 8,
      text: 'A tabloid photographer shoves a camera in your face as you carry an injured child out of a wreck. Something in you snaps.',
      choices: [
        { label: 'Smash the camera', fx: { media: -10, scandal: 1, burnout: -5, log: 'Assaulted a photographer on camera.', w: 3 }, text: 'It’s on every front page: "{hero} GOES BERSERK."' },
        { label: 'Count to ten', check: { stat: 'charm', diff: 50 }, fx: { burnout: 2, media: 2 }, text: 'You breathe and walk past. It takes everything you have.', fail: { fx: { media: -6, scandal: 1 }, text: 'You get to four.' } },
      ],
    },
    {
      id: 'breakdown', forced: true, title: 'Breaking Point', scene: 'night', art: 'home', sfx: '…', when: (run) => run.burnout >= 100, cover: 'BREAKDOWN!',
      text: 'You wake up on the floor of your hideout with no memory of the last two days. This can’t go on.',
      choices: [
        { label: 'Take a real break', fx: { skip: 1, burnout: -60, city: -6, media: -4, cash: -6, log: 'Took six months off after a breakdown.', w: 4 }, text: 'Six months. No mask, no scanner. You learn to sleep again.' },
        { label: 'Push through', fx: { burnout: -35, body: -20, power: -3, log: 'Pushed through a breakdown without stopping.', w: 3 }, text: 'You pull on the mask with shaking hands.' },
        { label: 'Hang it up for good', fx: { retire: 'retired after a breakdown', burnout: -50 }, text: 'You fold the costume and put it in a box.' },
      ],
    },
    {
      id: 'vacation', title: 'Somewhere Warm', scene: 'yellow', art: 'home', sfx: 'AHHHH', w: (run) => (run.burnout > 40 ? 2 : 0.6), cd: 12,
      text: 'A beach. A book. No scanner. Can you actually do it?',
      choices: [
        { label: 'Actually go', when: (run) => run.cash > 5, fx: { cash: -6, burnout: -20, bondAll: 4, city: -2 }, text: 'Nine days. You only check the news twice.' },
        { label: 'Go, but keep the scanner on', fx: { cash: -4, burnout: -6, saves: 4 }, text: 'You stop a jet-ski theft on day two. That was the vacation.' },
        { label: 'Next year', fx: { burnout: 3 }, text: 'Next year.' },
      ],
    },

    // ------------------------------------------------------------------ people
    {
      id: 'meet_someone', title: 'Meet Cute', scene: 'magenta', art: 'home', sfx: '♥', w: (run, q) => (!q.has('partner') && !q.married ? 2.5 : 0), cd: 10, minAge: 20, maxAge: 60,
      text: '{civ} caught you in the rain outside the bookstore and made you laugh twice in five minutes. You haven’t laughed in weeks.',
      choices: [
        { label: 'Ask {civ} to dinner', fx: { addRel: 'partner', burnout: -6, exposure: 4, log: 'Fell for {civ}.', w: 2 }, text: 'Dinner turns into a walk, and the walk turns into sunrise.' },
        { label: 'You can’t drag anyone into this life', fx: { burnout: 4 }, text: 'You walk away. It’s the responsible choice, and it feels awful.' },
      ],
    },
    {
      id: 'proposal', title: 'The Question', scene: 'magenta', art: 'home', sfx: '♥♥♥', w: 3, once: true, needs: ['partner'], when: (run) => { const p = HC.engine.relOf(run, 'partner'); return p && p.bond >= 45 && run.turn - p.since > 6; },
      text: 'It’s been years with {partner}. There’s a ring in your utility belt, and has been for a month.',
      choices: [
        { label: 'Propose', fx: { marry: true, bond: 20, burnout: -10, exposure: 6, log: 'Married {relFull}.', w: 5 }, text: 'Yes. Obviously yes. The wedding is small, and the best man is wanted in three states.' },
        { label: 'Tell them who you really are first', when: (run) => !run.flags.partnerKnows, fx: { flag: 'partnerKnows', bond: 10, marry: true, burnout: -12, exposure: 4, log: 'Revealed their identity to {relFull}, then married them.', w: 5 }, text: '"I KNEW it," they say. "I’ve known for two years."' },
        { label: 'Not yet', fx: { bond: -8 }, text: '{partner} notices you almost said something.' },
      ],
    },
    {
      id: 'baby', title: 'Due in June', scene: 'yellow', art: 'home', sfx: 'WAAAH!', w: 3, once: true, needs: ['partner'], when: (run, q) => q.married && run.age < 48,
      text: '{partner} sits you down. They’re holding a pregnancy test and smiling.',
      choices: [
        { label: 'Cry happy tears', fx: { addRel: 'child', burnout: -8, bondRole: { partner: 10 }, log: 'Became a parent.', w: 5, cover: 'A NEW ARRIVAL!' }, text: 'Seven pounds, three ounces. You’ve never been more afraid of anything.' },
      ],
    },
    {
      id: 'partner_ultimatum', title: 'Me or the Mask', scene: 'night', art: 'home', sfx: 'SLAM!', w: 3, cd: 16, needs: ['partner'], when: (run) => { const p = HC.engine.relOf(run, 'partner'); return p && (p.bond < 40 || run.burnout > 65); },
      text: '{partner} has packed a bag. "You missed the anniversary. You missed my father’s funeral. Me or the mask."',
      choices: [
        { label: 'Choose them. Scale back.', fx: { bond: 25, city: -6, burnout: -12, flag: 'scaledBack' }, text: 'You take the pager off at dinner. Crime goes up two percent, and your life gets better.' },
        { label: 'Choose the mask', fx: { relStatus: 'left', burnout: 12, log: 'Chose the mask over {relFull}.', w: 4 }, text: 'The door clicks shut.' },
        { label: 'Promise to do better', check: { stat: 'charm', diff: 50 }, fx: { bond: 10 }, text: 'They stay for now.', fail: { fx: { relStatus: 'left', burnout: 10 }, text: 'They’ve heard that before.' } },
      ],
    },
    {
      id: 'family_dinner', title: 'Sunday Dinner', scene: 'yellow', art: 'home', sfx: 'CLINK', w: 2, cd: 8, needs: ['family'],
      text: ['Your {kin} {relFull} has made your favorite. The police scanner in your pocket is buzzing.', 'It’s {relFull}’s birthday dinner. The scanner starts buzzing before the candles are lit.'],
      choices: [
        { label: 'Turn it off and stay', fx: { bond: 8, burnout: -8, casualties: 1 }, text: 'Best meal in months. Later you read about what happened across town.' },
        { label: 'Make an excuse and go', fx: { bond: -8, saves: 6, city: 2 }, text: 'Your plate is still on the table when you get back at 2 a.m.' },
      ],
    },
    {
      id: 'family_danger', title: 'Close to Home', scene: 'night', art: 'home', sfx: 'SMASH!', w: (run) => (run.exposure > 60 ? 2 : 0.3), cd: 16, needs: ['loved'],
      text: 'Someone threw a brick through {relFull}’s window. The note says: "WE KNOW, {hero}."',
      choices: [
        { label: 'Move them somewhere safe', fx: { cash: -10, bond: 5, exposure: -10 }, text: 'New town, new name. They hate it, but they’re safe.' },
        { label: 'Hunt down whoever did it', check: { stat: 'wits', diff: 50 }, fx: { exposure: -15, city: 3, saves: 1 }, text: 'A two-bit fence who guessed right. You make sure he forgets.', fail: { fx: { exposure: 8, bond: -5, burnout: 6 }, text: 'The trail goes cold.' } },
      ],
    },
    {
      id: 'sidekick_applies', title: 'The Kid', scene: 'cyan', art: 'hero', sfx: 'TA-DA!', w: (run, q) => (!q.has('sidekick') ? 2 : 0), cd: 14, minAge: 23, when: (run) => run.turn > 6,
      text: 'A teenager with a knack for {power} has been following you across rooftops for a week. Tonight they finally speak up: "Teach me."',
      choices: [
        { label: 'Take them on', fx: { addRel: 'sidekick', burnout: -3, city: 3, log: 'Took on a sidekick.', w: 3 }, text: 'You spend a month on the costume and a year on everything else.' },
        { label: 'Send them home', fx: {}, text: '"Stay in school." You feel like your own parent.' },
      ],
    },
    {
      id: 'sidekick_hurt', title: 'Collateral', scene: 'red', art: 'hospital', sfx: 'CRACK!', w: 1.5, cd: 20, needs: ['sidekick'],
      text: '{sidekick} took a hit meant for you. They’re in the ICU, and their parents are in the waiting room.',
      choices: [
        { label: 'Face the parents', fx: { bond: 10, burnout: 12, exposure: 6 }, text: 'Their mother slaps you. Their father shakes your hand. You deserve both.' },
        { label: 'Bench {sidekick} for a year', fx: { bond: -15, burnout: 4 }, text: 'Safe, and furious with you.' },
        { label: 'Hunt the attacker', fx: { saves: 2, city: 3, burnout: 8, gov: -4, win: 1 }, text: 'You find them in six hours. It isn’t pretty.' },
      ],
    },
    {
      id: 'sidekick_solo', title: 'Leaving the Nest', scene: 'cyan', art: 'hero', sfx: 'WHOOSH', w: 1.5, cd: 30, needs: ['sidekick'], when: (run) => { const s = HC.engine.relOf(run, 'sidekick'); return s && run.turn - s.since > 20; },
      text: '{sidekick} isn’t a kid anymore. They want to go solo in another city under their own name.',
      choices: [
        { label: 'Give your blessing', fx: { relStatus: 'left', city: 3, burnout: 4, log: '{sidekick} graduated to a solo career.', w: 3 }, text: 'You watch them fly off toward Philadelphia. You’re proud, and a bit lost.' },
        { label: 'Ask them to stay as a partner', check: { stat: 'charm', diff: 45 }, fx: { bond: 15, power: 2 }, text: 'Equal billing, and it suits you both.', fail: { fx: { relStatus: 'left', burnout: 8 }, text: 'They go anyway, and not on good terms.' } },
      ],
    },
    {
      id: 'mentor_legacy', title: 'The Old Hero', scene: 'yellow', art: 'hero', sfx: 'TAP TAP', w: 3, once: true, when: (run) => !!(run.legacy && run.legacy.mentor) && !HC.engine.relOf(run, 'mentor'),
      text: '{legend}, retired and gray, is sitting on your rooftop. "I watched you fight tonight. You drop your left shoulder. Want to learn how to fix it?"',
      choices: [
        { label: 'Learn from a legend', fx: { addRel: { role: 'mentor', legacy: true }, power: 3, wits: 3, log: 'Trained under the retired legend {legend}.', w: 4 }, text: 'Every Tuesday for years. {legend} never once says "good job," and you get better anyway.' },
        { label: 'Politely decline', fx: { media: 2 }, text: '{legend} nods. "Stubborn. Good."' },
      ],
    },
    {
      id: 'mentor_found', title: 'The Teacher', scene: 'yellow', art: 'hero', sfx: 'HMM.', w: (run, q) => (!q.has('mentor') && run.age < 30 ? 1.2 : 0), cd: 30,
      text: 'An old retired masked hero runs a boxing gym near the docks. Word is they only train people they think are worth it.',
      choices: [
        { label: 'Earn a spot', check: { stat: 'power', diff: 45 }, fx: { addRel: 'mentor', power: 4 }, text: 'Three rounds and a bloody nose. "Tuesday, 6 a.m. Don’t be late."', fail: { fx: { injury: 'minor' }, text: 'You are not worth it yet.' } },
        { label: 'You don’t need a teacher', fx: {}, text: 'Probably.' },
      ],
    },
    {
      id: 'mentor_counsel', title: 'Tuesday Lessons', scene: 'yellow', art: 'hero', sfx: 'THWAP!', w: 1.5, cd: 12, needs: ['mentor'],
      text: '{mentor} watches you spar and frowns. "You’re fighting angry. What’s going on?"',
      choices: [
        { label: 'Tell them everything', fx: { burnout: -10, bond: 6 }, text: '{mentor} listens, then tells you about their worst year.' },
        { label: 'Just keep sparring', fx: { power: 2, burnout: 2 }, text: 'Harder. Faster. Again.' },
      ],
    },
    {
      id: 'funeral', title: 'Rain at Greenwood', scene: 'night', art: 'home', sfx: '…', w: 1, cd: 40, minAge: 30,
      text: 'Lightbringer, a hero you came up with, died on a routine patrol. The funeral is full of capes.',
      choices: [
        { label: 'Give the eulogy', check: { stat: 'charm', diff: 45 }, fx: { city: 5, media: 4, burnout: 6 }, text: 'There isn’t a dry eye under a single mask.', fail: { fx: { burnout: 10 }, text: 'You can’t finish it.' } },
        { label: 'Stand in the back', fx: { burnout: 10 }, text: 'You leave before anyone sees you cry.' },
        { label: 'Hunt the killer', fx: { burnout: 6, gov: -4, win: 1, city: 3 }, text: 'You don’t sleep until it’s done.' },
      ],
    },

    // ------------------------------------------------------------------ identity
    {
      id: 'reporter', title: 'Nosy Reporter', scene: 'magenta', art: 'press', sfx: 'CLICK', w: (run) => (run.exposure > 45 ? 3 : 0.4), cd: 10,
      text: ['A Pulitzer-winning journalist named {civ} leaves a note on your civilian car: "I know. Let’s talk."', 'A photographer named {civ} has spent a year following you with a long lens. They have a folder of pictures, and one of them shows your face.', 'A young reporter named {civ} walks into your {workplace} and asks for {first} by name. They’re smiling like they’ve won the lottery.'],
      choices: [
        { label: 'Meet and appeal to their ethics', check: { stat: 'charm', diff: 55 }, fx: { exposure: -15, media: 5, trait: { honesty: 6 } }, text: 'They agree to sit on it, in exchange for exclusive interviews.', fail: { fx: { exposure: 15, media: -3 }, text: 'They take notes the whole time.' } },
        { label: 'Plant evidence that points elsewhere', check: { stat: 'wits', diff: 55 }, fx: { exposure: -25, trait: { honesty: -12 }, seed: 'lied_reporter' }, text: 'Your "twin brother" is very convincing.', fail: { fx: { exposure: 20, scandal: 1 }, text: 'They catch the lie. Now it’s a better story.' } },
        { label: 'Threaten them', fx: { exposure: -10, media: -10, scandal: 1, log: 'Threatened a journalist.', w: 3, trait: { mercy: -8, honesty: -6 }, seed: 'threatened_reporter' }, text: 'It works. It also ends up in their memoir.' },
      ],
    },
    {
      id: 'close_call', title: 'Close Call', scene: 'cyan', art: 'home', sfx: 'GULP!', w: 1.5, cd: 12,
      text: ['Your neighbor catches you climbing in your window at 4 a.m. with a bloody lip and part of the costume showing.', 'Your landlord lets themself in to fix the sink and finds a cape drying on the shower rail.', 'At a birthday party, you catch a falling toddler faster than any human could move. Twelve parents saw it.'],
      choices: [
        { label: 'Tell them it was a costume party', check: { stat: 'charm', diff: 45 }, fx: { exposure: 2 }, text: '"Must’ve been some party." They buy it.', fail: { fx: { exposure: 15 }, text: 'They don’t buy it.' } },
        { label: 'Trust them with the truth', fx: { exposure: 8, burnout: -4 }, text: 'Mrs. Castellano starts leaving soup on your windowsill.' },
      ],
    },
    {
      id: 'unmasked', forced: true, title: 'Unmasked', scene: 'red', art: 'press', sfx: 'GASP!', cover: 'UNMASKED!', when: (run) => run.exposure >= 100 && !run.flags.unmasked,
      text: 'Tomorrow’s front page has your face, your name and your address. {name} IS {hero}.',
      choices: [
        { label: 'Own it. Press conference at noon.', fx: { unmask: true, media: 15, city: 5, flag: 'public_identity' }, text: 'You take the mask off in front of the cameras. Sponsors start calling within the hour. So do your enemies.' },
        { label: 'Deny everything', check: { stat: 'charm', diff: 65 }, fx: { exposure: -50, trait: { honesty: -10 } }, text: 'Somehow, with a fake mustache and a well-timed public appearance next to your "impostor," it works.', fail: { fx: { unmask: true, media: -10, scandal: 1 }, text: 'Nobody believes you, and now you look like a liar too.' } },
      ],
    },

    // ------------------------------------------------------------------ age and endings
    {
      id: 'consultant_offer', title: 'Corner Office', scene: 'paper', art: 'money', sfx: 'DING', w: 1.5, once: true, minAge: 42,
      text: 'A private security firm offers you a consulting job: big salary, no mask, and no more being thrown through walls.',
      choices: [
        { label: 'Take it and retire', fx: { cash: 80, retire: 'retired to the private sector' }, text: 'You still check the police scanner every night.' },
        { label: 'Not yet', fx: { burnout: 2 }, text: 'Not yet.' },
      ],
    },
    {
      id: 'body_quits', forced: true, title: 'The Body Says No', scene: 'red', art: 'hospital', sfx: '…', when: (run) => HC.engine.maxBody(run) <= 25 && !run.flags.bodyQuit,
      text: 'The surgeon is blunt: "One more bad hit and you’re in a wheelchair, or worse."',
      choices: [
        { label: 'Listen to the doctor. Retire.', fx: { retire: 'retired on medical advice' }, text: 'You hand in the cape.' },
        { label: 'One more year', fx: { flag: 'bodyQuit', burnout: 10 }, text: 'The surgeon writes "AGAINST MEDICAL ADVICE" in very large letters.' },
      ],
    },
    {
      id: 'last_call', forced: true, title: 'Last Call', scene: 'paper', art: 'home', sfx: '…',
      when: (run, q) => !run.flags.lastCall && (q.years >= HC.engine.careerSpan(run) || run.age >= 74),
      text: (run) => {
        const y = HC.engine.careerYears(run);
        if (run.age >= 55) return 'You’re {age}. Your costume has been let out three times. The kids in capes call you “sir” now. After ' + y + ' years, you can feel it: the end is close.';
        if (HC.engine.chronicCount(run) >= 2) return 'You’re only {age}, but your body has kept score for ' + y + ' years. The people who love you watch you climb the stairs one step at a time, and nobody says anything.';
        return y + ' years behind the mask. You’re {age}, and one morning you wake up and realize you don’t want to put it on today. Or tomorrow.';
      },
      choices: [
        { label: 'Hang it up while you still can', fx: { retire: 'retired at {age} after {career} years' }, text: 'A good career. You got out on your own terms. Not everyone does.' },
        { label: 'Not yet', fx: { flag: 'lastCall', city: 3, burnout: 6 }, text: 'You tighten the belt one more notch. Somewhere, a clock starts ticking.' },
      ],
    },
    {
      id: 'final_bell', forced: true, title: 'The Final Bell', scene: 'night', art: 'hospital', sfx: '…',
      when: (run, q) => run.flags.lastCall && (q.years >= HC.engine.careerSpan(run) + 3 + (HC.hashString(run.seed) % 6) || run.age >= 78),
      text: ['It happens on an ordinary night. A fall you’d have shrugged off twenty years ago, a long time getting up, and a paramedic who recognizes you.', 'Your heart stutters on a rooftop in the rain. It keeps going, but it’s made its point.', 'A kid half your age catches the same bank robber you were chasing, and helps you to your feet afterward. They’re very polite about it.'],
      choices: [
        { label: 'Finally, let it go', fx: { retire: 'retired at {age} after {career} years' }, text: 'You fold the costume one last time. It’s smaller than you remember.' },
        { label: 'Disappear, so they remember you in your prime', fx: { end: { fate: 'vanished', cause: 'walked away after {career} years and was never seen in costume again' } }, text: 'No press conference. No goodbye. Just an empty rooftop, and a legend.' },
        { label: 'One last patrol', fx: { die: 'died on one last patrol after {career} years' }, text: 'They find you at dawn on your favorite rooftop, facing the city.' },
      ],
    },
    {
      id: 'crossroads', title: 'Another Life', scene: 'yellow', art: 'home', sfx: '…', w: (run, q) => (q.years >= 10 ? 1.6 + Math.max(0, 6 - q.spanLeft) * 0.4 : 0), cd: 18,
      text: ['Someone who loves you found you a job listing: normal hours, a pension, weekends off. It’s sitting on the kitchen table, circled in red.', 'A younger hero has been covering your nights while you healed, and the city barely noticed you were gone. You aren’t sure how that feels.', 'An old friend offers you a partnership in a hardware store upstate. “You could just stop, you know. People do.”', 'You fall asleep in the costume, in a chair, at 6 a.m. on a Tuesday, and wake up wondering how many more years you have in you.'],
      choices: [
        { label: 'Take the other life', fx: { retire: 'walked away at {age} for a quieter life' }, text: 'You don’t tell anyone for a week. Then you do, and the world keeps turning, and so do you.' },
        { label: 'Not yet. The city still needs you.', fx: { burnout: 4, city: 2 }, text: 'You put the listing in a drawer. You don’t throw it away.' },
        { label: 'Start training your replacement', when: (run, q) => q.has('sidekick') || q.has('ally'), fx: { bondAll: 6, burnout: -6, flag: 'heirReady' }, text: 'Someone will have to carry this. You might as well make sure they’re good at it.' },
      ],
    },
    {
      id: 'anniversary_gala', title: 'Lifetime Achievement', scene: 'yellow', art: 'crowd', sfx: 'APPLAUSE!', w: 3, once: true, minAge: 45, when: (run) => run.turn > 80 && HC.engine.apprAvg(run) > 50,
      text: 'The Hero’s Guild wants to give you its Lifetime Achievement Award. Everyone assumes it means you’re retiring.',
      choices: [
        { label: 'Accept it and retire', fx: { city: 10, retire: 'retired after a Lifetime Achievement award' }, text: 'Standing ovation. You keep it short.' },
        { label: 'Accept it, and announce you’re not done', fx: { media: 8, city: 5, burnout: 4 }, text: '"Lifetime isn’t over yet." The room goes wild.' },
      ],
    },
    {
      id: 'statue', title: 'In Bronze', scene: 'paper', art: 'city', sfx: '…', w: 3, once: true, when: (run) => !!(run.legacy && run.legacy.statue),
      text: 'You pass the bronze statue of {statue} in Liberty Park. Somebody has left fresh flowers, like they do every week.',
      choices: [
        { label: 'Leave flowers of your own', fx: { burnout: -6, city: 3 }, text: 'You stand there a while. It feels like being given permission.' },
        { label: 'Promise to outdo them', fx: { power: 2, burnout: 3, media: 2 }, text: 'Someday there will be a statue of you across the path.' },
      ],
    },

    // ------------------------------------------------------------------ filler
    {
      id: 'quiet_season', forced: true, title: 'Quiet Years', scene: 'paper', art: 'city', sfx: '…', cd: 0,
      text: ['For once, {city} is quiet. For months the scanner crackles with nothing but traffic.', 'A strange, peaceful stretch. You help an old man with his groceries and nobody asks for an autograph. It might be the best day of your year.', 'Nothing happens. You spend a whole season learning the names of the people on your block.'],
      choices: [
        { label: 'Rest', fx: { burnout: -8, body: 10 }, text: 'You sleep eleven hours.' },
        { label: 'Patrol anyway', fx: { saves: 4, burnout: 2, city: 1 }, text: 'A few purse-snatchers. Nothing major.' },
      ],
    },
    {
      id: 'patrol', tags: ['fight'], title: 'Night Patrol', scene: 'night', art: 'city', sfx: 'THWIP!', w: 2.5, cd: 3,
      text: ['A regular night: a stolen car, a mugging, a jumper on the {place} ledge.', 'The kid who tries to steal your tires tonight is about twelve. Then a real fight breaks out down the block.', 'The scanner won’t shut up: a bar fight, a car on fire, and someone on the ledge at {place}.', 'Full moon, so everyone’s wild tonight: a street race, a break-in, and a jumper at {place}.'],
      choices: [
        { label: 'Take all three', fx: { saves: 5, burnout: 5, city: 2 }, text: 'Home by five a.m.' },
        { label: 'Talk down the jumper, leave the rest', check: { stat: 'charm', diff: 40 }, fx: { saves: 1, burnout: -2, charm: 1, seed: 'saved_jumper' }, text: 'Two hours on a ledge, and they climb back in.', fail: { fx: { casualties: 1, burnout: 12 }, text: 'You said the wrong thing.' } },
        { label: 'Stay home', fx: { burnout: -5, city: -1 }, text: 'Crime goes on without you.' },
        { label: 'Stream the whole patrol live', when: (run) => run.traits.spotlight >= 25 && HC.engine.eraFor(run).id !== 'golden', fx: { media: 8, saves: 4, exposure: 6, burnout: 3 }, text: 'Two million viewers watch you tackle a car thief. The comments are mostly about your jawline.' },
      ],
    },
    {
      id: 'museum_heist', tags: ['mystery'], title: 'The Star of Kashmir', scene: 'purple', art: 'city', sfx: 'SHHH…', w: 1.5, cd: 16,
      text: 'The world’s largest sapphire has vanished from a locked vault at {place}. The insurance company is offering a reward.',
      choices: [
        { label: 'Crack the case', check: { stat: 'wits', diff: 52 }, fx: { cash: 10, wits: 2, gov: 4, media: 4 }, text: 'It was the curator. It’s always the curator.', fail: { fx: { media: -3 }, text: 'The trail goes cold. The sapphire turns up in Monaco.' } },
        { label: 'Leave it to the detectives', fx: {}, text: 'Rich people’s problems.' },
      ],
    },
    {
      id: 'space_mission', tags: ['rescue'], title: 'Houston Calling', scene: 'cyan', art: 'city', sfx: '3…2…1…', w: 0.8, once: true, when: (run) => ['wind', 'gravity', 'might', 'tech'].includes(run.hero.power), ew: { golden: 2 },
      text: 'A satellite repair mission has gone wrong, and three astronauts are drifting. NASA asks if you can fly that high.',
      choices: [
        { label: 'Go to space', check: { stat: 'power', diff: 65 }, fx: { saves: 3, media: 15, gov: 10, city: 8, cover: 'HERO IN SPACE!', log: 'Rescued three astronauts in orbit.', w: 6 }, text: 'You catch them one by one. Earth looks very small from up there.', fail: { fx: { injury: 'major', saves: 2, casualties: 1, burnout: 12 }, text: 'You save two.' } },
        { label: 'Too risky', fx: { gov: -4 }, text: 'They find another way. Barely.' },
      ],
    },
    {
      id: 'multiverse', tags: ['fight'], title: 'Crisis on Infinite Cities', scene: 'purple', art: 'villain', sfx: 'KRZZZZAKK!', w: 0.8, once: true, eras: ['cinematic'],
      text: 'The sky has split open. There are a thousand versions of {city} overhead, and one of them has a version of you that went bad.',
      choices: [
        { label: 'Fight your evil twin', check: { stat: 'power', diff: 65 }, fx: { power: 4, media: 12, city: 8, win: 1, cover: 'CROSSOVER EVENT!', log: 'Defeated their own evil twin from another universe.', w: 6 }, text: 'You win by doing the one thing they never would: you stop to save a bystander.', fail: { fx: { injury: 'severe', burnout: 15 }, text: 'They know every move you know, and some you don’t.' } },
        { label: 'Talk to them', check: { stat: 'charm', diff: 60 }, fx: { burnout: -10, charm: 3, log: 'Talked their evil twin from another universe out of it.', w: 5, seed: 'evil_twin', trait: { mercy: 8 } }, text: 'They were you, just unluckier. You both cry a little.', fail: { fx: { injury: 'major' }, text: 'Turns out you’re stubborn in every universe.' } },
      ],
    },
  ];

  // Tokens computed per run that the generic filler can't know.
  const byId = {};
  for (const ev of EVENTS) {
    byId[ev.id] = ev;
    if (ev.id === 'nightmares') {
      ev.text = (run) =>
        'You dream about the people you didn’t save. ' +
        (run.counters.casualties > 0 ? 'There have been ' + run.counters.casualties + ' of them. You know every name.' : 'So far there haven’t been any, but you dream about the ones there will be.');
    }
  }

  function add(list) {
    for (const ev of list) {
      if (byId[ev.id]) throw new Error('duplicate event id ' + ev.id);
      EVENTS.push(ev);
      byId[ev.id] = ev;
    }
  }

  HC.events = { deck: EVENTS, byId, add };
})((globalThis.HC = globalThis.HC || {}));
