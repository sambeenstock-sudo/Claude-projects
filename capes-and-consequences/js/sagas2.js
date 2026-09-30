// Sagas, second series. Built on what makes the great arcs work: the stakes
// are personal (your origin, your family, your block, your nemesis), a twist
// raises them halfway through, the villain wants something, the climax is
// played rather than rolled, and the ending changes the rest of the career.
//
// Extra fields the engine reads:
//   omen      a rumor shown one issue before the saga starts (foreshadowing)
//   teaser    shown as "NEXT ISSUE" when the previous part ends (cliffhanger)
//   originSaga  the origin this saga belongs to; it is heavily favored
//   game      on a choice, the climax is played as a mini-game
//   castSuspects  on a clues game, the suspects are people in your life
(function (HC) {
  'use strict';

  const next = (id, fx) => Object.assign({ queue: id, noTime: true }, fx || {});
  const saga = (id, name, beats, extra) => Object.assign({ saga: id, sagaName: name, beats }, extra || {});
  const beat = (s, n, ev) => Object.assign({ beat: n, chain: n > 1 }, s, ev);
  const lovedOk = (run) => run.rels.some((r) => r.status === 'ok' && r.role !== 'mentor');
  const castCount = (run) => run.rels.filter((r) => r.status === 'ok' && r.role !== 'family').length + (HC.engine.teamOn(run) ? HC.engine.mates(run).length : 0);

  const S = {
    clone: saga('clone', 'THE OTHER SAMPLE', 4, { originSaga: 'lab' }),
    last: saga('last', 'LAST OF THEIR KIND', 4, { originSaga: 'alien' }),
    parl: saga('parl', 'THE PARLIAMENT', 4, { originSaga: 'rich' }),
    god: saga('god', 'GOD LOVES', 4, { originSaga: 'mutant' }),
    deal: saga('deal', 'THE BARGAIN', 4, { originSaga: 'relic' }),
    bow: saga('bow', 'PROJECT LONGBOW', 4, { originSaga: 'military' }),
    first: saga('first', 'THE FIRST ONE', 4, { originSaga: 'legacy' }),
    voss: saga('voss', 'THE FOURTH SEAT', 4, { originSaga: 'cosmic' }),
    corr: saga('corr', 'THE CORRECTION', 4, { originSaga: 'time' }),
    gang: saga('gang', 'THE SECOND-CHANCE GANG', 4, { originSaga: 'reformed' }),
    suit: saga('suit', 'THE BLACK SUIT', 4),
    inv: saga('inv', 'IMPOSTORS', 4),
    lastnight: saga('lastnight', 'THE LAST STORY', 4),
    twi: saga('twi', 'TWILIGHT', 3),
    bld: saga('bld', 'THE BUILDING', 4),
    bye: saga('bye', 'THE LONG GOODBYE', 3),
  };

  const SAGAS = [
    // ============================================================ LAB — THE OTHER SAMPLE (after the Clone Saga)
    beat(S.clone, 1, {
      id: 'sg2_clone_1', minIssue: 5, title: 'The Other Sample', scene: 'cyan', art: 'hero', sfx: 'WHOOSH', cover: 'TWO OF THEM?!',
      omen: 'Someone broke into the old lab where it happened to you. They took one thing: a freezer box labeled with your blood type.',
      caption: '{city}, {year}. You were across town.',
      text: 'Someone with your face and your powers caught a falling school bus in {district} this morning, while you were across town eating breakfast. The news can’t tell you apart. Neither can you, watching the footage.',
      choices: [
        { label: 'Track down the double', check: { stat: 'wits', diff: 52 }, fx: next('sg2_clone_2', { flag: 'clone_found', wits: 1 }), text: 'They’re living in your old apartment, the one before this one. They still have the key.', fail: { fx: next('sg2_clone_2', { burnout: 6 }), text: 'Every lead ends at a mirror. Then they find you instead.' } },
        { label: 'Go public: “There are two of us”', fx: next('sg2_clone_2', { media: 8, exposure: 8 }), text: 'The city loses its mind. Two heroes for the price of one, they say. You don’t laugh.' },
        { label: 'Let them keep saving people. Watch.', fx: next('sg2_clone_2', { flag: 'clone_watch', trait: { mercy: 4 } }), text: 'They’re good. Better than you were at that age. That’s the part that scares you.' },
      ],
    }),
    beat(S.clone, 2, {
      id: 'sg2_clone_2', title: 'The Other Sample', scene: 'night', art: 'villain', sfx: 'CLICK-CLACK', caption: 'Your roof. Midnight.', needs: ['newVillain'],
      teaser: 'The double knows your name. Your real one.',
      villain: () => ({ style: 'tech', name: 'Doctor Hale Morrow', power: 66, origin: 'the director of the lab where it happened to you', gimmick: 'forty tanks of sleeping copies' }),
      text: 'They find you on your own roof. Same scar, same laugh, same memory of the night it happened. “One of us was grown in a tank eleven weeks ago,” they say quietly. “I’m not sure it was me.” Behind them, the lab’s old director steps out of the dark with a rifle. “Neither of you are going anywhere.”',
      choices: [
        { label: 'Put yourself between the double and the rifle', fx: next('sg2_clone_3', { addRival: true, flag: 'clone_ally', trait: { mercy: 8 }, injury: 'minor' }), text: 'The shot takes you in the shoulder. The double catches you before you hit the gravel.' },
        { label: 'Take the double down first. They’re the threat.', fx: next('sg2_clone_3', { addRival: true, flag: 'clone_enemy', trait: { mercy: -8 } }), text: 'You pin them in a second. They don’t fight back. Morrow smiles.' },
        { label: 'Talk to Morrow. What do you want?', check: { stat: 'charm', diff: 55 }, fx: next('sg2_clone_3', { addRival: true, flag: 'clone_motive' }), text: '“A buyer wants an army of heroes who never get tired and never say no. I want to retire.” Honest, at least.', fail: { fx: next('sg2_clone_3', { addRival: true, injury: 'minor' }), text: 'Morrow answers with the rifle.' } },
      ],
    }),
    beat(S.clone, 3, {
      id: 'sg2_clone_3', title: 'The Other Sample', scene: 'green', art: 'villain', sfx: 'BLUB BLUB', caption: 'Under the old facility.', tags: ['fight'],
      teaser: 'Morrow’s real lab. Forty tanks. Forty faces. All of them yours.',
      text: (run) => 'A basement under the old facility: forty tanks glowing green, and in every tank, you, asleep. ' + (run.flags.clone_ally ? 'Your double stands at your shoulder, staring at themself forty times.' : 'Your double is in handcuffs behind you, very quiet.') + ' Morrow is at the controls. The buyers arrive at dawn.',
      choices: [
        { label: 'Take Morrow down', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_clone_4', { rival: 'jailed', encounter: 1, win: 1 }), text: 'Morrow goes down among the tanks, still reaching for the controls.', fail: { fx: next('sg2_clone_4', { encounter: 1, loss: 1, injury: 'major', rivalGrudge: 10 }), text: 'Morrow escapes through a service tunnel with the only copy of the research.' } },
        { label: 'Shut off the tanks', fx: next('sg2_clone_4', { trait: { mercy: -12 }, gov: 6, burnout: 12, flag: 'clone_off' }), text: 'The green light fades from forty faces. You tell yourself they were never awake. You’ll tell yourself that for years.' },
        { label: 'Open every tank', fx: next('sg2_clone_4', { saves: 40, trait: { mercy: 12 }, seed: { id: 'clones_out', min: 5, max: 9 }, flag: 'clone_free', log: 'Freed forty copies of themself from a lab.', w: 5 }), text: 'Forty people with your face stumble out into the world, naked and confused and alive. The buyers find an empty room.' },
      ],
    }),
    beat(S.clone, 4, {
      id: 'sg2_clone_4', title: 'The Other Sample', scene: 'paper', art: 'hero', sfx: '…', caption: 'The file.', cover: 'WHICH ONE IS REAL?',
      teaser: 'Morrow kept one file. It says which of you is the original.',
      text: 'Morrow’s last file has one line about you: “Subject A: original? Unconfirmed. Recommend blood test.” Your double is reading it over your shoulder. The test would take an hour.',
      choices: [
        { label: 'Run the test', check: { stat: 'charm', diff: 50 }, fx: { burnout: -10, log: 'Learned they were the original.', w: 5 }, text: 'You’re the original. You thought it would matter more than it does.', fail: { fx: { burnout: 14, trait: { honesty: 8 }, log: 'Learned they were the copy, and kept going anyway.', w: 7 }, text: 'You’re the copy. Every memory you have, somebody else lived first. You put the mask on the next night anyway, because the city doesn’t care, and neither should you.' } },
        { label: 'Burn the file. You’re both real.', when: (run) => !run.flags.clone_enemy, fx: { addRel: { role: 'ally', name: '{name}', alias: 'the Other {hero}' }, trait: { mercy: 8, team: 8 }, log: 'Burned the file and gained a twin.', w: 6 }, text: 'Your double takes the west side of the city. You take the east. Thanksgiving is very strange.' },
        { label: 'Give the double your life, and go', fx: { end: { fate: 'vanished', cause: 'handed their life to their clone and walked away' } }, text: 'They’re better at it than you. You leave the mask on the kitchen table and take a bus west.' },
      ],
    }),
    { id: 'cb_clones_out', seed: 'clones_out', title: 'One of the Forty', scene: 'cyan', art: 'hero', sfx: 'WHOOSH',
      text: 'One of the forty copies you set free has turned up in Chicago, calling themself Echo, saving people with your powers and your face. They send you a postcard: “Thanks for the life.”',
      choices: [
        { label: 'Visit them', fx: { burnout: -12, addRel: { role: 'ally', name: '{name}', alias: 'Echo' } }, text: 'It’s like meeting a younger sibling you never knew you wanted.' },
        { label: 'Frame the postcard', fx: { burnout: -6 }, text: 'It hangs in the hideout next to your first newspaper clipping.' },
      ] },

    // ============================================================ ALIEN — LAST OF THEIR KIND (after Superman's lost Kryptonians)
    beat(S.last, 1, {
      id: 'sg2_last_1', minIssue: 5, title: 'Last of Their Kind', scene: 'purple', art: 'city', sfx: 'VWOOOM', cover: 'THEY’RE NOT ALONE!',
      omen: 'Astronomers have lost track of a comet. It changed course. Comets don’t do that.',
      caption: 'The harbor. The whole city is watching.',
      text: 'A ship shaped like the one that carried you here lands in the harbor. Out steps a general in the colors of your dead world, with forty soldiers who look like your family. “We thought you died with everyone else,” the General says, and embraces you. “We have found a way to bring our world back.”',
      choices: [
        { label: 'Welcome them home', fx: next('sg2_last_2', { burnout: -10, flag: 'last_trust', media: 6 }), text: 'You speak your first language out loud for the first time since you were a baby. You cry the whole time.' },
        { label: 'Ask exactly how', check: { stat: 'wits', diff: 50 }, fx: next('sg2_last_2', { flag: 'last_plan' }), text: 'The General is very patient with you, and very vague. That tells you plenty.', fail: { fx: next('sg2_last_2', {}), text: 'They answer every question with a smile.' } },
        { label: 'Keep your distance', fx: next('sg2_last_2', { gov: 6, trait: { spotlight: -4 } }), text: 'You stand with the army at the dock instead of with the General. The General notices.' },
      ],
    }),
    beat(S.last, 2, {
      id: 'sg2_last_2', title: 'Last of Their Kind', scene: 'red', art: 'city', sfx: 'HMMMMM', caption: 'Three days later.',
      teaser: 'The General’s plan has a price. About eight billion of them.',
      text: 'Their machine will turn Earth into your homeworld: its air, its heavy gravity, its red sky. The last forty of your people would live. Everyone else would suffocate in a day. The General explains it like weather. “They are not our people. You are.”',
      choices: [
        { label: 'Refuse, and warn the world', fx: next('sg2_last_3', { gov: 10, media: 6, flag: 'last_warned' }), text: 'The General looks at you the way your parents might have, if they had lived. Disappointed.' },
        { label: 'Find them another world', check: { stat: 'wits', diff: 58 }, fx: next('sg2_last_3', { flag: 'last_world', wits: 2 }), text: 'Four nights with a borrowed telescope. There’s a dead planet eleven light-years out with a sky exactly the right shade of red.', fail: { fx: next('sg2_last_3', { burnout: 8 }), text: 'The universe is very big and very empty.' } },
        { label: 'Stall them', check: { stat: 'charm', diff: 55 }, fx: next('sg2_last_3', { flag: 'last_stall' }), text: 'You buy two days. The General knows it, and lets you.', fail: { fx: next('sg2_last_3', {}), text: 'They start the machine early.' } },
      ],
    }),
    beat(S.last, 3, {
      id: 'sg2_last_3', title: 'Last of Their Kind', scene: 'red', art: 'villain', sfx: 'KRAKATHOOM', caption: 'Over the harbor.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'The machine is powering up. The General is waiting on top of it.',
      villain: () => ({ style: 'brute', name: 'General Vahn', power: 84, origin: 'the last general of your dead world', gimmick: 'your strength, without your restraint' }),
      text: 'The sky over the harbor is going red at the edges. The General stands on the machine with your planet’s strength and none of your restraint. “Last chance, child. Come home.”',
      choices: [
        { label: 'Fight the General', game: 'fight', check: { stat: 'power', diff: 'rival', mod: 6 }, fx: next('sg2_last_4', { addRival: true, rival: 'jailed', encounter: 1, win: 1, saves: 5000, city: 12, cover: 'THE RED SKY FALLS' }), text: 'You drive the General through the machine. The sky goes blue again, a little at a time.', fail: { fx: next('sg2_last_4', { addRival: true, encounter: 1, loss: 1, injury: 'severe', saves: 3000, casualties: 200, rivalGrudge: 20 }), text: 'You smash the machine, but not before the General leaves you in the harbor mud. The General escapes into orbit.' } },
        { label: 'Offer them the red world you found', when: (run) => run.flags.last_world, check: { stat: 'charm', diff: 'rival', mod: -8 }, fx: next('sg2_last_4', { addRival: true, rival: 'reformed', trait: { mercy: 14 }, saves: 5000, log: 'Gave the last of their people a new world instead of this one.', w: 8 }), text: 'The General stares at the star charts for a long time. Then, very slowly, they switch off the machine.', fail: { fx: next('sg2_last_4', { addRival: true, injury: 'major', rivalGrudge: 10 }), text: '“A dead rock for a living one? No.”' } },
        { label: 'Tear out the machine’s heart', check: { stat: 'power', diff: 62 }, fx: next('sg2_last_4', { addRival: true, saves: 4000, rivalGrudge: 25, body: -25 }), text: 'It burns your hands to the bone. The machine dies. The General swears you will pay for this, and leaves.', fail: { fx: next('sg2_last_4', { addRival: true, casualties: 300, injury: 'severe' }), text: 'The machine fires once before it dies. Three hundred people in the harbor district stop breathing.' } },
      ],
    }),
    beat(S.last, 4, {
      id: 'sg2_last_4', title: 'Last of Their Kind', scene: 'cyan', art: 'hero', sfx: '…', caption: 'After.',
      teaser: 'One of the soldiers is still standing on the dock. They’re barely older than you.',
      text: 'One of the General’s soldiers didn’t leave. Barely older than you, and terrified. “Where do we belong now?” they ask, in the language you only know from dreams.',
      choices: [
        { label: '“Here. With me.”', fx: { addRel: { role: 'ally', name: 'Kel Varo', alias: 'Kel' }, burnout: -12, trait: { mercy: 8 }, seed: { id: 'last_return', min: 6, max: 10 }, log: 'Took in a survivor of their dead world.', w: 6 }, text: 'You teach Kel how to use a fork. Kel teaches you your mother’s name.' },
        { label: '“Out there. Find somewhere of your own.”', fx: { burnout: -4, seed: { id: 'last_return', min: 6, max: 10 } }, text: 'Kel flies into the sky. You watch until you can’t see them anymore.' },
      ],
    }),
    { id: 'cb_last_return', seed: 'last_return', title: 'The General Returns', scene: 'purple', art: 'villain', sfx: 'VWOOOM', needs: ['newVillain'],
      villain: () => ({ style: 'brute', name: 'General Vahn', power: 86, gimmick: 'years of planning, and a fleet' }),
      text: 'Years later, a fleet appears behind the moon. The General did not forget. The General has brought more of your people, and a better machine.',
      choices: [
        { label: 'Meet them in orbit', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', saves: 10000, city: 15, cover: 'THE FLEET TURNS BACK' }, text: 'You break the new machine in space, where nobody can see you cry.', fail: { fx: { addRival: true, injury: 'severe', rivalGrudge: 20 }, text: 'They send you back to Earth like a meteor.' } },
        { label: 'Offer the General a seat at the United Nations', check: { stat: 'charm', diff: 'rival', mod: -5 }, fx: { addRival: true, rival: 'reformed', gov: 15, trait: { mercy: 10 } }, text: 'The first embassy of a dead world opens in Geneva.', fail: { fx: { addRival: true, rivalGrudge: 15 }, text: 'The General laughs.' } },
      ] },

    // ============================================================ RICH — THE PARLIAMENT (after the Court of Owls)
    beat(S.parl, 1, {
      id: 'sg2_parl_1', minIssue: 5, needs: ['family'], title: 'The Parliament', scene: 'night', art: 'city', sfx: '…', cover: 'WHO WATCHES THE CITY?',
      omen: 'A nursery rhyme is going around the schoolyards: “Beware the Parliament, that watches all the time…”',
      caption: '{district}. 4 a.m.',
      text: 'A body in {district}, pinned to a wall with antique knives, a porcelain owl mask in its coat pocket. The victim was about to testify against the city’s oldest families. In their notebook, underlined twice: your parents’ names.',
      choices: [
        { label: 'Follow the knives', check: { stat: 'wits', diff: 55 }, fx: next('sg2_parl_2', { flag: 'parl_clue', wits: 2 }), text: 'The knives were forged in 1812 by a smith whose shop is still standing. The shop is still taking orders.', fail: { fx: next('sg2_parl_2', { burnout: 6 }), text: 'Every door in old money closes as you reach it.' } },
        { label: 'Ask {rel}, your {kin}, what they know', fx: next('sg2_parl_2', { flag: 'parl_asked', bond: -4 }), text: '{rel} goes very pale and says they’ve never heard of any Parliament. {rel} has never lied to you before. You think.' },
        { label: 'Take it to the press', fx: next('sg2_parl_2', { media: 6, exposure: 6 }), text: 'The story runs for one day, and then every copy of the paper disappears.' },
      ],
    }),
    beat(S.parl, 2, {
      id: 'sg2_parl_2', title: 'The Parliament', scene: 'purple', art: 'crowd', sfx: 'CREEEAK', caption: 'Beneath the courthouse.',
      teaser: 'A society older than the city. And a seat at their table with your name on it.',
      text: 'A labyrinth under the old courthouse, and at its center, a round table of people in owl masks. The Parliament has quietly run {city} for two hundred years. “Your parents refused their seats,” says the eldest. “Take yours, and we will tell you who killed them.”',
      choices: [
        { label: 'Take the seat', fx: next('sg2_parl_3', { cash: 30, trait: { honesty: -12 }, flag: 'parl_seat' }), text: 'The mask fits perfectly. It was made for you years ago.' },
        { label: 'Refuse, and walk out', fx: next('sg2_parl_3', { burnout: 10, body: -15, flag: 'parl_maze' }), text: 'They let you walk into the labyrinth. It takes you eight days to walk out.' },
        { label: 'Pretend to accept', check: { stat: 'charm', diff: 58 }, fx: next('sg2_parl_3', { flag: 'parl_inside' }), text: 'You bow. They believe you. For now.', fail: { fx: next('sg2_parl_3', { flag: 'parl_maze', body: -10 }), text: 'The eldest smiles. They always know.' } },
      ],
    }),
    beat(S.parl, 3, {
      id: 'sg2_parl_3', title: 'The Parliament', scene: 'night', art: 'villain', sfx: 'SHNK', caption: 'That night.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'Their assassin has come for you. You know the walk.',
      villain: () => ({ style: 'assassin', name: 'the Talon', power: 72, origin: 'the Parliament’s knife', gimmick: 'two hundred years of practice' }),
      text: 'The Parliament’s assassin, the Talon, comes through your window at 3 a.m. You know the walk. You know the way they hold their shoulders. When the mask comes off, it’s {rel}, your {kin}.',
      choices: [
        { label: 'Fight them anyway', game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_parl_4', { addRival: true, rival: 'jailed', encounter: 1, bond: -30, flag: 'parl_fought' }), text: 'You win. You don’t feel like it.', fail: { fx: next('sg2_parl_4', { addRival: true, injury: 'major', bond: -20 }), text: 'They were trained for two hundred years. You weren’t.' } },
        { label: '“Did you kill them?”', check: { stat: 'charm', diff: 52 }, fx: next('sg2_parl_4', { addRival: true, rival: 'reformed', bond: 20, flag: 'parl_truth', log: 'Learned their {kin} was the Parliament’s assassin, and had refused to kill their parents.', w: 7 }), text: '“They ordered me to. I refused. Someone else did it, and I’ve been protecting you from them ever since.” {rel} puts the knife down.', fail: { fx: next('sg2_parl_4', { addRival: true, injury: 'minor', bond: -10 }), text: '{rel} can’t answer. They leave the way they came.' } },
      ],
    }),
    beat(S.parl, 4, {
      id: 'sg2_parl_4', title: 'The Parliament', scene: 'red', art: 'crowd', sfx: 'FWOOSH', caption: 'Under the courthouse, one last time.', cover: 'THE PARLIAMENT FALLS?',
      teaser: 'The eldest is waiting at the round table. They always knew you’d come back.',
      text: 'The round table. The eldest pours two glasses of wine. “Your parents made the same speech you’re about to make. Look where it got them.”',
      choices: [
        { label: 'Burn it all down', fx: { gov: 12, city: 10, cash: -30, trait: { mercy: -4 }, seed: { id: 'parl_return', min: 6, max: 10 }, log: 'Brought down the Parliament that ruled {city} for two hundred years.', w: 8 }, text: 'You drag every file into the light. Forty families lose everything. One of them had your parents killed. You make sure the jury knows which.' },
        { label: 'Take the eldest’s seat and change it from inside', fx: { gov: 10, cash: 40, trait: { honesty: -15 }, flag: 'parl_member', log: 'Took control of the secret Parliament.', w: 7 }, text: 'You put on the eldest’s mask. The city is quietly better run. You are quietly worse.' },
        { label: 'Expose them on live television', check: { stat: 'charm', diff: 56 }, fx: { media: 15, gov: -6, exposure: 15, log: 'Exposed the Parliament on live television.', w: 7 }, text: 'Two hundred years of secrets, in forty minutes, on every channel.', fail: { fx: { media: -8, exposure: 20 }, text: 'Their lawyers get an injunction by the second commercial break.' } },
      ],
    }),
    { id: 'cb_parl_return', seed: 'parl_return', title: 'The Owls Remember', scene: 'night', art: 'city', sfx: '…', tags: ['mystery'],
      text: 'A porcelain owl mask on your pillow, and a note in old-fashioned handwriting: “Two hundred years is a long time. We are patient.”',
      choices: [
        { label: 'Find who left it', check: { stat: 'wits', diff: 58 }, fx: { gov: 6, wits: 2 }, text: 'The last of the old families, a grandchild who inherited a grudge. You make sure it ends with them.', fail: { fx: { burnout: 10, exposure: 6 }, text: 'Nobody. It was just there.' } },
        { label: 'Put the mask on the shelf, next to your parents’ picture', fx: { burnout: -4 }, text: 'Let them watch.' },
      ] },

    // ============================================================ MUTANT — GOD LOVES (after God Loves, Man Kills)
    beat(S.god, 1, {
      id: 'sg2_god_1', minIssue: 5, title: 'God Loves', scene: 'paper', art: 'press', sfx: '…', cover: 'THE CRUSADE',
      omen: 'A televangelist named Reverend Aldous Crane just bought an hour of prime time on every channel. The topic: “The Mutant Question.”',
      caption: '{district}. Morning.',
      text: 'Two kids with powers were found dead in a schoolyard in {district}, and someone had painted GOD MADE MAN on the wall above them. On television, Reverend Crane condemns the violence, then spends forty minutes explaining why people born like you aren’t really human.',
      choices: [
        { label: 'Hunt the killers', check: { stat: 'wits', diff: 55 }, fx: next('sg2_god_2', { flag: 'god_killers', win: 1, gov: 4 }), text: 'Men in matching crosses. They call themselves the Purifiers. They work for Crane, and they aren’t even ashamed.', fail: { fx: next('sg2_god_2', { burnout: 8 }), text: 'The trail goes cold at a church parking lot.' } },
        { label: 'Debate Crane on live television', check: { stat: 'charm', diff: 60 }, fx: next('sg2_god_2', { media: 10, city: 6, flag: 'god_debate' }), text: 'You don’t win the argument. Nobody wins arguments. But millions of people saw a mutant be kinder than a preacher.', fail: { fx: next('sg2_god_2', { media: -8 }), text: 'Crane is very, very good at this.' } },
        { label: 'Protect every kid with powers in the city', fx: next('sg2_god_2', { saves: 20, burnout: 10, trait: { mercy: 8 } }), text: 'You sleep in shifts outside a school for a week.' },
      ],
    }),
    beat(S.god, 2, {
      id: 'sg2_god_2', title: 'God Loves', scene: 'night', art: 'hero', sfx: 'CLANK', caption: 'You wake up strapped to a chair.',
      teaser: 'Crane’s crusaders have a list. Your real name is on it.',
      text: 'The Purifiers take you in your civilian clothes, and you wake up strapped to a chair beside a terrified eleven-year-old who can amplify other people’s powers. Crane wants to wire the child into a machine at his rally tomorrow and use them to kill every person born with powers on the eastern seaboard at once.',
      choices: [
        { label: 'Break the straps', check: { stat: 'power', diff: 58 }, fx: next('sg2_god_3', { win: 1, flag: 'god_free' }), text: 'You get out. The child is already gone.', fail: { fx: next('sg2_god_3', { injury: 'minor' }), text: 'The straps hold. They were built for people like you.' } },
        { label: 'Talk to the child', check: { stat: 'charm', diff: 45 }, fx: next('sg2_god_3', { flag: 'god_child', trait: { mercy: 6 } }), text: 'Their name is Wren. They tell you something nobody else knows: Crane’s own son was born with powers, and Crane had him killed.', fail: { fx: next('sg2_god_3', {}), text: 'Wren is too scared to talk.' } },
      ],
    }),
    beat(S.god, 3, {
      id: 'sg2_god_3', title: 'God Loves', scene: 'yellow', art: 'crowd', sfx: 'HALLELUJAH', caption: 'The rally. Twenty thousand people.', tags: ['crowd'], needs: ['newVillain'],
      teaser: 'Twenty thousand people, one machine, and a child wired into it.',
      villain: () => ({ style: 'zealot', name: 'Reverend Crane', power: 50, origin: 'a preacher who thinks you’re a sin', gimmick: 'twenty thousand believers' }),
      text: 'The stadium is full. Crane is at the pulpit, the machine hums, Wren is wired in and crying, and every camera in the country is live.',
      choices: [
        { label: 'Tear the machine apart', game: 'fight', check: { stat: 'power', diff: 55 }, fx: next('sg2_god_4', { addRival: true, rival: 'jailed', saves: 10000, win: 1, city: 8 }), text: 'The Purifiers come at you in waves. You get to the machine. Wren gets out.', fail: { fx: next('sg2_god_4', { addRival: true, casualties: 12, injury: 'major', saves: 8000 }), text: 'The machine pulses once before it breaks. Twelve people with powers, all over the coast, die in their sleep.' } },
        { label: 'Tell the crowd about Crane’s son', when: (run) => run.flags.god_child, check: { stat: 'charm', diff: 50 }, fx: next('sg2_god_4', { addRival: true, rival: 'jailed', saves: 10000, media: 15, city: 10, cover: 'THE PREACHER’S SECRET', log: 'Exposed Reverend Crane’s secret in front of twenty thousand people.', w: 7 }), text: 'Twenty thousand people go silent. Crane can’t deny it. The crowd walks out on him, one row at a time.', fail: { fx: next('sg2_god_4', { addRival: true, media: -6, injury: 'minor' }), text: 'They drag you off the stage before you finish.' } },
        { label: 'Ask the crowd to look at you', check: { stat: 'charm', diff: 62 }, fx: next('sg2_god_4', { addRival: true, city: 12, media: 10, saves: 10000, trait: { mercy: 10 } }), text: '“Do I look like a monster?” A little girl in the front row says no. Then a lot of people do.', fail: { fx: next('sg2_god_4', { addRival: true, city: -6, injury: 'minor' }), text: 'Someone throws the first bottle.' } },
      ],
    }),
    beat(S.god, 4, {
      id: 'sg2_god_4', title: 'God Loves', scene: 'cyan', art: 'home', sfx: '…', caption: 'After.',
      teaser: 'Wren has nowhere to go.',
      text: 'Crane is in custody, calling you a devil to anyone who will listen. Wren, the child from the machine, is sitting on the curb outside the stadium in your jacket. Wren has nowhere to go.',
      choices: [
        { label: 'Take Wren in as your student', when: (run, q) => !q.has('sidekick'), fx: { addRel: { role: 'sidekick', name: 'Wren Adair', alias: 'Amp' }, trait: { team: 8 }, burnout: -8, log: 'Took in the child from Crane’s machine.', w: 6 }, text: 'Wren picks the name Amp. It’s a terrible name. You keep it.' },
        { label: 'Find Wren a school for kids like them', fx: { city: 6, gov: 4, burnout: -6, seed: { id: 'wren_grown', min: 7, max: 10 } }, text: 'A good school, far from here. Wren writes every week.' },
      ],
    }),
    { id: 'cb_wren_grown', seed: 'wren_grown', title: 'Graduation Day', scene: 'yellow', art: 'crowd', sfx: 'HOORAY',
      text: 'Wren, the child from Crane’s machine, graduates today, and gives the commencement speech. It’s about you.',
      choices: [
        { label: 'Sit in the back and listen', fx: { burnout: -18, city: 4 }, text: '“Somebody told me once to look at them. So I did. Look at us.”' },
      ] },

    // ============================================================ RELIC — THE BARGAIN (after Faust and every demon bargain)
    beat(S.deal, 1, {
      id: 'sg2_deal_1', minIssue: 5, needs: ['loved'], title: 'The Bargain', scene: 'red', art: 'fire', sfx: 'FWOOOSH', tags: ['fire', 'rescue'], cover: 'A DEAL WITH THE DEVIL',
      omen: 'The amulet has started whispering during the day. It keeps repeating a date.',
      caption: 'The date the amulet whispered.',
      text: 'It’s today. A fire is tearing through the tenements of {district} faster than any fire should, and for the first time the amulet speaks clearly: “I can put it out. All of it. For one small price, to be named later.”',
      choices: [
        { label: 'Take the deal', fx: next('sg2_deal_2', { saves: 300, city: 8, flag: 'deal_made' }), text: 'The fire goes out all at once, like someone blew out a candle. Three hundred people walk out of the smoke. The amulet is warm against your chest.' },
        { label: 'Fight the fire without it', check: { stat: 'power', diff: 55 }, fx: next('sg2_deal_2', { saves: 180, city: 6, burnout: 10 }), text: 'You carry people out until your arms stop working.', fail: { fx: next('sg2_deal_2', { saves: 100, casualties: 20, burnout: 15 }), text: 'Twenty people don’t come out. The amulet says nothing. It doesn’t have to.' } },
        { label: 'Ask what it is, first', check: { stat: 'wits', diff: 52 }, fx: next('sg2_deal_2', { flag: 'deal_name', saves: 150, burnout: 8 }), text: 'You catch a glimpse of a name in the heat shimmer: ASMODEL. Then you get to work the hard way.', fail: { fx: next('sg2_deal_2', { saves: 120, casualties: 10 }), text: 'It laughs, and the fire laughs with it.' } },
      ],
    }),
    beat(S.deal, 2, {
      id: 'sg2_deal_2', title: 'The Bargain', scene: 'night', art: 'home', sfx: '…', caption: 'Nine days later.',
      teaser: 'The price comes due.',
      text: (run) => (run.flags.deal_made ? 'Nine days later, the amulet names its price. It wants {rel}.' : 'The amulet is angry. Every night it shows you what the fire could have done, and then what it will do to {rel}.'),
      choices: [
        { label: 'Refuse', fx: next('sg2_deal_3', { burnout: 12, flag: 'deal_refuse' }), text: '“Then I will take them anyway.”' },
        { label: 'Offer yourself instead', fx: next('sg2_deal_3', { flag: 'deal_self', bond: 10 }), text: 'The amulet goes quiet for a long moment. “Interesting.”' },
        { label: 'Learn its true name', when: (run) => !run.flags.deal_name, check: { stat: 'wits', diff: 58 }, fx: next('sg2_deal_3', { flag: 'deal_name' }), text: 'Three nights in the rare books library. The demon’s name is Asmodel, and it wasn’t always a demon.', fail: { fx: next('sg2_deal_3', { burnout: 10 }), text: 'Every book on it has been burned.' } },
      ],
    }),
    beat(S.deal, 3, {
      id: 'sg2_deal_3', title: 'The Bargain', scene: 'purple', art: 'villain', sfx: 'KRRRRAKK', caption: 'Midnight.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'The amulet opens.',
      villain: () => ({ style: 'mystic', name: 'Asmodel the Bound', power: 82, origin: 'the thing inside your amulet', gimmick: 'every bargain ever made with it' }),
      text: 'The amulet cracks open. What comes out is tall, burning and very old, and {rel} is floating in the air above it, asleep. “The bargain,” says Asmodel. “Or the fight. I have not had a fight in four hundred years.”',
      choices: [
        { label: 'Fight it', game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_deal_4', { addRival: true, rival: 'jailed', bond: 10, win: 1 }), text: 'You drive it back into the amulet. {rel} falls, and you catch them.', fail: { fx: next('sg2_deal_4', { addRival: true, injury: 'severe', bond: -10, rivalGrudge: 20 }), text: 'It lets {rel} go only because it’s bored of you.' } },
        { label: 'Speak its true name', when: (run) => run.flags.deal_name, fx: next('sg2_deal_4', { addRival: true, rival: 'reformed', bond: 15, trait: { mercy: 12 }, log: 'Freed the demon in the amulet by speaking its true name.', w: 7 }), text: 'At its name, the demon becomes a tired old knight in rusted armor, who made the first bargain four hundred years ago and has been trapped by it ever since. “Thank you,” he says, and turns to dust.' },
        { label: 'Trade places with {rel}', when: (run) => run.flags.deal_self, fx: next('sg2_deal_4', { addRival: true, power: -15, bond: 25, trait: { mercy: 15 }, log: 'Gave up most of their power to save {rel} from a demon.', w: 7 }), text: 'Asmodel takes the power it gave you, all of it, and lets {rel} go.' },
      ],
    }),
    beat(S.deal, 4, {
      id: 'sg2_deal_4', title: 'The Bargain', scene: 'yellow', art: 'home', sfx: '…', caption: 'Dawn.',
      teaser: 'The amulet is cracked down the middle. It is still warm.',
      text: 'Dawn. The amulet lies on the kitchen floor, cracked down the middle, still warm. {rel} is asleep on the couch.',
      choices: [
        { label: 'Bury it at a crossroads', fx: { burnout: -10, trait: { honesty: 4 } }, text: 'You don’t tell anyone where.' },
        { label: 'Keep it. It still has power.', fx: { power: 4, burnout: 8, seed: { id: 'amulet_whisper', min: 6, max: 10 } }, text: 'It whispers less now. It hasn’t stopped.' },
      ],
    }),
    { id: 'cb_amulet_whisper', seed: 'amulet_whisper', title: 'It Whispers Again', scene: 'purple', art: 'home', sfx: 'shhhh',
      text: 'The cracked amulet has started whispering again, one new word every night. Tonight’s word is your name.',
      choices: [
        { label: 'Throw it into the sea', fx: { power: -3, burnout: -12 }, text: 'You fly out past the shipping lanes and let go.' },
        { label: 'Listen', check: { stat: 'wits', diff: 55 }, fx: { wits: 3, power: 3 }, text: 'It’s teaching you something. Something old, and useful.', fail: { fx: { burnout: 15 }, text: 'You don’t sleep for a week.' } },
      ] },

    // ============================================================ MILITARY — PROJECT LONGBOW (after Weapon X and the Winter Soldier)
    beat(S.bow, 1, {
      id: 'sg2_bow_1', minIssue: 5, title: 'Project Longbow', scene: 'night', art: 'home', sfx: '…', cover: 'WHAT DID YOU DO?',
      omen: 'A retired general from Project LONGBOW died in a car crash. The second one this month.',
      caption: 'You wake up. Eleven hours are missing.',
      text: 'You wake up in your own bed with blood on your knuckles and eleven hours missing. On the news: the senator who wanted to shut Project LONGBOW down was found dead. The security footage shows someone with your build.',
      choices: [
        { label: 'Turn yourself in', fx: next('sg2_bow_2', { gov: 8, trait: { honesty: 10 }, burnout: 8 }), text: 'The FBI takes your statement. An hour later, somebody with a colonel’s eagle on their collar makes the whole thing go away. That scares you more than the arrest did.' },
        { label: 'Find out what happened', check: { stat: 'wits', diff: 55 }, fx: next('sg2_bow_2', { flag: 'bow_code', wits: 2 }), text: 'A voicemail on your phone from a number that doesn’t exist, with a single word on it. Hearing it again makes your hands go numb.', fail: { fx: next('sg2_bow_2', { burnout: 8 }), text: 'Nothing. Eleven hours, gone.' } },
      ],
    }),
    beat(S.bow, 2, {
      id: 'sg2_bow_2', title: 'Project Longbow', scene: 'paper', art: 'press', sfx: 'CLICK', caption: 'A motel off the interstate.',
      teaser: 'Somebody still has the code word. And they’ve been using it.',
      text: 'LONGBOW built a trigger into you: a code word that turns you into a weapon for eleven hours. Colonel Rusk, your old handler, has been using it. And you aren’t the only one. There are three other subjects, and one of them is {civ}, who bunked next to you in training.',
      choices: [
        { label: 'Find {civ} first', check: { stat: 'wits', diff: 52 }, fx: next('sg2_bow_3', { flag: 'bow_ally' }), text: '{civ} is living as a short-order cook in Tucson and hasn’t slept a full night in six years. “I thought I was the only one,” they say.', fail: { fx: next('sg2_bow_3', {}), text: '{civ} has already been activated.' } },
        { label: 'Break the trigger', when: (run, q) => q.has('mentor') || run.hq.lab > 0, fx: next('sg2_bow_3', { flag: 'bow_immune', burnout: 10 }), text: 'Three nights in the lab, hearing the word over and over, until it’s just a word.' },
        { label: 'Go straight for Rusk', fx: next('sg2_bow_3', { burnout: 6 }), text: 'No plan. Just anger and a map.' },
      ],
    }),
    beat(S.bow, 3, {
      id: 'sg2_bow_3', title: 'Project Longbow', scene: 'red', art: 'villain', sfx: 'BZZZT', caption: 'A black site in the desert.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'Rusk is holding a microphone.',
      villain: () => ({ style: 'mastermind', name: 'Colonel Rusk', power: 58, origin: 'your old handler from Project LONGBOW', gimmick: 'a code word that owns you' }),
      text: 'Rusk’s black site in the desert. Rusk is holding a microphone, calm as a dentist. “LONGBOW. Stand down.” Your legs start to buckle.',
      choices: [
        { label: 'Hit Rusk before the word is finished', game: 'fight', check: { stat: 'power', diff: 'rival', mod: 8 }, fx: next('sg2_bow_4', { addRival: true, rival: 'jailed', win: 1, gov: 6 }), text: 'Half the word. That’s all Rusk gets out.', fail: { fx: next('sg2_bow_4', { addRival: true, injury: 'major', flag: 'bow_lost' }), text: 'You lose eleven more hours. You wake up in the sand. Rusk is gone.' } },
        { label: 'Hear the word, and stay yourself', when: (run) => run.flags.bow_immune, fx: next('sg2_bow_4', { addRival: true, rival: 'jailed', win: 1, trait: { mercy: 6 }, log: 'Broke the LONGBOW conditioning.', w: 6 }), text: 'It’s just a word. You take the microphone out of Rusk’s hand.' },
        { label: 'Let {civ} settle it', when: (run) => run.flags.bow_ally, fx: next('sg2_bow_4', { addRival: true, rival: 'dead', trait: { mercy: -14 } }), text: 'You don’t stop them. You don’t help, either.' },
      ],
    }),
    beat(S.bow, 4, {
      id: 'sg2_bow_4', title: 'Project Longbow', scene: 'paper', art: 'press', sfx: '…', caption: 'The files.',
      teaser: 'Every mission they ever made you do. Including the ones you don’t remember.',
      text: 'LONGBOW is finished. The files are on the table in front of you: every mission they ever sent you on, including the ones you don’t remember.',
      choices: [
        { label: 'Read all of them', fx: { burnout: 18, trait: { honesty: 12 }, wits: 2, log: 'Read every file Project LONGBOW kept on them.', w: 5 }, text: 'Some of it you did. Some of it you would never have done. You write letters to eleven families.' },
        { label: 'Burn them', fx: { burnout: -10, trait: { honesty: -8 } }, text: 'Some things you don’t need to know.' },
        { label: 'Give them to Congress', fx: { gov: -10, media: 12, exposure: 10, seed: { id: 'bow_hearings', min: 4, max: 8 } }, text: 'The hearings start in a month. You’re the first witness.' },
      ],
    }),
    { id: 'cb_bow_hearings', seed: 'bow_hearings', title: 'The Hearings', scene: 'paper', art: 'press', sfx: 'BANG',
      text: 'The Senate hearings on Project LONGBOW. A senator asks you, under oath, whether you are still a weapon.',
      choices: [
        { label: '“I’m a person. They tried to make me something else.”', check: { stat: 'charm', diff: 52 }, fx: { city: 10, gov: 8, media: 8 }, text: 'The room is silent. Then someone in the gallery starts clapping.', fail: { fx: { gov: -6, media: -4 }, text: 'The senator isn’t convinced. Neither is the country.' } },
        { label: '“Yes. That’s why I’m careful.”', fx: { gov: 6, trait: { honesty: 8 } }, text: 'It’s the most honest thing anyone says all week.' },
      ] },

    // ============================================================ LEGACY — THE FIRST ONE (after the golden-age legacy stories)
    beat(S.first, 1, {
      id: 'sg2_first_1', minIssue: 5, title: 'The First One', scene: 'yellow', art: 'hero', sfx: 'TAP TAP', cover: 'SHE’S ALIVE?!',
      omen: 'Someone left flowers on your aunt’s grave. The cemetery says the grave is empty.',
      caption: 'Your roof.',
      text: 'Your aunt is standing on your roof in the original costume, twenty years older than the day of her funeral. “I had to die,” she says. “Something was hunting me, and the only way to stop it was to end the line. Then you picked up the cape.”',
      choices: [
        { label: 'Hug her', fx: next('sg2_first_2', { burnout: -12 }), text: 'She smells exactly the same. Pipe tobacco and gun oil.' },
        { label: 'Demand the truth', fx: next('sg2_first_2', { trait: { honesty: 6 } }), text: '“You let me grieve for years.” “I let you live for years.”' },
        { label: 'Make sure it’s really her', check: { stat: 'wits', diff: 50 }, fx: next('sg2_first_2', { wits: 1 }), text: 'She knows the name of the dog you had when you were six. She also knows you cried at her funeral. She was there, in the back.', fail: { fx: next('sg2_first_2', { burnout: 4 }), text: 'You can’t tell. That’s the worst part.' } },
      ],
    }),
    beat(S.first, 2, {
      id: 'sg2_first_2', title: 'The First One', scene: 'night', art: 'city', sfx: '…', caption: 'That night.',
      teaser: 'The thing that hunted her. And why it waited for you.',
      text: 'The Revenant was her nemesis: a killer who can’t die, and won’t stop until everyone who ever wore the mantle is dead. It has been waiting twenty years for someone to wear it again. Tonight, it found you.',
      choices: [
        { label: 'Train with her, like the old days', fx: next('sg2_first_3', { power: 3, flag: 'first_team', burnout: 4 }), text: 'She’s slower, and smarter, and she still hits harder than you.' },
        { label: 'Hide her somewhere safe', fx: next('sg2_first_3', { cash: -10, flag: 'first_hidden' }), text: 'A cabin upstate. She hates it immediately.' },
        { label: 'Use her as bait', fx: next('sg2_first_3', { trait: { mercy: -10 }, flag: 'first_bait' }), text: 'She agrees before you finish asking. That’s how you know you’re related.' },
      ],
    }),
    beat(S.first, 3, {
      id: 'sg2_first_3', title: 'The First One', scene: 'purple', art: 'villain', sfx: 'THOOM', caption: 'The anniversary of her funeral.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'It comes on the anniversary of her funeral.',
      villain: () => ({ style: 'monster', name: 'the Revenant', power: 80, origin: 'the thing that hunts the mantle', gimmick: 'it cannot die' }),
      text: 'It comes on the anniversary of her funeral, just like she said it would: a shape made of old grave dirt and older hate. It says your name, and then it says hers.',
      choices: [
        { label: 'Fight it together', when: (run) => run.flags.first_team, game: 'fight', check: { stat: 'power', diff: 'rival', mod: -10 }, fx: next('sg2_first_4', { addRival: true, rival: 'jailed', win: 1, city: 8, log: 'Fought the Revenant beside the hero who came before them.', w: 6 }), text: 'Two generations, one fight. You pin it; she seals it in a lead coffin she’s been saving for twenty years.', fail: { fx: next('sg2_first_4', { addRival: true, injury: 'major', rivalGrudge: 15 }), text: 'It breaks her arm and walks away laughing.' } },
        { label: 'Fight it alone', game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_first_4', { addRival: true, rival: 'jailed', win: 1, city: 6 }), text: 'You bury it under nine tons of granite. It will take it a century to dig out.', fail: { fx: next('sg2_first_4', { addRival: true, injury: 'severe', rivalGrudge: 15 }), text: 'It can’t die. You can.' } },
        { label: 'Trap it where she couldn’t', check: { stat: 'wits', diff: 'rival' }, fx: next('sg2_first_4', { addRival: true, rival: 'jailed', wits: 2 }), text: 'An old bank vault, poured full of concrete. She laughs so hard she has to sit down.', fail: { fx: next('sg2_first_4', { addRival: true, injury: 'major' }), text: 'It’s smarter than it looks.' } },
      ],
    }),
    beat(S.first, 4, {
      id: 'sg2_first_4', title: 'The First One', scene: 'yellow', art: 'hero', sfx: '…', caption: 'The morning after.',
      teaser: 'She holds out the old costume.',
      text: 'Your aunt holds out the original costume, patched and faded. “It’s yours. It always was. Or,” and she smiles for the first time in twenty years, “we could share.”',
      choices: [
        { label: 'Share the mantle', when: (run, q) => !q.has('mentor'), fx: { addRel: { role: 'mentor', name: 'Vera Marlow', alias: 'the First' }, power: 2, wits: 2, burnout: -10, log: 'Shared the mantle with the hero who came before them.', w: 6 }, text: 'She takes Tuesdays and Thursdays. Crime drops forty percent on Tuesdays and Thursdays.' },
        { label: 'Send her somewhere warm to retire', fx: { burnout: -12, bondAll: 4 }, text: 'Florida. She sends you postcards of villains she’s spotted at the beach.' },
        { label: 'Give it back to her, and walk away', fx: { retire: 'handed the mantle back to the hero who came before them' }, text: 'It was hers first. You go home and sleep for two days.' },
      ],
    }),

    // ============================================================ COSMIC — THE FOURTH SEAT (after the Fantastic Four and the crew who didn't come back)
    beat(S.voss, 1, {
      id: 'sg2_voss_1', minIssue: 5, title: 'The Fourth Seat', scene: 'purple', art: 'hero', sfx: 'HUMMMM', cover: 'BACK FROM THE STORM!',
      omen: 'NASA picked up a signal from the wreck of your old shuttle. It is saying a name. Yours.',
      caption: '{place}.',
      text: 'Three of the crew died in the radiation storm. That’s what the report says. Tonight, one of them, Commander Ilya Voss, is standing in {place} in armor that glows with the same light you do. “You made the call to cut my tether,” Voss says. “Remember?”',
      choices: [
        { label: '“I remember. I’m sorry.”', fx: next('sg2_voss_2', { trait: { honesty: 10 }, burnout: 10 }), text: 'Voss’s face doesn’t change. “Sorry,” Voss repeats, like it’s a word in a foreign language.' },
        { label: '“There was nothing I could do.”', fx: next('sg2_voss_2', { flag: 'voss_denied' }), text: '“There’s always something,” says Voss. “I had eleven years out there to think of what.”' },
      ],
    }),
    beat(S.voss, 2, {
      id: 'sg2_voss_2', title: 'The Fourth Seat', scene: 'night', art: 'city', sfx: '…', caption: 'The next morning.',
      teaser: 'Voss didn’t come back alone.',
      text: 'Voss has been out there for eleven years, fused with the storm itself, and it made Voss a god with a grudge. Voss wants two things: for the world to know you cut the tether, and to take the storm’s power back, out of your body, whatever that does to you.',
      choices: [
        { label: 'Tell the world yourself, first', fx: next('sg2_voss_3', { media: -8, trait: { honesty: 14 }, city: 4, flag: 'voss_told' }), text: 'You tell the whole story on live television. Some people will never forgive you. Voss watches it, too.' },
        { label: 'Visit Voss’s family', fx: next('sg2_voss_3', { burnout: 12, flag: 'voss_family' }), text: 'Voss’s kid is grown now. They have their parent’s eyes and a picture of the whole crew on the mantel, you included.' },
        { label: 'Study the storm energy', check: { stat: 'wits', diff: 56 }, fx: next('sg2_voss_3', { flag: 'voss_weak', wits: 2 }), text: 'The storm in Voss is burning Voss up from the inside. Voss doesn’t have long, either way.', fail: { fx: next('sg2_voss_3', { burnout: 6 }), text: 'It’s beyond anything on Earth.' } },
      ],
    }),
    beat(S.voss, 3, {
      id: 'sg2_voss_3', title: 'The Fourth Seat', scene: 'red', art: 'villain', sfx: 'KRAKATHOOM', caption: 'The launch site.', tags: ['fight'], needs: ['newVillain'],
      teaser: 'The launch site where it all started.',
      villain: () => ({ style: 'elemental', name: 'Commander Voss', power: 84, origin: 'the crewmate you left in the storm', gimmick: 'the storm itself' }),
      text: (run) => 'The launch pad where it all started. Voss is burning bright enough to see from the moon. ' + (run.flags.voss_family ? 'Voss’s kid is in the crowd behind the fence, watching.' : 'The crowd behind the fence is very quiet.'),
      choices: [
        { label: 'Fight Voss', game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_voss_4', { addRival: true, rival: 'jailed', win: 1, saves: 500 }), text: 'You pull the storm out of Voss and into the ground. Voss lives, small and human and furious.', fail: { fx: next('sg2_voss_4', { addRival: true, injury: 'severe', power: -6, rivalGrudge: 20 }), text: 'Voss takes a piece of the storm back out of you. It feels like losing a limb.' } },
        { label: 'Give the power back to Voss', fx: next('sg2_voss_4', { addRival: true, rival: 'reformed', power: -14, trait: { mercy: 15 }, log: 'Gave the storm’s power back to the crewmate they left behind.', w: 8 }), text: 'You let it go. All of it, flowing back into Voss. For a moment you’re just a person again. Then Voss catches you as you fall.' },
        { label: 'Cut the tether again', when: (run) => run.flags.voss_weak, fx: next('sg2_voss_4', { addRival: true, rival: 'dead', trait: { mercy: -20 }, burnout: 15 }), text: 'You know exactly where to hit. Voss burns out like a match. The second time is easier. That’s the worst part.' },
      ],
    }),
    beat(S.voss, 4, {
      id: 'sg2_voss_4', title: 'The Fourth Seat', scene: 'paper', art: 'home', sfx: '…', caption: 'The memorial.',
      teaser: 'Three names on a memorial. Maybe it should be four.',
      text: 'The shuttle memorial has three names on it. The engraver asks if there should be a fourth.',
      choices: [
        { label: 'Add Voss’s name', fx: { burnout: -12, trait: { mercy: 6 } }, text: 'Four names. You bring flowers every year, for all of them.' },
        { label: 'Add your own name', fx: { burnout: -6, trait: { honesty: 8 }, log: 'Put their own name on the memorial for the crew they lost.', w: 5 }, text: 'The person who went up in that shuttle didn’t come back either.' },
      ],
    }),

    // ============================================================ TIME — THE CORRECTION (after the time-police stories)
    beat(S.corr, 1, {
      id: 'sg2_corr_1', minIssue: 5, title: 'The Correction', scene: 'cyan', art: 'hero', sfx: 'TICK. TICK.', cover: 'ERROR DETECTED',
      omen: 'Every clock in {city} stopped at 3:17 a.m. last night. Every single one.',
      caption: '3:17 a.m.',
      text: 'Three agents in grey coats appear in your apartment without opening the door. “Unauthorized temporal displacement. You are an error in the timeline, and you will be corrected.” The one in charge has your eyes.',
      choices: [
        { label: 'Run', game: 'chase', check: { stat: 'wits', diff: 52 }, fx: next('sg2_corr_2', { flag: 'corr_ran' }), text: 'You lose them in the subway, for about four minutes. Time agents are very punctual.', fail: { fx: next('sg2_corr_2', { injury: 'minor' }), text: 'They were waiting at the exit. Of course they were.' } },
        { label: '“Who are you?”', check: { stat: 'charm', diff: 50 }, fx: next('sg2_corr_2', { flag: 'corr_talk' }), text: 'The one with your eyes hesitates. That’s all you need to know it’s personal.', fail: { fx: next('sg2_corr_2', {}), text: '“Irrelevant.”' } },
      ],
    }),
    beat(S.corr, 2, {
      id: 'sg2_corr_2', title: 'The Correction', scene: 'purple', art: 'hero', sfx: '…', caption: 'A rooftop that keeps flickering.',
      teaser: 'The agent with your eyes is your descendant. Not born yet. Maybe never.',
      text: 'The agent with your eyes is named Rook, and Rook is your great-great-grandchild. In Rook’s timeline, the world was a paradise, and you erased it the day you arrived here and saved one child who was supposed to die. That child grew up to start a war.',
      choices: [
        { label: 'Ask to see the child', fx: next('sg2_corr_3', { flag: 'corr_child', burnout: 8 }), text: 'The child is eleven now, doing homework at a kitchen table in {district}. They wave at you through the window.' },
        { label: 'Refuse to be corrected', fx: next('sg2_corr_3', { trait: { spotlight: 6 } }), text: '“Your paradise doesn’t get to cost a kid their life.” Rook doesn’t argue. Rook just checks their watch.' },
        { label: 'Find a third way', check: { stat: 'wits', diff: 58 }, fx: next('sg2_corr_3', { flag: 'corr_fix', wits: 2 }), text: 'If you become a fixed point, a person the timeline has to route around, nothing gets erased. It will hurt. A lot.', fail: { fx: next('sg2_corr_3', { burnout: 8 }), text: 'The math is beyond you, even from the future.' } },
      ],
    }),
    beat(S.corr, 3, {
      id: 'sg2_corr_3', title: 'The Correction', scene: 'red', art: 'city', sfx: 'BZZZT', caption: 'The city begins to flicker.', tags: ['fight'],
      teaser: 'The Correction begins.',
      text: 'The Correction begins. Streets rewrite themselves. People blink out mid-sentence and come back as strangers. Rook is standing in the middle of it with a device that looks like an hourglass made of glass knives.',
      choices: [
        { label: 'Become a fixed point', when: (run) => run.flags.corr_fix, fx: next('sg2_corr_4', { body: -40, burnout: 10, flag: 'corr_fixed', log: 'Made themself a fixed point in time.', w: 7 }), text: 'Every version of you, in every possible timeline, all at once. It feels like being struck by lightning for a year. When it stops, the city is solid again, and so are you.' },
        { label: 'Fight the agents', game: 'fight', check: { stat: 'power', diff: 60 }, fx: next('sg2_corr_4', { win: 1, city: 6 }), text: 'You smash the hourglass. The city snaps back like a rubber band.', fail: { fx: next('sg2_corr_4', { injury: 'major', casualties: 30 }), text: 'Thirty people blink out and don’t come back.' } },
        { label: 'Let them correct you', fx: { end: { fate: 'vanished', cause: 'was corrected out of the timeline, and remembered by no one but their descendant' } }, text: 'You feel yourself becoming a rumor, then a story, then nothing. Rook is the only one who cries.' },
      ],
    }),
    beat(S.corr, 4, {
      id: 'sg2_corr_4', title: 'The Correction', scene: 'yellow', art: 'hero', sfx: '…', caption: 'After.',
      teaser: 'Rook has one more thing to say before they go home.',
      text: 'Rook is going home, to whatever future is left. At the edge of the portal they turn around. “For what it’s worth, the history books are wrong about you.”',
      choices: [
        { label: '“Wrong how?”', fx: { burnout: -12, charm: 2 }, text: '“You were kinder than they say.” Then Rook is gone.' },
        { label: '“Tell them I stayed.”', fx: { burnout: -8, city: 4 }, text: 'Rook smiles. “They know.”' },
      ],
    }),

    // ============================================================ REFORMED — THE SECOND-CHANCE GANG (after the Thunderbolts)
    beat(S.gang, 1, {
      id: 'sg2_gang_1', minIssue: 5, title: 'The Second-Chance Gang', scene: 'magenta', art: 'crowd', sfx: 'TA-DA!', cover: 'NEW HEROES?!',
      omen: 'A new team of heroes is debuting next week. Nobody has ever heard of any of them.',
      caption: 'The debut.',
      text: 'The Paragons are {city}’s newest heroes, shining and perfect, and you know every one of them. They’re your old crew from the Nightshade days, in new costumes. Their leader, Baron Blackwood, your old partner in crime, winks at you from the stage. “Join us. You showed us how it’s done.”',
      choices: [
        { label: 'Join them', fx: next('sg2_gang_2', { flag: 'gang_join', media: 6 }), text: 'The team photo runs on every front page. You’re in the middle.' },
        { label: 'Warn the city', fx: next('sg2_gang_2', { trait: { honesty: 10 }, media: -6 }), text: 'Nobody believes the former supervillain warning them about former supervillains.' },
        { label: 'Watch them quietly', check: { stat: 'wits', diff: 50 }, fx: next('sg2_gang_2', { flag: 'gang_watch' }), text: 'Blackwood has been buying warehouse space near the Federal Reserve.', fail: { fx: next('sg2_gang_2', {}), text: 'They’re too good at this. You taught them.' } },
      ],
    }),
    beat(S.gang, 2, {
      id: 'sg2_gang_2', title: 'The Second-Chance Gang', scene: 'red', art: 'fire', sfx: 'KA-BOOM', caption: 'Their first big rescue.',
      teaser: 'The Paragons’ first big rescue is a little too perfect.',
      text: 'The Paragons save two hundred people from a collapsing bridge on live television. It’s perfect. It’s too perfect: they rigged the bridge. But one of them, Mira, a kid you used to look out for in the old days, looks like she’s going to be sick.',
      choices: [
        { label: 'Talk to Mira', check: { stat: 'charm', diff: 48 }, fx: next('sg2_gang_3', { flag: 'gang_mira', trait: { mercy: 6 } }), text: '“I wanted it to be real,” she says. “I wanted to be what you are now.” She tells you about the big job.', fail: { fx: next('sg2_gang_3', {}), text: 'She won’t talk to you. She’s too scared of Blackwood.' } },
        { label: 'Take over the team', check: { stat: 'charm', diff: 60 }, fx: next('sg2_gang_3', { flag: 'gang_lead' }), text: 'Half of them follow you when you walk out. Half of them.', fail: { fx: next('sg2_gang_3', { burnout: 6 }), text: 'Blackwood owns their debts, and their fear.' } },
        { label: 'Expose the rigged bridge', fx: next('sg2_gang_3', { media: 8, gov: 6, trait: { honesty: 8 } }), text: 'The papers believe you this time. The Paragons go to ground.' },
      ],
    }),
    beat(S.gang, 3, {
      id: 'sg2_gang_3', title: 'The Second-Chance Gang', scene: 'yellow', art: 'villain', sfx: 'KRASH', caption: 'The hero appreciation parade.', tags: ['fight', 'crowd'], needs: ['newVillain'],
      teaser: 'The big score is during the parade. The parade is for heroes.',
      villain: () => ({ style: 'mastermind', name: 'Baron Blackwood', power: 64, origin: 'your old partner in crime', gimmick: 'every trick you ever taught him' }),
      text: 'The hero appreciation parade marches past the Federal Reserve. The Paragons wave from a float. Underneath the float, Blackwood’s crew is already inside the vault.',
      choices: [
        { label: 'Stop Blackwood', game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: next('sg2_gang_4', { addRival: true, rival: 'jailed', win: 1, gov: 10 }), text: 'Blackwood in the vault, in gold dust, in handcuffs. “You were more fun as a villain,” he says.', fail: { fx: next('sg2_gang_4', { addRival: true, loss: 1, injury: 'minor', cash: -10 }), text: 'Blackwood gets away with the gold, and the photo of you standing in the empty vault.' } },
        { label: 'Turn the team against him', when: (run) => run.flags.gang_mira || run.flags.gang_lead, fx: next('sg2_gang_4', { addRival: true, rival: 'jailed', win: 1, gov: 8, trait: { team: 10 }, flag: 'gang_team', log: 'Turned a team of fake heroes into real ones.', w: 7 }), text: 'Mira goes first. Then the rest. Blackwood is surrounded by his own crew, and none of them are on his side anymore.' },
        { label: 'Take your cut, like old times', fx: { end: { fate: 'villain', cause: 'walked into the vault with their old crew' } }, text: 'You tell yourself it’s just this once. It’s never just this once.' },
      ],
    }),
    beat(S.gang, 4, {
      id: 'sg2_gang_4', title: 'The Second-Chance Gang', scene: 'cyan', art: 'crowd', sfx: '…', caption: 'After the parade.',
      teaser: 'The Paragons are yours, if you want them.',
      text: 'What’s left of the Paragons stands in front of you, costumes torn, waiting. They don’t know what they are now. Neither did you, once.',
      choices: [
        { label: 'Keep them together, for real this time', fx: { flag: 'team', teamName: 'the Second Chances', trait: { team: 10 }, city: 6, log: 'Founded the Second Chances, a team of reformed villains.', w: 6 }, text: 'The Second Chances. Terrible name. Great team.' },
        { label: 'Send them home', fx: { burnout: -8 }, text: 'Some of them go straight. Some of them don’t. Mira sends you a card every year.' },
      ],
    }),

    // ============================================================ THE BLACK SUIT (after the Alien Costume Saga)
    beat(S.suit, 1, {
      id: 'sg2_suit_1', minIssue: 8, needs: ['rival'], title: 'The Black Suit', scene: 'night', art: 'hero', sfx: 'SHLRRP', cover: 'A NEW COSTUME!',
      omen: 'A meteor landed in the old quarry. The fire department says whatever was inside it crawled out.',
      caption: 'The morning after a bad fight.',
      text: 'Your costume was torn to shreds in last night’s fight. This morning there’s a new one lying on your bed: black, glossy and warm to the touch. When you think about what it should look like, it changes.',
      choices: [
        { label: 'Put it on', fx: next('sg2_suit_2', { power: 6, media: 6, flag: 'suit_on' }), text: 'You’ve never felt this strong. You’ve never felt this good. You don’t take it off for a week.' },
        { label: 'Take it to a scientist', check: { stat: 'wits', diff: 52 }, fx: next('sg2_suit_2', { flag: 'suit_known' }), text: '“It’s alive,” the scientist says. “And it hates loud noises.” You put it on anyway. Just to try.', fail: { fx: next('sg2_suit_2', { flag: 'suit_on' }), text: 'The scientist finds nothing. You put it on anyway.' } },
      ],
    }),
    beat(S.suit, 2, {
      id: 'sg2_suit_2', title: 'The Black Suit', scene: 'purple', art: 'city', sfx: 'THWACK', caption: 'Two weeks later.', tags: ['crowd'],
      teaser: 'The suit goes out at night. Without asking you.',
      text: 'You’re faster, stronger, angrier. You wake up exhausted every morning. A gang in {district} says a black figure beat them within an inch of their lives last night, while you were, as far as you know, asleep.',
      choices: [
        { label: 'Try to take it off', fx: next('sg2_suit_3', { burnout: 8, flag: 'suit_fight' }), text: 'It won’t come off. It pulls itself back over your hand like a glove.' },
        { label: 'Keep it one more week', fx: next('sg2_suit_3', { power: 3, trait: { mercy: -8 }, flag: 'suit_keep' }), text: 'Crime in {district} drops to nothing. So does the number of people who aren’t afraid of you.' },
      ],
    }),
    beat(S.suit, 3, {
      id: 'sg2_suit_3', title: 'The Black Suit', scene: 'red', art: 'villain', sfx: 'BWONNNG', caption: 'The bell tower.', tags: ['fight'],
      teaser: 'The bell tower. It hates loud noises.',
      text: 'The cathedral bell tower. The bells tear the suit off you, screaming. It pours down the bell rope and out into the night, straight toward the one person in {city} who hates you most: {rival}.',
      choices: [
        { label: 'Stop it before it reaches {rival}', game: 'chase', check: { stat: 'power', diff: 55 }, fx: next('sg2_suit_4', { flag: 'suit_dead', city: 4 }), text: 'You catch it in the gutter three blocks from {rival}’s hideout, and hold it under the church bells until it stops moving.', fail: { fx: next('sg2_suit_4', { flag: 'suit_bonded', rivalPower: 15, makeNemesis: true, cover: 'WE ARE VENGEANCE' }), text: 'Too slow. You hear {rival} scream from three blocks away, and then laugh.' } },
        { label: 'Take it back. You need it.', fx: next('sg2_suit_4', { flag: 'suit_kept', power: 8, burnout: 12, trait: { mercy: -10 } }), text: 'It crawls back up your arm like it never left. It’s almost affectionate.' },
      ],
    }),
    beat(S.suit, 4, {
      id: 'sg2_suit_4', title: 'The Black Suit', scene: 'night', art: 'villain', sfx: 'HISSSS', caption: 'That night.',
      teaser: 'Something is waiting for you in the fog.',
      text: (run) => (run.flags.suit_bonded ? '{rival} walks out of the fog wearing your old black suit, bigger than they ever were, with far too many teeth. “WE know who you are.”' : run.flags.suit_kept ? 'You wear it everywhere now. Sometimes you catch your reflection smiling when you aren’t.' : 'The suit is a grey puddle on the church floor. The priest asks what it was. You don’t have a good answer.'),
      choices: [
        { label: 'Fight them', when: (run) => run.flags.suit_bonded, game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', city: 8, log: 'Tore their old black suit off {rival}.', w: 6 }, text: 'You lure them under the church bells. Some fights you win by remembering what you learned.', fail: { fx: { encounter: 1, loss: 1, injury: 'severe', exposure: 20 }, text: 'They know every move you know. They also know your name, and now so does everyone they tell.' } },
        { label: 'Take it off, for good', when: (run) => run.flags.suit_kept, fx: { power: -6, burnout: -15, trait: { mercy: 8 } }, text: 'You stand under the bells until it lets go. Your old costume fits badly now. You wear it anyway.' },
        { label: 'Get a new costume', when: (run) => !run.flags.suit_bonded && !run.flags.suit_kept, fx: { burnout: -8, media: 4 }, text: 'Something with color in it, this time.' },
        { label: 'Learn to live with it', when: (run) => run.flags.suit_kept, fx: { power: 3, burnout: 6, flag: 'symbiote' }, text: 'It’s part of you now. You make it promise to let you sleep.' },
      ],
    }),

    // ============================================================ IMPOSTORS (after Secret Invasion)
    beat(S.inv, 1, {
      id: 'sg2_inv_1', minIssue: 10, when: (run) => castCount(run) >= 3, title: 'Impostors', scene: 'green', art: 'hero', sfx: 'SHLUCK', cover: 'WHO DO YOU TRUST?',
      omen: 'A crashed ship was found in the bay last month. The Navy says it was empty. The Navy is lying.',
      caption: 'An alley. A body that isn’t quite a body.',
      text: 'A shapeshifter dies in your arms, turning green, going soft at the edges. Its last words are for you: “We replaced someone close to you. Years ago. You never noticed.”',
      choices: [
        { label: 'Trust no one', fx: next('sg2_inv_2', { burnout: 12, bondAll: -4, flag: 'inv_paranoid' }), text: 'You stop answering the phone. You change the locks. You watch everyone’s hands.' },
        { label: 'Trust everyone. It could be a lie.', fx: next('sg2_inv_2', { bondAll: 3, trait: { mercy: 4 } }), text: 'You decide not to let a dying monster poison everything you love. Probably.' },
      ],
    }),
    beat(S.inv, 2, {
      id: 'sg2_inv_2', title: 'Impostors', scene: 'night', art: 'home', sfx: '…', caption: 'Dinner. Everyone you love, around one table.',
      teaser: 'Someone you love has been lying to you since the day you met.',
      text: 'You invite everyone you trust to dinner. One of them is wearing someone else’s face. You have until dessert.',
      choices: [
        { label: 'Find the impostor', game: 'clues', castSuspects: true, check: { stat: 'wits', diff: 55 }, fx: next('sg2_inv_3', { flag: 'inv_found', wits: 2 }), text: 'A fork held in the wrong hand, a story told slightly wrong. The face melts when you say its real name.', fail: { fx: next('sg2_inv_3', { bondAll: -10, burnout: 12, flag: 'inv_wrong' }), text: 'You accuse the wrong person. The look on their face will stay with you for years. The real impostor slips out while everyone is shouting.' } },
        { label: 'Say nothing, and watch', fx: next('sg2_inv_3', { flag: 'inv_wait', burnout: 6 }), text: 'Dinner is lovely. You don’t eat a bite.' },
      ],
    }),
    beat(S.inv, 3, {
      id: 'sg2_inv_3', title: 'Impostors', scene: 'green', art: 'city', sfx: 'VRRRRM', caption: 'The invasion.', tags: ['fight', 'disaster'],
      teaser: 'Every impostor in the city drops their disguise. At the same time.',
      text: (run) => (run.flags.inv_found ? 'Because you caught one, they have to move early. ' : '') + 'Ships rise out of the bay. All over {city}, police chiefs, news anchors and neighbors drop their faces at once and turn green.',
      choices: [
        { label: 'Hit their mothership', game: 'fight', check: { stat: 'power', diff: 62 }, fx: next('sg2_inv_4', { saves: 3000, city: 12, win: 1, cover: 'INVASION REPELLED' }), text: 'You crack the mothership open over the bay. Every shapeshifter in the city collapses at once.', fail: { fx: next('sg2_inv_4', { saves: 1500, casualties: 60, injury: 'major' }), text: 'It takes too long. The city pays for every minute.' } },
        { label: 'Rally everyone you trust', when: (run) => run.flags.inv_found, fx: next('sg2_inv_4', { saves: 3000, city: 10, trait: { team: 10 }, bondAll: 8 }), text: 'The real ones. You know who they are now. You’ve never been so glad to see anyone.' },
      ],
    }),
    beat(S.inv, 4, {
      id: 'sg2_inv_4', title: 'Impostors', scene: 'cyan', art: 'home', sfx: '…', caption: 'The mothership’s hold.', needs: ['loved'],
      teaser: 'Somewhere in the wreck, the real one is still alive.',
      text: 'In the hold of the wrecked mothership, rows of pods. In one of them, asleep for years: the real {rel}. The one who has been sharing your life was someone else the whole time.',
      choices: [
        { label: 'Wake them up', fx: { bond: 10, burnout: 10, log: 'Found the real {rel} in an alien pod after years.', w: 7 }, text: 'They don’t remember the last years at all. You get to tell them. It takes weeks. Some of it is wonderful to tell.' },
        { label: 'Sit with them until they wake on their own', fx: { bond: 18, burnout: -6 }, text: 'Three days. The first thing they see is you.' },
      ],
    }),

    // ============================================================ THE LAST STORY (after "Whatever Happened to the Man of Tomorrow?")
    beat(S.lastnight, 1, {
      id: 'sg2_ln_1', when: (run, q) => q.years >= 18 && run.rivals.length >= 2, title: 'The Last Story', scene: 'night', art: 'villain', sfx: 'KRAKOOM', cover: 'ALL OF THEM AT ONCE',
      omen: 'Every villain you ever put away has been writing letters to the same address.',
      caption: 'It starts on a Tuesday.',
      text: (run) => 'It starts on a Tuesday. ' + run.rivals.slice(0, 4).map((r) => r.name).join(', ') + ': every villain you ever fought, alive or dead or retired, is back at once. And they’re not robbing banks. They’re coming for you.',
      choices: [
        { label: 'Gather everyone you love at the hideout', fx: next('sg2_ln_2', { bondAll: 6, flag: 'ln_fort', burnout: 6 }), text: 'Everyone you love, in one room, behind four feet of steel. It’s the first time they’ve all met.' },
        { label: 'Go on the offensive', check: { stat: 'power', diff: 60 }, fx: next('sg2_ln_2', { win: 1, city: 6 }), text: 'You take down two of them before sunrise. There are many more than two.', fail: { fx: next('sg2_ln_2', { injury: 'major' }), text: 'They were expecting that. They know you too well now.' } },
        { label: 'Call every hero you know', fx: next('sg2_ln_2', { trait: { team: 8 }, flag: 'ln_allies' }), text: 'Everyone comes. Even the ones who don’t like you.' },
      ],
    }),
    beat(S.lastnight, 2, {
      id: 'sg2_ln_2', title: 'The Last Story', scene: 'magenta', art: 'press', sfx: 'CLICK', caption: 'Live, on every channel.',
      teaser: 'They know who you are.',
      text: 'They hijack every channel and show your face without the mask. {name}, age {age}. The address of the people you love scrolls along the bottom of the screen.',
      choices: [
        { label: 'Face the cameras yourself', fx: next('sg2_ln_3', { unmask: true, media: 10, city: 8, trait: { honesty: 10 } }), text: '“Yes. That’s me. Come and get me.” The city starts showing up outside the hideout with baseball bats, to help.' },
        { label: 'Get your people out of the city', fx: next('sg2_ln_3', { unmask: true, bondAll: 8, cash: -15 }), text: 'Every one of them, gone by morning. You’ll face the rest alone.' },
      ],
    }),
    beat(S.lastnight, 3, {
      id: 'sg2_ln_3', title: 'The Last Story', scene: 'red', art: 'villain', sfx: 'KRASH KRASH', caption: 'The siege.', tags: ['fight'],
      teaser: 'Every villain you’ve ever fought is outside the door.',
      text: 'The siege. Every villain you have ever fought is outside the hideout, and the walls are starting to give.',
      choices: [
        { label: 'Hold the door', game: 'fight', check: { stat: 'power', diff: 62 }, fx: next('sg2_ln_4', { win: 1, body: -20, city: 10 }), text: 'You hold it for six hours. They break before you do.', fail: { fx: next('sg2_ln_4', { injury: 'severe', flag: 'ln_loss' }), text: 'The door holds. You don’t. Somebody you love takes a hit meant for you.' } },
        { label: 'Let the heroes you called hold it with you', when: (run) => run.flags.ln_allies, fx: next('sg2_ln_4', { win: 1, city: 12, trait: { team: 8 } }), text: 'Every hero you ever helped, standing shoulder to shoulder in your doorway.' },
      ],
    }),
    beat(S.lastnight, 4, {
      id: 'sg2_ln_4', title: 'The Last Story', scene: 'yellow', art: 'villain', sfx: '…', caption: 'The one behind it all.', needs: ['newVillain'], cover: 'THE LAST STORY',
      teaser: 'The one who planned it all is someone you never took seriously.',
      villain: () => ({ style: 'trickster', name: 'Eddie Two-Bits', power: 90, origin: 'the small-time crook from your very first night', gimmick: 'decades of being ignored' }),
      text: 'The one who planned it all steps out of the smoke, and it’s the small-time crook you caught on your very first night, the one you never thought about again. “You forgot me,” they say. “Everyone forgets me. I made sure nobody would forget tonight.”',
      choices: [
        { label: 'Cross the line you swore you’d never cross', fx: { addRival: true, rival: 'dead', trait: { mercy: -30 }, end: { fate: 'depowered', cause: 'crossed their own line on the last night, then walked into the light and gave up their powers forever' } }, text: 'It’s over, and so are you. You walk into the machine that takes powers away and don’t look back.' },
        { label: 'Take them in, and then hang it up', fx: { addRival: true, rival: 'jailed', retire: 'retired the morning after the last story' }, text: 'You walk them to the police car yourself. Then you walk home, and don’t put the mask on again.' },
        { label: 'Take them in, and keep going', check: { stat: 'charm', diff: 55 }, fx: { addRival: true, rival: 'jailed', burnout: 15, city: 10, log: 'Survived the night every villain came for them at once.', w: 8 }, text: 'It isn’t the last story. Not yet.', fail: { fx: { addRival: true, rival: 'jailed', burnout: 25 }, text: 'You keep going. You’re not sure why.' } },
      ],
    }),

    // ============================================================ TWILIGHT (after Emerald Twilight)
    beat(S.twi, 1, {
      id: 'sg2_twi_1', minIssue: 10, needs: ['rival'], title: 'Twilight', scene: 'night', art: 'fire', sfx: 'KA-THOOOM', tags: ['rescue', 'disaster'], cover: 'A NEIGHBORHOOD GONE',
      omen: 'Seismographs keep picking up something under {district}. Something digging.',
      caption: 'Where {district} used to be.',
      text: '{district} is a crater. Forty blocks, gone in a single second. {rival} is laughing on every channel, and nobody is laughing back.',
      choices: [
        { label: 'Dig for survivors', game: 'triage', check: { stat: 'power', diff: 52 }, fx: next('sg2_twi_2', { saves: 400, city: 8, burnout: 10 }), text: 'Four hundred people, pulled out of the dark. It isn’t enough. It will never be enough.', fail: { fx: next('sg2_twi_2', { saves: 200, casualties: 400, burnout: 20 }), text: 'You find more bodies than survivors.' } },
        { label: 'Hunt {rival} down', fx: next('sg2_twi_2', { burnout: 16, trait: { mercy: -10 }, flag: 'twi_hunt' }), text: 'You don’t sleep. You don’t eat. You don’t stop.' },
      ],
    }),
    beat(S.twi, 2, {
      id: 'sg2_twi_2', title: 'Twilight', scene: 'purple', art: 'hero', sfx: 'whisper…', caption: 'The ruins, at night.',
      teaser: 'Someone offers you the power to bring it all back.',
      text: 'A voice in the ruins offers you enough power to rebuild {district} exactly as it was, with every single person back in it. All you have to do is take the power from every other hero on Earth.',
      choices: [
        { label: 'Take it', fx: next('sg2_twi_3', { power: 12, trait: { mercy: -15 }, flag: 'twi_fallen', gov: -15 }), text: 'The first hero you take it from is someone you trained with. They beg. You don’t stop.' },
        { label: 'Refuse', fx: next('sg2_twi_3', { trait: { mercy: 10 }, burnout: 12 }), text: 'You walk away from the voice. It’s the hardest walk you’ve ever taken.' },
        { label: 'Ask the heroes to give it willingly', check: { stat: 'charm', diff: 62 }, fx: next('sg2_twi_3', { flag: 'twi_given', trait: { team: 12 } }), text: 'One by one, they come. Each of them gives you a little. None of them give you all of it.', fail: { fx: next('sg2_twi_3', { burnout: 10 }), text: 'They’re afraid of what you would do with it. They’re right to be.' } },
      ],
    }),
    beat(S.twi, 3, {
      id: 'sg2_twi_3', title: 'Twilight', scene: 'red', art: 'villain', sfx: 'THOOOM', caption: 'The crater’s edge.', tags: ['fight'],
      teaser: 'It all ends at the crater.',
      text: (run) => (run.flags.twi_fallen ? 'Every hero on Earth is standing at the edge of the crater, and all of them are here to stop you.' : '{rival} is waiting for you at the edge of the crater, sure you’ve finally broken.'),
      choices: [
        { label: 'Rebuild {district} anyway', when: (run) => run.flags.twi_fallen, fx: { saves: 5000, city: 10, gov: -20, end: { fate: 'villain', cause: 'rebuilt a lost neighborhood with power stolen from every other hero, and could not give it back' } }, text: 'Forty blocks rise from the crater, whole and full of people. They look up at you with terror.' },
        { label: 'Give the power back', when: (run) => run.flags.twi_fallen, fx: { power: -12, trait: { mercy: 15 }, burnout: 20, log: 'Took every hero’s power, and gave it all back.', w: 7 }, text: 'You open your hands. It all goes home. You fall a long way, and your friends catch you.' },
        { label: 'Finish {rival}', when: (run) => !run.flags.twi_fallen, game: 'fight', check: { stat: 'power', diff: 'rival' }, fx: { rival: 'jailed', encounter: 1, win: 1, city: 10, seed: { id: 'twi_rebuild', min: 4, max: 7 } }, text: 'You don’t kill {rival}. You want to. You don’t.', fail: { fx: { encounter: 1, loss: 1, injury: 'severe', rivalGrudge: 20 }, text: 'Rage makes you sloppy.' } },
        { label: 'Rebuild with what the heroes gave you', when: (run) => run.flags.twi_given, fx: { saves: 3000, city: 15, trait: { team: 8 }, districtSafety: 40, log: 'Rebuilt a lost neighborhood with power the other heroes gave them freely.', w: 8, cover: 'FROM THE ASHES' }, text: 'Not everything comes back. But the bodega does, and the corner with the streetlight, and the people who were inside it.' },
      ],
    }),
    { id: 'cb_twi_rebuild', seed: 'twi_rebuild', title: 'Groundbreaking', scene: 'yellow', art: 'crowd', sfx: 'CHUNK',
      text: 'The first new building goes up in the crater where the neighborhood used to be. They ask you to lay the first brick.',
      choices: [
        { label: 'Lay it', fx: { city: 10, burnout: -12, districtSafety: 20 }, text: 'You press your handprint into the wet cement next to it.' },
      ] },

    // ============================================================ THE BUILDING (after Hawkeye: My Life as a Weapon)
    beat(S.bld, 1, {
      id: 'sg2_bld_1', minIssue: 5, w: 0.35, title: 'The Building', scene: 'yellow', art: 'crowd', sfx: 'BRO.', cover: 'OKAY, THIS LOOKS BAD',
      omen: 'Somebody bought your building. They want everybody out by the first of the month.',
      caption: 'Your building. The stairwell.',
      text: 'A crew of guys in matching tracksuits is going door to door in your building, telling your neighbors to leave or else. They call everyone “bro.” They are not joking about the “or else.” {bodega} from the corner store says they’ve been in the shop, too.',
      choices: [
        { label: 'Buy the building yourself', when: (run) => run.cash >= 40, fx: next('sg2_bld_2', { cash: -40, flag: 'bld_owner', local: { bodega: 10 } }), text: 'You’re a landlord now. The tracksuits are very confused.' },
        { label: '“Leave, bro.”', game: 'fight', check: { stat: 'power', diff: 45 }, fx: next('sg2_bld_2', { win: 1, city: 3, exposure: 6 }), text: 'Five tracksuits down the stairs. They take it personally.', fail: { fx: next('sg2_bld_2', { injury: 'minor' }), text: 'One of them has a bat. Okay. This looks bad.' } },
        { label: 'Organize the tenants', check: { stat: 'charm', diff: 48 }, fx: next('sg2_bld_2', { local: { bodega: 8, cabbie: 8, kid: 8 }, trait: { team: 6 } }), text: 'A tenants’ meeting in the laundry room. Everyone brings a folding chair and a grievance.', fail: { fx: next('sg2_bld_2', { burnout: 4 }), text: 'Three people show up. One of them is asleep.' } },
      ],
    }),
    beat(S.bld, 2, {
      id: 'sg2_bld_2', title: 'The Building', scene: 'night', art: 'city', sfx: 'WOOF', caption: 'That night.', tags: ['fight'],
      teaser: 'The tracksuits come back. With more tracksuits.',
      text: 'They come back at night with twenty guys and a dog. The dog, a big yellow mutt with one eye, runs straight past them to you, sits down on your feet, and refuses to move.',
      choices: [
        { label: 'Chase them off', game: 'chase', check: { stat: 'power', diff: 48 }, fx: next('sg2_bld_3', { win: 1, flag: 'bld_dog', city: 3 }), text: 'Twenty tracksuits scatter down the fire escapes. The dog comes home with you. You name it Lucky.', fail: { fx: next('sg2_bld_3', { flag: 'bld_dog', burnout: 6 }), text: 'They get away. The dog doesn’t leave. You name it Lucky, ironically.' } },
        { label: 'Find out who’s paying them', check: { stat: 'wits', diff: 50 }, fx: next('sg2_bld_3', { flag: 'bld_boss' }), text: 'A shell company, owned by a shell company, owned by a man everyone calls the Landlord.', fail: { fx: next('sg2_bld_3', {}), text: 'The tracksuits don’t know. They just call their boss “the boss, bro.”' } },
      ],
    }),
    beat(S.bld, 3, {
      id: 'sg2_bld_3', title: 'The Building', scene: 'red', art: 'fire', sfx: 'FWOOSH', caption: 'The rooftop barbecue.', tags: ['fire', 'rescue'],
      teaser: 'The rooftop barbecue. The tracksuits have gasoline.',
      text: 'The whole building is on the roof for a barbecue, {cabbie} manning the grill and {kid} in charge of the music, when the tracksuits set the stairwell on fire.',
      choices: [
        { label: 'Get everyone out', game: 'triage', check: { stat: 'power', diff: 50 }, fx: next('sg2_bld_4', { saves: 40, city: 6, local: { bodega: 10, cabbie: 10, kid: 10 } }), text: 'Everybody down the fire escape, including Lucky, including the grill.', fail: { fx: next('sg2_bld_4', { saves: 30, casualties: 1, burnout: 12 }), text: 'Everyone but one. Mrs. Okafor from 4B. She was ninety-one, and she made the best pie in the building.' } },
      ],
    }),
    beat(S.bld, 4, {
      id: 'sg2_bld_4', title: 'The Building', scene: 'yellow', art: 'crowd', sfx: '…', caption: 'The next morning.', needs: ['newVillain'],
      teaser: 'Time to meet the Landlord.',
      villain: () => ({ style: 'mastermind', name: 'the Landlord', power: 50, origin: 'the man who wanted your building', gimmick: 'an army of tracksuits' }),
      text: 'The Landlord is sitting in a white car across the street, eating a sandwich, watching the firefighters. He waves.',
      choices: [
        { label: 'Knock on the car window', check: { stat: 'power', diff: 'rival', mod: -10 }, fx: { addRival: true, rival: 'jailed', city: 6, districtSafety: 10, seed: { id: 'lucky_dog', min: 4, max: 8 }, log: 'Saved their building from the Landlord.', w: 5 }, text: 'He’s arrested with mustard on his tie. The tenants throw you a party in the parking lot.', fail: { fx: { addRival: true, rivalGrudge: 10 }, text: 'He drives away laughing. The building is still standing, though.' } },
        { label: 'Buy him out, with the tenants', fx: { addRival: true, cash: -20, trait: { team: 10 }, districtSafety: 8 }, text: 'Everyone chips in. The building belongs to the people who live in it now.' },
      ],
    }),
    { id: 'cb_lucky_dog', seed: 'lucky_dog', title: 'Good Dog', scene: 'yellow', art: 'home', sfx: 'WOOF!', when: (run) => run.flags.bld_dog,
      text: 'You’re down, in an alley, and the man with the knife is about to finish it. Then a big yellow dog with one eye comes out of nowhere.',
      choices: [
        { label: 'Good dog', fx: { body: 20, burnout: -10, win: 1 }, text: 'Lucky gets a steak. Lucky gets many steaks.' },
      ] },

    // ============================================================ THE LONG GOODBYE (after The Death of Captain Marvel)
    beat(S.bye, 1, {
      id: 'sg2_bye_1', when: (run, q) => (run.flags.illness || HC.engine.chronicCount(run) >= 2 || run.age >= 55) && q.years >= 14, title: 'The Long Goodbye', scene: 'paper', art: 'hospital', sfx: '…', cover: 'THE LONG GOODBYE',
      omen: 'Your doctor left three messages. The third one just says “please call.”',
      caption: 'The doctor’s office.',
      text: 'The scans are back. It isn’t a villain, and it isn’t a fight you can win. The doctor gives you a year. Maybe two.',
      choices: [
        { label: 'Tell everyone', fx: next('sg2_bye_2', { bondAll: 10, burnout: -6 }), text: 'Everyone cries. Then everyone gets organized. You have very good friends.' },
        { label: 'Tell no one', fx: next('sg2_bye_2', { burnout: 12, flag: 'bye_secret' }), text: 'You keep patrolling. You just stop taking the stairs.' },
        { label: 'Look for a miracle', check: { stat: 'wits', diff: 60 }, fx: next('sg2_bye_2', { flag: 'bye_hope', wits: 2 }), text: 'There’s a scientist in Geneva with an experimental treatment. It almost never works. Almost.', fail: { fx: next('sg2_bye_2', { burnout: 8 }), text: 'There are no miracles. There is just time.' } },
      ],
    }),
    beat(S.bye, 2, {
      id: 'sg2_bye_2', title: 'The Long Goodbye', scene: 'yellow', art: 'crowd', sfx: '…', caption: 'Word gets out.',
      teaser: 'Everyone you ever saved wants to say goodbye.',
      text: (run) => 'Word gets out. Heroes you haven’t seen in years fly in. The villains you put away send cards from prison.' + (HC.engine.nemesisOf(run) ? ' ' + HC.engine.rivalFull(HC.engine.nemesisOf(run)) + ' sends a single black flower, and no note.' : ''),
      choices: [
        { label: 'One last mission', check: { stat: 'power', diff: 58 }, fx: next('sg2_bye_3', { saves: 100, city: 10, media: 10 }), text: 'A dam, a flood, a valley full of people. Exactly the kind of thing you were made for.', fail: { fx: next('sg2_bye_3', { saves: 60, body: -20 }), text: 'You get most of them out. Your body tells you, very clearly, that it was the last time.' } },
        { label: 'Visit everyone you love', fx: next('sg2_bye_3', { bondAll: 15, burnout: -15 }), text: 'Every kitchen table, every hospital bed, every rooftop. You say what you should have said years ago.' },
        { label: 'Record a message for the next hero', fx: next('sg2_bye_3', { city: 8, trait: { team: 8 } }), text: 'Forty minutes of everything you learned. Most of it is about listening.' },
      ],
    }),
    beat(S.bye, 3, {
      id: 'sg2_bye_3', title: 'The Long Goodbye', scene: 'night', art: 'home', sfx: '…', caption: 'The last night.',
      teaser: 'The last night. Everyone is here.',
      text: 'The last night. The room is full: everyone you ever loved, everyone you ever saved, and a few people you never expected. Somebody is holding your hand. You can’t tell who. You can tell it doesn’t matter.',
      choices: [
        { label: 'Say goodbye', fx: { die: 'died peacefully after a long illness, surrounded by everyone they ever saved' }, text: 'You close your eyes on a room full of people who love you. It is, it turns out, enough.' },
        { label: 'Try the treatment', when: (run) => run.flags.bye_hope, check: { stat: 'wits', diff: 62 }, fx: { body: 30, burnout: -20, unflag: 'illness', log: 'Beat an illness nobody thought they could beat.', w: 8, cover: 'A MIRACLE!' }, text: 'It works. Nobody knows why. You go back to work, and you never take a sunrise for granted again.', fail: { fx: { die: 'died after a long illness, fighting to the last' }, text: 'You fought to the very end. Of course you did.' } },
        { label: 'Retire, and spend the time you have left', fx: { retire: 'retired to spend their last years with the people they loved' }, text: 'A year, maybe two. You spend every day of it on purpose.' },
      ],
    }),
  ];

  HC.events.add(SAGAS);
})((globalThis.HC = globalThis.HC || {}));
