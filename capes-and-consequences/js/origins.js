// Origin storylines. Each origin unfolds over four or five chapters spread
// across the career (the engine schedules the next chapter a few issues after
// the last). Choices set flags that later chapters read, and the last chapter
// records how the story ended; some endings end the career outright.
(function (HC) {
  'use strict';

  const E = [
    // ================================================================ LAB ACCIDENT
    { id: 'lab_1', origin: 'lab', step: 1, title: 'They Want You Back', scene: 'cyan', art: 'press', sfx: 'KNOCK KNOCK',
      text: 'A recruiter from Kessler Pharmaceuticals, the lab where your accident happened, is at your door. They’d like you to come in for “voluntary follow-up testing.” They pay well.',
      choices: [
        { label: 'Go in for the tests', fx: { cash: 15, flag: 'lab_tests', wits: 2, gov: 3 }, text: 'Blood draws, treadmills, a lot of clipboards. The head scientist, Dr. Voss, watches you like you’re a lottery ticket.' },
        { label: 'Slam the door', fx: { flag: 'lab_refused', trait: { team: -5 } }, text: 'The recruiter leaves a card. It’s printed on very expensive paper.' },
        { label: 'Break into their files that night', check: { stat: 'wits', diff: 50 }, fx: { flag: 'lab_files', wits: 3, trait: { honesty: -5 } }, text: 'Your file is three inches thick. It starts two years before the accident.', fail: { fx: { exposure: 12, gov: -5 }, text: 'A guard sees your face. Kessler knows you came looking.' } },
      ] },
    { id: 'lab_2', origin: 'lab', step: 2, title: 'Side Effects', scene: 'red', art: 'hospital', sfx: 'drip… drip',
      text: (run) => 'Nosebleeds every morning. Your cells are coming apart at the edges. ' + (run.flags.lab_tests ? 'Dr. Voss calls: Kessler has a stabilizer. It’s yours, if you keep coming in.' : 'The doctors at Mercy have never seen anything like it.'),
      choices: [
        { label: 'Take Kessler’s stabilizer', when: (run) => run.flags.lab_tests, fx: { body: 25, flag: 'lab_dependent', gov: 2 }, text: 'The nosebleeds stop. You need a shot every month now. Kessler has the only supply.' },
        { label: 'Synthesize your own stabilizer', check: { stat: 'wits', diff: 58 }, fx: { body: 20, wits: 4, flag: 'lab_selfmade', log: 'Cured their own cellular decay in a basement lab.', w: 4 }, text: 'Six weeks in a borrowed lab. It works. It even tastes like cherries.', fail: { fx: { flagAdd: { illness: 1 }, burnout: 10 }, text: 'It slows the damage. It doesn’t stop it.' } },
        { label: 'Live with it', fx: { flagAdd: { illness: 1 }, burnout: 5 }, text: 'You carry tissues. Your ceiling is a little lower now.' },
      ] },
    { id: 'lab_3', origin: 'lab', step: 3, title: 'The Other Intern', scene: 'purple', art: 'villain', sfx: 'CRACKLE', needs: ['newVillain'],
      villain: () => ({ style: 'tech', name: 'Catalyst', origin: 'the other survivor of the Kessler accident', gimmick: 'hands that make anything explode' }),
      text: 'You weren’t the only one in the lab that night. Another intern survived the accident, and Kessler kept them in a basement for years. They just escaped, calling themself Catalyst, and they blame you for getting out.',
      choices: [
        { label: 'Talk them down. You understand them.', check: { stat: 'charm', diff: 55 }, fx: { city: 6, trait: { mercy: 12 }, addRel: { role: 'sidekick', name: 'Priya Hale', alias: 'Catalyst' }, flag: 'lab_catalyst_ally', log: 'Turned Catalyst, the other lab survivor, into a partner.', w: 5 }, text: '“You’re the only one who knows what it felt like.” Catalyst puts their hands down.', fail: { fx: { addRival: true, encounter: 1, injury: 'minor', rivalGrudge: 30 }, text: 'Catalyst doesn’t want understanding. They want Kessler to burn, and you with it.' } },
        { label: 'Stop them before someone gets hurt', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', city: 5 }, text: 'You win. As they take Catalyst away, they scream that Kessler will do it to you too.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'Catalyst blows a hole in the street and disappears.' } },
      ] },
    { id: 'lab_4', origin: 'lab', step: 4, title: 'Project Genesis', scene: 'paper', art: 'press', sfx: 'GASP',
      text: (run) => (run.flags.lab_files ? 'The file you stole finally makes sense. ' : 'An anonymous envelope arrives. ') + 'Project Genesis: the “accident” was a planned human trial. Kessler made you on purpose, and they’re doing it again next month.',
      choices: [
        { label: 'Give everything to the newspapers', fx: { media: 12, city: 8, gov: -6, trait: { honesty: 12 }, flag: 'lab_exposed', log: 'Exposed Kessler Pharmaceuticals’ human experiments.', w: 6, cover: 'KESSLER EXPOSED!' }, text: 'Front page for a month. Kessler’s stock craters. Dr. Voss disappears.' },
        { label: 'Blackmail Kessler for money and a shutdown', fx: { cash: 60, trait: { honesty: -15 }, flag: 'lab_blackmail' }, text: 'They sign everything. You’re rich, and nobody else will ever know what they did.' },
        { label: 'Burn the lab to the ground tonight', fx: { gov: -10, city: 3, trait: { mercy: -12 }, scandal: 1, flag: 'lab_burned', log: 'Destroyed Kessler’s research lab.', w: 5 }, text: 'No more subjects. No more evidence either.' },
      ] },
    { id: 'lab_5', origin: 'lab', step: 5, final: true, title: 'The Cure', scene: 'cyan', art: 'hospital', sfx: '…', cover: 'THE CURE!',
      text: (run) => (run.flags.lab_dependent ? 'Dr. Voss has one more offer, and it comes with your monthly shot. ' : 'Dr. Voss finds you on a rooftop. ') + '“I can reverse it. Normal cells, a normal life, a normal lifespan. Or you can keep burning.”',
      choices: [
        { label: 'Take the cure. Be normal.', fx: { end: { fate: 'depowered', cause: 'took the Kessler cure and gave up their powers' }, arcEnd: 'took the cure and walked away a normal person' }, text: 'It takes an hour. You walk out into the sun without a nosebleed for the first time in years.' },
        { label: 'Refuse. You are what they made you.', fx: { power: 5, arcEnd: 'refused the Kessler cure and stayed what they made them', burnout: -8 }, text: 'You pour the cure down the drain in front of Voss.' },
        { label: 'Take the cure and give it to every Genesis subject', fx: { city: 10, trait: { mercy: 15 }, arcEnd: 'gave the cure to every other Genesis subject and kept none for themself', saves: 40 }, text: 'Forty other Genesis kids get their lives back. You keep your powers, and your nosebleeds.' },
      ] },

    // ================================================================ ALIEN
    { id: 'alien_1', origin: 'alien', step: 1, title: 'The Signal', scene: 'purple', art: 'hero', sfx: 'BWEEEP',
      text: 'The radio telescope at the observatory picked up a message. It’s in your native language, and only you can read it: “Is anyone left?”',
      choices: [
        { label: 'Answer it', fx: { flag: 'alien_answered', burnout: -6 }, text: 'You transmit your name. The reply comes in six minutes: “We’re coming.”' },
        { label: 'Tell the government', fx: { gov: 10, flag: 'alien_gov', trait: { team: 6 } }, text: 'Men in suits take over the observatory. They thank you very politely.' },
        { label: 'Ignore it. Earth is home now.', fx: { flag: 'alien_ignored' }, text: 'The signal repeats every night for a year, then stops.' },
      ] },
    { id: 'alien_2', origin: 'alien', step: 2, title: 'The Pod', scene: 'cyan', art: 'hero', sfx: 'KRAKOOM',
      text: 'A small pod crashes in a soybean field. Inside is a frightened young survivor from your world. They don’t speak English and they’re strong enough to flip a tractor by accident.',
      choices: [
        { label: 'Take them in and raise them', fx: { addRel: { role: 'family', kin: 'cousin from home', name: 'Tal Oru', alias: null }, burnout: 6, trait: { mercy: 8 }, flag: 'alien_cousin', log: 'Took in a young survivor from their dead homeworld.', w: 5 }, text: 'Tal learns English from cartoons. They call you by your real name, the one nobody on Earth can pronounce.' },
        { label: 'Hand them to the government', fx: { gov: 12, trait: { mercy: -12 }, flag: 'alien_handed' }, text: 'The survivor looks at you through the truck window as they drive away.' },
      ] },
    { id: 'alien_3', origin: 'alien', step: 3, title: 'The Conquerors', scene: 'purple', art: 'villain', sfx: 'VWORP VWORP', needs: ['newVillain'],
      villain: () => ({ style: 'monster', name: 'Warlord Kest', origin: 'the conqueror who burned your homeworld', power: 78, gimmick: 'a fleet in orbit' }),
      text: 'The signal wasn’t from survivors. It was bait. Warlord Kest, who burned your world, has followed it to Earth.',
      choices: [
        { label: 'Meet Kest in orbit', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, media: 10, city: 8, rivalGrudge: 30, log: 'Drove Warlord Kest’s fleet out of orbit.', w: 6 }, text: 'You break the flagship’s engines with your bare hands. The fleet pulls back to the moon.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'severe' }, text: 'Kest throws you back to Earth like a meteor.' } },
        { label: 'Warn the world first', fx: { addRival: true, gov: 10, media: 8, exposure: 15 }, text: 'Every nation points its missiles upward. Kest laughs at them.' },
      ] },
    { id: 'alien_4', origin: 'alien', step: 4, title: 'The Envoy', scene: 'purple', art: 'villain', sfx: '…', needs: ['rival'], rivalFilter: (r) => r.name === 'Warlord Kest',
      text: 'Kest’s envoy: “Surrender Earth’s heroes and the planet is spared. Or join us, last child of a dead world, and rule this one.”',
      choices: [
        { label: 'Refuse and take the fight to their fleet', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'dead', win: 1, city: 15, media: 12, saves: 5000, log: 'Destroyed Warlord Kest’s fleet and saved Earth.', w: 9, cover: 'EARTH SAVED!' }, text: 'You fly through the flagship’s core. It burns like your world burned.', fail: { fx: { injury: 'severe', casualties: 200, city: -8, loss: 1 }, text: 'You break the fleet, but debris rains on three cities.' } },
        { label: 'Pretend to accept, then betray them', check: { stat: 'wits', diff: 'rival' }, fx: { rival: 'jailed', win: 1, gov: 12, trait: { honesty: -8 }, log: 'Tricked Warlord Kest into a trap.', w: 7 }, text: 'Kest ends up in a containment cell under a mountain in Nevada.', fail: { fx: { gov: -15, media: -10, scandal: 1 }, text: 'Earth thinks you really did betray it.' } },
        { label: 'Accept. Earth never really loved you.', when: (run) => run.traits.mercy <= -20 || HC.engine.apprAvg(run) < 35, fx: { end: { fate: 'villain', cause: 'joined the invaders who burned their homeworld' } }, text: 'You kneel. Kest smiles. Somewhere below, a child cries.' },
      ] },
    { id: 'alien_5', origin: 'alien', step: 5, final: true, title: 'A New Home', scene: 'cyan', art: 'hero', sfx: '…',
      text: 'A second signal, and this one is real: survivors of your world have settled a new planet. They want you to come lead them.',
      choices: [
        { label: 'Go home to the stars', fx: { end: { fate: 'vanished', cause: 'left Earth to lead the survivors of their homeworld' }, arcEnd: 'left Earth to lead their people among the stars' }, text: 'You leave a note for {city}. Then you go up, and up, and don’t come down.' },
        { label: 'Stay. Earth is home.', fx: { city: 10, burnout: -10, arcEnd: 'chose Earth over the stars' }, text: 'You send them a message. It says: “I have a family here.”' },
      ] },

    // ================================================================ GRIEVING HEIR
    { id: 'rich_1', origin: 'rich', step: 1, title: 'The Case File', scene: 'night', art: 'press', sfx: 'CREAK',
      text: 'A retired detective gives you the file on your parents’ murder. Every lead goes cold at the same place: a nightclub called the Emerald.',
      choices: [
        { label: 'Stake out the Emerald', check: { stat: 'wits', diff: 50 }, fx: { flag: 'rich_lead', wits: 3 }, text: 'You spot the bartender who was there that night. He’s very nervous.', fail: { fx: { exposure: 10 }, text: 'The bouncer remembers the rich kid who kept watching the door.' } },
        { label: 'Let it go. Revenge won’t bring them back.', fx: { burnout: -10, trait: { mercy: 10 }, flag: 'rich_letgo' }, text: 'You put the file in a drawer. You take it out once a year.' },
      ] },
    { id: 'rich_2', origin: 'rich', step: 2, title: 'The Board', scene: 'paper', art: 'money', sfx: 'GAVEL',
      text: 'The family company’s board gives you an ultimatum: take your seat as CEO, or they buy you out.',
      choices: [
        { label: 'Run the company', fx: { cash: 30, burnout: 10, flag: 'rich_ceo', gov: 5, exposure: 8 }, text: 'Board meetings by day, rooftops by night. You fall asleep in both.' },
        { label: 'Sell your shares', fx: { cash: 70, flag: 'rich_sold' }, text: 'You’re richer than ever, and the company forgets your name.' },
        { label: 'Give the company to the workers', fx: { cash: 10, city: 12, gov: -5, trait: { mercy: 10 }, flag: 'rich_coop', log: 'Gave the family company to its workers.', w: 4 }, text: 'The first employee-owned company in the state. The country club stops inviting you.' },
      ] },
    { id: 'rich_3', origin: 'rich', step: 3, title: 'The Man Who Did It', scene: 'night', art: 'hospital', sfx: 'beep… beep',
      text: 'You finally find him: Leo Ferris, the gunman from that night. He’s seventy, dying of cancer in a hospice, and he recognizes you.',
      choices: [
        { label: 'Finish it', fx: { trait: { mercy: -30 }, burnout: 10, flag: 'rich_killed', scandal: 1, log: 'Killed the man who murdered their parents.', w: 7 }, text: 'Nobody investigates a dying man’s death. You know.' },
        { label: 'Get his confession and turn him in', check: { stat: 'charm', diff: 50 }, fx: { gov: 8, trait: { honesty: 8 }, flag: 'rich_confession' }, text: 'He tells you everything. He was paid. He gives you the name.', fail: { fx: { burnout: 8 }, text: 'He dies before he says the name.' } },
        { label: 'Forgive him', fx: { trait: { mercy: 25 }, burnout: -20, flag: 'rich_forgave', log: 'Forgave the man who killed their parents.', w: 6 }, text: 'You hold his hand as he dies. You feel lighter than you have in twenty years.' },
      ] },
    { id: 'rich_4', origin: 'rich', step: 4, title: 'Blood Money', scene: 'paper', art: 'money', sfx: '…',
      text: 'The name leads to the truth: your father’s fortune came from running guns, and the hit was ordered by his old partner, Victor Bram, who still sits on the board.',
      choices: [
        { label: 'Make amends with the fortune', fx: { cash: -40, city: 12, trait: { honesty: 10 }, log: 'Paid reparations from their family’s blood money.', w: 5 }, text: 'You fund clinics in every neighborhood your father’s guns hurt.' },
        { label: 'Bury it. The money does good now.', fx: { trait: { honesty: -12 }, seed: 'blood_money_leak' }, text: 'You burn the ledger. You keep the money.' },
        { label: 'Take Victor Bram down', check: { stat: 'wits', diff: 55 }, fx: { gov: 10, city: 6, win: 1, log: 'Took down Victor Bram, who ordered their parents’ murder.', w: 7, cover: 'JUSTICE!' }, text: 'Bram goes to prison in handcuffs, still in his tuxedo.', fail: { fx: { injury: 'major', cash: -20 }, text: 'Bram’s lawyers and his hired muscle both win this round.' } },
      ] },
    { id: 'rich_5', origin: 'rich', step: 5, final: true, title: 'The Heir’s Choice', scene: 'yellow', art: 'money', sfx: '…',
      text: 'The case is closed. For the first time you have to decide what the money, and the mask, are for.',
      choices: [
        { label: 'Found an institute to train new heroes', fx: { cash: -30, city: 10, hq: { gym: 1, med: 1 }, arcEnd: 'turned the family fortune into an academy for young heroes', trait: { team: 12 } }, text: 'The Institute opens with nine students. The first class is terrified of you, in a good way.' },
        { label: 'Retire to the manor', fx: { retire: 'retired to the family manor with the case finally closed', arcEnd: 'closed their parents’ case and finally rested' }, text: 'You sleep through the night for the first time since you were eight.' },
        { label: 'Keep going. There’s always another alley.', fx: { power: 3, arcEnd: 'closed the case and kept the mask anyway' }, text: 'The city still needs you, and maybe you need it.' },
      ] },

    // ================================================================ MUTANT
    { id: 'mutant_1', origin: 'mutant', step: 1, title: 'Registration Day', scene: 'paper', art: 'press', sfx: 'STAMP',
      text: 'The city council passes the Mutant Disclosure Ordinance. Every mutant must register with the police within ninety days.',
      choices: [
        { label: 'Register. Show them you’re not a threat.', fx: { gov: 10, exposure: 20, flag: 'mutant_registered' }, text: 'Photo, fingerprints, a number. The clerk won’t touch your hand.' },
        { label: 'Refuse, and help others hide', fx: { gov: -8, city: 4, trait: { mercy: 8 }, flag: 'mutant_underground' }, text: 'Your apartment becomes a stop on an underground railroad.' },
        { label: 'Burn the registry office down', fx: { gov: -15, trait: { mercy: -12 }, scandal: 1, flag: 'mutant_arson' }, text: 'Ninety days of records, gone overnight. The papers call it terrorism.' },
      ] },
    { id: 'mutant_2', origin: 'mutant', step: 2, title: 'The School', scene: 'yellow', art: 'crowd', sfx: 'RING RING',
      text: 'A hidden school for mutant kids asks you to teach a class. Half the students can’t control their powers yet.',
      choices: [
        { label: 'Teach', fx: { addRel: 'sidekick', trait: { team: 10 }, burnout: 4, flag: 'mutant_teacher', log: 'Taught at a hidden school for mutant kids.', w: 4 }, text: 'Your best student follows you on patrol whether you like it or not.' },
        { label: 'You can’t be anyone’s role model', fx: { trait: { team: -6 } }, text: 'The headmistress says she understands. She doesn’t.' },
      ] },
    { id: 'mutant_3', origin: 'mutant', step: 3, title: 'Purity Rally', scene: 'red', art: 'villain', sfx: 'CHANT', needs: ['newVillain'], tags: ['crowd'],
      villain: () => ({ style: 'mastermind', name: 'Brother Vance', origin: 'leading a movement to purge mutants', gimmick: 'a crowd that will do anything he says' }),
      text: 'Ten thousand people at a rally in the park, cheering a preacher named Brother Vance. His sermon is about “the mutant plague.”',
      choices: [
        { label: 'Take the stage and tell your story', check: { stat: 'charm', diff: 60 }, fx: { addRival: true, city: 10, media: 10, log: 'Turned a mutant-hate rally around with a speech.', w: 5 }, text: 'You take off your mask on stage. You tell them about algebra class. Half the crowd goes home ashamed.', fail: { fx: { addRival: true, injury: 'minor', unmask: true }, text: 'The crowd rushes the stage. Someone gets a clear photo of your face.' } },
        { label: 'Dig into Vance’s finances', check: { stat: 'wits', diff: 55 }, fx: { addRival: true, rival: 'jailed', gov: 6, log: 'Exposed Brother Vance’s embezzlement.', w: 4 }, text: 'Vance has been stealing from his own followers. He goes to prison. His followers don’t forgive him.', fail: { fx: { addRival: true, media: -5 }, text: 'His books are clean. He calls you a stalker on TV.' } },
      ] },
    { id: 'mutant_4', origin: 'mutant', step: 4, title: 'The Cure Bill', scene: 'paper', art: 'press', sfx: 'BANG BANG',
      text: 'Congress is debating mandatory “treatment” for mutant children. You’ve been invited to testify, and it’s televised.',
      choices: [
        { label: 'Testify', check: { stat: 'charm', diff: 60 }, fx: { city: 10, media: 10, gov: 5, log: 'Testified before Congress and killed the mutant Cure Bill.', w: 6, cover: 'THE HEARING!' }, text: 'The bill dies in committee. A senator cries on camera.', fail: { fx: { gov: -10, media: -5 }, text: 'It passes the House. You have work to do.' } },
        { label: 'Bring the school kids to testify with you', fx: { city: 8, media: 12, exposure: 10, trait: { team: 8 }, bondRole: { sidekick: 10 } }, text: 'A nine-year-old who can’t stop floating reads a poem. The bill doesn’t survive the week.' },
      ] },
    { id: 'mutant_5', origin: 'mutant', step: 5, final: true, title: 'Sentinels', scene: 'red', art: 'city', sfx: 'CLANK CLANK', tags: ['fight'], cover: 'SENTINELS!',
      text: 'Thirty-foot robots are walking through {city}, scanning for mutant DNA. Someone built them, and someone is paying for them.',
      choices: [
        { label: 'Tear them apart', check: { stat: 'power', diff: 62 }, fx: { saves: 300, city: 12, win: 1, arcEnd: 'tore down the Sentinels and made {city} safe for mutants', log: 'Destroyed the mutant-hunting Sentinels.', w: 7 }, text: 'Scrap metal all over Main Street. Mutant kids pose for photos on the heads.', fail: { fx: { injury: 'severe', arcEnd: 'fought the Sentinels and barely survived', casualties: 10 }, text: 'You stop them, but not before they take eleven kids.' } },
        { label: 'Hack them to hunt the people who built them', check: { stat: 'wits', diff: 60 }, fx: { gov: 12, city: 10, arcEnd: 'turned the Sentinels on the men who built them' }, text: 'The robots walk into the building of the company that built them and sit down on the board.', fail: { fx: { injury: 'major', arcEnd: 'survived the Sentinel attack' }, text: 'The firewall fights back.' } },
      ] },

    // ================================================================ CURSED RELIC
    { id: 'relic_1', origin: 'relic', step: 1, title: 'It Whispers', scene: 'night', art: 'hero', sfx: 'hsssss',
      text: 'The amulet has started talking in full sentences. Tonight it asks for something small: “Leave the jeweler’s window unlocked.”',
      choices: [
        { label: 'Do it. What’s the harm?', fx: { power: 6, trait: { honesty: -6 }, flag: 'relic_bargain' }, text: 'The next morning the jeweler’s is robbed. You feel stronger than you ever have.' },
        { label: 'Refuse', fx: { burnout: 10, trait: { mercy: 4 }, flag: 'relic_resist' }, text: 'It screams in your head all night. It doesn’t ask again for a while.' },
      ] },
    { id: 'relic_2', origin: 'relic', step: 2, title: 'The Price', scene: 'purple', art: 'hospital', sfx: 'cough cough', needs: ['loved'],
      text: '{relFull} is sick and the doctors can’t say why. The sicker they get, the stronger the amulet feels.',
      choices: [
        { label: 'Take the amulet off for good', fx: { power: -8, bond: 12, flag: 'relic_off', burnout: -4 }, text: 'You lock it in a box. {rel} recovers in a week. You feel very ordinary.' },
        { label: 'Keep using it. You need it.', fx: { power: 5, bond: -15, trait: { mercy: -10 }, flag: 'relic_feeding' }, text: '{rel} gets worse, slowly. You tell yourself it’s a coincidence.' },
        { label: 'Research the amulet’s history', check: { stat: 'wits', diff: 55 }, fx: { wits: 4, flag: 'relic_lore' }, text: 'The amulet feeds on love. You learn how to feed it something else.', fail: { fx: { bond: -6 }, text: 'Every book on it has been burned.' } },
      ] },
    { id: 'relic_3', origin: 'relic', step: 3, title: 'The Collector', scene: 'purple', art: 'villain', sfx: 'MWAHAHA', needs: ['newVillain'],
      villain: () => ({ style: 'mystic', name: 'The Collector', origin: 'hunting the amulet you wear', gimmick: 'a coat lined with a thousand stolen curses' }),
      text: 'A sorcerer called the Collector has chased the amulet across four centuries. He’s finally found it, on you.',
      choices: [
        { label: 'Fight him', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rivalGrudge: 25 }, text: 'You throw him through a stained glass window. He laughs as he falls.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'He takes a piece of your soul as a down payment.' } },
        { label: 'Sell it to him', fx: { addRival: true, rival: 'retired', cash: 50, power: -10, flag: 'relic_sold', trait: { honesty: -5 }, arcEnd: 'sold the cursed amulet to the Collector' }, text: 'He pays in gold coins from a shipwreck. Two weeks later, a city in Portugal burns.' },
      ] },
    { id: 'relic_4', origin: 'relic', step: 4, title: 'The Name', scene: 'night', art: 'hero', sfx: '…',
      when: (run) => !run.flags.relic_sold,
      text: 'You finally learn the name of the thing inside the amulet: Azhorath. With its name, you can bind it or bargain with it.',
      choices: [
        { label: 'Bind it to your will', check: { stat: 'wits', diff: 60 }, fx: { power: 6, flag: 'relic_bound', log: 'Bound the demon Azhorath to their will.', w: 6 }, text: 'Azhorath screams, then goes quiet. For the first time, you’re the one in charge.', fail: { fx: { injury: 'major', burnout: 20 }, text: 'Azhorath laughs at your pronunciation.' } },
        { label: 'Make a deal: power for years of your life', fx: { power: 12, flagAdd: { illness: 1 }, trait: { mercy: -8 }, flag: 'relic_deal' }, text: 'You feel it take something. You feel it give something back.' },
      ] },
    { id: 'relic_5', origin: 'relic', step: 5, final: true, title: 'Unbound', scene: 'purple', art: 'hero', sfx: 'KRAKOOOM', cover: 'THE DEMON!',
      when: (run) => !run.flags.relic_sold,
      text: 'The amulet cracks. Azhorath is coming out, whether you’re ready or not.',
      choices: [
        { label: 'Destroy the amulet and the demon with it', fx: { end: { fate: 'depowered', cause: 'destroyed the cursed amulet and every power it gave them' }, arcEnd: 'destroyed the amulet and the demon inside it' }, text: 'You smash it on the cathedral altar. The light goes out of the world, and out of you.' },
        { label: 'Master it', check: { stat: 'power', diff: 65 }, fx: { power: 10, arcEnd: 'mastered the demon in the amulet', log: 'Mastered the demon Azhorath.', w: 7 }, text: 'You and Azhorath come to an understanding. It sits behind your eyes now, and it obeys.', fail: { fx: { end: { fate: 'villain', cause: 'was possessed by the demon Azhorath' } }, text: 'Azhorath wins. The thing that walks away wears your face.' } },
      ] },

    // ================================================================ SUPER-SOLDIER
    { id: 'mil_1', origin: 'military', step: 1, title: 'Recall Notice', scene: 'paper', art: 'press', sfx: 'ATTEN-HUT',
      text: 'A letter from the Department of Defense: Project LONGBOW is reactivating its subjects. Report to Fort Carver in thirty days.',
      choices: [
        { label: 'Report for duty', fx: { gov: 12, cash: 15, flag: 'mil_served', trait: { team: 8 } }, text: 'Six weeks of classified missions. You come back with a medal you can’t show anyone.' },
        { label: 'Refuse', fx: { gov: -12, flag: ['mil_awol', 'outlaw'], trait: { team: -6 } }, text: 'You’re now officially AWOL. MPs start watching your building.' },
        { label: 'Negotiate your own terms', check: { stat: 'charm', diff: 55 }, fx: { gov: 6, flag: 'mil_deal', cash: 10 }, text: 'Consultant status. Your terms. The general hates it.', fail: { fx: { gov: -6, flag: 'mil_awol' }, text: 'The general doesn’t negotiate.' } },
      ] },
    { id: 'mil_2', origin: 'military', step: 2, title: 'Subject Seven', scene: 'night', art: 'villain', sfx: 'KNOCK', needs: ['newVillain'],
      villain: () => ({ style: 'brute', name: 'Subject Seven', origin: 'another LONGBOW super-soldier', power: 70, gimmick: 'the same training you had, and none of the restraint' }),
      text: 'Another LONGBOW subject finds you: Subject Seven. They’re falling apart, their cells failing, and they want you to help them break into Fort Carver for the formula.',
      choices: [
        { label: 'Help them', fx: { addRival: true, rival: 'reformed', trait: { mercy: 12 }, gov: -10, flag: 'mil_seven_friend', log: 'Helped Subject Seven steal the LONGBOW formula to survive.', w: 5 }, text: 'You get the formula. Seven lives. Seven owes you everything.' },
        { label: 'Turn them in', fx: { addRival: true, rival: 'jailed', gov: 10, trait: { mercy: -8 } }, text: 'Seven looks at you as the MPs drag them away. “You’re next.”' },
        { label: 'Stop them from breaking in', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rivalGrudge: 30 }, text: 'You beat them in the rain outside the fence. They escape, hating you.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'Seven is stronger than you. They were always the better soldier.' } },
      ] },
    { id: 'mil_3', origin: 'military', step: 3, title: 'Black Site', scene: 'night', art: 'city', sfx: 'CLICK', tags: ['mystery'],
      text: 'You find a black site under the old munitions depot. They’re still making LONGBOW soldiers, from prisoners who never volunteered.',
      choices: [
        { label: 'Free them all', check: { stat: 'power', diff: 55 }, fx: { saves: 40, gov: -15, city: 8, trait: { mercy: 12 }, flag: 'mil_freed', log: 'Freed forty prisoners from a LONGBOW black site.', w: 6 }, text: 'Forty half-finished soldiers walk out under the stars.', fail: { fx: { injury: 'major', saves: 10 }, text: 'You get ten out before the guards react.' } },
        { label: 'Leak it to the press', fx: { media: 12, gov: -12, trait: { honesty: 10 }, flag: 'mil_leaked' }, text: 'Senate hearings. The general retires to a golf course.' },
        { label: 'Take it over. Build your own army.', fx: { gov: -5, trait: { mercy: -15, team: 10 }, flag: 'mil_army' }, text: 'Forty soldiers now call you commander.' },
      ] },
    { id: 'mil_4', origin: 'military', step: 4, title: 'Kill Switch', scene: 'red', art: 'hospital', sfx: 'ZZZZT',
      text: 'General Harlan activates the LONGBOW kill switch hidden in your blood. Your heart is slowing down.',
      choices: [
        { label: 'Fight through it to Fort Carver', check: { stat: 'power', diff: 60 }, fx: { body: -20, gov: -5, flag: 'mil_harlan_down', log: 'Survived the LONGBOW kill switch and took down General Harlan.', w: 7 }, text: 'You tear the transmitter out of Harlan’s wall with your heart at twenty beats a minute.', fail: { fx: { body: -45, injury: 'major' }, text: 'You collapse at the gate. Someone switches it off, eventually.' } },
        { label: 'Have your ally hack the signal', when: (run) => run.flags.mil_seven_friend || run.rels.some((r) => r.status === 'ok' && (r.role === 'sidekick' || r.role === 'mentor')), fx: { body: -10, bondAll: 6, trait: { team: 10 } }, text: 'Someone you trust breaks the signal with ninety seconds to spare.' },
      ] },
    { id: 'mil_5', origin: 'military', step: 5, final: true, title: 'The Last Soldier', scene: 'paper', art: 'hero', sfx: '…',
      text: 'LONGBOW is finished. The Pentagon offers you a general’s stars to run what’s left of it, properly this time.',
      choices: [
        { label: 'Take command', fx: { gov: 15, flag: 'govSalary', arcEnd: 'took command of LONGBOW and reformed it from the inside', trait: { team: 10 } }, text: 'Your first order: every subject gets a lawyer.' },
        { label: 'Shut it down forever', fx: { city: 8, gov: -6, arcEnd: 'shut Project LONGBOW down for good' }, text: 'You watch them fill the black site with concrete.' },
        { label: 'Hang up the uniform and the cape', fx: { retire: 'retired after ending Project LONGBOW', arcEnd: 'ended Project LONGBOW and walked away from both uniforms' }, text: 'You burn both uniforms in a barrel behind your house.' },
      ] },

    // ================================================================ INHERITED MANTLE
    { id: 'legacy_1', origin: 'legacy', step: 1, title: 'Her Old Enemy', scene: 'purple', art: 'villain', sfx: 'CACKLE', needs: ['newVillain'],
      villain: () => ({ style: 'mastermind', name: 'Madame Grimalkin', age: 71, origin: 'your aunt’s greatest enemy, out of retirement', gimmick: 'forty years of grudges and a very sharp cane' }),
      text: 'Madame Grimalkin fought your aunt for twenty years. She’s seventy-one, and she heard there’s someone new in the costume.',
      choices: [
        { label: 'Show her the mantle is in good hands', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', city: 8, log: 'Beat their aunt’s old nemesis, Madame Grimalkin.', w: 4 }, text: 'Grimalkin, in handcuffs: “You fight like her. It’s infuriating.”', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'minor' }, text: 'A seventy-one-year-old beats you with a cane. The footage is humiliating.' } },
        { label: 'Take her to tea', check: { stat: 'charm', diff: 55 }, fx: { addRival: true, rival: 'reformed', wits: 4, log: 'Had tea with Madame Grimalkin and learned their aunt’s secrets.', w: 4 }, text: 'Four hours of stories about your aunt that nobody else knows.', fail: { fx: { addRival: true, rivalGrudge: 20 }, text: 'She poisons your tea. Just a little. For old times’ sake.' } },
      ] },
    { id: 'legacy_2', origin: 'legacy', step: 2, title: 'Her Diary', scene: 'paper', art: 'home', sfx: 'rustle',
      text: 'You find your aunt’s diary behind a loose brick. She had a daughter she gave up, and she never stopped looking for her.',
      choices: [
        { label: 'Find the daughter', check: { stat: 'wits', diff: 50 }, fx: { addRel: { role: 'family', kin: 'cousin', name: 'June Marlow' }, flag: 'legacy_cousin', burnout: -8, log: 'Found their aunt’s lost daughter.', w: 5 }, text: 'June Marlow, a nurse in Toledo. She has your aunt’s laugh.', fail: { fx: { burnout: 6 }, text: 'The trail ends at a closed orphanage.' } },
        { label: 'Some secrets should stay buried', fx: { trait: { honesty: -4 } }, text: 'You put the brick back.' },
      ] },
    { id: 'legacy_3', origin: 'legacy', step: 3, title: 'The Old Team', scene: 'yellow', art: 'crowd', sfx: 'CHEERS',
      text: 'Your aunt’s old team, the Liberty Brigade, is getting back together for a reunion tour. They’re gray, slow and broke, and they want you as their draw.',
      choices: [
        { label: 'Join the tour', fx: { cash: 20, media: 10, trait: { team: 12 }, flag: ['legacy_brigade', 'team'], log: 'Toured with their aunt’s old team, the Liberty Brigade.', w: 4 }, text: 'They’re slower than they were, but they know things about teamwork you never learned.' },
        { label: 'Decline politely', fx: { trait: { team: -6 } }, text: 'The tour is canceled. They blame you, then forgive you.' },
      ] },
    { id: 'legacy_4', origin: 'legacy', step: 4, title: 'How She Really Died', scene: 'night', art: 'press', sfx: '…',
      text: 'The coroner’s report was faked. Your aunt didn’t die of a heart attack. Someone from the Liberty Brigade poisoned her.',
      choices: [
        { label: 'Find out who', check: { stat: 'wits', diff: 55 }, fx: { gov: 6, flag: 'legacy_truth', log: 'Uncovered that their aunt was murdered by her own teammate.', w: 6 }, text: 'Captain Valor. Her best friend, jealous for thirty years. He confesses and weeps.', fail: { fx: { burnout: 10, trait: { team: -8 } }, text: 'You can’t prove it. You look at each of them differently now.' } },
        { label: 'Let her rest', fx: { burnout: 6, trait: { mercy: 8 } }, text: 'Whatever happened, it’s over. You tell yourself that.' },
      ] },
    { id: 'legacy_5', origin: 'legacy', step: 5, final: true, title: 'Passing It On', scene: 'yellow', art: 'hero', sfx: '…', cover: 'THE NEXT GENERATION!',
      text: 'You’ve worn the costume longer than you ever expected to. Your aunt’s last diary entry says: “Find the next one early.”',
      choices: [
        { label: 'Find someone to inherit the mantle', fx: { addRel: 'sidekick', arcEnd: 'found their own successor, as their aunt wished', trait: { team: 10 } }, text: 'A kid who won’t stop getting into trouble. Perfect.' },
        { label: 'Train your sidekick as the heir', when: (run, q) => q.has('sidekick'), fx: { bondRole: { sidekick: 25 }, arcEnd: 'named their sidekick heir to the family mantle' }, text: 'You give {sidekick} your aunt’s original mask. They don’t say anything for a long time.' },
        { label: 'The mantle ends with you', fx: { power: 3, arcEnd: 'decided the family mantle would end with them' }, text: 'You burn the diary. Some legacies should stop.' },
      ] },

    // ================================================================ COSMIC RAYS
    { id: 'cosmic_1', origin: 'cosmic', step: 1, title: 'The Families', scene: 'paper', art: 'press', sfx: '…',
      text: 'The families of the three astronauts who died on your shuttle want to know what really happened. NASA has asked you to stay quiet.',
      choices: [
        { label: 'Tell them the truth', fx: { gov: -10, media: 8, city: 6, trait: { honesty: 15 }, flag: 'cosmic_truth' }, text: 'A frozen O-ring and a rushed launch. NASA’s administrator resigns.' },
        { label: 'Follow NASA’s script', fx: { gov: 10, trait: { honesty: -10 }, seed: 'cosmic_lie' }, text: '“A tragic accident.” You can’t look at the widows.' },
      ] },
    { id: 'cosmic_2', origin: 'cosmic', step: 2, title: 'Glowing', scene: 'yellow', art: 'hospital', sfx: 'HMMMMM',
      text: 'You’re getting brighter. Geiger counters click when you walk past. Your doctor wears lead to your appointments.',
      choices: [
        { label: 'Bleed off the energy into the sun every month', fx: { power: -3, body: 15, flag: 'cosmic_vent' }, text: 'You fly to the edge of space once a month and let it go.' },
        { label: 'Keep it all. Get stronger.', fx: { power: 8, flagAdd: { illness: 1 }, exposure: 10 }, text: 'You glow in the dark now. You have to wear the mask to bed.' },
      ] },
    { id: 'cosmic_3', origin: 'cosmic', step: 3, title: 'The Commander', scene: 'purple', art: 'villain', sfx: 'WHOOOM', needs: ['newVillain'],
      villain: () => ({ style: 'mystic', name: 'Commander Nova', origin: 'your shuttle commander, believed dead, remade by the storm', power: 76, gimmick: 'a body made of starlight and grief' }),
      text: 'Your shuttle commander didn’t die in the storm. She’s been drifting in orbit for years, remade into something made of light, and she’s come home angry.',
      choices: [
        { label: 'Reach the person she used to be', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', city: 8, log: 'Brought their shuttle commander back from the edge.', w: 6 }, text: 'She remembers the launch-day donuts. She remembers you.', fail: { fx: { addRival: true, encounter: 1, injury: 'major' }, text: 'Whatever she was is gone. She hits you with a sun’s worth of light.' } },
        { label: 'Stop her before she hurts anyone', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rivalGrudge: 30 }, text: 'You drive her back into orbit. She’ll be back.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major', casualties: 5 }, text: 'She’s brighter than you.' } },
      ] },
    { id: 'cosmic_4', origin: 'cosmic', step: 4, title: 'The Storm Returns', scene: 'purple', art: 'city', sfx: 'KRRZZZZT', tags: ['disaster'],
      text: 'The radiation storm that made you is back, and this time it’s heading for Earth. When it hits, it will change everyone. Most of them it will kill.',
      choices: [
        { label: 'Fly into the storm and absorb it', check: { stat: 'power', diff: 65 }, fx: { saves: 100000, city: 15, media: 15, flagAdd: { illness: 1 }, flag: 'cosmic_absorbed', log: 'Absorbed a cosmic storm to save Earth.', w: 9, cover: 'THE STORM!' }, text: 'You drink the storm until it’s gone. Something in you burns a lot brighter, and it hurts.', fail: { fx: { injury: 'severe', saves: 50000, casualties: 2000 }, text: 'You take most of it. Not all.' } },
        { label: 'Work with NASA to deflect it', check: { stat: 'wits', diff: 60 }, fx: { saves: 100000, gov: 15, trait: { team: 10 } }, text: 'Three satellites and your body as a lightning rod. It swerves past.', fail: { fx: { saves: 40000, casualties: 5000, burnout: 25 }, text: 'The deflection is partial. The Southern Hemisphere is changed forever.' } },
      ] },
    { id: 'cosmic_5', origin: 'cosmic', step: 5, final: true, title: 'Into the Light', scene: 'yellow', art: 'hero', sfx: '…',
      text: 'The storm left a door open in the sky. On the other side is where the light comes from. You’ve always wanted to see it.',
      choices: [
        { label: 'Go through the door', fx: { end: { fate: 'vanished', cause: 'flew into the light at the edge of the sky and never came back' }, arcEnd: 'went into the light the storm left behind' }, text: 'Satellites track you for eleven minutes past the moon. Then nothing.' },
        { label: 'Close it forever', check: { stat: 'power', diff: 60 }, fx: { power: -6, city: 10, arcEnd: 'closed the door the storm left in the sky' }, text: 'You seal it with everything the storm put in you. You’re dimmer now, and freer.', fail: { fx: { injury: 'severe', arcEnd: 'nearly died closing the door in the sky' }, text: 'It closes. You almost go with it.' } },
      ] },

    // ================================================================ TIME-DISPLACED (unlockable)
    { id: 'time_1', origin: 'time', step: 1, title: 'Future History', scene: 'cyan', art: 'hero', sfx: 'TICK TOCK',
      text: 'You remember this date from school: next Tuesday, the Grand Hotel collapses and kills 212 people. It’s in every history book in 2291.',
      choices: [
        { label: 'Evacuate the hotel on Monday', fx: { saves: 212, city: 8, flag: 'time_changed', log: 'Prevented a disaster they remembered from history class.', w: 5 }, text: 'Tuesday comes. The hotel falls. Nobody’s inside. You’ve just rewritten history.' },
        { label: 'Don’t touch history', fx: { burnout: 15, trait: { mercy: -10 }, flag: 'time_purist' }, text: 'You watch it happen on TV exactly the way the books said.' },
      ] },
    { id: 'time_2', origin: 'time', step: 2, title: 'Great-Grandmother', scene: 'yellow', art: 'home', sfx: '…',
      text: 'The waitress at the diner is your great-great-grandmother. Tonight, according to family history, she marries the wrong man.',
      choices: [
        { label: 'Let it happen. Or you won’t exist.', fx: { burnout: 6, flag: 'time_stable' }, text: 'You leave a very large tip.' },
        { label: 'Stop the wedding', fx: { power: -6, burnout: 10, flag: 'time_paradox', log: 'Stopped their own ancestor’s wedding and started to fade.', w: 5 }, text: 'She’s happier. You look at your hands. They’re a little see-through.' },
      ] },
    { id: 'time_3', origin: 'time', step: 3, title: 'The Chrononaut', scene: 'purple', art: 'villain', sfx: 'VWORP', needs: ['newVillain'],
      villain: () => ({ style: 'tech', name: 'Agent Tessel', origin: 'a time cop sent from 2291 to bring you home', gimmick: 'a gun that shoots seconds' }),
      text: 'A time cop from 2291 has come to bring you back. Your presence here is a “temporal contamination event.”',
      choices: [
        { label: 'Fight', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rivalGrudge: 25 }, text: 'You break his time belt. He’s stuck here now, too, and furious about it.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'He shoots you with a few seconds. You lose a week.' } },
        { label: 'Convince him this era needs you', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', gov: 5 }, text: 'He files a report: “Contamination beneficial. Recommend no action.”', fail: { fx: { addRival: true, rivalGrudge: 20 }, text: 'Time cops don’t do exceptions.' } },
      ] },
    { id: 'time_4', origin: 'time', step: 4, final: true, title: 'Fixed Point', scene: 'red', art: 'hero', sfx: '…',
      text: 'There’s one more entry about you in the history books: you die tomorrow, saving the mayor from an assassin. It’s a fixed point in time.',
      choices: [
        { label: 'Go anyway', check: { stat: 'power', diff: 70 }, fx: { city: 15, saves: 1, arcEnd: 'broke a fixed point in time and lived', log: 'Survived the day history said they would die.', w: 8 }, text: 'You take the bullet. You live. Somewhere in 2291, a textbook rewrites itself.', fail: { fx: { die: 'died saving the mayor, exactly as history recorded', arcEnd: 'died on the day history said they would' }, text: 'History gets what it wants.' } },
        { label: 'Don’t go. Let history be wrong.', fx: { burnout: 10, trait: { mercy: -8 }, arcEnd: 'refused to die on schedule' }, text: 'The mayor lives anyway, through dumb luck. History shrugs.' },
      ] },

    // ================================================================ REFORMED VILLAIN (unlockable)
    { id: 'ref_1', origin: 'reformed', step: 1, title: 'One Last Job', scene: 'night', art: 'villain', sfx: 'PSST',
      text: 'Your old crew from your Nightshade days wants you for one last job: the Midtown vault. Your cut would be two million dollars.',
      choices: [
        { label: 'Say no, and warn the bank', fx: { gov: 8, trait: { honesty: 10 }, flag: 'ref_snitch', seed: 'old_crew' }, text: 'The crew is arrested in the vault. They know who told.' },
        { label: 'Say no and walk away', fx: { burnout: 5 }, text: 'They do it without you. You read about it in the paper.' },
        { label: 'Do it. Just once.', fx: { cash: 60, trait: { honesty: -20 }, scandal: 1, flag: 'ref_relapsed', log: 'Pulled one last heist with their old crew.', w: 5 }, text: 'It goes perfectly. That’s the worst part.' },
      ] },
    { id: 'ref_2', origin: 'reformed', step: 2, title: 'The Victim', scene: 'paper', art: 'press', sfx: '…',
      text: 'A woman stops you on the street. Nightshade’s poison put her husband in a coma ten years ago. He’s still in it.',
      choices: [
        { label: 'Pay for his care, forever', fx: { cash: -30, city: 6, trait: { mercy: 12 }, flag: 'ref_amends' }, text: 'You visit him every Sunday. You read him the sports pages.' },
        { label: 'Try to cure him with your powers', check: { stat: 'wits', diff: 60 }, fx: { saves: 1, city: 12, trait: { mercy: 15 }, log: 'Woke the man their villain self had poisoned.', w: 7 }, text: 'Three weeks later he opens his eyes. She hugs you and doesn’t let go.', fail: { fx: { burnout: 12 }, text: 'Nothing works.' } },
      ] },
    { id: 'ref_3', origin: 'reformed', step: 3, title: 'Clemency', scene: 'paper', art: 'press', sfx: 'GAVEL',
      text: 'The governor will decide on a full pardon for Nightshade’s crimes. Your record as a hero is the only evidence in your favor.',
      choices: [
        { label: 'Make your case in person', check: { stat: 'charm', diff: 55 }, fx: { gov: 15, flag: 'ref_pardoned', burnout: -10, log: 'Received a full pardon for their crimes as Nightshade.', w: 6, cover: 'PARDONED!' }, text: 'Pardoned. You frame the letter.', fail: { fx: { gov: -8, flag: 'outlaw' }, text: 'Denied. You’re technically still wanted.' } },
        { label: 'Let your record speak for itself', fx: { gov: (0), flag: 'ref_waiting' }, text: 'The decision is postponed indefinitely.' },
      ] },
    { id: 'ref_4', origin: 'reformed', step: 4, final: true, title: 'Nightshade Returns', scene: 'purple', art: 'villain', sfx: 'HSSSS', needs: ['newVillain'],
      villain: () => ({ style: 'mystic', name: 'Nightshade II', origin: 'wearing your old villain costume', gimmick: 'your old poisons, improved' }),
      text: 'Someone is committing crimes in your old costume, with your old poisons, and the city thinks it’s you.',
      choices: [
        { label: 'Catch the new Nightshade', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', city: 12, arcEnd: 'caught the new Nightshade and buried their villain past', log: 'Caught the impostor wearing their old villain costume.', w: 7 }, text: 'Under the mask: a kid who idolized the old you. You know exactly what to say to them.', fail: { fx: { addRival: true, encounter: 1, loss: 1, city: -10, arcEnd: 'never fully escaped the shadow of Nightshade' }, text: 'They get away. The city stops believing you changed.' } },
        { label: 'Put the old costume back on', fx: { end: { fate: 'villain', cause: 'put the Nightshade costume back on' } }, text: 'It still fits.' },
      ] },
  ];

  HC.events.add(E);
})((globalThis.HC = globalThis.HC || {}));
