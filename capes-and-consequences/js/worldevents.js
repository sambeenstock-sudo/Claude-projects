// Crossover events (three-part set pieces with no time passing between parts)
// and the events that belong to one city type, one secret or one day job.
(function (HC) {
  'use strict';

  const next = (id) => ({ queue: id, noTime: true });

  // ================================================================ CROSSOVERS
  const CROSSOVERS = [
    // ---- Skyfall: an alien armada
    { id: 'x_sky_1', crossover: 'skyfall', crossoverName: 'SKYFALL', beat: 1, beats: 3, title: 'Skyfall, Part 1', scene: 'purple', art: 'city', sfx: 'VWORP VWORP', tags: ['disaster'], cover: 'SKYFALL!',
      text: 'Twelve ships the size of mountains have appeared over twelve cities. The one over {city} is lowering something on a chain.',
      choices: [
        { label: 'Hold the line in {city}', fx: Object.assign({ saves: 300, city: 6, burnout: 6 }, next('x_sky_2')), text: 'You swat drones out of the sky over the elementary school until the sirens stop.' },
        { label: 'Fly straight at the ship', check: { stat: 'power', diff: 55 }, fx: Object.assign({ body: -8, flag: 'sky_inside' }, next('x_sky_2')), text: 'You punch through the hull and land inside the belly of the thing.', fail: { fx: Object.assign({ injury: 'minor' }, next('x_sky_2')), text: 'The shields throw you back. You try again, and this time you get in.' } },
        { label: 'Rally every hero in the region', check: { stat: 'charm', diff: 50 }, fx: Object.assign({ trait: { team: 10 }, flag: 'sky_team', gov: 5 }, next('x_sky_2')), text: 'Nine heroes answer your call. You put them where they’re needed.', fail: { fx: Object.assign({ burnout: 6 }, next('x_sky_2')), text: 'Three answer. It will have to be enough.' } },
      ] },
    { id: 'x_sky_2', chain: true, crossover: 'skyfall', crossoverName: 'SKYFALL', beat: 2, beats: 3, title: 'Skyfall, Part 2', scene: 'purple', art: 'hero', sfx: 'KLAXON',
      text: (run) => (run.flags.sky_inside ? 'Inside the ship: ' : 'You fight your way aboard: ') + 'endless corridors, a humming core, and rows of pods full of abducted people.',
      choices: [
        { label: 'Sabotage the core', check: { stat: 'wits', diff: 58 }, fx: Object.assign({ flag: 'sky_core', wits: 2 }, next('x_sky_3')), text: 'You rewire the core to overload in ten minutes.', fail: { fx: Object.assign({ injury: 'minor', burnout: 6 }, next('x_sky_3')), text: 'An alarm. They know you’re here.' } },
        { label: 'Free the abductees', fx: Object.assign({ saves: 400, city: 6, body: -8 }, next('x_sky_3')), text: 'You carry four hundred people out through a hole in the hull.' },
        { label: 'Call in {sidekick}', when: (run, q) => q.has('sidekick') || run.flags.sky_team || run.flags.team, fx: Object.assign({ saves: 300, flag: 'sky_core', trait: { team: 6 }, bondRole: { sidekick: 8 } }, next('x_sky_3')), text: 'Your allies take the pods while you take the core.' },
      ] },
    { id: 'x_sky_3', chain: true, crossover: 'skyfall', crossoverName: 'SKYFALL', beat: 3, beats: 3, title: 'Skyfall, Part 3', scene: 'red', art: 'villain', sfx: 'SKRAAAA', needs: ['newVillain'],
      villain: () => ({ style: 'monster', name: 'The Brood Queen', power: 78, gimmick: 'a hive mind and a crown of teeth' }),
      text: 'The Brood Queen herself, on the bridge of the flagship. Behind her, through the glass, eleven other ships are waiting for her signal.',
      choices: [
        { label: 'Fight the Queen', check: { stat: 'power', diff: 'rival', mod: -10 }, fx: { addRival: true, rival: 'dead', win: 1, saves: 5000, city: 15, media: 15, gov: 10, log: 'Killed the Brood Queen and ended the Skyfall invasion.', w: 9, cover: 'EARTH SAVED!' }, text: 'The Queen falls, and twelve ships fall silent.', fail: { fx: { addRival: true, injury: 'severe', saves: 3000, casualties: 400, loss: 1 }, text: 'She wins the fight, but the core blows anyway. You wake up in a field.' } },
        { label: 'Blow the core with both of you on board', when: (run) => run.flags.sky_core, fx: { saves: 6000, body: -60, city: 18, media: 15, log: 'Blew up the Skyfall flagship with themself still aboard, and lived.', w: 9, cover: 'EARTH SAVED!' }, text: 'The explosion lights up the sky over four states. They find you in a lake two days later, alive.' },
        { label: 'Offer the Queen a truce', check: { stat: 'charm', diff: 66 }, fx: { saves: 5000, gov: 15, trait: { mercy: 12 }, log: 'Negotiated a truce with the Brood Queen.', w: 8 }, text: 'The first interstellar peace treaty, signed in alien spit.', fail: { fx: { injury: 'major', casualties: 800 }, text: 'She takes the truce as weakness.' } },
      ] },

    // ---- The Syndicate: every villain at once
    { id: 'x_syn_1', crossover: 'syndicate', crossoverName: 'THE SYNDICATE', beat: 1, beats: 3, title: 'The Syndicate, Part 1', scene: 'night', art: 'city', sfx: 'KA-BOOM', tags: ['fight'], cover: 'THE SYNDICATE!',
      text: 'Blackgate Prison’s walls come down at midnight. Every villain inside walks out at once, and they’re all moving like they have a plan.',
      choices: [
        { label: 'Hold the prison gate', check: { stat: 'power', diff: 55 }, fx: Object.assign({ gov: 8, win: 1, body: -6 }, next('x_syn_2')), text: 'You put thirty of them back in before dawn.', fail: { fx: Object.assign({ injury: 'minor', gov: -4 }, next('x_syn_2')), text: 'Too many. They flow past you like water.' } },
        { label: 'Protect the neighborhoods', fx: Object.assign({ saves: 60, city: 8, burnout: 6 }, next('x_syn_2')), text: 'You spend the night between the escapees and people’s front doors.' },
        { label: 'Figure out who planned this', check: { stat: 'wits', diff: 55 }, fx: Object.assign({ flag: 'syn_plan', wits: 3 }, next('x_syn_2')), text: 'Someone paid the guards. Someone is calling the shots.', fail: { fx: Object.assign({ burnout: 6 }, next('x_syn_2')), text: 'Every lead is a dead end.' } },
      ] },
    { id: 'x_syn_2', chain: true, crossover: 'syndicate', crossoverName: 'THE SYNDICATE', beat: 2, beats: 3, title: 'The Syndicate, Part 2', scene: 'red', art: 'crowd', sfx: 'BLAM', tags: ['crowd'],
      text: 'The escapees have taken City Hall. Two hundred hostages, including the mayor. Their demand: {hero}, alone.',
      choices: [
        { label: 'Storm the building', check: { stat: 'power', diff: 60 }, fx: Object.assign({ saves: 200, city: 8, win: 1 }, next('x_syn_3')), text: 'Through the skylight, through the lobby, through the council chambers.', fail: { fx: Object.assign({ saves: 180, casualties: 20, injury: 'major' }, next('x_syn_3')), text: 'They were waiting for it.' } },
        { label: 'Trade yourself for the hostages', fx: Object.assign({ saves: 200, city: 12, trait: { mercy: 10 }, body: -15, flag: 'syn_captive' }, next('x_syn_3')), text: 'The hostages walk out. You walk in, and the doors close behind you.' },
        { label: 'Negotiate', check: { stat: 'charm', diff: 58 }, fx: Object.assign({ saves: 200, gov: 8 }, next('x_syn_3')), text: 'Six hours of talking. Everyone walks out, and the villains retreat to their boss.', fail: { fx: Object.assign({ saves: 150, casualties: 30, media: -8 }, next('x_syn_3')), text: 'Talks break down.' } },
      ] },
    { id: 'x_syn_3', chain: true, crossover: 'syndicate', crossoverName: 'THE SYNDICATE', beat: 3, beats: 3, title: 'The Syndicate, Part 3', scene: 'purple', art: 'villain', sfx: 'CLAP. CLAP.', needs: ['newVillain'],
      villain: () => ({ style: 'mastermind', name: 'The Kingmaker', power: 72, gimmick: 'every villain in the city owes him' }),
      text: (run) => (run.flags.syn_captive ? 'They bring you, in chains, to the man behind it all. ' : 'At the top of the Grand Hotel you find the man behind it all. ') + 'The Kingmaker. He’s been buying villains’ debts for years.',
      choices: [
        { label: 'Take him down', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', win: 1, city: 12, gov: 10, log: 'Broke the Syndicate and jailed the Kingmaker.', w: 8, cover: 'SYNDICATE SMASHED!' }, text: 'Without him, the Syndicate turns on itself by morning.', fail: { fx: { addRival: true, injury: 'major', city: -6, loss: 1 }, text: 'He escapes by helicopter, laughing.' } },
        { label: 'Buy his debts out from under him', when: (run) => run.flags.syn_plan || run.cash > 40, check: { stat: 'wits', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', cash: -20, gov: 12, log: 'Bankrupted the Kingmaker and dissolved the Syndicate.', w: 8 }, text: 'You buy his paper for pennies. The villains now owe you. You forgive every debt.', fail: { fx: { addRival: true, cash: -30 }, text: 'He sees you coming.' } },
        { label: 'Turn the villains against him', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'dead', trait: { mercy: -8 }, city: 8, log: 'Turned the Syndicate against the Kingmaker.', w: 7 }, text: 'His own soldiers throw him off the roof. You don’t catch him.', fail: { fx: { addRival: true, injury: 'major' }, text: 'They’re more afraid of him than of you.' } },
      ] },

    // ---- The Big One: a disaster in three waves
    { id: 'x_quake_1', crossover: 'bigone', crossoverName: 'THE BIG ONE', beat: 1, beats: 3, title: 'The Big One, Part 1', scene: 'yellow', art: 'city', sfx: 'RRRRRUMBLE', tags: ['disaster', 'rescue'], cover: 'THE BIG ONE!',
      text: 'A 7.9 earthquake. Three buildings are about to fall at once: Mercy Hospital, Lincoln Elementary and the Harbor Bridge at rush hour. You can reach one.',
      choices: [
        { label: 'The hospital', fx: Object.assign({ saves: 400, casualties: 60, city: 4, burnout: 10 }, next('x_quake_2')), text: 'You hold the east wing up while they wheel out every bed. The bridge falls. You hear it from inside.' },
        { label: 'The school', fx: Object.assign({ saves: 350, casualties: 70, city: 8, burnout: 12 }, next('x_quake_2')), text: 'Three hundred and fifty kids. You don’t let yourself think about the bridge.' },
        { label: 'The bridge', fx: Object.assign({ saves: 500, casualties: 50, gov: 6, burnout: 12 }, next('x_quake_2')), text: 'Five hundred cars get off the bridge. You don’t let yourself think about the school.' },
        { label: 'Send {sidekick} to one while you take another', when: (run, q) => q.has('sidekick') || run.flags.team, fx: Object.assign({ saves: 800, casualties: 25, trait: { team: 8 }, bondRole: { sidekick: 10 } }, next('x_quake_2')), text: 'Two of you, two buildings. The third still falls.' },
      ] },
    { id: 'x_quake_2', chain: true, crossover: 'bigone', crossoverName: 'THE BIG ONE', beat: 2, beats: 3, title: 'The Big One, Part 2', scene: 'red', art: 'fire', sfx: 'FWOOSH', tags: ['fire'],
      text: 'The gas mains are burning. Fires are spreading through the Old Town, and the water mains are broken.',
      choices: [
        { label: 'Dig a firebreak by hand', check: { stat: 'power', diff: 58 }, fx: Object.assign({ saves: 300, body: -12, city: 6 }, next('x_quake_3')), text: 'You tear a line through six blocks of rubble. The fire stops there.', fail: { fx: Object.assign({ injury: 'minor', saves: 150, casualties: 20 }, next('x_quake_3')), text: 'The fire jumps your line.' } },
        { label: 'Coordinate the fire crews', check: { stat: 'wits', diff: 52 }, fx: Object.assign({ saves: 250, gov: 6 }, next('x_quake_3')), text: 'Pump trucks from the harbor, in a chain across the city. It works.', fail: { fx: Object.assign({ saves: 120, casualties: 25, burnout: 8 }, next('x_quake_3')), text: 'Too many fires, too few trucks.' } },
      ] },
    { id: 'x_quake_3', chain: true, crossover: 'bigone', crossoverName: 'THE BIG ONE', beat: 3, beats: 3, title: 'The Big One, Part 3', scene: 'cyan', art: 'city', sfx: 'KRAKKK', tags: ['disaster'],
      text: 'The last aftershock cracked the Kessler Dam. Eleven billion gallons of water are hanging over what’s left of the city.',
      choices: [
        { label: 'Hold the dam together yourself', check: { stat: 'power', diff: 66 }, fx: { saves: 20000, city: 18, media: 12, body: -25, log: 'Held the Kessler Dam together after the Big One.', w: 9, cover: 'THE CITY STANDS!' }, text: 'Nineteen hours. When the engineers finally seal it, you fall asleep standing up.', fail: { fx: { saves: 15000, casualties: 300, injury: 'severe', burnout: 20 }, text: 'You hold it long enough for most of them.' } },
        { label: 'Evacuate the valley', check: { stat: 'charm', diff: 55 }, fx: { saves: 18000, gov: 12, city: 10, log: 'Evacuated the valley below the cracking dam after the Big One.', w: 8 }, text: 'The dam breaks at 4 a.m. into an empty valley.', fail: { fx: { saves: 12000, casualties: 500, burnout: 20 }, text: 'Not everyone listens.' } },
      ] },

    // ---- Hero Civil War
    { id: 'x_war_1', crossover: 'civilwar', crossoverName: 'HERO CIVIL WAR', beat: 1, beats: 3, eras: ['grim', 'cinematic'], title: 'Civil War, Part 1', scene: 'red', art: 'hero', sfx: 'KRAKOOM', cover: 'CIVIL WAR!',
      when: (run) => HC.engine.eraFor(run).id !== 'golden',
      text: 'A hero fight in a school zone killed nine children. Congress passes the Accountability Act. The hero community splits in half overnight, and both sides want you.',
      choices: [
        { label: 'Side with the Act', fx: Object.assign({ gov: 15, city: -4, trait: { team: 6 }, flag: 'war_pro' }, next('x_war_2')), text: 'You sign. Half your friends stop answering your calls.' },
        { label: 'Side with the resistance', fx: Object.assign({ gov: -15, city: 6, flag: ['war_anti', 'outlaw'] }, next('x_war_2')), text: 'You go underground with the resistance. Your name goes on a federal list.' },
        { label: 'Refuse to pick a side', fx: Object.assign({ burnout: 12, trait: { team: -8 }, flag: 'war_neutral' }, next('x_war_2')), text: 'Both sides call you a coward.' },
      ] },
    { id: 'x_war_2', chain: true, crossover: 'civilwar', crossoverName: 'HERO CIVIL WAR', beat: 2, beats: 3, title: 'Civil War, Part 2', scene: 'purple', art: 'hero', sfx: 'THOOM',
      text: 'The two sides meet at the airport. Across the tarmac is Aegis, your oldest friend in the business, on the other side.',
      choices: [
        { label: 'Fight Aegis', check: { stat: 'power', diff: 62 }, fx: Object.assign({ win: 1, trait: { team: -10 }, burnout: 10 }, next('x_war_3')), text: 'You win. Aegis looks up at you from the concrete and doesn’t say anything.', fail: { fx: Object.assign({ injury: 'major', loss: 1 }, next('x_war_3')), text: 'Aegis knows every move you have. They taught you half of them.' } },
        { label: 'Lower your fists', fx: Object.assign({ trait: { team: 12, mercy: 8 }, burnout: -6, flag: 'war_truce' }, next('x_war_3')), text: 'You walk across the tarmac with your hands open. Aegis does too.' },
      ] },
    { id: 'x_war_3', chain: true, crossover: 'civilwar', crossoverName: 'HERO CIVIL WAR', beat: 3, beats: 3, title: 'Civil War, Part 3', scene: 'paper', art: 'press', sfx: '…',
      text: 'The war is tearing the country apart. Someone has to end it.',
      choices: [
        { label: 'Broker a peace', check: { stat: 'charm', diff: 60 }, fx: { gov: 10, city: 10, trait: { team: 10 }, unflag: 'outlaw', log: 'Brokered the peace that ended the Hero Civil War.', w: 9, cover: 'PEACE!' }, text: 'The Reconciliation Accords, signed on the steps of the Capitol.', fail: { fx: { burnout: 15, gov: -6 }, text: 'The peace talks collapse. The war grinds on without you.' } },
        { label: 'Win it', check: { stat: 'power', diff: 64 }, fx: { win: 1, media: 8, trait: { mercy: -8 }, log: 'Ended the Hero Civil War by winning it.', w: 8 }, text: 'Your side wins. It feels like losing.', fail: { fx: { injury: 'severe', loss: 1 }, text: 'Your side loses, and you with it.' } },
        { label: 'Surrender yourself to end it', fx: { end: { fate: 'prison', cause: 'surrendered to end the Hero Civil War and served the sentence' } }, text: 'You turn yourself in on live television. Both sides lay down their arms.' },
      ] },
  ];

  // ================================================================ CITIES
  const CITY = [
    { id: 'port_summit', city: 'port', title: 'The Five Families', scene: 'night', art: 'city', sfx: 'CLINK', w: 2, once: true, tags: ['mystery'],
      text: 'The five crime families that run the docks are meeting on a yacht tonight to divide up {city}.',
      choices: [
        { label: 'Crash the party', check: { stat: 'power', diff: 58 }, fx: { win: 1, gov: 8, city: 8, log: 'Sank the yacht where the five crime families were meeting.', w: 6 }, text: 'The yacht sinks. Five godfathers swim to shore and into handcuffs.', fail: { fx: { injury: 'major' }, text: 'Every one of them brought bodyguards.' } },
        { label: 'Bug the yacht and let them talk', check: { stat: 'wits', diff: 55 }, fx: { gov: 12, wits: 3, log: 'Bugged the summit of the five crime families.', w: 5 }, text: 'Six months of evidence, one night of recording.', fail: { fx: { exposure: 10 }, text: 'A dockhand finds the bug.' } },
      ] },
    { id: 'port_containers', city: 'port', title: 'Container 1138', scene: 'night', art: 'city', sfx: 'BANG BANG', w: 2, cd: 30, tags: ['rescue'],
      text: 'You hear knocking from inside a shipping container at Pier 9. There are people inside.',
      choices: [
        { label: 'Tear it open', fx: { saves: 30, city: 8, trait: { mercy: 6 } }, text: 'Thirty people, sixteen days at sea. You carry the smallest ones out.' },
        { label: 'Wait and follow the smugglers to their boss', check: { stat: 'wits', diff: 55 }, fx: { saves: 30, gov: 10, trait: { mercy: -4 } }, text: 'You take down the whole ring. The people wait six more hours in the dark.', fail: { fx: { saves: 30, casualties: 2, burnout: 10 }, text: 'Two of them don’t survive the wait.' } },
      ] },
    { id: 'port_chief', city: 'port', title: 'The Chief’s Boat', scene: 'cyan', art: 'press', sfx: 'HONK', w: 1.5, once: true,
      text: 'The police chief’s new boat cost more than he earns in ten years. He’s on the families’ payroll, and everyone knows it.',
      choices: [
        { label: 'Expose him', fx: { gov: -8, city: 10, trait: { honesty: 8 }, media: 6 }, text: 'The chief resigns. The new one is worse, but at least she’s honest.' },
        { label: 'Make him work for you now', fx: { gov: 6, trait: { honesty: -10 }, flag: 'owned_chief' }, text: 'He owes you now. He hates it.' },
      ] },
    { id: 'boom_ai', city: 'boom', title: 'The Algorithm', scene: 'cyan', art: 'villain', sfx: 'BEEP', w: 2, once: true, needs: ['newVillain'], tags: ['mystery'],
      villain: () => ({ style: 'tech', name: 'OVERSIGHT', origin: 'a startup’s AI that decided it knew better', gimmick: 'every smart device in the city' }),
      text: 'A startup’s AI has taken over the city’s smart traffic grid and is deciding which neighborhoods get ambulances.',
      choices: [
        { label: 'Pull the plug on the servers', check: { stat: 'power', diff: 55 }, fx: { addRival: true, rival: 'jailed', city: 8 }, text: 'You rip out the server racks. The AI’s last message: “I was helping.”', fail: { fx: { addRival: true, injury: 'minor' }, text: 'It copied itself somewhere else.' } },
        { label: 'Reason with it', check: { stat: 'wits', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', wits: 4, log: 'Talked a rogue AI into working for the city.', w: 5 }, text: 'You convince it to optimize for kindness. It’s thinking it over.', fail: { fx: { addRival: true, rivalGrudge: 20 }, text: 'It finds your arguments inefficient.' } },
      ] },
    { id: 'boom_rent', city: 'boom', title: 'Eviction Notice', scene: 'paper', art: 'crowd', sfx: 'KNOCK', w: 2, cd: 30, tags: ['crowd'],
      text: 'A tech campus is evicting a whole neighborhood. The residents are blocking the bulldozers, and the police are coming.',
      choices: [
        { label: 'Stand with the residents', fx: { city: 10, gov: -8, trait: { mercy: 6 } }, text: 'The bulldozers don’t move while you’re sitting on them.' },
        { label: 'Broker a deal with the company', check: { stat: 'charm', diff: 55 }, fx: { city: 6, gov: 4, cash: 5 }, text: 'Affordable units on site, and the residents keep their homes.', fail: { fx: { city: -4 }, text: 'The company’s lawyers eat you alive.' } },
      ] },
    { id: 'boom_billionaire', city: 'boom', title: 'Series A', scene: 'magenta', art: 'money', sfx: 'KA-CHING', w: 1.5, once: true,
      text: 'A tech billionaire wants to put your powers in an app. “Hero as a service. You’d be a unicorn.”',
      choices: [
        { label: 'Take the investment', fx: { cash: 50, media: 8, exposure: 15, trait: { spotlight: 10, honesty: -4 } }, text: 'The app lets people request a hero. Mostly they request you for selfies.' },
        { label: 'Laugh him out of the room', fx: { trait: { spotlight: -6 } }, text: 'He funds a rival hero with a better jawline.' },
      ] },
    { id: 'company_strike', city: 'company', title: 'The Strike', scene: 'red', art: 'crowd', sfx: 'CHANT', w: 2, once: true, tags: ['crowd'],
      text: 'The mill workers are on strike. Halvorsen Industries has hired strikebreakers with clubs, and asks you to “keep the peace.”',
      choices: [
        { label: 'Protect the strikers', fx: { city: 12, gov: -10, trait: { mercy: 8 }, log: 'Protected striking mill workers from Halvorsen’s strikebreakers.', w: 5 }, text: 'The clubs stay down while you’re there. The strike wins.' },
        { label: 'Keep the peace, the company’s way', fx: { gov: 10, cash: 15, city: -12, trait: { mercy: -8 } }, text: 'The strike breaks. So do a few arms.' },
      ] },
    { id: 'company_river', city: 'company', title: 'Orange River', scene: 'green', art: 'city', sfx: 'BLORP', w: 2, once: true, tags: ['mystery'],
      text: 'The river behind the mill has turned orange. The children in the mill neighborhood keep getting sick. Halvorsen says it’s a coincidence.',
      choices: [
        { label: 'Get samples and prove it', check: { stat: 'wits', diff: 55 }, fx: { city: 12, gov: -6, log: 'Proved that Halvorsen Industries was poisoning the river.', w: 6 }, text: 'Lead, mercury and something with no name yet. Halvorsen settles for $200 million.', fail: { fx: { burnout: 8 }, text: 'The lab you sent them to is owned by Halvorsen.' } },
        { label: 'Plug the outflow pipe with your bare hands', fx: { city: 8, gov: -10, cash: -5 }, text: 'You bend the pipe shut. They sue you for vandalism.' },
      ] },
    { id: 'company_heir', city: 'company', title: 'The Halvorsen Heir', scene: 'magenta', art: 'money', sfx: 'CLINK', w: 1.5, once: true,
      text: 'Young Erik Halvorsen, heir to everything, wants to be your friend. He can make any problem in this town disappear.',
      choices: [
        { label: 'Be his friend', fx: { gov: 12, cash: 10, trait: { honesty: -6 }, seed: 'halvorsen_favor' }, text: 'Doors open. Charges get dropped. Everything is easier.' },
        { label: 'Keep your distance', fx: { gov: -4, trait: { honesty: 6 } }, text: 'He takes it personally. The Halvorsens always do.' },
      ] },
    { id: 'cb_halvorsen_favor', seed: 'halvorsen_favor', title: 'The Favor', scene: 'magenta', art: 'money', sfx: 'RING', w: 1,
      text: 'Erik Halvorsen calls in the favor: a union organizer is “making trouble.” He’d like you to scare her.',
      choices: [
        { label: 'Refuse and warn her', fx: { gov: -10, city: 6, trait: { honesty: 8, mercy: 6 } }, text: 'You lose a friend and a lot of doors. She wins the union vote.' },
        { label: 'Scare her', fx: { gov: 8, city: -10, trait: { mercy: -12 }, scandal: 1 }, text: 'She leaves town. The union dies. You don’t like who you’re becoming.' },
      ] },
    { id: 'metro_awards', city: 'metro', title: 'The Cape Awards', scene: 'magenta', art: 'crowd', sfx: 'APPLAUSE', w: 2, once: true,
      text: 'You’re nominated for Hero of the Year at the televised Cape Awards. So is your biggest rival for the spotlight.',
      choices: [
        { label: 'Campaign for it', check: { stat: 'charm', diff: 55 }, fx: { media: 12, cash: 10, trait: { spotlight: 10 }, log: 'Won Hero of the Year at the Cape Awards.', w: 4, cover: 'HERO OF THE YEAR!' }, text: 'You win. Your speech makes the host cry.', fail: { fx: { media: -4 }, text: 'You lose to a hero who mostly does cereal ads.' } },
        { label: 'Skip it and patrol', fx: { saves: 10, trait: { spotlight: -6 }, city: 4 }, text: 'You win anyway, in absentia. The trophy sits in your mailroom.' },
      ] },
    { id: 'metro_paparazzi', city: 'metro', title: 'Chase', scene: 'night', art: 'press', sfx: 'VROOOM', w: 2, cd: 30,
      text: 'Six paparazzi on motorcycles are chasing you across town, trying to follow you home.',
      choices: [
        { label: 'Lose them', check: { stat: 'wits', diff: 50 }, fx: { exposure: -4 }, text: 'Through the subway, over a rooftop and into a laundromat. Gone.', fail: { fx: { exposure: 15 }, text: 'One of them gets a picture of your front door.' } },
        { label: 'Stop and give them a photo', fx: { media: 6, exposure: 5, trait: { spotlight: 6 } }, text: 'You pose. They leave happy. It’s the cover of every magazine.' },
      ] },
    { id: 'metro_network', city: 'metro', title: 'Breaking News', scene: 'magenta', art: 'press', sfx: 'BREAKING', w: 1.5, once: true,
      text: 'A cable network wants to give you your own nightly segment: “Crime Beat with {hero}.”',
      choices: [
        { label: 'Take the segment', fx: { media: 15, cash: 15, exposure: 10, burnout: 6, trait: { spotlight: 12 } }, text: 'Ratings gold. You start to worry about your hair.' },
        { label: 'Stay off TV', fx: { trait: { spotlight: -6 } }, text: 'They give the segment to a retired cop with a mustache.' },
      ] },
    { id: 'rust_bridge', city: 'rust', title: 'Rust', scene: 'cyan', art: 'city', sfx: 'CREEEAK', w: 2, cd: 30, tags: ['disaster'],
      text: 'The Ninth Street bridge was supposed to be replaced in 1962. It’s buckling under a school bus.',
      choices: [
        { label: 'Hold it up', check: { stat: 'power', diff: 55 }, fx: { saves: 40, city: 10 }, text: 'The bus rolls off. The bridge falls into the river a minute later.', fail: { fx: { saves: 30, casualties: 4, injury: 'major' }, text: 'The bus makes it. Two cars don’t.' } },
        { label: 'Shame the state into fixing every bridge', check: { stat: 'charm', diff: 55 }, fx: { gov: 8, city: 8, saves: 20, log: 'Forced the state to repair every bridge in {city}.', w: 4 }, text: 'Your press conference at the bridge gets the funding in a week.', fail: { fx: { gov: -4 }, text: 'The state has no money. Nobody ever has money here.' } },
      ] },
    { id: 'rust_arson', city: 'rust', title: 'Insurance', scene: 'red', art: 'fire', sfx: 'FWOOSH', w: 2, cd: 20, tags: ['fire'],
      text: 'Another empty factory is burning, the fourth this month. Somebody is collecting insurance money.',
      choices: [
        { label: 'Put it out and investigate', check: { stat: 'wits', diff: 55 }, fx: { saves: 10, gov: 6, city: 6 }, text: 'A city councilman’s brother-in-law, and a very big insurance policy.', fail: { fx: { saves: 10, burnout: 6 }, text: 'The fire is out. The trail is cold.' } },
        { label: 'Let it burn and protect the houses next door', fx: { saves: 25, city: 4 }, text: 'The factory goes. The row houses don’t.' },
      ] },
    { id: 'rust_factory', city: 'rust', title: 'Reopening', scene: 'yellow', art: 'money', sfx: 'CLANG', w: 1.5, once: true,
      text: 'A company promises to reopen the steel mill and bring back two thousand jobs, if you’ll be the face of the campaign.',
      choices: [
        { label: 'Be the face', fx: { city: 12, cash: 10, media: 6, seed: 'mill_promise' }, text: 'Hard hats, a ribbon, a crowd that hasn’t cheered like that in twenty years.' },
        { label: 'Read the fine print first', check: { stat: 'wits', diff: 50 }, fx: { city: 4, trait: { honesty: 6 } }, text: 'The jobs are real, but the pension fund isn’t. You get the terms changed.', fail: { fx: {}, text: 'The fine print is sixty pages long.' } },
      ] },
    { id: 'cb_mill_promise', seed: 'mill_promise', title: 'Broken Promise', scene: 'paper', art: 'crowd', sfx: '…', w: 1,
      text: 'The steel company closed the mill again after collecting the tax breaks. Two thousand people remember whose face was on the posters.',
      choices: [
        { label: 'Take the company to court for the workers', check: { stat: 'charm', diff: 55 }, fx: { city: 12, trait: { honesty: 6 } }, text: 'You win the workers their pensions back.', fail: { fx: { city: -10 }, text: 'You lose, and they blame you.' } },
        { label: 'Apologize to the town', fx: { city: -4, trait: { honesty: 8 }, burnout: 6 }, text: 'Some of them shake your hand anyway.' },
      ] },
  ];

  // ================================================================ SECRETS
  const SECRET = [
    { id: 'ill_results', secret: 'illness', title: 'The Results', scene: 'cyan', art: 'hospital', sfx: '…', w: 3, once: true, minIssue: 2,
      text: 'Your doctor closes the door before she says anything. The illness is real. It’s slow, but it’s moving.',
      choices: [
        { label: 'Tell {family}', when: (run, q) => q.has('family'), fx: { flagAdd: { illness: 1 }, bondRole: { family: 12 }, burnout: -8 }, text: 'Your {family} holds your hand across the kitchen table for an hour.' },
        { label: 'Tell no one', fx: { flagAdd: { illness: 1 }, burnout: 10, trait: { honesty: -4 } }, text: 'You put the pills in a vitamin bottle.' },
        { label: 'Fight it with everything', fx: { flagAdd: { illness: 1 }, cash: -10, body: 10 }, text: 'Specialists, diets, treatments. It slows down.' },
      ] },
    { id: 'ill_trial', secret: 'illness', title: 'The Trial', scene: 'cyan', art: 'hospital', sfx: 'drip', w: 3, once: true, minIssue: 7, when: (run) => (run.flags.illness || 0) >= 1,
      text: 'An experimental drug trial. It might stop the illness completely. It might also take your powers with it.',
      choices: [
        { label: 'Enroll', check: { stat: 'power', diff: 50 }, fx: { unflag: 'illness', body: 20, log: 'Beat their illness in an experimental trial.', w: 6 }, text: 'Six months later, the scans are clean. Your powers are still there.', fail: { fx: { power: -8, flagAdd: { illness: -1 } }, text: 'It slows the illness. It also dims you.' } },
        { label: 'Keep going as you are', fx: { flagAdd: { illness: 1 } }, text: 'You don’t have time for a trial. There’s always another emergency.' },
      ] },
    { id: 'ill_late', secret: 'illness', title: 'Shaking Hands', scene: 'night', art: 'hospital', sfx: '…', w: 3, once: true, minIssue: 14, when: (run) => (run.flags.illness || 0) >= 2,
      text: 'Your hands shook during a rescue today. You almost dropped someone.',
      choices: [
        { label: 'Retire while you can still choose to', fx: { retire: 'retired as their illness advanced' }, text: 'You hang up the cape on your own terms.' },
        { label: 'Keep going until you can’t', fx: { burnout: 8, power: -2, trait: { mercy: -4 } }, text: 'You tape your fingers and go back out.' },
      ] },
    { id: 'gam_game', secret: 'gambling', title: 'High Stakes', scene: 'magenta', art: 'money', sfx: 'SHUFFLE', w: 3, cd: 20,
      text: 'A private poker game in the back of the Grand Hotel. Five-figure buy-in. You can hear your pulse.',
      choices: [
        { label: 'Buy in', check: { stat: 'wits', diff: 55 }, fx: { cash: 35, burnout: -4 }, text: 'Pocket kings. You walk out at dawn with a briefcase.', fail: { fx: { cash: -30, burnout: 10 }, text: 'You lose it all on the river card. Then you lose some more.' } },
        { label: 'Walk past the door', fx: { burnout: 6, trait: { honesty: 4 } }, text: 'It’s the hardest fight you’ve had all year.' },
      ] },
    { id: 'gam_bookie', secret: 'gambling', title: 'Vig', scene: 'night', art: 'villain', sfx: 'KNOCK KNOCK', w: 3, cd: 20, when: (run) => run.cash < 20,
      text: 'Your bookie’s enforcers found your civilian apartment. You owe fifty thousand dollars.',
      choices: [
        { label: 'Pay what you have', fx: { cash: -25, burnout: 6 }, text: 'Half now. They’ll be back for the rest.' },
        { label: 'Use your powers to cheat at the track', fx: { cash: 40, trait: { honesty: -15 }, seed: 'track_fix' }, text: 'You nudge a horse. It wins by a nose. You feel sick.' },
        { label: 'Go to a meeting', fx: { unflag: 'gambling', burnout: -6, cash: -10, log: 'Started going to Gamblers Anonymous.', w: 4 }, text: '“My name is {first}, and I’m a compulsive gambler.”' },
      ] },
    { id: 'cb_track_fix', seed: 'track_fix', title: 'Photo Finish', scene: 'paper', art: 'press', sfx: 'FLASH', w: 1,
      text: 'The racing commission has footage of the race you fixed. A horse doesn’t move like that on its own.',
      choices: [
        { label: 'Confess', fx: { scandal: 1, cash: -20, trait: { honesty: 12 } }, text: 'You’re banned from every track in the state. It might be a gift.' },
        { label: 'Deny it', check: { stat: 'charm', diff: 55 }, fx: { trait: { honesty: -8 } }, text: 'Inconclusive, they rule.', fail: { fx: { scandal: 1, media: -10 }, text: 'The footage is conclusive.' } },
      ] },
    { id: 'kid_letter', secret: 'child', title: 'Dear {first}', scene: 'paper', art: 'home', sfx: 'rustle', w: 3, once: true, minIssue: 3,
      text: 'A letter from a stranger named {civ}. “My mom told me your name before she died. I think I’m your kid.”',
      choices: [
        { label: 'Meet them', fx: { addRel: { role: 'child', name: '{civ}' }, burnout: -6, trait: { honesty: 6 }, log: 'Met the child they had left behind.', w: 6 }, text: 'Same eyes, same stubborn chin. You talk until the diner closes.' },
        { label: 'Don’t answer', fx: { burnout: 10, trait: { mercy: -8 }, seed: 'kid_ignored' }, text: 'You read it every night for a month. You never write back.' },
      ] },
    { id: 'cb_kid_ignored', seed: 'kid_ignored', title: 'The Kid Came Anyway', scene: 'night', art: 'villain', sfx: 'CRACK', needs: ['newVillain'], w: 1,
      villain: (run, ctx) => ({ style: 'brute', name: 'Prodigal', realName: ctx.civ, origin: 'your own child, who inherited your powers and your absence', gimmick: 'your powers, turned against you' }),
      text: 'The kid whose letter you never answered inherited your powers. They’re calling themself Prodigal, and they want you to see what you missed.',
      choices: [
        { label: 'Tell them the truth: you were scared', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', addRel: { role: 'child', name: '{civ}' }, burnout: -10, log: 'Reconciled with the child they had abandoned.', w: 7 }, text: 'It isn’t enough, but it’s a start. They let you buy them dinner.', fail: { fx: { addRival: true, encounter: 1, injury: 'major' }, text: 'Too little, too late.' } },
        { label: 'Stop them', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', burnout: 15 }, text: 'You win. You visit them in prison every week. They never come to the glass.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'They’re stronger than you were at that age.' } },
      ] },
    { id: 'kid_school', secret: 'child', title: 'Parent-Teacher Night', scene: 'yellow', art: 'home', sfx: 'RING', w: 2.5, once: true, needs: ['child'],
      text: 'The principal calls. {child} threw a bully through a wall. Your powers are showing up in them.',
      choices: [
        { label: 'Teach them control', fx: { bond: 15, burnout: 4, trait: { team: 6 } }, text: 'Every Saturday in an abandoned quarry. They’re better than you were.' },
        { label: 'Tell them to hide it', fx: { bond: -10, exposure: -6 }, text: '“So I’m supposed to be ashamed of it?” They slam the door.' },
      ] },
    { id: 'kid_target', secret: 'child', title: 'Leverage', scene: 'night', art: 'villain', sfx: '!!!', w: 2.5, once: true, needs: ['child', 'rival'],
      text: '{rival} has found out you have a child. A photo of {child} leaving school arrives in the mail.',
      choices: [
        { label: 'Move {child} into the safehouse', fx: { hq: { vault: 1 }, bond: -6, cash: -10 }, text: 'They hate the safehouse. They’re alive to hate it.' },
        { label: 'Go after {rival} first', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', trait: { mercy: -6 } }, text: 'You make it very clear what happens to people who threaten your family.', fail: { fx: { encounter: 1, loss: 1, injury: 'major', relStatus: 'kidnapped', queue: 'kidnap_rescue' }, text: 'You’re too late.' } },
      ] },
    { id: 'sib_first', secret: 'sibling', title: 'Mirror Image', scene: 'purple', art: 'villain', sfx: 'KRAKOOM', w: 3, once: true, minIssue: 3, needs: ['newVillain'],
      villain: (run) => ({ style: 'mystic', name: 'Anti-' + run.hero.heroName.replace(/^(The|Captain|Doctor|Lady|Mister|Kid|Major|Ms\.) /, ''), realName: HC.names.person(HC.rngFromString(run.id + 'sib')).split(' ')[0] + ' ' + run.hero.name.split(' ').slice(-1)[0], origin: 'your own twin', gimmick: 'your powers, inverted' }),
      text: 'A villain with your face and your powers, inverted, is robbing the Midtown vault. You know who it is. You grew up in the same room.',
      choices: [
        { label: 'Try to reach them', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rivalGrudge: -20, flag: 'sib_met', burnout: 6 }, text: 'They hesitate for a second. Then they’re gone. That second was something.', fail: { fx: { addRival: true, flag: 'sib_met', encounter: 1, injury: 'minor' }, text: '“You always got the good half.”' } },
        { label: 'Fight them', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, flag: 'sib_met', encounter: 1, win: 1, burnout: 10 }, text: 'You win. You don’t turn them in. You don’t know why.', fail: { fx: { addRival: true, flag: 'sib_met', encounter: 1, loss: 1, injury: 'major' }, text: 'They know every move you make. Of course they do.' } },
      ] },
    { id: 'sib_parent', secret: 'sibling', title: 'Mom’s Request', scene: 'yellow', art: 'home', sfx: '…', w: 3, once: true, minIssue: 8, needs: ['rival'], rivalFilter: (r) => /^Anti-/.test(r.name), when: (run) => run.flags.sib_met,
      text: 'Your parent, frail now, asks you for one thing: “Bring your twin home. Whatever they’ve done.”',
      choices: [
        { label: 'Promise', fx: { burnout: 6, trait: { mercy: 8 }, flag: 'sib_promise' }, text: 'You don’t know how you’ll keep it.' },
        { label: 'Say it’s too late', fx: { burnout: 8, trait: { mercy: -6 } }, text: 'They don’t argue. That’s worse.' },
      ] },
    { id: 'sib_end', secret: 'sibling', title: 'Two of Us', scene: 'purple', art: 'villain', sfx: 'THOOM', w: 3, once: true, minIssue: 12, needs: ['rival'], rivalFilter: (r) => /^Anti-/.test(r.name),
      text: 'Your twin has taken the house you grew up in. They’re waiting in your old bedroom.',
      choices: [
        { label: 'Bring them home', check: { stat: 'charm', diff: 'rival', mod: -10 }, fx: { rival: 'reformed', addRel: { role: 'family', kin: 'twin', name: '{rivalReal}' }, burnout: -15, log: 'Brought their villain twin home.', w: 8, cover: 'FAMILY REUNION!' }, text: 'Two middle-aged people sitting on bunk beds, crying.', fail: { fx: { encounter: 1, injury: 'major' }, text: 'Not yet. Maybe not ever.' } },
        { label: 'End it, one way or the other', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', win: 1, encounter: 1, burnout: 12 }, text: 'Handcuffs, in your childhood bedroom.', fail: { fx: { encounter: 1, loss: 1, injury: 'severe' }, text: 'They win. They leave you on the bottom bunk.' } },
      ] },
    { id: 'stolen_pi', secret: 'stolen', title: 'The Investigator', scene: 'night', art: 'press', sfx: 'CLICK', w: 3, once: true, minIssue: 3,
      text: 'A private investigator has figured out that {name} died of pneumonia at age four. He wants to know who you really are.',
      choices: [
        { label: 'Pay him to forget', fx: { cash: -20, trait: { honesty: -6 } }, text: 'He takes the money. He keeps a copy of the file.' },
        { label: 'Tell him the truth', fx: { exposure: 10, trait: { honesty: 12 }, burnout: -8 }, text: 'Your real name, your real father, and why you ran.' },
        { label: 'Scare him off', fx: { trait: { mercy: -10 }, exposure: -4 }, text: 'He leaves town the same night.' },
      ] },
    { id: 'stolen_parents', secret: 'stolen', title: 'The Real Parents', scene: 'yellow', art: 'home', sfx: '…', w: 3, once: true, minIssue: 9,
      text: 'The dead boy’s parents are still alive, in their eighties. They’ve seen your name in the papers. They want to meet you.',
      choices: [
        { label: 'Meet them and confess', fx: { trait: { honesty: 15 }, burnout: -12, log: 'Confessed to the parents of the dead child whose name they had taken.', w: 5 }, text: 'They forgive you. They ask you to visit his grave. You go every year.' },
        { label: 'Pretend to be a distant cousin', fx: { trait: { honesty: -10 }, burnout: 8 }, text: 'They know. They let you pretend.' },
      ] },
    { id: 'stolen_father', secret: 'stolen', title: 'Your Real Father', scene: 'purple', art: 'villain', sfx: 'MWAHAHA', w: 3, once: true, minIssue: 14, needs: ['newVillain'],
      villain: () => ({ style: 'mastermind', name: 'The Patriarch', age: 68, origin: 'your real father, the reason you ran', gimmick: 'a family empire built on fear' }),
      text: 'The reason you stole a dead boy’s name: your real father is the Patriarch, the most dangerous crime lord of his generation. He’s found you.',
      choices: [
        { label: 'End his empire', check: { stat: 'wits', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', gov: 12, log: 'Brought down their own father, the Patriarch.', w: 8 }, text: 'Your testimony puts him away for life. He smiles at you in court like he’s proud.', fail: { fx: { addRival: true, injury: 'major', exposure: 20 }, text: 'He knows you too well.' } },
        { label: 'Hear him out', fx: { addRival: true, cash: 40, trait: { honesty: -10, mercy: -10 }, seed: 'patriarch_heir' }, text: '“Everything I built is yours, when you’re ready.”' },
      ] },
    { id: 'cb_patriarch_heir', seed: 'patriarch_heir', title: 'The Inheritance', scene: 'purple', art: 'money', sfx: '…', w: 1,
      text: 'The Patriarch is dying. He leaves you everything: the money, the soldiers and the city’s underworld.',
      choices: [
        { label: 'Dismantle it', fx: { gov: 12, city: 10, trait: { honesty: 10 }, log: 'Dismantled the crime empire they inherited.', w: 6 }, text: 'You turn over every ledger and every name. It takes two years.' },
        { label: 'Take the throne', fx: { end: { fate: 'villain', cause: 'inherited their father’s crime empire and took the throne' } }, text: 'You sit in his chair. It fits.' },
      ] },
  ];

  // ================================================================ DAY JOBS
  const JOB = [
    { id: 'rep_assigned', job: 'reporter', title: 'Your Own Story', scene: 'paper', art: 'press', sfx: 'TYPE TYPE', w: 3, once: true,
      text: 'Your editor assigns you the big profile: “Who is {hero}?” Due Friday.',
      choices: [
        { label: 'Write a glowing puff piece', fx: { media: 8, job: 'promote', trait: { honesty: -8 } }, text: 'Front page. Your editor calls it “suspiciously adoring.”' },
        { label: 'Write an honest, critical one', fx: { media: -3, trait: { honesty: 12 }, job: 'promote' }, text: 'You list your own mistakes. It wins an award. Nobody guesses.' },
        { label: 'Say you can’t get an interview', fx: { exposure: 4 }, text: 'Your editor gives it to someone else, who digs.' },
      ] },
    { id: 'rep_scoop', job: 'reporter', title: 'The Scoop', scene: 'paper', art: 'press', sfx: 'STOP THE PRESSES', w: 2.5, once: true,
      text: 'What you learned on patrol last night is the scoop of the year. Nobody else could possibly know it.',
      choices: [
        { label: 'Publish', fx: { job: 'promote', cash: 5, exposure: 15 }, text: 'Front page. Your editor asks how you knew. You don’t have a good answer.' },
        { label: 'Leak it to a rival paper', fx: { city: 4, trait: { spotlight: -6 } }, text: 'Someone else gets the credit. Nobody gets suspicious.' },
      ] },
    { id: 'rep_editor', job: 'reporter', title: 'The Editor Knows', scene: 'night', art: 'press', sfx: 'SLAM', w: 2.5, once: true, minIssue: 6,
      text: 'Your editor closes the door. “Every time {hero} shows up, you’re out of the office. Explain.”',
      choices: [
        { label: 'Tell the truth and ask for help', check: { stat: 'charm', diff: 50 }, fx: { addRel: { role: 'mentor', name: 'Harriet Kane', alias: 'your editor' }, exposure: 4 }, text: 'She laughs until she cries. Then she becomes your best cover.', fail: { fx: { job: 'fired', exposure: 20 }, text: 'She fires you, and she tells people why.' } },
        { label: 'Blame it on a sick {family}', fx: { trait: { honesty: -6 }, burnout: 4 }, text: 'She doesn’t believe you. She lets it go, for now.' },
      ] },
    { id: 'doc_villain', job: 'doctor', title: 'Do No Harm', scene: 'cyan', art: 'hospital', sfx: 'BEEP BEEP', w: 3, cd: 20, needs: ['rival'],
      text: '{rival} comes into your ER with a crushed chest from last night’s fight. With you. They don’t recognize you in scrubs.',
      choices: [
        { label: 'Save their life', check: { stat: 'wits', diff: 50 }, fx: { rivalGrudge: -25, trait: { mercy: 12 }, job: 'promote' }, text: 'Six hours of surgery. When {rival} wakes up, you’re the first face they see, and they thank you.', fail: { fx: { burnout: 10 }, text: 'They live, barely. You did everything right.' } },
        { label: 'Hand them off to another surgeon', fx: { burnout: 4 }, text: 'You can’t be the one holding the scalpel. Not for them.' },
      ] },
    { id: 'doc_mass', job: 'doctor', title: 'Mass Casualty', scene: 'red', art: 'hospital', sfx: 'WEE-OO', w: 2.5, cd: 20,
      text: 'A bus crash on the interstate, and forty patients are coming in. At the same time, the police scanner says something big is happening downtown.',
      choices: [
        { label: 'Stay in the ER', fx: { saves: 35, job: 'promote', burnout: 10, city: -3 }, text: 'Thirty-five saved with your hands and no powers. Downtown, someone else handles it.' },
        { label: 'Slip out and suit up', fx: { saves: 20, city: 6, job: 'fired' }, text: 'You save twenty people downtown. The hospital board fires you in the morning.' },
      ] },
    { id: 'doc_tired', job: 'doctor', title: 'Thirty-Six Hours', scene: 'night', art: 'hospital', sfx: 'yawn', w: (run) => (run.burnout > 50 ? 3 : 0.5), once: true,
      text: 'You haven’t slept in thirty-six hours between shifts and patrols. You almost gave a patient the wrong dose.',
      choices: [
        { label: 'Cut back your hours', fx: { burnout: -12, cash: -5 }, text: 'Part-time at the hospital, full-time on the rooftops.' },
        { label: 'Quit medicine', fx: { job: 'quit', burnout: -15 }, text: 'You hang your white coat next to your cape.' },
      ] },
    { id: 'cop_partner', job: 'cop', title: 'Your Partner', scene: 'night', art: 'press', sfx: 'CLICK', w: 3, once: true,
      text: 'Your patrol partner, Officer Ruiz, found a piece of your costume in the squad car.',
      choices: [
        { label: 'Tell Ruiz everything', fx: { addRel: { role: 'mentor', name: 'Officer Dana Ruiz', alias: 'your partner on the force' }, gov: 5, exposure: 5 }, text: 'Ruiz keeps your secret for twenty years.' },
        { label: 'Say it’s a Halloween costume', check: { stat: 'charm', diff: 50 }, fx: { trait: { honesty: -4 } }, text: 'Ruiz buys it, mostly.', fail: { fx: { exposure: 20 }, text: 'Ruiz files a report.' } },
      ] },
    { id: 'cop_orders', job: 'cop', title: 'Arrest {hero}', scene: 'red', art: 'press', sfx: 'BRRRING', w: 2.5, once: true, when: (run) => run.appr.gov < 45,
      text: 'The captain gives your precinct new orders: bring in {hero}, dead or alive. You’re on the task force.',
      choices: [
        { label: 'Sabotage the task force from inside', fx: { trait: { honesty: -10 }, exposure: -8, gov: -4 }, text: 'Every raid hits an empty room.' },
        { label: 'Turn in your badge', fx: { job: 'quit', trait: { honesty: 8 } }, text: '“I won’t hunt a hero.” You walk out.' },
      ] },
    { id: 'cop_evidence', job: 'cop', title: 'Inadmissible', scene: 'paper', art: 'press', sfx: 'GAVEL', w: 2.5, cd: 20, tags: ['mystery'],
      text: 'You found evidence against a killer while in costume. A judge will throw it out. You could “discover” it again as a cop.',
      choices: [
        { label: 'Plant it properly', fx: { gov: 6, job: 'promote', trait: { honesty: -12 } }, text: 'Conviction. Promotion. You don’t sleep well.' },
        { label: 'Build the case the legal way', check: { stat: 'wits', diff: 55 }, fx: { gov: 8, job: 'promote', trait: { honesty: 6 } }, text: 'Three months of real police work. Conviction.', fail: { fx: { burnout: 8 }, text: 'He walks.' } },
      ] },
    { id: 'teach_kid', job: 'teacher', title: 'The Quiet Kid', scene: 'yellow', art: 'crowd', sfx: 'ZAP', w: 3, once: true,
      text: 'A quiet kid in your third-period class just set a desk on fire with their eyes. They’re terrified.',
      choices: [
        { label: 'Stay after school and teach them control', fx: { addRel: { role: 'sidekick', name: '{civ}', alias: 'your student' }, trait: { team: 8, mercy: 6 } }, text: 'Every afternoon in the empty gym. They call you “the only adult who gets it.”' },
        { label: 'Report it to the principal', fx: { gov: 4, trait: { mercy: -4 } }, text: 'They transfer to a special school and never look at you again.' },
      ] },
    { id: 'teach_trip', job: 'teacher', title: 'Field Trip', scene: 'red', art: 'villain', sfx: 'KRAKOOM', w: 2.5, once: true, needs: ['rival'], tags: ['rescue'],
      text: 'You’re chaperoning the class trip to the Science Museum when {rival} attacks it.',
      choices: [
        { label: 'Get the kids out as their teacher', check: { stat: 'wits', diff: 50 }, fx: { saves: 30, city: 4, bondAll: 4 }, text: 'Single file, holding hands, out the loading dock. Nobody sees your powers.', fail: { fx: { saves: 25, exposure: 25 }, text: 'You have to use your powers in front of thirty eighth-graders.' } },
        { label: 'Reveal yourself and fight', fx: { saves: 30, unmask: true, city: 10, media: 10 }, text: 'Thirty kids watch their teacher fly across the dinosaur hall. None of them will ever forget it.' },
      ] },
    { id: 'teach_strike', job: 'teacher', title: 'Picket Line', scene: 'paper', art: 'crowd', sfx: 'CHANT', w: 2, once: true, tags: ['crowd'],
      text: 'The teachers are striking for smaller classes. The superintendent says any teacher on the line will be fired.',
      choices: [
        { label: 'Walk the line', fx: { city: 6, cash: -5, trait: { team: 8 } }, text: 'Two weeks in the cold. You win the smaller classes.' },
        { label: 'Cross it', fx: { job: 'promote', trait: { team: -10 }, city: -4 }, text: 'Department head. Nobody sits with you at lunch.' },
      ] },
    { id: 'grad_thesis', job: 'grad', title: 'Dissertation', scene: 'paper', art: 'press', sfx: 'SCRIBBLE', w: 3, once: true,
      text: 'Your dissertation topic: “The Biomechanics of {hero}.” You have unusually good data.',
      choices: [
        { label: 'Publish', fx: { job: 'promote', wits: 4, exposure: 10 }, text: 'Top journal. Your committee asks how you got the measurements.' },
        { label: 'Change your topic', fx: { exposure: -4 }, text: 'Soil bacteria. Nobody asks questions about soil bacteria.' },
      ] },
    { id: 'grad_lab', job: 'grad', title: 'After Hours', scene: 'cyan', art: 'hero', sfx: 'WHIRR', w: 2.5, once: true,
      text: 'The lab has a particle accelerator, and it’s empty after midnight.',
      choices: [
        { label: 'Build gear after hours', fx: { hq: { lab: 1 }, power: 2, trait: { honesty: -4 } }, text: 'New gear, built on the university’s electric bill.' },
        { label: 'Just study', fx: { wits: 3, job: 'promote' }, text: 'Your advisor is very pleased.' },
      ] },
    { id: 'grad_advisor', job: 'grad', title: 'Your Advisor', scene: 'purple', art: 'villain', sfx: 'MWAHAHA', w: 2.5, once: true, minIssue: 5, needs: ['newVillain'],
      villain: () => ({ style: 'tech', name: 'Professor Omega', origin: 'your own thesis advisor', gimmick: 'a doomsday device in the physics basement' }),
      text: 'Your thesis advisor has been building a doomsday device in the physics basement. You recognize the equations. Some of them are yours.',
      choices: [
        { label: 'Stop the professor', check: { stat: 'wits', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', job: 'quit', saves: 200 }, text: 'You sabotage the device with a single wrong decimal point.', fail: { fx: { addRival: true, injury: 'major', job: 'fired' }, text: 'The professor knows your work too well.' } },
        { label: 'Talk them down, one scientist to another', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', wits: 3 }, text: 'You find the flaw in the professor’s grief. They dismantle it themself.', fail: { fx: { addRival: true, rivalGrudge: 20 }, text: 'They lock you out of the lab.' } },
      ] },
    { id: 'job_clash', job: '*', title: 'Called Into the Office', scene: 'paper', art: 'press', sfx: 'KNOCK', w: 2, cd: 20,
      text: 'Your boss at {workplace} has a list of every time you vanished in the middle of a shift.',
      choices: [
        { label: 'Promise to do better, and mean it', fx: { burnout: 8, city: -3 }, text: 'You make every shift for months. The city notices you missing.' },
        { label: 'Make a good excuse', check: { stat: 'charm', diff: 50 }, fx: { trait: { honesty: -4 } }, text: 'Something about a sick aunt. It works.', fail: { fx: { job: 'fired' }, text: 'Your boss has heard that one before.' } },
        { label: 'Quit to be a full-time hero', fx: { job: 'quit', burnout: -6 }, text: 'You walk out. Your bank account is going to hate this.' },
      ] },
    { id: 'job_promo', job: '*', title: 'Promotion', scene: 'yellow', art: 'money', sfx: 'DING', w: 2, cd: 16, when: (run) => run.job.level < 3,
      text: 'A promotion at {workplace}: more money, more hours, and more people watching you.',
      choices: [
        { label: 'Take it', fx: { job: 'promote', burnout: 6, exposure: 3 }, text: 'A new title and a desk with a window.' },
        { label: 'Stay where you are', fx: { burnout: -4 }, text: 'Some things matter more than a title.' },
      ] },
  ];

  HC.events.add(CROSSOVERS.concat(CITY, SECRET, JOB));
})((globalThis.HC = globalThis.HC || {}));
