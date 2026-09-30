// The city at street level: the people on your block, the districts that
// get safer or worse, chases, gear, and the mid-career challenge offers.
(function (HC) {
  'use strict';

  const E = () => HC.engine;
  const local = (run, id) => E().localOf(run, id);
  const kidAge = (run) => { const k = local(run, 'kid'); return k ? k.age + Math.floor(run.turn / 4) : 0; };

  const CITY = [
    // ---------------------------------------------------------------- challenge offers (scheduled by the engine)
    {
      id: 'contract_offer', forced: true, title: 'A Challenge', scene: 'paper', art: 'press', sfx: 'RING RING', kindLabel: 'Challenge',
      text: (run, ctx) => {
        const c = HC.world.CONTRACTS.find((x) => x.id === ctx.contract);
        return (c ? c.pitch : 'Someone has a proposition for you.') + ' The deal: {contract}.';
      },
      choices: [
        { label: 'Take the challenge', fx: { contract: true }, text: 'You shake on it. The clock starts now.' },
        { label: 'Not now', fx: { burnout: -2 }, text: 'Maybe next time.' },
      ],
    },

    // ---------------------------------------------------------------- your block
    {
      id: 'local_bodega_robbed', local: true, kindLabel: 'Your block', title: 'Corner Store', scene: 'night', art: 'city', sfx: 'CRASH!', w: 1.6, cd: 16, tags: ['fight'],
      text: 'Three guys with bats are wrecking the bodega. {bodega}, who has sold you coffee every morning for years, is behind the counter with their hands up.',
      choices: [
        { label: 'Go in as yourself, right now', fx: { saves: 1, exposure: 10, local: { bodega: 20 }, win: 1, districtSafety: 3 }, text: 'Bats on the floor, three guys on the sidewalk. {bodega} looks at you for a long moment and says nothing, ever.' },
        { label: 'Suit up first', check: { stat: 'power', diff: 42 }, fx: { saves: 1, win: 1, local: { bodega: 10 }, city: 3, districtSafety: 3 }, text: 'Two minutes to change, ten seconds to finish it.', fail: { fx: { local: { bodega: -10 }, cash: -3 }, text: 'By the time you’re back, they’re gone, and so is the register.' } },
        { label: 'Pay for the damage anonymously', fx: { cash: -8, local: { bodega: 8 }, burnout: 4 }, text: 'An envelope under the door. {bodega} reopens on Monday.' },
      ],
    },
    {
      id: 'local_bodega_gift', local: true, kindLabel: 'Your block', title: 'On the House', scene: 'yellow', art: 'home', sfx: 'DING!', w: (run) => ((local(run, 'bodega') || {}).mood >= 60 ? 1.8 : 0), cd: 16,
      text: '{bodega} slides a sandwich across the counter and won’t take your money. “For whoever keeps this block safe. Tell them thanks.”',
      choices: [
        { label: '“I’ll pass it on.”', fx: { burnout: -10, body: 5 }, text: 'Best sandwich of your life. You’re pretty sure {bodega} knows.' },
        { label: 'Insist on paying', fx: { burnout: -4, local: { bodega: 4 } }, text: 'You leave a big tip in the charity jar instead.' },
      ],
    },
    {
      id: 'local_bodega_rent', local: true, kindLabel: 'Your block', title: 'For Lease', scene: 'paper', art: 'money', sfx: '…', w: 1.1, once: true, minIssue: 8,
      text: 'The landlord tripled the rent. {bodega} is closing the store after twenty-two years. The whole block is signing a petition.',
      choices: [
        { label: 'Pay the difference yourself', when: (run) => run.cash >= 15, fx: { cash: -15, local: { bodega: 25 }, city: 3, districtSafety: 4 }, text: 'A mystery benefactor. The store stays. The block throws a party.' },
        { label: 'Have a word with the landlord', check: { stat: 'charm', diff: 55 }, fx: { local: { bodega: 15 }, districtSafety: 3 }, text: 'In costume. The landlord reconsiders.', fail: { fx: { local: { bodega: -5 }, gov: -3 }, text: 'The landlord calls the police. The store closes.' } },
        { label: 'It’s not your business', fx: { local: { bodega: -15 } }, text: 'It becomes a phone store. You buy your coffee somewhere worse.' },
      ],
    },
    {
      id: 'local_cabbie_tip', local: true, kindLabel: 'Your block', title: 'Fare', scene: 'night', art: 'city', sfx: 'HONK', w: 1.5, cd: 14, tags: ['mystery'],
      text: '{cabbie} flags you down from the cab rank at 3 a.m. “I drove two guys to the old cannery tonight. They tipped with bloody money. Thought you should know.”',
      choices: [
        { label: 'Check out the cannery', check: { stat: 'wits', diff: 50 }, fx: { saves: 6, win: 1, gov: 4, local: { cabbie: 10 } }, text: 'A smuggling crew and six people in a shipping container. {cabbie} is the hero of the story, as far as you’re concerned.', fail: { fx: { burnout: 6 }, text: 'The cannery is empty. Whatever was there is gone.' } },
        { label: 'Slip {cabbie} some cash for the tip', fx: { cash: -3, local: { cabbie: 12 } }, text: '“Keep your money.” They keep it anyway.' },
      ],
    },
    {
      id: 'local_cabbie_chase', local: true, kindLabel: 'Your block', title: 'Follow That Car!', scene: 'yellow', art: 'city', sfx: 'SKRRRT!', w: 1.5, cd: 16, tags: ['fight'],
      text: 'A getaway car blows past you with the bank’s money. {cabbie}’s cab is idling at the curb. “Get in. I’ve been waiting my whole life for someone to say it.”',
      choices: [
        { label: '“Follow that car!”', game: 'chase', check: { stat: 'wits', diff: 50 }, fx: { saves: 3, win: 1, city: 5, local: { cabbie: 15 }, log: 'Rode {cabbie}’s cab through a car chase.', w: 2 }, text: 'They corner the getaway car at the docks. {cabbie} is laughing like a maniac.', fail: { fx: { cash: -4, local: { cabbie: 5 } }, text: 'They lose the car at the bridge. {cabbie} is thrilled anyway, and so is the damage bill.' } },
        { label: 'Go after them yourself', check: { stat: 'power', diff: 52 }, fx: { saves: 3, win: 1, city: 4 }, text: 'Over the rooftops, straight to the drop-off.', fail: { fx: { injury: 'minor' }, text: 'They’re faster than you on four wheels.' } },
      ],
    },
    {
      id: 'local_kid_fan', local: true, kindLabel: 'Your block', title: 'Number One Fan', scene: 'cyan', art: 'home', sfx: 'WOW!', w: (run) => (kidAge(run) < 15 ? 1.6 : 0), cd: 14,
      text: '{kid}, the kid from your block, has a {hero} lunchbox, a {hero} poster, and a homemade cape. Today they ask {first} if heroes are ever scared.',
      choices: [
        { label: '“All the time. They go anyway.”', fx: { local: { kid: 15 }, burnout: -4 }, text: '{kid} nods very seriously and tucks that away somewhere important.' },
        { label: '“Heroes are for comic books.”', fx: { local: { kid: -15 } }, text: 'They take the cape off. You feel terrible for a week.' },
        { label: 'Show them a card trick instead', fx: { local: { kid: 6 }, burnout: -6 }, text: 'They make you do it eleven more times.' },
      ],
    },
    {
      id: 'local_kid_trouble', local: true, kindLabel: 'Your block', title: 'Wrong Crowd', scene: 'night', art: 'city', sfx: '…', w: (run) => (kidAge(run) >= 13 && kidAge(run) < 19 && !local(run, 'kid').fate ? 2 : 0), once: true,
      text: '{kid} is older now, and running with a crew from {district}. Tonight you watch them keep lookout outside a warehouse break-in.',
      choices: [
        { label: 'Talk to them, as yourself', check: { stat: 'charm', diff: 50 }, fx: { local: { kid: 25 }, exposure: 6 }, text: 'You sit on the curb and talk until the sun comes up. They go home.', fail: { fx: { local: { kid: 5 } }, text: 'They don’t want to hear it from you. But they heard it.' } },
        { label: 'Scare them straight in costume', fx: { local: { kid: -10 }, win: 1, districtSafety: 3 }, text: 'You break up the job. The kid runs. They hate you now, a little.' },
        { label: 'Get them a job at the bodega', fx: { local: { kid: 15, bodega: 5 } }, text: 'Stocking shelves. {kid} complains about it every day, and never misses a shift.' },
      ],
    },
    {
      id: 'local_kid_grown', local: true, kindLabel: 'Your block', title: 'All Grown Up', scene: 'yellow', art: 'hero', sfx: '!', w: (run) => (kidAge(run) >= 19 && !local(run, 'kid').fate ? 5 : 0), once: true,
      text: (run) => {
        const m = local(run, 'kid').mood;
        return m >= 65 ? '{kid}, the kid from your block, is grown up now. They’re standing on your roof in a homemade costume, and it’s actually good. “I learned from watching you.”' : m >= 40 ? '{kid}, the kid from your block, is grown up now, and wearing a police uniform. “Somebody has to do it by the book.”' : '{kid}, the kid from your block, is grown up now. You find them in a warehouse, in a mask, running a crew. “You were never there for this block. I am.”';
      },
      choices: [
        { label: 'Tell them you’re proud of them', when: (run) => local(run, 'kid').mood >= 40, fx: { kidGrow: true, burnout: -8 }, text: 'They try not to cry. They fail.' },
        { label: 'Try to talk them out of it', when: (run) => local(run, 'kid').mood < 40, check: { stat: 'charm', diff: 62 }, fx: { local: { kid: 40 }, kidGrow: true, trait: { mercy: 8 } }, text: 'It takes all night. They take the mask off.', fail: { fx: { kidGrow: true }, text: 'They put the mask back on and walk away.' } },
        { label: 'Take them down', when: (run) => local(run, 'kid').mood < 40, fx: { kidGrow: true, burnout: 8, districtSafety: 3 }, text: 'You break up the crew, and they get away, and they’ll be back.' },
      ],
    },
    {
      id: 'local_block_party', local: true, kindLabel: 'Your block', title: 'Block Party', scene: 'yellow', art: 'crowd', sfx: 'WOOO!', needs: ['safeDistrict'], w: 1.8, cd: 20,
      text: '{district} is throwing its first block party in ten years. There’s a banner across the street: THANK YOU, {hero}. {bodega} is running the grill, and {cabbie} brought a sound system.',
      choices: [
        { label: 'Show up in costume', fx: { city: 6, media: 4, burnout: -12, exposure: 3, local: { bodega: 5, cabbie: 5, kid: 5 } }, text: 'You dance badly for two hours. It’s on the front page.' },
        { label: 'Show up as {first} and just enjoy it', fx: { burnout: -16, bondAll: 4 }, text: 'Nobody knows it’s your party. That’s the best part.' },
      ],
    },

    // ---------------------------------------------------------------- districts
    {
      id: 'district_falls', local: true, kindLabel: 'The city', title: 'No-Go Zone', scene: 'night', art: 'crowd', sfx: 'BANG BANG', needs: ['hotDistrict'], w: 2.6, cd: 10, tags: ['crowd', 'fight'],
      text: 'While you were busy elsewhere, {district} fell. The gangs run the streets, the cabs won’t go there, and the police only go in fours.',
      choices: [
        { label: 'Take it back, block by block', check: { stat: 'power', diff: 55 }, fx: { districtSafety: 25, saves: 30, win: 1, burnout: 12, city: 6, log: 'Took back {district} block by block.', w: 3 }, text: 'Three weeks of nights. By the end, kids are playing in the street again.', fail: { fx: { districtSafety: 8, injury: 'minor', burnout: 12 }, text: 'You take back two blocks. The rest will take longer.' } },
        { label: 'Organize the neighbors', check: { stat: 'charm', diff: 52 }, fx: { districtSafety: 20, city: 8, gov: 2, trait: { team: 4 } }, text: 'A neighborhood watch, porch lights on, and you on call. It works.', fail: { fx: { districtSafety: 5, burnout: 6 }, text: 'Too many people are too scared to join.' } },
        { label: 'Leave it to the police', fx: { gov: 4, city: -6, districtSafety: -5 }, text: 'The police say they have it under control. They don’t.' },
      ],
    },
    {
      id: 'district_turf', local: true, kindLabel: 'The city', title: 'Turf', scene: 'red', art: 'city', sfx: 'SCREECH', w: 1.4, cd: 14, tags: ['fight'], needs: ['rival'],
      text: '{rival} is moving in on {district}, buying up buildings and leaning on shop owners. Nobody will say it out loud, but everyone knows who’s behind it.',
      choices: [
        { label: 'Hit their new operation', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', districtSafety: 12, city: 4 }, text: 'You dismantle it one building at a time.', fail: { fx: { encounter: 1, loss: 1, injury: 'minor', districtSafety: -6 }, text: '{rival} was expecting you.' } },
        { label: 'Follow the money', check: { stat: 'wits', diff: 'rival' }, fx: { encounter: 1, districtSafety: 10, gov: 6 }, text: 'Shell companies, a crooked zoning board, and a very embarrassing audit.', fail: { fx: { rivalGrudge: 6, burnout: 6 }, text: 'The paper trail ends in a shredder.' } },
      ],
    },

    // ---------------------------------------------------------------- chases
    {
      id: 'chase_rooftops', title: 'Rooftop Run', scene: 'night', art: 'city', sfx: 'THUD THUD THUD', w: 1.6, cd: 10, tags: ['fight'],
      text: ['A jewel thief in a black bodysuit just went out a skylight at {place} and is running the rooftops toward the river.', 'A pickpocket grabbed a briefcase full of bearer bonds on {place}, and they’re fast. Really fast.'],
      choices: [
        { label: 'Give chase', game: 'chase', check: { stat: 'power', diff: 50 }, fx: { saves: 1, win: 1, city: 4, media: 3 }, text: 'You tackle them on the last roof before the river. The jewels bounce everywhere.', fail: { fx: { burnout: 6, media: -2 }, text: 'They jump the gap you can’t make. Gone.' } },
        { label: 'Cut them off at the bridge', check: { stat: 'wits', diff: 50 }, fx: { saves: 1, win: 1, gov: 3 }, text: 'You’re waiting on the bridge when they arrive, out of breath.', fail: { fx: { burnout: 4 }, text: 'Wrong bridge.' } },
      ],
    },
    {
      id: 'chase_getaway', title: 'Getaway', scene: 'yellow', art: 'city', sfx: 'VROOOOM', w: 1.5, cd: 10, tags: ['fight', 'crowd'],
      text: ['A getaway van just blew through three red lights on {place} with the armored-car money, and it’s heading for the highway.', 'Bank robbers in a stolen ambulance, sirens on, weaving through rush hour on {place}.'],
      choices: [
        { label: 'Chase them down', game: 'chase', check: { stat: 'power', diff: 52 }, fx: { saves: 8, win: 1, city: 5 }, text: 'You stop the van by standing in front of it. The driver faints.', fail: { fx: { casualties: 1, city: -3, burnout: 6 }, text: 'They crash into a bus stop getting away. One person doesn’t get up.' } },
        { label: 'Clear the traffic and let the police close in', fx: { saves: 10, gov: 5, media: -2 }, text: 'Nobody gets hurt. The robbers get away with the money.' },
      ],
    },
    {
      id: 'chase_rival', title: 'The Escape', scene: 'purple', art: 'villain', sfx: 'ZOOM', w: (run, q) => q.rivals * 0.8, cd: 12, tags: ['fight'], needs: ['rival'],
      text: '{rival} was spotted at {place}. By the time you arrive, they’re already running.',
      choices: [
        { label: 'After them!', game: 'chase', check: { stat: 'power', diff: 'rival', mod: -8 }, fx: { encounter: 1, win: 1, rival: 'jailed', city: 6 }, text: 'You catch them with one hand on the escape helicopter’s ladder.', fail: { fx: { encounter: 1, rivalGrudge: 6, burnout: 6 }, text: '{rival} waves from the helicopter.' } },
        { label: 'Let them run and follow quietly', check: { stat: 'wits', diff: 'rival' }, fx: { encounter: 1, tracked: true, gov: 4 }, text: 'They lead you straight to their hideout. Now you know where they sleep.', fail: { fx: { burnout: 4 }, text: 'They know they’re being followed.' } },
      ],
    },

    // ---------------------------------------------------------------- gear
    {
      id: 'gear_workshop', title: 'The Workshop', scene: 'cyan', art: 'money', sfx: 'CLANK', w: (run) => ((run.gear || []).length < 4 ? 1.4 : 0.3), cd: 12,
      text: 'A retired inventor in a garage full of half-finished gadgets has been waiting for someone like you. “Everything’s for sale. Some of it even works.”',
      choices: [
        { label: 'Buy the grapple line ($12k)', when: (run) => run.cash >= 12 && !(run.gear || []).some((g) => g.id === 'grapple'), fx: { cash: -12, gear: 'grapple' }, text: 'It works. It works great, actually. You spend a whole night swinging around.' },
        { label: 'Buy the smoke pellets ($6k)', when: (run) => run.cash >= 6 && !(run.gear || []).some((g) => g.id === 'smoke'), fx: { cash: -6, gear: 'smoke' }, text: 'You test one in the garage. You’re both coughing for an hour.' },
        { label: 'Buy the police scanner ($8k)', when: (run) => run.cash >= 8 && !(run.gear || []).some((g) => g.id === 'scanner'), fx: { cash: -8, gear: 'scanner' }, text: 'Every cop in the city, in your ear. You stop sleeping entirely.' },
        { label: 'Trade a favor for something prototype', fx: { gear: 'boots', burnout: 4, seed: 'inventor_favor' }, text: 'Jet boots. “Don’t crash them. And one day I’ll need something from you.”' },
      ],
    },
    {
      id: 'cb_inventor_favor', seed: 'inventor_favor', title: 'The Favor', scene: 'cyan', art: 'city', sfx: 'BZZT', tags: ['disaster'],
      text: 'The inventor calls in their favor. One of their old machines got loose in the subway, and it’s building more of itself.',
      choices: [
        { label: 'Shut it down', check: { stat: 'power', diff: 55 }, fx: { saves: 40, city: 6, gear: 'rebreather' }, text: 'You pull the plug in a tunnel full of little robots. The inventor gives you a rebreather to say thanks.', fail: { fx: { injury: 'minor', saves: 20 }, text: 'It takes two tries and a lot of bruises.' } },
        { label: 'Find its off switch', check: { stat: 'wits', diff: 55 }, fx: { saves: 40, gov: 4, gear: 'drone' }, text: 'It had a little red button all along. The inventor gives you a camera drone.', fail: { fx: { burnout: 6, saves: 15 }, text: 'There is no off switch. You improvise.' } },
      ],
    },
    {
      id: 'gear_gift', title: 'A Gift', scene: 'yellow', art: 'home', sfx: '♥', w: (run) => (run.rels.some((r) => r.status === 'ok' && r.bond >= 60) ? 1 : 0), once: true, needs: ['loved'],
      text: '{rel} hands you a small box with a bow on it. “For luck. Promise you’ll carry it.” Inside is an old silver coin.',
      choices: [
        { label: 'Carry it everywhere', fx: { gear: 'coin', bond: 8, burnout: -4 }, text: 'In your left boot, every night, for the rest of your career.' },
      ],
    },
    {
      id: 'gear_armor', title: 'Standard Issue', scene: 'paper', art: 'money', sfx: 'SHNK', w: (run) => (run.appr.gov >= 60 && !(run.gear || []).some((g) => g.id === 'cape') ? 1.4 : 0), cd: 30,
      text: 'The government is offering you a prototype armored cape, courtesy of a defense contractor. It comes with a camera in the collar.',
      choices: [
        { label: 'Take it, camera and all', fx: { gear: 'cape', gov: 5, exposure: 8 }, text: 'It stops a bullet the first week. The camera sees everything.' },
        { label: 'Take it and remove the camera', check: { stat: 'wits', diff: 50 }, fx: { gear: 'cape', gov: -2 }, text: 'Two hours with a screwdriver. They never mention it.', fail: { fx: { gear: 'cape', gov: -8, exposure: 5 }, text: 'You break the camera loudly. They notice.' } },
        { label: 'Refuse it', fx: { gov: -4, city: 2 }, text: 'You don’t need their help.' },
      ],
    },
  ];

  HC.events.add(CITY);
})((globalThis.HC = globalThis.HC || {}));
