// Sagas: multi-issue stories played back to back, with no time passing
// between the parts. Each one is an original story shaped like one of the
// great comic book storylines (the one it echoes is noted above it).
//
// A saga starts with its beat-1 event, which the engine schedules every
// six to nine issues. Every choice in a non-final beat queues the next beat
// with next(); the final beat's choices don't queue anything, which ends it.
(function (HC) {
  'use strict';

  const next = (id, fx) => Object.assign({ queue: id, noTime: true }, fx || {});
  const saga = (id, name, beats) => ({ saga: id, sagaName: name, beats });
  const beat = (s, n, ev) => Object.assign({ beat: n, chain: n > 1 }, s, ev);
  const q = (run) => HC.engine.helpers(run);
  const lovedOk = (run) => run.rels.some((r) => r.status === 'ok' && r.role !== 'mentor');
  const HOT = ['fire', 'mind', 'gravity', 'volt', 'necro', 'sonic'];

  const S = {
    born: saga('born', 'ROCK BOTTOM', 4),
    burn: saga('burn', 'THE BURNING', 4),
    hunt: saga('hunt', 'THE LAST HUNT', 3),
    unst: saga('unst', 'THE UNSTOPPABLE', 4),
    break: saga('break', 'BREAKING POINT', 4),
    ware: saga('ware', 'THE WAREHOUSE', 3),
    hood: saga('hood', 'UNDER THE MASK', 3),
    mole: saga('mole', 'THE MOLE', 3),
    ashes: saga('ashes', 'TOMORROW’S ASHES', 3),
    watch: saga('watch', 'WHO WATCHES', 3),
    night: saga('night', 'ONE MORE NIGHT', 3),
    year: saga('year', 'YEAR ONE', 3),
    joke: saga('joke', 'ONE BAD DAY', 3),
    cal: saga('cal', 'THE CALENDAR KILLER', 3),
    bottle: saga('bottle', 'THE BOTTLE', 3),
    kingdom: saga('kingdom', 'KINGDOM', 3),
    cold: saga('cold', 'THE COLD SOLDIER', 3),
    swap: saga('swap', 'THE SUPERIOR', 3),
    stones: saga('stones', 'THE SIX STONES', 3),
    dream: saga('dream', 'THE PERFECT DREAM', 2),
    crisis: saga('crisis', 'CRISIS', 3),
    sins: saga('sins', 'FATHER’S SINS', 3),
    devour: saga('devour', 'THE DEVOURER', 3),
    bridge: saga('bridge', 'THE BRIDGE', 2),
  };

  const SAGAS = [
    // ---------------------------------------------------------------- ROCK BOTTOM (after Born Again)
    beat(S.born, 1, {
      id: 'sg_born_1', needs: ['nemesis'], minIssue: 6, title: 'Rock Bottom', scene: 'night', art: 'villain', sfx: 'FWOOSH', cover: 'ROCK BOTTOM!',
      caption: '{city}, {year}. Three days that took everything.',
      text: '{rival} bought your real name from a desperate informant for the price of a bus ticket. This morning your bank froze your accounts. At noon someone mailed your secret to your {workplace}. Tonight your apartment is on fire.',
      choices: [
        { label: 'Grab what you can and disappear', fx: next('sg_born_2', { cash: -15, exposure: 15, burnout: 10 }), text: 'You walk out of the smoke with a duffel bag and the clothes you’re wearing.' },
        { label: 'Stand in the ashes and swear on it', fx: next('sg_born_2', { power: 2, burnout: 14, trait: { mercy: -6 } }), text: 'The firefighters find you sitting on the curb. You don’t hear a word they say.' },
        { label: 'Get everyone you love out of the city first', when: (run) => lovedOk(run), fx: next('sg_born_2', { bondAll: 8, burnout: 6, cash: -8 }), text: 'Bus tickets, a cousin’s farmhouse, no phones. Then you go back alone.' },
      ],
    }),
    beat(S.born, 2, {
      id: 'sg_born_2', title: 'Rock Bottom', scene: 'paper', art: 'home', sfx: '…', caption: 'Days later…',
      text: 'You wake up in a church shelter with a fever and two cracked ribs. A volunteer named {civ} has been changing your bandages for two days and has never once asked your name.',
      choices: [
        { label: 'Let {civ} help you heal', fx: next('sg_born_3', { body: 25, burnout: -12, trait: { mercy: 4 } }), text: '{civ} brings soup and doesn’t ask. For the first time in years, you sleep through the night.' },
        { label: 'Train in the basement until you can stand', fx: next('sg_born_3', { power: 4, body: 10, burnout: 4 }), text: 'Push-ups on a stone floor. Then pull-ups on a water pipe. Then the heavy bag you made from a mail sack.' },
        { label: 'Find out who sold you out', check: { stat: 'wits', diff: 55 }, fx: next('sg_born_3', { wits: 2, flag: 'born_informant' }), text: 'It takes one phone call from a pay phone. The informant was desperate and scared. You know exactly how that feels.', fail: { fx: next('sg_born_3', { burnout: 6 }), text: 'Every door you knock on is closed.' } },
      ],
    }),
    beat(S.born, 3, {
      id: 'sg_born_3', title: 'Rock Bottom', scene: 'red', art: 'villain', sfx: 'CRASH!', tags: ['fight', 'crowd'], caption: 'That night…', noJail: true,
      text: '{rival} is done waiting for you to crawl back. A killer in a stolen copy of your costume walks into {place} and starts smashing, so the whole city can watch “{hero}” lose their mind.',
      choices: [
        { label: 'Stop the impostor in front of everyone', check: { stat: 'power', diff: 58 }, fx: next('sg_born_4', { win: 1, city: 10, media: 8, saves: 20 }), text: 'Your ribs scream the whole time. The cameras catch two costumes, and only one of them catching falling glass.', fail: { fx: next('sg_born_4', { injury: 'major', city: -8, casualties: 3 }), text: 'The impostor gets away, and the news runs the footage all night.' } },
        { label: 'Get the civilians out first', fx: next('sg_born_4', { saves: 30, city: 6, casualties: 1, media: -3 }), text: 'You carry people out the back while the copy wrecks the front. Nobody believes the story until later.' },
      ],
    }),
    beat(S.born, 4, {
      id: 'sg_born_4', title: 'Born Again', scene: 'yellow', art: 'villain', sfx: 'THOOM', caption: 'Dawn.', cover: 'BORN AGAIN!',
      text: '{rival} is waiting at the top of their tower, certain you’re finished. You aren’t. You have never been clearer about anything in your life.',
      choices: [
        { label: 'Break them in front of their own people', check: { stat: 'power', diff: 'rival' }, fx: { win: 1, encounter: 1, rival: 'jailed', city: 12, media: 8, burnout: -20, log: 'Came back from rock bottom and put {rival} away.', w: 7 }, text: 'Their bodyguards watch you do it. None of them step in.', fail: { fx: { loss: 1, encounter: 1, injury: 'major', burnout: 10, rivalGrudge: 10 }, text: 'Not today. But they saw you get up again, and they’re scared now.' } },
        { label: 'Take their empire apart piece by piece', check: { stat: 'wits', diff: 'rival' }, fx: { rival: 'jailed', encounter: 1, gov: 12, wits: 2, burnout: -15, log: 'Dismantled {rival}’s empire from the ground up.', w: 7 }, text: 'Their accountant, their judge, their informants. By Friday they’re alone in a courtroom.', fail: { fx: { gov: -4, rivalGrudge: 10, burnout: 6 }, text: 'Their lawyers are better than your evidence. For now.' } },
        { label: 'Walk away. They don’t own you anymore.', fx: { burnout: -30, charm: 3, rivalGrudge: 10, log: 'Lost everything to {rival}, and walked away free.', w: 6, trait: { mercy: 8 } }, text: 'You turn your back on the tower and go find {civ} to say thank you.' },
      ],
    }),

    // ---------------------------------------------------------------- THE BURNING (after The Dark Phoenix Saga)
    beat(S.burn, 1, {
      id: 'sg_burn_1', when: (run) => HOT.includes(run.hero.power), minIssue: 8, title: 'The Burning', scene: 'red', art: 'hero', sfx: 'FWAAASH', cover: 'THE BURNING!',
      caption: '{city}, {year}. Something woke up.',
      text: 'Last night your {power} spiked in the middle of a rescue, and you caught a falling satellite with one thought. This morning you can hear every heartbeat in {city}. It feels wonderful. That’s the problem.',
      choices: [
        { label: 'Push it. See how far it goes.', fx: next('sg_burn_2', { power: 6, saves: 200, burnout: 6, flag: 'burn_push' }), text: 'You stop a hurricane off the coast before lunch. Nobody has ever done that.' },
        { label: 'Tell someone you trust', fx: next('sg_burn_2', { bondAll: 4, burnout: -4, flag: 'burn_told' }), text: 'They listen, and they’re scared for you. You love them for it.' },
        { label: 'Lock yourself away until it passes', fx: next('sg_burn_2', { burnout: 8, city: -3, flag: 'burn_hide' }), text: 'The walls of the hideout glow at night. It doesn’t pass.' },
      ],
    }),
    beat(S.burn, 2, {
      id: 'sg_burn_2', title: 'The Burning', scene: 'purple', art: 'hero', sfx: 'HUNGRRR', caption: 'Hours later…',
      text: 'You drained a power station without meaning to. Then a star went out on the evening news, and some part of you knew it was you, and liked it.',
      choices: [
        { label: 'Feed it. Just a little.', fx: next('sg_burn_3', { power: 5, casualties: 5, burnout: 10, flag: 'burn_fed', trait: { mercy: -6 } }), text: 'It’s the best you have ever felt. Five people in a blacked-out hospital don’t wake up.' },
        { label: 'Fight it with everything you are', check: { stat: 'wits', diff: 60 }, fx: next('sg_burn_3', { burnout: 10, wits: 2, flag: 'burn_control' }), text: 'You sit on the roof all night, holding it in with both hands. By dawn you have a grip on it. Barely.', fail: { fx: next('sg_burn_3', { burnout: 15, casualties: 2, flag: 'burn_fed' }), text: 'It slips. Twice.' } },
      ],
    }),
    beat(S.burn, 3, {
      id: 'sg_burn_3', title: 'The Burning', scene: 'cyan', art: 'crowd', sfx: 'ZZZARK', caption: 'The next day…',
      text: 'The world’s heroes, and an alien tribunal nobody knew existed, have come to decide what to do about you. They want you to surrender and let them cut the power out.',
      choices: [
        { label: 'Submit to their judgment', fx: next('sg_burn_4', { gov: 10, media: 6, flag: 'burn_submit', trait: { team: 8 } }), text: 'You kneel on the landing pad. Every hero there lets out a breath.' },
        { label: 'Fight them all', check: { stat: 'power', diff: 65 }, fx: next('sg_burn_4', { power: 3, gov: -15, flag: 'burn_fed' }), text: 'You throw the tribunal’s ship into orbit and immediately hate yourself for how easy it was.', fail: { fx: next('sg_burn_4', { injury: 'major', gov: -10 }), text: 'It takes all of them, but they bring you down.' } },
      ],
    }),
    beat(S.burn, 4, {
      id: 'sg_burn_4', title: 'The Burning', scene: 'night', art: 'hero', sfx: '…', caption: 'On the edge of the moon.', cover: 'THE LAST CHOICE',
      text: 'The fire is almost all of you now. On the edge of the moon, with the whole world watching through telescopes, you get one clear moment to choose.',
      choices: [
        { label: 'Tear it out. All of it.', fx: { power: -18, burnout: -20, city: 10, media: 8, log: 'Tore the fire out of themself and gave up most of their power.', w: 7 }, text: 'You scream, and the moon lights up, and then you’re just a person in a torn costume, freezing, alive.' },
        { label: 'Hold it, the way you practiced', when: (run) => run.flags.burn_control, check: { stat: 'wits', diff: 50 }, fx: { power: 8, saves: 500, city: 12, log: 'Mastered the fire that almost consumed them.', w: 8, cover: 'REBORN!' }, text: 'It fights you. You win. It curls up inside you like a sleeping animal.', fail: { fx: { power: -15, casualties: 50, burnout: 30, city: -15, log: 'Lost control of the fire over the Pacific.', w: 7 }, text: 'It gets loose over the ocean. The tidal waves reach Hawaii.' } },
        { label: 'Hold it by willpower alone', when: (run) => !run.flags.burn_control, check: { stat: 'wits', diff: 72 }, fx: { power: 8, saves: 500, city: 12, log: 'Mastered the fire that almost consumed them.', w: 8, cover: 'REBORN!' }, text: 'Somehow, impossibly, you win.', fail: { fx: { power: -15, casualties: 50, burnout: 30, city: -15, log: 'Lost control of the fire over the Pacific.', w: 7 }, text: 'It gets loose over the ocean. The tidal waves reach Hawaii.' } },
        { label: 'End it the only way you can be sure', fx: { die: 'gave their life on the moon so the fire would die with them', city: 25, media: 25 }, text: 'You step into the path of the tribunal’s cannon. The last thing you feel is relief.' },
      ],
    }),

    // ---------------------------------------------------------------- THE LAST HUNT (after Kraven's Last Hunt)
    beat(S.hunt, 1, {
      id: 'sg_hunt_1', needs: ['rival'], minIssue: 5, title: 'The Last Hunt', scene: 'night', art: 'villain', sfx: 'THP.', cover: 'BURIED ALIVE!',
      caption: 'A cemetery outside {city}. Nobody knows where you are.',
      text: '{rival} put a dart in your neck on a rooftop. You woke up in a coffin, in the dark, with dirt on the lid. You don’t know how long you’ve been down here.',
      choices: [
        { label: 'Claw your way out', check: { stat: 'power', diff: 50 }, fx: next('sg_hunt_2', { power: 2, burnout: 10 }), text: 'Six feet of wet dirt, with your fingernails. You come up in the rain, screaming.', fail: { fx: next('sg_hunt_2', { injury: 'minor', burnout: 16, body: -10 }), text: 'It takes a whole night, and something in your hand breaks, but you get out.' } },
        { label: 'Slow your breathing. Think.', check: { stat: 'wits', diff: 50 }, fx: next('sg_hunt_2', { wits: 2, burnout: 6 }), text: 'You find the weak board, then the gap, then the way up.', fail: { fx: next('sg_hunt_2', { body: -15, burnout: 12 }), text: 'You nearly run out of air before you find the way up.' } },
      ],
    }),
    beat(S.hunt, 2, {
      id: 'sg_hunt_2', title: 'The Last Hunt', scene: 'paper', art: 'press', sfx: 'EXTRA!', caption: 'The newsstand.',
      text: 'Two weeks. You were in the ground two weeks. And for those two weeks, someone in your costume has been patrolling {city} and beating criminals half to death. The papers say {hero} has changed.',
      choices: [
        { label: 'Go public and set the record straight', check: { stat: 'charm', diff: 55 }, fx: next('sg_hunt_3', { media: 8, city: 5 }), text: 'You show them the dirt still under your nails. They believe you.', fail: { fx: next('sg_hunt_3', { media: -6, city: -6 }), text: '“Buried alive?” The anchor laughs on air.' } },
        { label: 'Hunt the hunter', fx: next('sg_hunt_3', { burnout: 6, power: 2 }), text: 'You follow the trail of broken jaws all the way to {rival}’s estate.' },
      ],
    }),
    beat(S.hunt, 3, {
      id: 'sg_hunt_3', title: 'The Last Hunt', scene: 'green', art: 'villain', sfx: '…', caption: 'The trophy room.',
      text: '{rival} is sitting in their trophy room, still wearing your costume and strangely calm. “I proved I could be you. Better than you. I have nothing left to prove.”',
      choices: [
        { label: 'Take them in', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', win: 1, encounter: 1, city: 8, log: 'Came back from the grave and took {rival} in.', w: 6 }, text: 'They don’t even fight very hard.', fail: { fx: { loss: 1, encounter: 1, injury: 'minor', rivalGrudge: 10 }, text: 'They were right about one thing: they’re very, very good.' } },
        { label: 'Let them walk away', fx: { rival: 'retired', burnout: -10, trait: { mercy: 8 }, log: '{rival} laid down their weapons after the last hunt and was never seen again.', w: 6 }, text: 'They fold your costume, set it on the table, and walk out into the woods.' },
        { label: 'Burn the costume they wore', fx: { burnout: -12, media: 2, rivalGrudge: 5, flag: 'new_costume' }, text: 'You stand over the fire until it’s ash. The next suit you make is different.' },
      ],
    }),

    // ---------------------------------------------------------------- THE UNSTOPPABLE (after The Death of Superman)
    beat(S.unst, 1, {
      id: 'sg_unst_1', needs: ['newVillain'], minIssue: 8, title: 'The Unstoppable', scene: 'red', art: 'villain', sfx: 'DOOM. DOOM.', tags: ['fight'], cover: 'IT’S COMING!',
      villain: () => ({ style: 'monster', name: 'Terminus', power: 84, gimmick: 'it doesn’t stop' }),
      caption: 'The interstate, sixty miles out.',
      text: 'Something smashed out of a buried bunker in the hills and started walking toward {city} in a straight line. It doesn’t talk. It doesn’t stop. It has gone through two towns and a tank battalion.',
      choices: [
        { label: 'Meet it on the highway, alone', check: { stat: 'power', diff: 'rival' }, fx: next('sg_unst_2', { addRival: true, encounter: 1, saves: 200, injury: 'minor' }), text: 'You slow it down. You don’t stop it. Nothing has ever not-stopped for you before.', fail: { fx: next('sg_unst_2', { addRival: true, encounter: 1, injury: 'major' }), text: 'It swats you into a hillside and keeps walking.' } },
        { label: 'Call every hero you know', fx: next('sg_unst_2', { addRival: true, saves: 150, trait: { team: 8 }, flag: 'unst_team' }), text: 'Eleven heroes answer. That’s never happened before either.' },
        { label: 'Clear the towns in its path', fx: next('sg_unst_2', { addRival: true, saves: 400, city: 6 }), text: 'School buses, church vans, a man with a hay wagon. Nobody is home when it arrives.' },
      ],
    }),
    beat(S.unst, 2, {
      id: 'sg_unst_2', title: 'The Unstoppable', scene: 'night', art: 'villain', sfx: 'KRAKOOM', caption: 'Nightfall.', noAssist: true,
      text: (run) => (run.flags.unst_team ? 'It went through the heroes like paper. Eleven in the hospital. ' : 'The army tried again. ') + 'Now it’s in downtown {city}, and there’s nobody left standing between it and a hundred thousand people but you.',
      choices: [
        { label: 'Slug it out, block by block', fx: next('sg_unst_3', { body: -30, saves: 800, city: 8 }), text: 'Every time it hits you, you hit it back. Every block you lose, you take back.' },
        { label: 'Lure it away from the people', check: { stat: 'wits', diff: 55 }, fx: next('sg_unst_3', { saves: 1000, wits: 2 }), text: 'You lead it through the empty rail yards like a matador.', fail: { fx: next('sg_unst_3', { casualties: 40, body: -20 }), text: 'It doesn’t take the bait. It goes through a hospital instead.' } },
      ],
    }),
    beat(S.unst, 3, {
      id: 'sg_unst_3', title: 'The Unstoppable', scene: 'yellow', art: 'villain', sfx: '…', caption: 'Main Street. Morning.', noAssist: true,
      text: 'Every window on {place} is gone. You can barely see. It can barely stand. One more punch each.',
      choices: [
        { label: 'Throw everything into the last punch', fx: next('sg_unst_4', { rival: 'dead', win: 1, encounter: 1, body: -60, flag: 'unst_died', saves: 3000, city: 20, media: 20, cover: 'THE DAY {hero} FELL', log: 'Traded the last punch with Terminus. Both went down.', w: 9 }), text: 'The shockwave breaks every window in {city}. Then silence. Then a photographer crying.' },
        { label: 'Pull back. You can’t win this.', fx: next('sg_unst_4b', { casualties: 120, city: -15, burnout: 20, rivalGrudge: 20 }), text: 'You pull back. It keeps walking, straight through the city and out the other side.' },
      ],
    }),
    beat(S.unst, 4, {
      id: 'sg_unst_4', title: 'The Return', scene: 'cyan', art: 'hero', sfx: 'BA-DUMP.', caption: 'Eleven minutes later.', cover: 'THE RETURN!',
      text: 'You were dead for eleven minutes, long enough for the networks to run the obituary. When you open your eyes there are four new heroes on the news, each wearing your emblem and claiming to be the real {hero}.',
      choices: [
        { label: 'Reclaim your name from all four', check: { stat: 'power', diff: 55 }, fx: { media: 12, city: 10, power: 3, log: 'Came back from the dead and reclaimed their name.', w: 7 }, text: 'You stand on the steps of City Hall in a black suit. Nobody argues.', fail: { fx: { media: -5, burnout: 8 }, text: 'It takes months, and it gets ugly.' } },
        { label: 'Let them keep it. You’ve earned a rest.', fx: { burnout: -25, media: -4, log: 'Came back from the dead and let four new heroes share the name.', w: 5 }, text: 'There’s a lot more {hero} to go around now. You’ll take the Tuesdays.' },
        { label: 'Take the best of them as your student', when: (run, q) => !q.has('sidekick'), fx: { addRel: { role: 'sidekick', alias: 'Steelheart' }, trait: { team: 8 }, log: 'Took one of their replacements, Steelheart, as a student.', w: 4 }, text: 'The kid in the homemade steel suit cries when you ask.' },
      ],
    }),
    beat(S.unst, 4, {
      id: 'sg_unst_4b', title: 'The Aftermath', scene: 'paper', art: 'city', sfx: '…', caption: 'The next week.',
      text: 'Terminus walked into the sea and disappeared. {city} is half rubble, and there is a question on every front page: where was {hero}?',
      choices: [
        { label: 'Rebuild, brick by brick', fx: { city: 10, burnout: 8, body: -10, log: 'Rebuilt {city} with their own hands after Terminus.', w: 5 }, text: 'You don’t answer the question. You pick up a brick.' },
        { label: 'Face the cameras and tell the truth', check: { stat: 'charm', diff: 55 }, fx: { media: 10, city: 6, trait: { honesty: 10 } }, text: '“I was afraid.” It’s the most honest thing a hero has ever said on television.', fail: { fx: { media: -10, scandal: 1 }, text: 'It sounds like an excuse.' } },
      ],
    }),

    // ---------------------------------------------------------------- BREAKING POINT (after Knightfall)
    beat(S.break, 1, {
      id: 'sg_break_1', minIssue: 7, title: 'Breaking Point', scene: 'night', art: 'city', sfx: 'KA-BOOOM', tags: ['fight'], cover: 'MASS BREAKOUT!', noAssist: true,
      caption: 'Night one.',
      text: 'Someone blew the walls off Blackstone Asylum at midnight. Forty of the worst people in {city} are loose. You catch nine before sunrise.',
      choices: [
        { label: 'Keep going. No sleep.', fx: next('sg_break_2', { saves: 40, burnout: 15, body: -10, gov: 6 }), text: 'Nine becomes fourteen. Your hands start shaking around dawn.' },
        { label: 'Pace yourself', fx: next('sg_break_2', { saves: 20, casualties: 3, burnout: 4 }), text: 'You sleep three hours. Three people die while you sleep.' },
      ],
    }),
    beat(S.break, 2, {
      id: 'sg_break_2', title: 'Breaking Point', scene: 'red', art: 'city', sfx: 'WHAM', caption: 'Night four.', noAssist: true,
      text: 'Your hands won’t stop shaking. The escapees all fight like someone taught them your weak side, your bad knee, the half-second you hesitate.',
      choices: [
        { label: 'Keep going', check: { stat: 'power', diff: 55 }, fx: next('sg_break_3', { win: 1, saves: 30, burnout: 12 }), text: 'Twenty-eight caught. Twelve to go.', fail: { fx: next('sg_break_3', { injury: 'minor', burnout: 15 }), text: 'You wake up in an alley with no idea how you got there.' } },
        { label: 'Let {sidekick} take a shift', when: (run, q) => q.has('sidekick'), fx: next('sg_break_3', { burnout: -8, bondRole: { sidekick: 6 }, trait: { team: 5 } }), text: '{sidekick} catches four on their own. You sleep, finally.' },
        { label: 'Call in {team}', when: (run, q) => q.team, fx: next('sg_break_3', { burnout: -8, teamMorale: 6, trait: { team: 5 } }), text: '{Team} sweeps the east side while you sleep.' },
        { label: 'Find out who’s pulling the strings', check: { stat: 'wits', diff: 55 }, fx: next('sg_break_3', { wits: 2, flag: 'break_found' }), text: 'The breakout was bought. The buyer has been studying you for years.', fail: { fx: next('sg_break_3', { burnout: 8 }), text: 'You chase a ghost for a night.' } },
      ],
    }),
    beat(S.break, 3, {
      id: 'sg_break_3', title: 'Breaking Point', scene: 'purple', art: 'villain', sfx: 'SNAP.', caption: 'Home.', needs: ['newVillain'], noAssist: true,
      villain: () => ({ style: 'brute', name: 'Fulcrum', power: 72, gimmick: 'a venom pump and a genius for patience' }),
      text: (run) => 'You come home and there’s a man sitting in your chair. ' + (run.flags.break_found ? 'You know his name now: Fulcrum.' : 'He calls himself Fulcrum.') + ' “I let you catch them. Every one of them. Now you’re tired.”',
      choices: [
        { label: 'Fight him anyway', check: { stat: 'power', diff: 'rival', mod: 12 }, fx: next('sg_break_4', { addRival: true, encounter: 1, win: 1, rival: 'jailed', city: 12, cover: 'NOT BROKEN!' }), text: 'He was sure you were empty. He was wrong.', fail: { fx: next('sg_break_4', { addRival: true, encounter: 1, loss: 1, injury: 'severe', part: 'back', flag: 'break_broken', cover: 'BROKEN!' }), text: 'He lifts you over his head and brings you down across his knee. You hear it before you feel it.' } },
        { label: 'Get out the window', fx: next('sg_break_4', { addRival: true, burnout: 10, city: -6, rivalGrudge: 10 }), text: 'You live. He laughs.' },
      ],
    }),
    beat(S.break, 4, {
      id: 'sg_break_4', title: 'The Replacement', scene: 'cyan', art: 'hero', sfx: 'SHNK', caption: 'Months pass in a hospital bed.',
      text: (run) => (run.flags.break_broken ? 'Your back is broken. From a hospital bed you watch someone new wear your emblem.' : 'While you recover, someone new is wearing your emblem.') + ' They’re faster and crueler, they carry blades, and the city loves the results.',
      choices: [
        { label: 'Take it back', check: { stat: 'power', diff: 55 }, fx: { media: 8, city: 6, power: 2, log: 'Took their name back from a violent replacement.', w: 5 }, text: 'You beat the replacement on a burning oil platform, and then you take them to dinner and explain why.', fail: { fx: { media: -6, injury: 'minor' }, text: 'The replacement beats you. The city watches.' } },
        { label: 'Train them to be better', fx: { trait: { mercy: 6, team: 6 }, burnout: -4, city: 3 }, text: 'No blades. No broken necks. They hate you for a year and thank you for the rest of their life.' },
        { label: 'Let them have the night shift', fx: { burnout: -15, media: -4, city: -2 }, text: 'You take the mornings. It’s peaceful. It’s strange.' },
      ],
    }),

    // ---------------------------------------------------------------- THE WAREHOUSE (after A Death in the Family)
    beat(S.ware, 1, {
      id: 'sg_ware_1', needs: ['sidekick', 'rival'], title: 'The Warehouse', scene: 'night', art: 'villain', sfx: 'TICK TICK', cover: 'KIDNAPPED!',
      caption: '{city}, {year}. A ransom note, a map and a clock.',
      text: '{sidekick} went after {rival} alone after the two of you argued. Now there’s a ransom note in {sidekick}’s handwriting, a map of the docks, and a clock counting down from three hours.',
      choices: [
        { label: 'Pay whatever they ask', fx: next('sg_ware_2', { cash: -25, flag: 'ware_paid' }), text: 'You empty the account. It buys you an address.' },
        { label: 'Follow the map', check: { stat: 'wits', diff: 55 }, fx: next('sg_ware_2', { flag: 'ware_fast' }), text: 'The map is a trap, and you see it. There’s a faster way in.', fail: { fx: next('sg_ware_2', { burnout: 6 }), text: 'The map sends you in circles for an hour.' } },
        { label: 'Tear the city apart looking', fx: next('sg_ware_2', { gov: -6, burnout: 10, flag: 'ware_fast' }), text: 'You break down fourteen doors. The fifteenth has an answer.' },
      ],
    }),
    beat(S.ware, 2, {
      id: 'sg_ware_2', title: 'The Warehouse', scene: 'red', art: 'city', sfx: 'KLANG', caption: 'Forty minutes left.', tags: ['fight'], noAssist: true, noJail: true,
      text: 'The warehouse on Pier 9. {rival}’s people are on every door, and somewhere inside something is ticking.',
      choices: [
        { label: 'Straight through the front door', check: { stat: 'power', diff: 58 }, fx: next('sg_ware_3', { win: 1, flag: 'ware_fast' }), text: 'You go through them like they aren’t there.', fail: { fx: next('sg_ware_3', { injury: 'minor', unflag: 'ware_fast' }), text: 'They slow you down. Every second counts.' } },
        { label: 'Over the roof, silently', check: { stat: 'wits', diff: 55 }, fx: next('sg_ware_3', { flag: 'ware_fast' }), text: 'Nobody sees you until you’re already inside.', fail: { fx: next('sg_ware_3', { burnout: 8, unflag: 'ware_fast' }), text: 'A skylight alarm. A long detour.' } },
      ],
    }),
    beat(S.ware, 3, {
      id: 'sg_ware_3', title: 'The Warehouse', scene: 'yellow', art: 'fire', sfx: 'KA-BLAMM', caption: 'Zero.', noAssist: true,
      text: (run) => (run.flags.ware_fast ? 'You kick in the door with forty seconds on the clock. {sidekick} is tied to a chair, bloody, alive.' : 'You kick in the door as the clock hits zero. {sidekick} is on the floor, trying to crawl toward you.'),
      choices: [
        { label: 'Grab {sidekick} and run', when: (run) => run.flags.ware_fast, fx: { bond: 20, burnout: 6, saves: 1, rivalGrudge: 10, log: 'Pulled {sidekick} out of {rival}’s warehouse with seconds to spare.', w: 5 }, text: 'The blast throws you both into the harbor. {sidekick} is laughing and crying at the same time.' },
        { label: 'Chase {rival} while you have them', when: (run) => run.flags.ware_fast, check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', encounter: 1, win: 1, bond: -10, log: 'Caught {rival} on the pier, and {sidekick} got themself out.', w: 5 }, text: '{sidekick} gets themself out. You don’t talk about it for a year.', fail: { fx: { encounter: 1, loss: 1, bond: -15 }, text: 'You lose {rival} and nearly lose {sidekick}.' } },
        { label: 'Throw yourself over them', when: (run) => !run.flags.ware_fast, check: { stat: 'power', diff: 62 }, fx: { bond: 25, injury: 'major', log: 'Took the blast in the warehouse to save {sidekick}.', w: 6 }, text: 'Your back takes the blast. {sidekick} walks out of the hospital before you do.', fail: { fx: { relStatus: 'dead', flag: 'lost_sidekick', burnout: 20, rivalGrudge: 20, injury: 'major', log: '{sidekick} died in the warehouse. {rival} set the bomb.', w: 9, cover: 'A DEATH IN THE FAMILY' }, text: 'You dig through the rubble with your hands until morning.' } },
      ],
    }),

    // ---------------------------------------------------------------- UNDER THE MASK (after Under the Hood)
    beat(S.hood, 1, {
      id: 'sg_hood_1', needs: ['lostLoved'], minIssue: 8, title: 'Under the Mask', scene: 'night', art: 'city', sfx: 'BLAM BLAM', cover: 'A NEW MASK IN TOWN',
      caption: '{city}, {year}.',
      text: 'Someone new is running {city}’s underworld with a pistol and a blank red mask, killing dealers and leaving a calling card: your old emblem, scratched out. The handwriting on the card is {rel}’s.',
      choices: [
        { label: 'Find out if it’s really them', check: { stat: 'wits', diff: 55 }, fx: next('sg_hood_2', { wits: 1, flag: 'hood_known' }), text: 'The fingerprints come back. You sit down on the floor of the lab.', fail: { fx: next('sg_hood_2', { burnout: 8 }), text: 'It can’t be. You keep telling yourself that.' } },
        { label: 'It can’t be. Hunt the impostor.', fx: next('sg_hood_2', { burnout: 8, power: 1 }), text: 'You tell yourself it’s a cruel joke all the way to the rooftop where they’re waiting.' },
      ],
    }),
    beat(S.hood, 2, {
      id: 'sg_hood_2', title: 'Under the Mask', scene: 'red', art: 'hero', sfx: 'CLICK.', caption: 'A rooftop. Rain.',
      text: 'They take the mask off. It’s {rel}, alive somehow, older and furious. “You let me die. And you let the people who did it keep breathing.”',
      choices: [
        { label: 'Tell them the truth: you tried', check: { stat: 'charm', diff: 58 }, fx: next('sg_hood_3', { revive: true, bond: 10 }), text: 'They don’t believe you. But they don’t leave, either.', fail: { fx: next('sg_hood_3', { revive: true, bond: -10 }), text: '“Tried.” They laugh until it turns into something else.' } },
        { label: 'Hold them. Just hold them.', fx: next('sg_hood_3', { revive: true, bond: 6, burnout: -6 }), text: 'They fight you for a second. Then they stop fighting.' },
        { label: 'Fight them', check: { stat: 'power', diff: 55 }, fx: next('sg_hood_3', { revive: true, bond: -12, win: 1 }), text: 'You win. It’s the worst fight you’ve ever won.', fail: { fx: next('sg_hood_3', { revive: true, bond: -8, injury: 'minor' }), text: 'They were trained by you. They know every trick.' } },
      ],
    }),
    beat(S.hood, 3, {
      id: 'sg_hood_3', title: 'Under the Mask', scene: 'purple', art: 'hero', sfx: '…', caption: 'A basement across town.',
      text: 'They have the person who killed them chained to a pipe, and they press a pistol into your hand. “Them or me. You don’t get both. You never did.”',
      choices: [
        { label: 'Put the gun down', fx: { relStatus: 'left', trait: { mercy: 12 }, burnout: 10, log: '{rel} came back from the dead, and walked away again.', w: 6 }, text: 'They look at you for a long time. Then they go out the window.' },
        { label: 'Talk them down', check: { stat: 'charm', diff: 62 }, fx: { bond: 20, trait: { mercy: 6 }, burnout: -10, log: '{rel} came back from the dead, and came home.', w: 7, cover: 'WELCOME HOME' }, text: 'They lower the pistol. You drive them home, and nobody says anything the whole way.', fail: { fx: { relStatus: 'left', burnout: 15 }, text: 'A gunshot as you leave. You don’t look back.' } },
        { label: 'Pull the trigger', fx: { bond: 15, trait: { mercy: -30 }, gov: -10, scandal: 1, log: 'Killed the person who murdered {rel}.', w: 7 }, text: '{rel} stares at you like they’ve never seen you before.' },
      ],
    }),

    // ---------------------------------------------------------------- THE MOLE (after The Judas Contract)
    beat(S.mole, 1, {
      id: 'sg_mole_1', needs: ['rival'], when: (run, h) => h.team || h.has('sidekick'), minIssue: 6, title: 'The Mole', scene: 'cyan', art: 'hero', sfx: 'RUMBLE', cover: 'NEW RECRUIT!',
      caption: 'Headquarters, {year}.',
      text: (run) => 'A teenage prodigy who can split the ground with a stomp calls themself Faultline, and they want in. ' + (HC.engine.teamOn(run) ? 'Everyone on {team} loves them within a week.' : '{sidekick} loves them within a week.') + ' You catch them looking at the security codes once. Just once.',
      choices: [
        { label: 'Trust them', fx: next('sg_mole_2', { trait: { team: 6 }, burnout: -4, flag: 'mole_trust' }), text: 'Everybody deserves a chance. You were given one.' },
        { label: 'Watch them quietly', check: { stat: 'wits', diff: 55 }, fx: next('sg_mole_2', { wits: 1, flag: 'mole_seen' }), text: 'A second phone. Calls at 3 a.m. You don’t say anything yet.', fail: { fx: next('sg_mole_2', {}), text: 'You find nothing. Maybe you were wrong.' } },
        { label: 'Confront them now', fx: next('sg_mole_2', { trait: { honesty: 6 }, flag: 'mole_warned' }), text: 'They laugh it off. Then they’re very careful around you.' },
      ],
    }),
    beat(S.mole, 2, {
      id: 'sg_mole_2', title: 'The Mole', scene: 'red', art: 'villain', sfx: 'KRAK-THOOM', caption: 'Three weeks later.', tags: ['fight'], noAssist: true, noJail: true,
      text: '{rival} knew exactly where you’d all be tonight, and exactly what would stop each of you. Faultline is the one who opens the door for them.',
      choices: [
        { label: 'Spring your counter-trap', when: (run) => run.flags.mole_seen, fx: next('sg_mole_3', { win: 1, encounter: 1, wits: 2, flag: 'mole_turned' }), text: 'You swapped the codes a week ago. {rival}’s people walk into an empty room and a locked door.' },
        { label: 'Fight your way out', check: { stat: 'power', diff: 'rival', mod: 8 }, fx: next('sg_mole_3', { win: 1, encounter: 1 }), text: 'Out through the wall, carrying your friends.', fail: { fx: next('sg_mole_3', { loss: 1, encounter: 1, injury: 'major', bondAll: -4 }), text: 'They take most of you. You get out alone.' } },
        { label: 'Talk to Faultline, right now', check: { stat: 'charm', diff: 58 }, fx: next('sg_mole_3', { flag: 'mole_turned' }), text: '“They told me you’d never trust me.” “I did. I do.” They hesitate.', fail: { fx: next('sg_mole_3', { burnout: 8 }), text: 'They look away.' } },
      ],
    }),
    beat(S.mole, 3, {
      id: 'sg_mole_3', title: 'The Mole', scene: 'yellow', art: 'villain', sfx: 'RRRRUMBLE', caption: 'The rubble.',
      text: (run) => (run.flags.mole_turned ? 'Faultline stands between you and {rival}, the ground shaking under all three of you. They’re crying.' : 'Faultline stands next to {rival}, the ground shaking under all of you. They’re crying, and they don’t know why.'),
      choices: [
        { label: 'Reach out one more time', check: { stat: 'charm', diff: 60 }, fx: { rival: 'jailed', encounter: 1, addRel: { role: 'ally', name: 'Mara Quill', alias: 'Faultline' }, trait: { mercy: 8, team: 6 }, log: 'Turned Faultline against {rival} and gained an ally.', w: 7 }, text: 'Faultline stamps once. The floor opens under {rival} and closes again up to their neck.', fail: { fx: { casualties: 5, rivalGrudge: 10, burnout: 12, log: 'Faultline brought the building down on themself and {rival}’s crew.', w: 6 }, text: 'They bring the whole building down. They don’t come out.' } },
        { label: 'Take them both down', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', win: 1, encounter: 1, trait: { mercy: -4 }, log: 'Jailed {rival} and the mole who betrayed them.', w: 5 }, text: 'Two sets of cuffs. Neither of them will look at you.', fail: { fx: { loss: 1, encounter: 1, injury: 'minor' }, text: 'They escape together.' } },
      ],
    }),

    // ---------------------------------------------------------------- TOMORROW'S ASHES (after Days of Future Past)
    beat(S.ashes, 1, {
      id: 'sg_ashes_1', minIssue: 5, title: 'Tomorrow’s Ashes', scene: 'purple', art: 'hero', sfx: 'KRSSSH', cover: 'FROM THE FUTURE!',
      caption: 'Tonight. And forty years from now.',
      text: 'A scarred, gray-haired stranger crashes through your skylight. They know your real name, and they know how you die. “In three days Senator Hale is assassinated. The Sentinel Act passes. In twenty years, everyone with powers is in a camp.”',
      choices: [
        { label: 'Believe them', fx: next('sg_ashes_2', { flag: 'ashes_believe', trait: { honesty: 4 } }), text: 'They’re wearing your ring. The one on your hand right now, with the same scratch. You believe them.' },
        { label: 'Test them with something only you know', check: { stat: 'wits', diff: 50 }, fx: next('sg_ashes_2', { wits: 1, flag: 'ashes_believe' }), text: 'They know the name of the dog you had when you were six. They start crying when they say it.', fail: { fx: next('sg_ashes_2', { burnout: 4 }), text: 'They get it wrong. Or you do. You’re not sure anymore.' } },
        { label: 'Lock them up and check their story', fx: next('sg_ashes_2', { gov: 3, burnout: 4 }), text: 'They don’t fight it. “You did this last time too.”' },
      ],
    }),
    beat(S.ashes, 2, {
      id: 'sg_ashes_2', title: 'Tomorrow’s Ashes', scene: 'paper', art: 'crowd', sfx: 'BANG!', caption: 'Three days later. The Senate hearing.', tags: ['crowd'],
      text: 'Senator Hale is at the podium. The assassin is a shapeshifter who could be anyone in the room, including people you trust.',
      choices: [
        { label: 'Watch the room for the tell', check: { stat: 'wits', diff: 58 }, fx: next('sg_ashes_3', { flag: 'ashes_stopped', wits: 2 }), text: 'A page blinks twice as fast as anyone should. You’re moving before they draw.', fail: { fx: next('sg_ashes_3', {}), text: 'Everyone looks like a killer. Nobody does.' } },
        { label: 'Tackle the senator off the stage', fx: next('sg_ashes_3', { flag: 'ashes_stopped', media: -4, gov: -3 }), text: 'The shot hits the podium where Hale was standing. The photo of you tackling a senator runs everywhere.' },
      ],
    }),
    beat(S.ashes, 3, {
      id: 'sg_ashes_3', title: 'Tomorrow’s Ashes', scene: 'cyan', art: 'hero', sfx: '…', caption: 'After.',
      text: (run) => (run.flags.ashes_stopped ? 'The senator is alive. The assassin, a terrified young shapeshifter who believes they are saving their own kind, is on the floor under your knee.' : 'The senator is dead. The Sentinel Act will pass. The stranger from the future is fading, like a photograph left in the sun.'),
      choices: [
        { label: 'Let the assassin go, quietly', when: (run) => run.flags.ashes_stopped, fx: { trait: { mercy: 12 }, gov: -6, city: 4, flag: 'future_saved', log: 'Stopped an assassination and changed the future.', w: 7 }, text: '“Go. Be better than this.” The stranger from the future smiles and fades away, satisfied.' },
        { label: 'Hand the assassin to Hale', when: (run) => run.flags.ashes_stopped, fx: { gov: 12, media: 6, flag: 'future_saved', log: 'Stopped an assassination and changed the future.', w: 7 }, text: 'Hale shakes your hand on camera. The Sentinel Act dies in committee, for now.' },
        { label: 'Fight the Sentinel Act in public', when: (run) => !run.flags.ashes_stopped, check: { stat: 'charm', diff: 62 }, fx: { city: 10, media: 10, gov: -8, flag: 'future_saved', log: 'Talked the country out of the Sentinel Act.', w: 7 }, text: 'You speak for forty minutes. You change enough minds.', fail: { fx: { gov: -12, burnout: 12, flag: ['outlaw'], log: 'Failed to stop the Sentinel Act and was declared an outlaw.', w: 6 }, text: 'The Act passes. You are now a registered threat.' } },
        { label: 'Go underground and prepare', when: (run) => !run.flags.ashes_stopped, fx: { exposure: -15, gov: -10, flag: 'outlaw', trait: { spotlight: -8 } }, text: 'Safehouses. Codes. A list of names to protect. It’s a start.' },
      ],
    }),

    // ---------------------------------------------------------------- WHO WATCHES (after Watchmen)
    beat(S.watch, 1, {
      id: 'sg_watch_1', minAge: 30, minIssue: 10, eras: ['grim', 'cinematic'], title: 'Who Watches', scene: 'night', art: 'city', sfx: 'KSSSH', cover: 'MURDER!',
      caption: '{city}, {year}. It’s raining.',
      text: 'Sergeant Glory, a retired government hero nobody liked, went out of a thirtieth-floor window last night. The police call it a robbery. There’s a bloodstained medal on the sidewalk, and nothing was taken.',
      choices: [
        { label: 'Work the case', check: { stat: 'wits', diff: 55 }, fx: next('sg_watch_2', { wits: 2, flag: 'watch_lead' }), text: 'Glory’s apartment has a hidden closet. Inside: files on every hero of your generation, including you.', fail: { fx: next('sg_watch_2', { burnout: 6 }), text: 'Dead ends, in the rain.' } },
        { label: 'Warn the other retired heroes', fx: next('sg_watch_2', { charm: 1, trait: { team: 6 } }), text: 'Most of them laugh at you. One of them doesn’t.' },
      ],
    }),
    beat(S.watch, 2, {
      id: 'sg_watch_2', title: 'Who Watches', scene: 'purple', art: 'hero', sfx: '…', caption: 'A week later.',
      text: 'Somebody is killing or discrediting the old heroes, one by one. Every thread leads to Aurelian, the richest retired hero on Earth, in a fortress at the bottom of the world.',
      choices: [
        { label: 'Fly south tonight', fx: next('sg_watch_3', { burnout: 6, body: -8 }), text: 'Eleven hours over ice. You arrive frozen and furious.' },
        { label: 'Build a case first', check: { stat: 'wits', diff: 58 }, fx: next('sg_watch_3', { flag: 'watch_proof' }), text: 'Shell companies, a missing island, a team of vanished artists and scientists. You bring the proof with you.', fail: { fx: next('sg_watch_3', { burnout: 8 }), text: 'Aurelian’s lawyers bury every thread.' } },
      ],
    }),
    beat(S.watch, 3, {
      id: 'sg_watch_3', title: 'Who Watches', scene: 'yellow', art: 'hero', sfx: '…', caption: 'Thirty-five minutes too late.', cover: 'WHO WATCHES?',
      text: '“I did it thirty-five minutes ago.” On Aurelian’s wall of screens: a manufactured monster has killed three million people in New York, and the whole world, terrified of a common enemy, has stopped every war at once. “Tell them, and the peace dies with the truth.”',
      choices: [
        { label: 'Tell the world the truth', fx: { trait: { honesty: 20 }, gov: -15, media: 10, burnout: 12, log: 'Exposed the man who faked an alien attack, and the peace collapsed.', w: 8 }, text: 'The peace lasts three weeks after your broadcast. You would do it again. You think.' },
        { label: 'Keep the secret', fx: { trait: { honesty: -15 }, burnout: 20, gov: 8, flag: 'kept_secret', log: 'Kept the worst secret in history to keep the peace.', w: 8 }, text: 'You fly home. The world is peaceful. You never sleep through a night again.' },
        { label: 'Bring Aurelian in, quietly', check: { stat: 'power', diff: 70 }, fx: { gov: 10, trait: { honesty: -5 }, log: 'Took Aurelian into custody without telling the world why.', w: 8 }, text: 'He catches your first punch. He doesn’t catch the second.', fail: { fx: { injury: 'severe', burnout: 15 }, text: 'He was always faster than any of you.' } },
      ],
    }),

    // ---------------------------------------------------------------- ONE MORE NIGHT (after The Dark Knight Returns)
    beat(S.night, 1, {
      id: 'sg_night_1', minAge: 50, title: 'One More Night', scene: 'night', art: 'city', sfx: 'THUNDER', cover: 'THE RETURN!',
      caption: '{city}, {year}. A storm.',
      text: 'You’re {age}. A gang of painted kids calling themselves the Jackals has taken the south side, and every other hero is gone or on a government payroll. Lightning hits the building across the street, and you feel twenty again.',
      choices: [
        { label: 'Suit up like it’s the old days', fx: next('sg_night_2', { power: 2, burnout: 6, saves: 20, body: -10, city: 6 }), text: 'Your knees complain. You don’t listen to them.' },
        { label: 'Build a tank', when: (run) => run.cash >= 30, fx: next('sg_night_2', { cash: -30, flag: 'night_tank', saves: 30 }), text: 'Six tons of armor with your emblem on the grille. The Jackals scatter when they see it.' },
        { label: 'Train a kid who’s been watching you', when: (run, h) => !h.has('sidekick'), fx: next('sg_night_2', { addRel: { role: 'sidekick', alias: 'Carrie Wren' }, trait: { team: 6 } }), text: 'Thirteen, fearless, and wearing a costume made of a Halloween bag.' },
      ],
    }),
    beat(S.night, 2, {
      id: 'sg_night_2', title: 'One More Night', scene: 'red', art: 'crowd', sfx: 'SPLUDGE', caption: 'The drainage canal.', tags: ['fight'],
      text: 'The Jackal leader challenges you in the mud of the drainage canal: young, huge, and fast. The whole gang is watching from the banks.',
      choices: [
        { label: 'Fight smarter in the mud', check: { stat: 'wits', diff: 55 }, fx: next('sg_night_3', { win: 1, city: 10, flag: 'night_won', saves: 40 }), text: 'The mud slows him down more than it slows you. The Jackals change their name the next day.', fail: { fx: next('sg_night_3', { injury: 'major', city: -4 }), text: 'He breaks something. You crawl out of the canal.' } },
        { label: 'Match him blow for blow', check: { stat: 'power', diff: 65 }, fx: next('sg_night_3', { win: 1, city: 12, flag: 'night_won', saves: 40 }), text: 'Old, slow and heavier. He’s never been hit like that in his life.', fail: { fx: next('sg_night_3', { injury: 'severe', city: -6 }), text: 'Twenty years ago, you would have won.' } },
      ],
    }),
    beat(S.night, 3, {
      id: 'sg_night_3', title: 'One More Night', scene: 'cyan', art: 'hero', sfx: '…', caption: 'The alley where it began.', cover: 'THE LAST NIGHT?',
      text: 'The government sends its golden hero, your oldest friend, to bring you in. “It’s over. They want you in a cell, and they’ll level this city to put you there.”',
      choices: [
        { label: 'Fight your old friend', check: { stat: 'power', diff: 66 }, fx: { gov: -15, city: 12, media: 8, log: 'Beat the government’s golden hero in the alley where it all began.', w: 8 }, text: '“I want you to remember, in all the years to come, the one person who beat you.”', fail: { fx: { injury: 'severe', gov: -8 }, text: 'They hold back. You can tell, and it’s worse than losing.' } },
        { label: 'Fake your death and go underground', fx: { end: { fate: 'vanished', cause: 'faked their death after one last night and went underground' } }, text: 'Your heart stops on camera. Your friend hears it start again, and winks at the grave.' },
        { label: 'Stand down with dignity', fx: { retire: 'retired after one more night', gov: 10, burnout: -15 }, text: 'You take off the cowl and hand it to them. “Take care of it.”' },
      ],
    }),

    // ---------------------------------------------------------------- YEAR ONE (after Batman: Year One)
    beat(S.year, 1, {
      id: 'sg_year_1', w: 0.12, when: (run) => run.issue <= 8, title: 'Year One', scene: 'night', art: 'city', sfx: 'SKREEE', cover: 'YEAR ONE',
      caption: '{city}, {year}. The first year.',
      text: '{city}’s police are for sale, and the commissioner most of all. One lieutenant, Ada Reyes, won’t take the money. They were just transferred to the worst precinct in the city as punishment.',
      choices: [
        { label: 'Leave Reyes an anonymous tip', fx: next('sg_year_2', { gov: 2, flag: 'year_tip' }), text: 'An envelope on their windshield: ledger pages and a name. They don’t tell anyone.' },
        { label: 'Crash the mob boss’s dinner party', check: { stat: 'charm', diff: 55 }, fx: next('sg_year_2', { media: 8, city: 6, gov: -4 }), text: 'Lights out. One sentence in the dark: “You have eaten well. Your time is over.” Nobody sleeps that night.', fail: { fx: next('sg_year_2', { injury: 'minor', media: -2 }), text: 'Somebody has a gun under the table. You leave faster than you came in.' } },
        { label: 'Hit their money where it hurts', check: { stat: 'power', diff: 50 }, fx: next('sg_year_2', { win: 1, city: 6, cash: 5 }), text: 'Three counting houses in one night. The money burns in the street.', fail: { fx: next('sg_year_2', { injury: 'minor' }), text: 'The third one was waiting.' } },
      ],
    }),
    beat(S.year, 2, {
      id: 'sg_year_2', title: 'Year One', scene: 'red', art: 'city', sfx: 'BLAM BLAM BLAM', caption: 'A condemned building.', tags: ['fight'],
      text: 'The commissioner sends a SWAT team to kill you in a condemned building, then orders a bomb dropped on the roof. You’re cornered and bleeding.',
      choices: [
        { label: 'Break out through the wall', check: { stat: 'power', diff: 55 }, fx: next('sg_year_3', { city: 6, win: 1 }), text: 'Through the brick, into the alley, out of sight before the smoke clears.', fail: { fx: next('sg_year_3', { injury: 'major' }), text: 'You get out. Not cleanly.' } },
        { label: 'Out-think them in the dark', check: { stat: 'wits', diff: 55 }, fx: next('sg_year_3', { wits: 2, media: 4 }), text: 'A sonic lure in the basement. Forty officers chase your echo while you walk out the front.', fail: { fx: next('sg_year_3', { injury: 'minor', burnout: 6 }), text: 'Close. Much too close.' } },
      ],
    }),
    beat(S.year, 3, {
      id: 'sg_year_3', title: 'Year One', scene: 'cyan', art: 'city', sfx: 'SKRRRT', caption: 'The bridge. One minute later.', tags: ['rescue'],
      text: 'The commissioner’s people have Lieutenant Reyes’s baby in a car speeding toward the river bridge. Reyes is on foot, running, and too far behind.',
      choices: [
        { label: 'Stop the car', check: { stat: 'power', diff: 50 }, fx: { saves: 1, gov: 10, addRel: { role: 'contact', name: 'Ada Reyes', kin: 'police lieutenant' }, log: 'Saved Lieutenant Reyes’s child and earned an ally on the force.', w: 6 }, text: 'You catch the baby in midair off the bridge. Reyes takes one look at you and decides they never saw your face.', fail: { fx: { saves: 1, injury: 'major', gov: 6, addRel: { role: 'contact', name: 'Ada Reyes', kin: 'police lieutenant' }, log: 'Saved Lieutenant Reyes’s child and earned an ally on the force.', w: 6 }, text: 'You go into the river after the baby. You both come out alive.' } },
        { label: 'Take down the commissioner instead', check: { stat: 'wits', diff: 58 }, fx: { gov: 15, city: 8, log: 'Brought down {city}’s crooked police commissioner in their first year.', w: 6 }, text: 'Reyes catches the car. You catch the commissioner, with the ledger. Two arrests on the same night.', fail: { fx: { gov: -6, burnout: 10 }, text: 'The commissioner walks. Reyes won’t return your signal.' } },
      ],
    }),

    // ---------------------------------------------------------------- ONE BAD DAY (after The Killing Joke)
    beat(S.joke, 1, {
      id: 'sg_joke_1', needs: ['nemesis', 'loved'], minIssue: 8, title: 'One Bad Day', scene: 'night', art: 'home', sfx: 'BANG.', cover: 'ONE BAD DAY',
      caption: 'Your {kin}’s front door.',
      text: '{rel} opened the door, and {rival} was standing there with a camera and a gun. The doctors say {rel} will live. They may never walk again. There is a note on the hospital pillow: “All it takes is one bad day.”',
      choices: [
        { label: 'Stay at the bedside', fx: next('sg_joke_2', { bond: 15, burnout: 10, relOut: 6 }), text: 'You hold {rel}’s hand all night. They squeeze back once, near dawn.' },
        { label: 'Go after {rival} now', fx: next('sg_joke_2', { bond: -5, burnout: 14, trait: { mercy: -6 }, relOut: 6, flag: 'joke_rage' }), text: 'You don’t say goodbye. You don’t remember the drive.' },
      ],
    }),
    beat(S.joke, 2, {
      id: 'sg_joke_2', title: 'One Bad Day', scene: 'magenta', art: 'villain', sfx: 'HA HA HA', caption: 'An abandoned carnival.',
      text: '{rival} has covered the funhouse with photos of your worst days, and a loudspeaker is playing your own voice screaming. It’s built to break you, piece by piece.',
      choices: [
        { label: 'Keep your head', check: { stat: 'wits', diff: 55 }, fx: next('sg_joke_3', { wits: 2, burnout: -4 }), text: 'You walk through the whole thing without looking at a single photo.', fail: { fx: next('sg_joke_3', { burnout: 15 }), text: 'One photo gets you. You stand there for a long time.' } },
        { label: 'Smash everything', fx: next('sg_joke_3', { power: 1, burnout: 8, flag: 'joke_rage' }), text: 'The mirrors, the speakers, the ride. Nothing is left standing when you find {rival}.' },
      ],
    }),
    beat(S.joke, 3, {
      id: 'sg_joke_3', title: 'One Bad Day', scene: 'night', art: 'villain', sfx: '…', caption: 'The rain.',
      text: 'You have {rival} on the ground in the rain. They start telling you a joke, and halfway through, you realize you’re about to laugh.',
      choices: [
        { label: 'Arrest them, by the book', fx: { rival: 'jailed', encounter: 1, win: 1, trait: { mercy: 10 }, city: 8, log: 'Brought {rival} in after the worst night of their life, by the book.', w: 7 }, text: 'You cuff them, and you both laugh in the rain until the sirens come.' },
        { label: 'Offer them help. Real help.', check: { stat: 'charm', diff: 66 }, fx: { rival: 'reformed', encounter: 1, trait: { mercy: 16 }, log: 'Offered {rival} a way out, and they took it.', w: 8 }, text: '“It’s too late for me.” It isn’t. It takes years, but it isn’t.', fail: { fx: { rival: 'jailed', encounter: 1, burnout: 8 }, text: '“No. It’s too late for that.” You take them in.' } },
        { label: 'Finish it', when: (run) => run.flags.joke_rage || run.traits.mercy < 0, fx: { rival: 'dead', encounter: 1, trait: { mercy: -30 }, gov: -8, burnout: 10, log: 'Killed {rival} in the rain.', w: 8 }, text: 'The joke never gets its punchline.' },
      ],
    }),

    // ---------------------------------------------------------------- THE CALENDAR KILLER (after The Long Halloween)
    beat(S.cal, 1, {
      id: 'sg_cal_1', minIssue: 4, eras: ['grim', 'cinematic'], title: 'The Calendar Killer', scene: 'night', art: 'city', sfx: 'BANG.', tags: ['mystery'], cover: 'A KILLER A MONTH',
      caption: 'New Year’s Eve.',
      text: 'Halloween: a mob accountant, shot dead. Thanksgiving: a mob driver. Christmas: a mob lawyer. Each time, a torn calendar page pinned to the body. It’s New Year’s Eve, and every gangster in {city} is at one party.',
      choices: [
        { label: 'Stake out the party', check: { stat: 'power', diff: 50 }, fx: next('sg_cal_2', { saves: 3, city: 4 }), text: 'You catch a shooter in the coat room. It’s the wrong shooter.', fail: { fx: next('sg_cal_2', { casualties: 1, burnout: 6 }), text: 'Midnight. A bang that isn’t a champagne cork.' } },
        { label: 'Study the calendar pages', check: { stat: 'wits', diff: 55 }, fx: next('sg_cal_2', { wits: 2, flag: 'cal_clue' }), text: 'The pages come from a court docket calendar. Someone in the justice system.', fail: { fx: next('sg_cal_2', { burnout: 6 }), text: 'Paper, ink and nothing.' } },
      ],
    }),
    beat(S.cal, 2, {
      id: 'sg_cal_2', title: 'The Calendar Killer', scene: 'magenta', art: 'city', sfx: '♥ BANG ♥', caption: 'Valentine’s Day.', tags: ['mystery'],
      text: 'Your prime suspect was found dead this morning, with a calendar page. The only people left who knew every victim: District Attorney Hollis Kane, a mob heir, and Kane’s spouse.',
      choices: [
        { label: 'Lean on the mob heir', check: { stat: 'charm', diff: 55 }, fx: next('sg_cal_3', { flag: 'cal_heir' }), text: 'The heir talks, and cries, and swears it wasn’t them. You believe them.', fail: { fx: next('sg_cal_3', { media: -3 }), text: 'Lawyers. Lots of lawyers.' } },
        { label: 'Follow the District Attorney', check: { stat: 'wits', diff: 55 }, fx: next('sg_cal_3', { flag: 'cal_da' }), text: 'Kane isn’t the killer. But Kane keeps looking at their spouse like they already know.', fail: { fx: next('sg_cal_3', { burnout: 6 }), text: 'Kane spots the tail.' } },
      ],
    }),
    beat(S.cal, 3, {
      id: 'sg_cal_3', title: 'The Calendar Killer', scene: 'night', art: 'home', sfx: '…', caption: 'Halloween, one year later.',
      text: (run) => (run.flags.cal_da || run.flags.cal_clue ? 'You were right about the court calendar. The killer was Kane’s spouse, cleaning up the city the only way they thought would work. They’re holding the gun on you now, and they’re so tired.' : 'Another body. Another page. And then a confession letter: Kane’s spouse, cleaning up the city the only way they thought would work.'),
      choices: [
        { label: 'Talk them into giving up the gun', check: { stat: 'charm', diff: 55 }, fx: { city: 8, gov: 8, saves: 1, log: 'Solved the Calendar Killer murders.', w: 6 }, text: 'The gun clatters on the floor. A year of murders ends in a kitchen.', fail: { fx: { injury: 'minor', gov: 4, log: 'Solved the Calendar Killer murders, at a cost.', w: 5 }, text: 'One more shot. It hits you in the shoulder.' } },
        { label: 'Let Kane decide what happens', fx: { trait: { mercy: 6 }, gov: -4, burnout: 8, seed: 'cal_kane' }, text: 'Kane takes the gun from their spouse’s hand. You never find out what they did with it.' },
      ],
    }),

    // ---------------------------------------------------------------- THE BOTTLE (after Demon in a Bottle)
    beat(S.bottle, 1, {
      id: 'sg_bottle_1', when: (run) => run.burnout >= 45 || run.flags.pills, minIssue: 5, title: 'The Bottle', scene: 'night', art: 'home', sfx: 'CLINK.', cover: 'DEMONS',
      caption: 'The hideout. 4 a.m.',
      text: 'You started keeping a bottle in the hideout. Just to sleep. Last night, mid-rescue, your hands shook and a car went into the river. Everyone lived. Barely.',
      choices: [
        { label: 'It’s under control', fx: next('sg_bottle_2b', { burnout: -6, media: -3, trait: { honesty: -6 } }), text: 'One more. To sleep.' },
        { label: 'Pour it down the sink', check: { stat: 'wits', diff: 50 }, fx: next('sg_bottle_2', { burnout: 4 }), text: 'You watch it go down the drain. Then you sit on the kitchen floor until morning.', fail: { fx: next('sg_bottle_2b', { burnout: 4 }), text: 'You pour it out. You buy another on the way home.' } },
      ],
    }),
    beat(S.bottle, 2, {
      id: 'sg_bottle_2', title: 'The Bottle', scene: 'paper', art: 'home', sfx: '…', caption: 'Day twelve.',
      text: 'Day twelve. The shakes are worse than any beating you’ve taken. You can’t eat. You can’t patrol.',
      choices: [
        { label: 'Let the people who love you in', when: (run) => lovedOk(run), fx: next('sg_bottle_3', { bondAll: 8, burnout: -10 }), text: 'They take shifts on your couch. Nobody lectures you.' },
        { label: 'Tough it out alone', fx: next('sg_bottle_3', { burnout: 10, power: 1 }), text: 'You survive it. Alone, which is its own kind of lesson.' },
        { label: 'Call {mentor}', when: (run, h) => h.has('mentor'), fx: next('sg_bottle_3', { bondRole: { mentor: 10 }, burnout: -12 }), text: '{mentor} has been where you are. They say so, for the first time.' },
      ],
    }),
    beat(S.bottle, 2, {
      id: 'sg_bottle_2b', title: 'The Bottle', scene: 'magenta', art: 'press', sfx: 'CLICK CLICK', caption: 'Weeks later.',
      text: 'A photographer caught you slurring at a crime scene. The picture of {hero} holding a bottle is on the front page of the {paper}.',
      choices: [
        { label: 'Deny it', fx: next('sg_bottle_3b', { media: -8, trait: { honesty: -8 } }), text: 'Nobody believes you, and it shows.' },
        { label: 'Admit it and check into a clinic', fx: next('sg_bottle_3', { media: 4, city: 4, cash: -10, trait: { honesty: 10 } }), text: 'You say the words at a podium. It’s the hardest thing you’ve ever done in a costume.' },
      ],
    }),
    beat(S.bottle, 3, {
      id: 'sg_bottle_3', title: 'The Bottle', scene: 'yellow', art: 'home', sfx: '…', caption: 'Ninety days.',
      text: 'Ninety days. You stand up at the meeting in the church basement, and it’s your turn to say your name.',
      choices: [
        { label: 'Your real name', fx: { exposure: 8, burnout: -20, trait: { honesty: 10 }, log: 'Got sober.', w: 5 }, text: 'Nobody in that room has any idea. Everybody claps anyway.' },
        { label: 'Just your first name', fx: { burnout: -15, log: 'Got sober.', w: 5 }, text: '“Hi, {first}.” It’s enough.' },
      ],
    }),
    beat(S.bottle, 3, {
      id: 'sg_bottle_3b', title: 'The Bottle', scene: 'night', art: 'home', sfx: 'CRASH', caption: 'Rock bottom.',
      text: 'You wake up on the hideout floor with no memory of the last two days and a police scanner full of your name.',
      choices: [
        { label: 'Get help. Now.', fx: { burnout: -20, media: -4, cash: -10, trait: { honesty: 8 }, log: 'Hit rock bottom and got sober.', w: 5 }, text: 'It’s never too late. It just feels like it.' },
        { label: 'One more drink', fx: { burnout: 12, power: -4, flag: 'drinking', trait: { honesty: -6 }, log: 'Kept drinking.', w: 3 }, text: 'You tell yourself tomorrow. You’ve been saying that for a long time.' },
      ],
    }),

    // ---------------------------------------------------------------- KINGDOM (after Kingdom Come)
    beat(S.kingdom, 1, {
      id: 'sg_kingdom_1', minAge: 44, title: 'Kingdom', scene: 'yellow', art: 'city', sfx: 'KA-THOOOM', cover: 'KINGDOM!',
      caption: 'Kansas. Ground zero.',
      text: 'The new heroes fight for fun and for ratings. Today two of them brawled over Kansas, and a reactor split open. A county is gone. The world wants the old guard back.',
      choices: [
        { label: 'Come back and lead them', fx: next('sg_kingdom_2', { media: 8, gov: 6, trait: { team: 8 } }), text: 'You walk into their bar in your old colors. The music stops.' },
        { label: 'Build a prison for the reckless ones', fx: next('sg_kingdom_2', { gov: 12, city: -4, trait: { mercy: -8 }, flag: 'kingdom_prison' }), text: 'A prison in the desert. You fill it in a month.' },
      ],
    }),
    beat(S.kingdom, 2, {
      id: 'sg_kingdom_2', title: 'Kingdom', scene: 'red', art: 'crowd', sfx: 'KRAKATHOOM', caption: 'The desert.', tags: ['fight', 'crowd'],
      text: (run) => (run.flags.kingdom_prison ? 'The prison riots.' : 'The new heroes refuse to follow you.') + ' Superhumans are fighting across the desert, and somewhere overhead, the government has ordered a bomb to end all of you at once.',
      choices: [
        { label: 'Break up the fight', check: { stat: 'power', diff: 62 }, fx: next('sg_kingdom_3', { win: 1, saves: 100, flag: 'kingdom_calm' }), text: 'You stand in the center of it and don’t move, and one by one, they stop.', fail: { fx: next('sg_kingdom_3', { injury: 'major' }), text: 'It’s too big for any one hero.' } },
        { label: 'Go after the bomb', check: { stat: 'wits', diff: 60 }, fx: next('sg_kingdom_3', { flag: 'kingdom_bomb' }), text: 'You’re in the air before anyone notices.', fail: { fx: next('sg_kingdom_3', { burnout: 10 }), text: 'Too late. It’s already falling.' } },
      ],
    }),
    beat(S.kingdom, 3, {
      id: 'sg_kingdom_3', title: 'Kingdom', scene: 'cyan', art: 'hero', sfx: 'FLASH', caption: 'The bomb.',
      text: (run) => (run.flags.kingdom_bomb ? 'You catch the bomb with seconds left, high over the desert.' : 'The bomb falls on the desert, on all of them.') + ' When the light fades, the world is asking one question: what are heroes for?',
      choices: [
        { label: 'Answer it. Out loud. To everyone.', check: { stat: 'charm', diff: 60 }, fx: { media: 12, gov: 10, city: 10, trait: { team: 6 }, log: 'Stopped a war between heroes and told the world what heroes are for.', w: 8 }, text: 'Heroes stop fighting heroes and start farming, rebuilding and teaching. It’s a kingdom worth coming back for.', fail: { fx: { media: -6, burnout: 12, log: 'Survived the desert war between heroes.', w: 6 }, text: 'Nobody listens. The survivors scatter.' } },
        { label: 'Shield as many as you can', fx: { saves: 300, body: -40, city: 15, log: 'Shielded hundreds of heroes from a government bomb.', w: 8 }, text: 'You wrap yourself around as many of them as you can reach.' },
      ],
    }),

    // ---------------------------------------------------------------- THE COLD SOLDIER (after The Winter Soldier)
    beat(S.cold, 1, {
      id: 'sg_cold_1', minIssue: 8, title: 'The Cold Soldier', scene: 'night', art: 'city', sfx: 'KRAK', tags: ['fight'], cover: 'THE GHOST!', noAssist: true,
      caption: 'A highway overpass. 2 a.m.',
      text: 'An assassin nobody has ever photographed has killed four people this year. Tonight they came for you, and they fought exactly like {civ}, your best friend, who died years ago, the night everything changed for you.',
      choices: [
        { label: 'Chase them', check: { stat: 'power', diff: 58 }, fx: next('sg_cold_2', { win: 1, flag: 'cold_seen' }), text: 'You catch them on the overpass and tear the mask off.', fail: { fx: next('sg_cold_2', { injury: 'minor' }), text: 'They’re gone. But they dropped something: your old friendship bracelet.' } },
        { label: 'Say their name', fx: next('sg_cold_2', { flag: 'cold_named' }), text: '“{civ}?” They freeze, just for a moment, and then they run.' },
      ],
    }),
    beat(S.cold, 2, {
      id: 'sg_cold_2', title: 'The Cold Soldier', scene: 'cyan', art: 'hero', sfx: 'HSSSS', caption: 'A frozen vault under the city.',
      text: 'It’s {civ}. Older, emptier, and they don’t know your name. Someone has been wiping their memory and keeping them on ice between jobs for years.',
      choices: [
        { label: 'Find the people who did this', check: { stat: 'wits', diff: 58 }, fx: next('sg_cold_3', { wits: 2, gov: 6, flag: 'cold_handler' }), text: 'A secret program inside your own government. You have names now.', fail: { fx: next('sg_cold_3', { burnout: 8 }), text: 'The files are already burned.' } },
        { label: 'Keep saying their name until they remember', check: { stat: 'charm', diff: 58 }, fx: next('sg_cold_3', { flag: 'cold_remember' }), text: 'Something flickers behind their eyes.', fail: { fx: next('sg_cold_3', { burnout: 8 }), text: 'Nothing. Not yet.' } },
      ],
    }),
    beat(S.cold, 3, {
      id: 'sg_cold_3', title: 'The Cold Soldier', scene: 'red', art: 'hero', sfx: 'KRRRRASH', caption: 'The falling platform.',
      text: 'The handlers’ sky platform is coming down over the river. {civ} is pinned under a beam, and you both know they could still finish their mission right now.',
      choices: [
        { label: 'Drop your guard and pull them out', fx: { addRel: { role: 'ally', name: '{civ}', alias: 'the Cold Soldier' }, trait: { mercy: 10 }, burnout: -8, log: 'Brought their best friend, {civ}, back from the cold.', w: 8, cover: 'FRIENDS AGAIN' }, text: '“I’m with you till the end of the line.” They remember. It’s enough.' },
        { label: 'Take them into custody', check: { stat: 'power', diff: 55 }, fx: { gov: 10, burnout: 10, log: 'Took the Cold Soldier into custody.', w: 6 }, text: 'You carry them to shore in handcuffs. You visit every week.', fail: { fx: { injury: 'major', burnout: 12 }, text: 'They break free and disappear into the river.' } },
      ],
    }),

    // ---------------------------------------------------------------- THE SUPERIOR (after Superior Spider-Man)
    beat(S.swap, 1, {
      id: 'sg_swap_1', needs: ['nemesis'], rivalFilter: (r) => ['tech', 'mystic', 'mastermind'].includes(r.style), minIssue: 10, title: 'The Superior', scene: 'purple', art: 'villain', sfx: 'ZZZAP', cover: 'SWITCHED!',
      caption: 'A prison hospital.',
      text: 'You wake up in a prison hospital bed, in {rival}’s failing body. On the TV in the corner, {rival} is wearing yours, and the news anchor says {hero} has never been better.',
      choices: [
        { label: 'Break out', check: { stat: 'power', diff: 60 }, fx: next('sg_swap_2', { body: -15 }), text: 'Their body is weak and it hurts, but it’s enough.', fail: { fx: next('sg_swap_2', { body: -25, burnout: 8 }), text: 'Three tries. The third works.' } },
        { label: 'Convince a guard who you are', check: { stat: 'charm', diff: 60 }, fx: next('sg_swap_2', { flag: 'swap_guard' }), text: 'You tell a guard what your {family} said to you on your first day. They open the door.', fail: { fx: next('sg_swap_2', { burnout: 10 }), text: 'Nobody believes the villain. You get out anyway, eventually.' } },
      ],
    }),
    beat(S.swap, 2, {
      id: 'sg_swap_2', title: 'The Superior', scene: 'cyan', art: 'villain', sfx: 'WHRRRR', caption: 'Weeks later.',
      text: '{rival}-as-{hero} has cut crime by sixty percent with drones, fear and a private army. People love them. And they’re sitting at your {family}’s dinner table, pretending to be you.',
      choices: [
        { label: 'Expose them with proof', check: { stat: 'wits', diff: 58 }, fx: next('sg_swap_3', { flag: 'swap_proof' }), text: 'Every drone has their old serial numbers. You have enough to show the world.', fail: { fx: next('sg_swap_3', { burnout: 8 }), text: 'They’re better at being you than you are at being them.' } },
        { label: 'Fight your own body', check: { stat: 'power', diff: 'rival', mod: 10 }, fx: next('sg_swap_3', { win: 1 }), text: 'It’s very strange to punch your own face.', fail: { fx: next('sg_swap_3', { injury: 'minor' }), text: 'You know your own weak spots. So do they.' } },
      ],
    }),
    beat(S.swap, 3, {
      id: 'sg_swap_3', title: 'The Superior', scene: 'yellow', art: 'villain', sfx: 'FZZZT', caption: 'The machine.',
      text: 'You get {rival} back into the machine. Before you throw the switch, they say it quietly: “I was a better you than you ever were. Admit it.”',
      choices: [
        { label: 'Take your life back', fx: { rival: 'jailed', encounter: 1, win: 1, city: 6, log: 'Won their body back from {rival}.', w: 7 }, text: 'You wake up in your own skin. It has new habits you’ll spend a year breaking.' },
        { label: 'Offer {rival} a way to do good as themself', check: { stat: 'charm', diff: 62 }, fx: { rival: 'reformed', encounter: 1, trait: { mercy: 12 }, log: 'Swapped back with {rival}, who chose to stay good.', w: 8 }, text: '“You liked being a hero. So be one.” They do.', fail: { fx: { rival: 'jailed', encounter: 1 }, text: 'They laugh. You throw the switch.' } },
      ],
    }),

    // ---------------------------------------------------------------- THE SIX STONES (after The Infinity Gauntlet)
    beat(S.stones, 1, {
      id: 'sg_stones_1', minIssue: 12, needs: ['newVillain'], title: 'The Six Stones', scene: 'purple', art: 'villain', sfx: 'SNAP.', cover: 'HALF OF EVERYONE',
      villain: () => ({ style: 'mystic', name: 'Mortis the Collector', power: 92, gimmick: 'six stones that run reality' }),
      caption: 'Noon.',
      text: 'Out past Jupiter, someone called Mortis the Collector finished a set of six stones that run reality. At noon they snapped their fingers. Half of the people in {city} are gone.',
      choices: [
        { label: 'Gather every hero who’s left', fx: next('sg_stones_2', { addRival: true, trait: { team: 8 }, flag: 'stones_team' }), text: 'Half of them are gone too. The rest follow you anyway.' },
        { label: 'Look after the ones who remain', fx: next('sg_stones_2', { addRival: true, city: 10, saves: 300, burnout: 10 }), text: 'Cars with no drivers. Planes with no pilots. You catch what you can.' },
      ],
    }),
    beat(S.stones, 2, {
      id: 'sg_stones_2', title: 'The Six Stones', scene: 'night', art: 'villain', sfx: 'KZZZRRT', caption: 'The edge of the galaxy.', noAssist: true,
      text: 'Mortis is sitting on a throne on a dead world. Every hero who attacks them is turned to glass, or to sand, or to nothing. You get closer than anyone.',
      choices: [
        { label: 'Go for the glove', check: { stat: 'power', diff: 'rival', mod: 10 }, fx: next('sg_stones_3', { flag: 'stones_touch' }), text: 'Your fingers brush it. Mortis looks at you, for the first time, with interest.', fail: { fx: next('sg_stones_3', { injury: 'major' }), text: 'They don’t even stand up.' } },
        { label: 'Talk. Keep them talking.', check: { stat: 'charm', diff: 60 }, fx: next('sg_stones_3', { flag: 'stones_doubt' }), text: '“Why do you want to be loved by something that isn’t even alive?” They hesitate.', fail: { fx: next('sg_stones_3', { burnout: 10 }), text: 'They’re bored. That’s the worst thing to be to a god.' } },
      ],
    }),
    beat(S.stones, 3, {
      id: 'sg_stones_3', title: 'The Six Stones', scene: 'yellow', art: 'villain', sfx: 'SNAP!', caption: 'One chance.',
      text: 'For one second Mortis leaves their body to become one with the universe, and the glove is unattended on the throne.',
      choices: [
        { label: 'Grab it and snap them back', check: { stat: 'wits', diff: 55 }, fx: { rival: 'jailed', encounter: 1, saves: 500000, city: 20, media: 15, log: 'Stole the six stones and brought back everyone Mortis erased.', w: 9, cover: 'EVERYONE COMES HOME!' }, text: 'Everyone comes back. In {city}, a million people blink and wonder why the clocks are wrong.', fail: { fx: { saves: 300000, rivalGrudge: 30, injury: 'severe', log: 'Brought back most of those Mortis erased.', w: 8 }, text: 'You undo most of it. Not all. Nobody ever finds out who you missed.' } },
        { label: 'Hand the glove to someone wiser', fx: { rival: 'jailed', encounter: 1, saves: 500000, city: 12, trait: { team: 8 }, log: 'Helped undo the Collector’s snap.', w: 8 }, text: 'The oldest hero there takes it, snaps, and gives it back to the universe.' },
      ],
    }),

    // ---------------------------------------------------------------- THE PERFECT DREAM (after For the Man Who Has Everything)
    beat(S.dream, 1, {
      id: 'sg_dream_1', minIssue: 6, title: 'The Perfect Dream', scene: 'magenta', art: 'home', sfx: 'shhhhh', cover: 'HAPPY BIRTHDAY',
      caption: 'Your birthday.',
      text: 'A present on your doorstep: a strange flower. It leaps onto your chest and sinks its roots in, and suddenly you are home. A different life. No mask. Your {family} laughing at the dinner table, and a kid who looks just like you asking for help with their homework.',
      choices: [
        { label: 'Stay a little longer', fx: next('sg_dream_2', { burnout: -20, flag: 'dream_stay' }), text: 'You help with the homework. You stay for dessert. You stay for years, in there.' },
        { label: 'Something is wrong. Wake up.', check: { stat: 'wits', diff: 55 }, fx: next('sg_dream_2', { wits: 2 }), text: 'The kitchen clock has no numbers. You start to fight it.', fail: { fx: next('sg_dream_2', { burnout: -10, flag: 'dream_stay' }), text: 'It’s so warm in here.' } },
      ],
    }),
    beat(S.dream, 2, {
      id: 'sg_dream_2', title: 'The Perfect Dream', scene: 'night', art: 'hero', sfx: 'RRRIP', caption: 'Out there, somewhere.',
      text: (run) => (run.flags.dream_stay ? 'Out in the real world, your friends are fighting the villain who sent the flower, and losing. ' : '') + 'Tearing out the flower means tearing that kid out of your life forever.',
      choices: [
        { label: 'Say goodbye to the kid', fx: { burnout: 12, wits: 2, trait: { mercy: 4 }, log: 'Woke up from the perfect dream and said goodbye to a life that never was.', w: 6 }, text: '“You’re not real.” “I know. Go anyway.” You tear it out and come up swinging.' },
        { label: 'Rip it out and don’t look back', check: { stat: 'power', diff: 50 }, fx: { power: 2, burnout: 6, log: 'Tore the dream-flower out of their chest.', w: 5 }, text: 'You come up furious. Whoever sent the flower regrets it.', fail: { fx: { body: -20, burnout: 10 }, text: 'The roots don’t want to let go.' } },
      ],
    }),

    // ---------------------------------------------------------------- CRISIS (after Crisis on Infinite Earths)
    beat(S.crisis, 1, {
      id: 'sg_crisis_1', minIssue: 14, title: 'Crisis', scene: 'red', art: 'city', sfx: 'WHOOOOM', cover: 'WORLDS WILL DIE!',
      caption: 'The sky is red.',
      text: 'The sky has turned red. A wall of white is eating universes one after another, and a being called the Keeper has gathered heroes from fifty Earths. One of them is you, from another world.',
      choices: [
        { label: 'Team up with the other you', fx: next('sg_crisis_2', { flag: 'crisis_twin', trait: { team: 6 } }), text: 'They’re older. They wear a different color. They make the same bad jokes.' },
        { label: 'Protect this Earth first', fx: next('sg_crisis_2', { city: 8, saves: 1000 }), text: 'Somebody has to hold the line at home.' },
      ],
    }),
    beat(S.crisis, 2, {
      id: 'sg_crisis_2', title: 'Crisis', scene: 'purple', art: 'city', sfx: 'KRAKATHOOM', caption: 'Earth after Earth.', tags: ['disaster'],
      text: 'Whole worlds fade out on the Keeper’s screens. The heroes who are left are split: evacuate who they can to the last surviving Earths, or attack the machine at the center of it all.',
      choices: [
        { label: 'Evacuate', fx: next('sg_crisis_3', { saves: 20000, burnout: 12 }), text: 'Twenty thousand people from a dying world, through a door no bigger than a garage.' },
        { label: 'Attack the machine', check: { stat: 'power', diff: 62 }, fx: next('sg_crisis_3', { flag: 'crisis_core' }), text: 'You find the heart of it: a cannon aimed at the beginning of time.', fail: { fx: next('sg_crisis_3', { injury: 'major' }), text: 'Its guardians throw you back across three universes.' } },
      ],
    }),
    beat(S.crisis, 3, {
      id: 'sg_crisis_3', title: 'Crisis', scene: 'yellow', art: 'hero', sfx: '…', caption: 'The heart of the wave.', cover: 'THE LAST RUN',
      text: 'Someone has to fly into the heart of the machine and break it from the inside. Nobody who goes in is coming back out.',
      choices: [
        { label: 'You go', fx: { die: 'flew into the heart of the Crisis and saved every Earth that was left', saves: 100000, city: 30, media: 30, cover: 'THEY SAVED EVERYTHING' }, text: 'You run faster than you’ve ever run, flown, or fought. On every surviving Earth, the sky turns blue.' },
        { label: 'The other you goes', when: (run) => run.flags.crisis_twin, fx: { burnout: 20, saves: 100000, city: 12, log: 'Watched another version of themself die to end the Crisis.', w: 8 }, text: '“You’ve got people waiting. I don’t.” They wink, and they’re gone.' },
        { label: 'Break the cannon from out here', when: (run) => run.flags.crisis_core, check: { stat: 'wits', diff: 62 }, fx: { saves: 100000, city: 15, wits: 3, log: 'Broke the Crisis cannon and saved the surviving Earths.', w: 9 }, text: 'You crack its foundations. It collapses on itself, and the universes stop dying.', fail: { fx: { saves: 60000, injury: 'severe', casualties: 1000, log: 'Survived the Crisis, barely.', w: 8 }, text: 'It breaks, but not cleanly. Some worlds stay lost.' } },
      ],
    }),

    // ---------------------------------------------------------------- FATHER'S SINS (after Invincible)
    beat(S.sins, 1, {
      id: 'sg_sins_1', needs: ['mentor'], minIssue: 6, title: 'Father’s Sins', scene: 'red', art: 'hero', sfx: 'KRUNCH', cover: 'MASSACRE!',
      caption: 'The Guardian Tower.',
      text: 'The five greatest heroes on Earth were found dead in their tower this morning. {mentor} is the only survivor, bruised and silent. And {mentor} is lying about something.',
      choices: [
        { label: 'Ask {mentor} directly', check: { stat: 'charm', diff: 55 }, fx: next('sg_sins_2', { flag: 'sins_asked' }), text: '“Not here,” they say. “Tonight. Above the clouds.”', fail: { fx: next('sg_sins_2', { bond: -6 }), text: 'They smile, and it isn’t a smile you’ve seen before.' } },
        { label: 'Investigate the tower', check: { stat: 'wits', diff: 55 }, fx: next('sg_sins_2', { wits: 2, flag: 'sins_proof' }), text: 'The security footage was wiped. The blood on the walls wasn’t. It’s not the killer’s — it’s the victims’. All of it.', fail: { fx: next('sg_sins_2', { burnout: 6 }), text: 'Somebody cleaned up very well.' } },
      ],
    }),
    beat(S.sins, 2, {
      id: 'sg_sins_2', title: 'Father’s Sins', scene: 'cyan', art: 'hero', sfx: '…', caption: 'Above the clouds.',
      text: '{mentor} tells you the truth in the sky over {city}. They were sent here to conquer Earth, and they killed the Guardians because they were in the way. “Join me. In five hundred years, these people will be dust, and we’ll still be here.”',
      choices: [
        { label: 'Refuse', fx: next('sg_sins_3', { trait: { honesty: 6 } }), text: '“No.” They look almost proud of you. Then they hit you.' },
        { label: 'Pretend to agree', check: { stat: 'wits', diff: 58 }, fx: next('sg_sins_3', { flag: 'sins_trick' }), text: 'They believe you. It’s the worst thing you’ve ever done.', fail: { fx: next('sg_sins_3', { injury: 'minor' }), text: 'They know you too well.' } },
      ],
    }),
    beat(S.sins, 3, {
      id: 'sg_sins_3', title: 'Father’s Sins', scene: 'red', art: 'hero', sfx: 'THOOM', caption: 'Through the city.', tags: ['fight'], noAssist: true,
      text: 'The fight goes through a subway train and eight city blocks. {mentor} is holding you up by the throat above the wreckage. “Think! What will you have after five hundred years?”',
      choices: [
        { label: '“I’d still have you.”', check: { stat: 'charm', diff: 62 }, fx: { relStatus: 'left', bond: 20, city: 6, burnout: 10, log: '{mentor} dropped them in the rubble and flew away into space, crying.', w: 8 }, text: 'Their grip loosens. They look at you, and then at the sky, and then they’re gone.', fail: { fx: { injury: 'severe', turnVillain: { style: 'brute', name: 'Conquest' }, casualties: 30, log: '{mentor} left them broken in the rubble and became Conquest.', w: 9 }, text: 'It doesn’t work. They drop you in the rubble and don’t look back.' } },
        { label: 'Fight back with everything', check: { stat: 'power', diff: 68 }, fx: { turnVillain: { style: 'brute', name: 'Conquest' }, win: 1, city: 12, log: 'Drove off {mentor}, who became the conqueror Conquest.', w: 9 }, text: 'You drive them off Earth, bleeding. They’ll be back. They’re your nemesis now.', fail: { fx: { injury: 'severe', turnVillain: { style: 'brute', name: 'Conquest' }, casualties: 30, log: '{mentor} left them broken in the rubble and became Conquest.', w: 9 }, text: 'You wake up in a hospital a week later. The news calls them Conquest now.' } },
      ],
    }),

    // ---------------------------------------------------------------- THE DEVOURER (after The Galactus Trilogy)
    beat(S.devour, 1, {
      id: 'sg_devour_1', minIssue: 10, title: 'The Devourer', scene: 'purple', art: 'city', sfx: 'VWOOOM', cover: 'THE HERALD!', eras: ['golden', 'cinematic'],
      caption: 'The sky over {city}.',
      text: 'A figure of living chrome is skating across the sky on a sheet of light. The Herald. Behind them, filling half the sky, a shape too big to understand is coming to eat the planet.',
      choices: [
        { label: 'Fight the Herald', check: { stat: 'power', diff: 66 }, fx: next('sg_devour_2', { city: 6, flag: 'devour_fought' }), text: 'You knock them off their board. They look surprised, and then curious.', fail: { fx: next('sg_devour_2', { injury: 'major' }), text: 'They send you through three buildings without looking.' } },
        { label: 'Talk to the Herald', check: { stat: 'charm', diff: 58 }, fx: next('sg_devour_2', { flag: 'devour_herald' }), text: 'A blind sculptor you pulled out of a fire years ago is the one who reaches the Herald first. You do the rest.', fail: { fx: next('sg_devour_2', { burnout: 6 }), text: 'The Herald doesn’t answer. They just point up.' } },
      ],
    }),
    beat(S.devour, 2, {
      id: 'sg_devour_2', title: 'The Devourer', scene: 'night', art: 'city', sfx: 'HMMMMMM', caption: 'The machine on the roof.', tags: ['disaster'],
      text: 'The Devourer has landed on top of the Baxter Tower and is building a machine to drain the Earth. Your city is the plate.',
      choices: [
        { label: 'Wreck the machine', check: { stat: 'power', diff: 64 }, fx: next('sg_devour_3', { saves: 5000 }), text: 'You tear out one cable. It builds three more.', fail: { fx: next('sg_devour_3', { injury: 'minor' }), text: 'The machine hums louder.' } },
        { label: 'Find the weapon that frightens it', check: { stat: 'wits', diff: 60 }, fx: next('sg_devour_3', { flag: 'devour_weapon' }), text: 'Somewhere across the galaxy there’s a device small enough to fit in your hand, and the Devourer fears it.', fail: { fx: next('sg_devour_3', { burnout: 8 }), text: 'Nothing on Earth can hurt it.' } },
      ],
    }),
    beat(S.devour, 3, {
      id: 'sg_devour_3', title: 'The Devourer', scene: 'yellow', art: 'city', sfx: '…', caption: 'Last light.',
      text: (run) => (run.flags.devour_herald ? 'The Herald has turned on their master and is fighting at your side.' : 'The Herald watches from the rooftop, undecided.') + ' The Devourer looks down at you like you are a very small, very brave insect.',
      choices: [
        { label: 'Threaten it with the weapon', when: (run) => run.flags.devour_weapon, fx: { saves: 1000000, city: 20, media: 20, log: 'Faced down the Devourer and sent it away from Earth.', w: 9, cover: 'EARTH SPARED!' }, text: '“Take the weapon, and leave.” It takes the weapon. It leaves.' },
        { label: 'Beg it to spare a world with people on it', check: { stat: 'charm', diff: 66 }, fx: { saves: 1000000, city: 15, trait: { mercy: 10 }, log: 'Talked the Devourer into sparing Earth.', w: 9, cover: 'EARTH SPARED!' }, text: 'It considers you for a very long time. Then it goes.', fail: { fx: { saves: 800000, casualties: 5000, injury: 'severe', log: 'Drove off the Devourer at a terrible cost.', w: 9 }, text: 'It takes a bite before the Herald drives it off.' } },
        { label: 'Hit it with everything you have left', check: { stat: 'power', diff: 75 }, fx: { saves: 1000000, city: 18, power: 3, log: 'Punched the Devourer off the planet.', w: 9, cover: 'EARTH SPARED!' }, text: 'You don’t hurt it. But you annoy it, and it decides Earth isn’t worth the trouble.', fail: { fx: { saves: 800000, casualties: 5000, injury: 'severe', log: 'Drove off the Devourer at a terrible cost.', w: 9 }, text: 'It swats you across the continent. The Herald finishes the job.' } },
      ],
    }),

    // ---------------------------------------------------------------- THE BRIDGE (after The Night Gwen Stacy Died)
    beat(S.bridge, 1, {
      id: 'sg_bridge_1', needs: ['nemesis', 'partner'], minIssue: 6, title: 'The Bridge', scene: 'night', art: 'villain', sfx: 'WHOOSH', cover: 'THE BRIDGE',
      caption: 'The top of the Harbor Bridge.',
      text: '{rival} has {partner} at the top of the Harbor Bridge. “You took everything from me. Now I’ll take something from you.” They let go.',
      choices: [
        { label: 'Dive after {partner}', check: { stat: 'power', diff: 58 }, fx: next('sg_bridge_2', { flag: 'bridge_saved', bond: 20 }), text: 'You catch {partner} twenty feet above the water, gently, like you’d catch an egg.', fail: { fx: next('sg_bridge_2', { relStatus: 'dead', burnout: 25, log: '{partner} fell from the Harbor Bridge. {rival} let them go.', w: 9, cover: 'THE NIGHT {partner} DIED' }), text: 'You catch them. It’s too sudden. You hear a sound you will hear for the rest of your life.' } },
        { label: 'Grab {partner} with whatever you can reach', check: { stat: 'wits', diff: 55 }, fx: next('sg_bridge_2', { flag: 'bridge_saved', bond: 15, injury: 'minor' }), text: 'A cable, a gust, a lucky angle. You swing them to safety and dislocate your shoulder doing it.', fail: { fx: next('sg_bridge_2', { relStatus: 'dead', burnout: 25, log: '{partner} fell from the Harbor Bridge. {rival} let them go.', w: 9, cover: 'THE NIGHT {partner} DIED' }), text: 'Your fingers close on air.' } },
      ],
    }),
    beat(S.bridge, 2, {
      id: 'sg_bridge_2', title: 'The Bridge', scene: 'red', art: 'villain', sfx: 'THOOM', caption: 'Minutes later.', noAssist: true,
      text: (run) => (run.flags.bridge_saved ? '{partner} is shaking in your arms, alive. {rival} is laughing on the bridge above, sure you’ll never leave their side again.' : '{rival} is still on the bridge, laughing. They weren’t laughing an hour ago.'),
      choices: [
        { label: 'Take them in', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', encounter: 1, win: 1, city: 10, log: 'Took {rival} in after the night on the bridge.', w: 7 }, text: 'You don’t say a word the whole time.', fail: { fx: { loss: 1, encounter: 1, injury: 'major', rivalGrudge: 10 }, text: 'They get away across the rooftops.' } },
        { label: 'Stay with {partner}', when: (run) => run.flags.bridge_saved, fx: { bond: 15, burnout: -10, rivalGrudge: 10 }, text: '{rival} can wait. {partner} can’t.' },
        { label: 'Make them pay', when: (run) => !run.flags.bridge_saved, check: { stat: 'power', diff: 'rival' }, fx: { rival: 'dead', encounter: 1, trait: { mercy: -25 }, burnout: 10, log: 'Killed {rival} on the Harbor Bridge.', w: 8 }, text: 'You stop only when there’s nothing left to stop.', fail: { fx: { loss: 1, encounter: 1, injury: 'major' }, text: 'Grief makes you sloppy. They escape.' } },
      ],
    }),
  ];

  HC.events.add(SAGAS);
})((globalThis.HC = globalThis.HC || {}));
