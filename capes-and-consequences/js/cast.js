// The people in a hero's life, with stories of their own: the nemesis who
// won't stop, the team, the mentor, the student and the friends who became
// heroes. These events are weighted up so the cast shows up often, and what
// happens to these people changes the odds on everything else (see
// engine.chanceOf and the TEAM-UP option in engine.buildAssist).
(function (HC) {
  'use strict';

  const E = () => HC.engine;
  const sk = (run) => E().relOf(run, 'sidekick');
  const mentor = (run) => E().relOf(run, 'mentor');

  const CAST = [
    // ---------------------------------------------------------------- your corner (always early)
    {
      id: 'cast_first', forced: true, title: 'Your Corner', scene: 'cyan', art: 'hero', sfx: 'KNOCK KNOCK', cover: 'NEW ALLIES!',
      text: 'Nobody lasts in this job alone. Word about {hero} has gotten around, and tonight three different people want in: a kid with a knack for {power}, a retired hero with a gym and a bad knee, and a police lieutenant who is tired of losing.',
      choices: [
        { label: 'Take the kid on as your student', fx: { addRel: 'sidekick', city: 3, trait: { team: 6 }, log: 'Took on a student.', w: 3 }, text: 'You spend a month on their costume and a year on everything else. They’re better than you were.' },
        { label: 'Train under the old hero', fx: { addRel: 'mentor', power: 2, wits: 2, log: 'Found a mentor.', w: 3 }, text: '“Tuesday, 6 a.m. Don’t be late.” You’re never late again.' },
        { label: 'Work with the lieutenant', fx: { addRel: { role: 'contact', kin: 'police lieutenant' }, gov: 5, log: 'Made a friend on the police force.', w: 3 }, text: 'A signal on the precinct roof, a thermos of bad coffee, and someone who believes in you.' },
        { label: 'Stay a lone wolf', fx: { burnout: 4, power: 1, trait: { team: -15 } }, text: 'You thank them all and go out alone. The city is quiet and very big.' },
      ],
    },
    // ---------------------------------------------------------------- nemesis
    {
      id: 'nem_letter', cast: true, kindLabel: 'Nemesis', needs: ['nemesis'], title: 'Special Delivery', scene: 'night', art: 'villain', sfx: 'KNOCK KNOCK', w: 2, cd: 14,
      text: ['A package on your real doorstep, addressed to your real name. Inside: a photo of you taking off your mask, and a note from {rival}. “Just so we understand each other.”', 'Your {family} got flowers today. The card was signed by {rival}.'],
      choices: [
        { label: 'Move everyone you love tonight', fx: { cash: -10, exposure: -10, bondAll: -4, burnout: 6 }, text: 'New apartment, new locks, new route home. Everyone is angry and alive.' },
        { label: 'Send a message back', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rivalGrudge: 10, city: 4 }, text: 'You leave the photo pinned to their front door with a knife. They get the message.', fail: { fx: { encounter: 1, loss: 1, injury: 'minor', exposure: 8 }, text: 'They were waiting. Of course they were.' } },
        { label: 'Ignore it. That’s what they want.', fx: { exposure: 12, burnout: 4 }, text: 'Nothing happens for a month. That’s worse.' },
      ],
    },
    {
      id: 'nem_target', cast: true, kindLabel: 'Nemesis', needs: ['nemesis', 'loved'], title: 'Leverage', scene: 'red', art: 'villain', sfx: 'CRASH', w: 2.2, cd: 16, tags: ['fight'], noJail: true,
      text: '{rival} doesn’t come for you anymore. They go for {rel}. Tonight their people are outside {rel}’s building, and you’re across town.',
      choices: [
        { label: 'Get there first', check: { stat: 'power', diff: 55 }, fx: { bond: 10, encounter: 1, win: 1, city: 4 }, text: 'You come through the window as the door comes off its hinges. {rel} never even wakes up.', fail: { fx: { bond: -6, relOut: 3, injury: 'minor', rivalGrudge: 6 }, text: 'You get there late. {rel} is hurt, and you weren’t there.' } },
        { label: 'Call {contact} at the precinct', when: (run, q) => q.has('contact'), fx: { bond: 6, gov: 4, bondRole: { contact: 6 } }, text: 'Twelve squad cars. {rival}’s people scatter before the sirens stop.' },
        { label: 'Hit {rival} where they live instead', check: { stat: 'wits', diff: 'rival' }, fx: { rivalGrudge: 12, encounter: 1, gov: -3, trait: { mercy: -4 } }, text: 'You call them from their own living room. They call off the job.', fail: { fx: { bond: -10, relStatus: 'kidnapped', queue: 'kidnap_rescue' }, text: 'They weren’t home. {rel} is gone when you get back.' } },
      ],
    },
    {
      id: 'nem_truce', cast: true, kindLabel: 'Nemesis', needs: ['nemesis', 'newVillain'], title: 'The Enemy of My Enemy', scene: 'purple', art: 'villain', sfx: 'HMPH', w: 1.4, cd: 30, once: true,
      villain: () => ({ style: 'monster', power: 80 }),
      text: '{rival} shows up on your roof with their hands raised. Something called {villain} is coming out of the harbor, and it eats villains too. “Truce. One night.”',
      choices: [
        { label: 'Fight side by side, one night only', check: { stat: 'power', diff: 60 }, fx: { saves: 300, city: 8, rivalGrudge: -20, trait: { team: 6 }, log: 'Fought beside their nemesis {rival} for one night.', w: 5 }, text: 'You’re good together. It’s horrible how good you are together.', fail: { fx: { saves: 150, injury: 'major', rivalGrudge: -10 }, text: 'You win, barely. {rival} drags you out of the water.' } },
        { label: 'Refuse. You’ll handle it alone.', check: { stat: 'power', diff: 68 }, fx: { saves: 250, city: 10, media: 6, rivalGrudge: 8 }, text: 'You handle it alone. {rival} watches from a rooftop, and doesn’t help.', fail: { fx: { injury: 'severe', saves: 100, casualties: 20 }, text: 'You can’t do it alone.' } },
        { label: 'Use the truce to arrest them', fx: { rival: 'jailed', encounter: 1, saves: 100, casualties: 12, trait: { honesty: -12 }, rivalGrudge: 30 }, text: 'You cuff them the moment the monster turns its back. It works. People die because of it.' },
      ],
    },
    {
      id: 'nem_origin', cast: true, kindLabel: 'Nemesis', needs: ['nemesis'], title: 'Why They Hate You', scene: 'paper', art: 'villain', sfx: '…', w: 1.6, once: true, minIssue: 6,
      text: 'You finally find it in an old police file. Years ago, in your first year, you saved a bus full of people and left one car on the bridge for a second too long. The driver was {rivalReal}’s brother.',
      choices: [
        { label: 'Go and tell {rival} you’re sorry', check: { stat: 'charm', diff: 'rival', mod: 10 }, fx: { rivalGrudge: -25, trait: { mercy: 10, honesty: 6 }, burnout: -6, seed: 'nem_apology' }, text: 'They listen. They don’t forgive you. But for the first time, they look at you like a person.', fail: { fx: { rivalGrudge: 15, burnout: 8 }, text: '“Sorry doesn’t bring him back.” It doesn’t.' } },
        { label: 'Burn the file', fx: { burnout: 10, trait: { honesty: -6 } }, text: 'You can’t save everyone. You say it until you almost believe it.' },
        { label: 'Use it: they’re not thinking straight', fx: { wits: 2, rivalGrudge: 10, trait: { mercy: -6 } }, text: 'Grief makes people predictable. You hate that you know that.' },
      ],
    },
    {
      id: 'cb_nem_apology', seed: 'nem_apology', title: 'Flowers', scene: 'yellow', art: 'home', sfx: '…', w: 1,
      when: (run) => { const n = E().nemesisOf(run); return !!n; },
      text: 'Someone left flowers on the grave of the driver you couldn’t save. There’s a card with two names on it. One of them is yours. The other is your nemesis’s.',
      choices: [
        { label: 'Leave your own flowers next to them', fx: { burnout: -10, trait: { mercy: 6 } }, text: 'You come back every year on the same day. Sometimes you see them across the cemetery. Neither of you says a word.' },
      ],
    },
    {
      id: 'nem_visit', cast: true, kindLabel: 'Nemesis', needs: ['nemesisJailed'], title: 'Visiting Hours', scene: 'paper', art: 'villain', sfx: 'BZZZT', w: 2, cd: 14,
      text: '{rival} has asked for you by name from their cell. They say there’s something coming that they want to warn you about. They also say they like watching you age.',
      choices: [
        { label: 'Listen', check: { stat: 'wits', diff: 55 }, fx: { wits: 2, gov: 4, saves: 20, rivalGrudge: -5 }, text: 'They’re telling the truth. You stop a bombing because of it, and you hate owing them.', fail: { fx: { burnout: 8, rivalGrudge: 5 }, text: 'It was a game. They wanted to see your face.' } },
        { label: 'Offer them a way out if they change', check: { stat: 'charm', diff: 'rival', mod: 8 }, fx: { rival: 'reformed', log: '{rival} took the long road back, starting with a conversation in prison.', w: 6, trait: { mercy: 10 } }, text: 'It takes a lot of visits. But they come out a different person.', fail: { fx: { rivalGrudge: 8 }, text: 'They laugh. “Come back when you mean it.”' } },
        { label: 'Don’t go', fx: { burnout: -2 }, text: 'You spend the evening with people who love you instead.' },
      ],
    },
    {
      id: 'nem_mirror', cast: true, kindLabel: 'Nemesis', needs: ['nemesis'], title: 'Their Own Sidekick', scene: 'purple', art: 'villain', sfx: 'HA!', w: 1.5, cd: 30, when: (run, q) => q.has('sidekick') || q.team,
      text: '{rival} has started training a kid of their own, and dressing them in a twisted copy of your colors. The kid is good. The kid is very good, and very young.',
      choices: [
        { label: 'Save the kid from them', check: { stat: 'charm', diff: 58 }, fx: { city: 6, rivalGrudge: 15, trait: { mercy: 8 }, log: 'Pulled {rival}’s young apprentice out of a life of crime.', w: 4 }, text: 'You find the kid’s parents. You find the kid a better school. {rival} is furious.', fail: { fx: { rivalGrudge: 5, burnout: 6 }, text: 'The kid spits at your feet.' } },
        { label: 'Send {sidekick} to talk to them', when: (run, q) => q.has('sidekick'), fx: { bondRole: { sidekick: 8 }, rivalGrudge: 15, city: 4 }, text: 'Two kids on a rooftop. They talk until dawn. One of them goes home.' },
        { label: 'Break up the whole operation', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', city: 6 }, text: 'Teacher and student, same cell block.', fail: { fx: { encounter: 1, loss: 1, injury: 'minor' }, text: 'They’ve learned to work together.' } },
      ],
    },
    {
      id: 'nem_campaign', cast: true, kindLabel: 'Nemesis', needs: ['nemesis'], title: 'Vote {rival}', scene: 'paper', art: 'press', sfx: 'VOTE!', w: 1.2, once: true, rivalFilter: (r) => r.style === 'mastermind' || r.style === 'tech', minIssue: 8,
      text: '{rival} has shaved, bought a suit and announced a run for city council. Their slogan is “Safer Streets.” Their polling is excellent.',
      choices: [
        { label: 'Expose them', check: { stat: 'wits', diff: 'rival' }, fx: { gov: 8, media: 6, rivalGrudge: 15, encounter: 1 }, text: 'You leak the ledgers. The campaign ends in a week.', fail: { fx: { gov: -8, media: -6 }, text: 'Their lawyers make you look like the villain.' } },
        { label: 'Beat them at their own game', check: { stat: 'charm', diff: 60 }, fx: { city: 8, media: 8 }, text: 'You endorse their opponent at a rally. The crowd chants your name.', fail: { fx: { gov: -10, flag: 'nem_council' }, text: '{rival} wins. They send you a thank-you note.' } },
      ],
    },

    // ---------------------------------------------------------------- the team
    {
      id: 'team_recruit', cast: true, kindLabel: 'The team', title: 'Tryouts', scene: 'cyan', art: 'hero', sfx: 'WHOOSH', w: 2, cd: 14, when: (run, q) => q.team,
      text: '{Team} has one open seat. Two candidates: Rampart, a steady veteran who has never had a bad day, and Nova Nix, a teenage prodigy who has never had a good one.',
      choices: [
        { label: 'Take the veteran', fx: { addMate: { alias: 'Rampart', power: 'a living fortress' }, teamMorale: 8, gov: 3 }, text: 'Rampart shows up early to every meeting. Everyone relaxes.' },
        { label: 'Take the prodigy', fx: { addMate: { alias: 'Nova Nix', power: 'a teenage starburst' }, teamMorale: -2, media: 6, trait: { mercy: 4 } }, text: 'Nova Nix blows up the kitchen on the first day. By the fifth day they save a city.' },
        { label: 'Leave the seat empty for the fallen', when: (run) => run.team && run.team.members.some((m) => m.status === 'dead'), fx: { teamMorale: 10, burnout: -4 }, text: 'Nobody sits in that chair. Everybody touches it on the way in.' },
      ],
    },
    {
      id: 'team_vote', cast: true, kindLabel: 'The team', needs: ['teammate', 'rival'], title: 'The Vote', scene: 'purple', art: 'hero', sfx: '…', w: 2, cd: 18,
      text: '{teammate} wants {Team} to put {rival} down permanently. They have the votes, except yours. “Every time we jail them, somebody dies when they get out.”',
      choices: [
        { label: 'Vote no. We don’t kill.', fx: { teamMorale: -6, mateBond: -10, trait: { mercy: 10 }, city: 3 }, text: 'The vote fails. {teammate} doesn’t speak to you for a month.' },
        { label: 'Vote yes', fx: { teamMorale: 4, mateBond: 10, rival: 'dead', trait: { mercy: -20 }, gov: -6, log: '{Team} voted to kill {rival}. They cast the deciding vote.', w: 6 }, text: 'It’s done by morning. Nobody on the team is quite the same.' },
        { label: 'Propose something better', check: { stat: 'charm', diff: 58 }, fx: { teamMorale: 8, mateBond: 4, gov: 4, trait: { team: 6 } }, text: 'A prison in orbit. The vote is unanimous.', fail: { fx: { teamMorale: -8 }, text: 'Nobody likes it. The meeting ends in shouting.' } },
      ],
    },
    {
      id: 'team_loss', cast: true, kindLabel: 'The team', needs: ['teammate'], title: 'The Last Stand', scene: 'red', art: 'city', sfx: 'KRAKOOM', w: 1.3, cd: 26, tags: ['disaster'], noAssist: true,
      text: 'A collapsing reactor, three hundred workers still inside, and only time to get one of you out of the core. {teammate} is already walking toward it.',
      choices: [
        { label: 'Go instead of them', check: { stat: 'power', diff: 60 }, fx: { saves: 300, body: -30, mateBond: 20, teamMorale: 10, city: 10, log: 'Walked into a failing reactor so {teammate} wouldn’t have to, and walked back out.', w: 6 }, text: 'You come out the other side, glowing a little. {teammate} is waiting at the door.', fail: { fx: { saves: 250, injury: 'severe', mateBond: 20 }, text: 'It nearly kills you. They carry you out.' } },
        { label: 'Let them go', fx: { saves: 300, mateStatus: 'dead', city: 8, burnout: 15, log: '{teammate} gave their life in a reactor to save 300 workers.', w: 7, cover: 'A HERO FALLS' }, text: '“Tell them I was fast.” They were.' },
        { label: 'Find a third way', check: { stat: 'wits', diff: 64 }, fx: { saves: 300, wits: 2, teamMorale: 12, city: 6 }, text: 'You vent the core into the sky. Nobody has to die tonight.', fail: { fx: { saves: 200, mateStatus: 'dead', casualties: 20, burnout: 15, log: '{teammate} died when the reactor went.', w: 7 }, text: 'The third way doesn’t work. {teammate} goes in anyway.' } },
      ],
    },
    {
      id: 'team_traitor', cast: true, kindLabel: 'The team', needs: ['teammate'], title: 'Leaks', scene: 'night', art: 'hero', sfx: 'CLICK', w: 1.3, cd: 30, once: true, minIssue: 8,
      text: 'Somebody on {Team} has been selling your patrol schedules. The evidence points at {teammate}, {mateJob} who has been on the team since the start.',
      choices: [
        { label: 'Confront {teammate} in front of everyone', check: { stat: 'wits', diff: 55 }, fx: { mateStatus: 'traitor', teamMorale: -4, log: 'Unmasked {teammate} as a traitor.', w: 5 }, text: 'You were right. They run, and they aren’t your friend anymore.', fail: { fx: { mateBond: -20, teamMorale: -12 }, text: 'You were wrong. It was a setup. {teammate} never forgives you.' } },
        { label: 'Talk to {teammate} alone first', check: { stat: 'charm', diff: 55 }, fx: { mateBond: 12, teamMorale: 4, log: 'Talked {teammate} out of betraying {team}.', w: 4 }, text: 'Blackmail. Their family. You fix it together, quietly.', fail: { fx: { mateStatus: 'traitor', teamMorale: -8 }, text: 'They’re gone by morning, with the codes.' } },
        { label: 'Feed them false information', fx: { mateStatus: 'traitor', win: 1, gov: 6, trait: { honesty: -4 } }, text: 'The buyers walk into an ambush. So does {teammate}.' },
      ],
    },
    {
      id: 'team_split', cast: true, kindLabel: 'The team', title: 'Sides', scene: 'paper', art: 'hero', sfx: 'SLAM', w: 1.4, once: true, minIssue: 10, when: (run, q) => q.team && q.mates >= 3,
      text: 'The government wants {Team} on its payroll, with oversight and a flag on the uniforms. Half the team is for it. Half would rather quit. Everyone is waiting for you.',
      choices: [
        { label: 'Sign with the government', fx: { gov: 12, city: -4, flag: 'govSalary', teamMorale: -6, log: 'Took {team} to work for the government.', w: 5 }, text: 'New uniforms. New rules. Two teammates hand in their badges.' },
        { label: 'Stay independent', fx: { gov: -10, city: 6, teamMorale: 4 }, text: 'You lose the funding and keep the team.' },
        { label: 'Hold them together anyway', check: { stat: 'charm', diff: 64 }, fx: { teamMorale: 14, gov: 4, log: 'Kept {team} together through the oversight fight.', w: 5 }, text: 'Somehow, everyone stays. Everyone grumbles. That’s a team.', fail: { fx: { teamMorale: -18, burnout: 10 }, text: 'The team splits down the middle.' } },
      ],
    },
    {
      id: 'team_night', cast: true, kindLabel: 'The team', needs: ['teammate'], title: 'Movie Night', scene: 'yellow', art: 'home', sfx: 'POP POP', w: 1.4, cd: 14,
      text: 'Nothing is on fire. {teammate} has brought a projector to the headquarters, and the whole team is on the couch in pajamas, arguing about what to watch.',
      choices: [
        { label: 'Stay up all night with them', fx: { teamMorale: 10, mateBond: 8, burnout: -10 }, text: 'Three movies. {teammate} falls asleep on your shoulder during the second one.' },
        { label: 'Go on patrol instead', fx: { saves: 5, teamMorale: -4, burnout: 2 }, text: 'You can hear them laughing from the roof.' },
      ],
    },

    // ---------------------------------------------------------------- mentor
    {
      id: 'mentor_lesson', cast: true, kindLabel: 'Your mentor', needs: ['mentor'], title: 'The Lesson', scene: 'yellow', art: 'hero', sfx: 'THWAK', w: 2, cd: 12,
      text: ['{mentor} throws you a pair of gloves and a blindfold. “Today you learn to fight what you can’t see.”', '{mentor} takes you to a rooftop at 4 a.m. “Tell me what’s happening on every street you can see. Then tell me what’s about to happen.”', '{mentor} makes you give a speech to an empty room. “You’ll talk your way out of more fights than you’ll win with your fists. Again.”'],
      choices: [
        { label: 'Learn to fight blind', fx: { power: 3, bond: 6, burnout: 4 }, text: 'By the end of the month you can hear a punch before it’s thrown.' },
        { label: 'Learn to read the street', fx: { wits: 3, bond: 6 }, text: 'You start to see crimes before they happen. It’s unsettling.' },
        { label: 'Learn to talk anyone down', fx: { charm: 3, bond: 6 }, text: 'The empty room gives you a standing ovation. {mentor} doesn’t.' },
      ],
    },
    {
      id: 'mentor_final', cast: true, kindLabel: 'Your mentor', needs: ['mentor'], title: 'The Last Lesson', scene: 'paper', art: 'hospital', sfx: 'beep… beep…', w: (run) => (mentor(run) && run.turn - mentor(run).since > 24 ? 2.2 : 0), once: true,
      text: '{mentor} is dying, in a hospital bed that’s too small for them. They send everyone else out of the room. “One more lesson. The one I never taught you.”',
      choices: [
        { label: 'Listen', fx: { relStatus: 'dead', wits: 3, power: 2, burnout: 6, perk: 'iron_will', log: '{mentor} died after one last lesson.', w: 6 }, text: '“You can’t save everyone. Save the next one anyway.” They die holding your hand.' },
        { label: 'Promise to carry on their name', fx: { relStatus: 'dead', city: 6, media: 6, burnout: 8, log: '{mentor} died, and they promised to carry on the name.', w: 6 }, text: 'You wear their emblem on your sleeve for the rest of your career.' },
        { label: 'Tell them they were like a parent to you', fx: { relStatus: 'dead', burnout: -6, charm: 2, log: '{mentor} died knowing what they meant to them.', w: 6 }, text: 'They laugh, weakly. “Took you long enough.”' },
      ],
    },
    {
      id: 'mentor_enemy', cast: true, kindLabel: 'Your mentor', needs: ['mentor', 'newVillain'], title: 'Old Business', scene: 'night', art: 'villain', sfx: 'CLANK', w: 1.5, once: true, tags: ['fight'], noAssist: true,
      villain: () => ({ style: 'brute', power: 68, origin: 'your mentor’s old nemesis' }),
      text: '{villain}, {mentor}’s old nemesis, is out of prison after thirty years, and has come looking for them. {mentor} is too old for this fight. {mentor} is going anyway.',
      choices: [
        { label: 'Fight beside {mentor}', check: { stat: 'power', diff: 'rival', mod: -6 }, fx: { addRival: true, rival: 'jailed', encounter: 1, win: 1, bond: 15, log: 'Fought beside {mentor} against their oldest enemy.', w: 5 }, text: 'One last team-up. {mentor} lands the final punch, and grins like a kid.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major', relOut: 4 }, text: 'You both end up in the hospital, in beds next to each other, arguing.' } },
        { label: 'Handle it yourself before they find out', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', encounter: 1, win: 1, bond: -6, city: 6 }, text: '{mentor} is furious. And proud. Mostly furious.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: '{villain} throws you through a wall and goes looking for {mentor}.' } },
      ],
    },
    {
      id: 'mentor_secret', cast: true, kindLabel: 'Your mentor', needs: ['mentor'], title: 'What They Did', scene: 'paper', art: 'press', sfx: '…', w: 1.1, once: true, minIssue: 8,
      text: 'A journalist has proof that forty years ago, {mentor} let a villain die in a fire and covered it up. They want your comment before it runs.',
      choices: [
        { label: 'Stand by {mentor}', fx: { bond: 15, media: -6, trait: { honesty: -4 } }, text: '“I trust them with my life.” The story runs anyway. {mentor} never says thank you, but they don’t have to.' },
        { label: 'Ask {mentor} if it’s true', fx: { bond: -4, trait: { honesty: 8 }, burnout: 4 }, text: '“Yes.” That’s all they say.' },
        { label: 'Distance yourself', fx: { bond: -20, media: 4, gov: 2 }, text: 'You issue a statement. {mentor} reads it on television, alone.' },
      ],
    },

    // ---------------------------------------------------------------- student (sidekick)
    {
      id: 'sk_graduate', cast: true, kindLabel: 'Your student', needs: ['sidekick'], title: 'A Name of Their Own', scene: 'cyan', art: 'hero', sfx: 'SHWING', w: (run) => { const s = sk(run); return s && s.xp >= 6 && s.bond >= 50 ? 4 : 0; }, once: true,
      text: '{sidekick} has been with you for years. Tonight they show up in a costume you’ve never seen before, one they designed themself. “I’m not your sidekick anymore. I want my own name.”',
      choices: [
        { label: 'Give them your blessing', fx: { graduate: true, city: 4, burnout: -6, trait: { team: 6 } }, text: 'You shake their hand like an equal. They hug you like a kid.' },
        { label: 'Tell them they aren’t ready', fx: { bond: -20, burnout: 4 }, text: 'They go quiet. You were wrong, and you both know it.' },
        { label: 'Hand them your old emblem', fx: { graduate: true, bond: 10, media: 6, log: 'Passed an old emblem on to their student.', w: 3 }, text: 'They wear it on their chest. It fits them better than it ever fit you.' },
      ],
    },
    {
      id: 'sk_dark', cast: true, kindLabel: 'Your student', needs: ['sidekick'], title: 'Cracks', scene: 'night', art: 'hero', sfx: '…', w: (run) => { const s = sk(run); return s && s.bond <= 28 ? 4 : 0; }, cd: 10,
      text: '{sidekick} came back from patrol with blood on their gloves that isn’t theirs. They won’t say whose. They haven’t said much to you at all for a long time.',
      choices: [
        { label: 'Sit down with them. Really listen.', check: { stat: 'charm', diff: 55 }, fx: { bond: 25, burnout: 4, trait: { mercy: 6 } }, text: 'It all comes out: the anger, the loneliness, and the thing they did tonight. You fix what can be fixed.', fail: { fx: { bond: -10, turnVillain: { style: 'mastermind' } }, text: 'They walk out mid-sentence and don’t come back. The next time you see them, they’re wearing a mask of their own design and pointing a gun at you.' } },
        { label: 'Bench them', fx: { bond: -15, turnVillain: { style: 'mastermind' } }, text: 'They take the costume off, lay it on the table, and leave. A month later, somebody in a red mask starts killing dealers.' },
        { label: 'Take them on a long trip, just the two of you', fx: { bond: 20, cash: -10, burnout: -8, city: -3 }, text: 'Two weeks in the mountains. No masks. They start laughing again on day nine.' },
      ],
    },
    {
      id: 'sk_saves_you', cast: true, kindLabel: 'Your student', needs: ['sidekick'], title: 'Role Reversal', scene: 'red', art: 'hero', sfx: 'KRAK!', w: (run) => { const s = sk(run); return s && s.xp >= 4 ? 1.6 : 0; }, cd: 16, tags: ['fight'], noAssist: true,
      text: 'You’re down, with a boot on your throat, and the lights are going. Then {sidekick} comes through the skylight exactly the way you taught them.',
      choices: [
        { label: 'Let them finish it', fx: { bond: 12, xp: 3, saves: 10, city: 4, media: 4 }, text: 'They don’t need your help. They haven’t for a while.' },
        { label: 'Get up and finish it together', check: { stat: 'power', diff: 50 }, fx: { bond: 8, win: 1, city: 6 }, text: 'Back to back, the way you practiced. It’s over in a minute.', fail: { fx: { injury: 'minor', bond: 4 }, text: 'You get up too fast. They carry you home.' } },
      ],
    },
    {
      id: 'sk_school', cast: true, kindLabel: 'Your student', needs: ['sidekick'], title: 'Report Card', scene: 'paper', art: 'home', sfx: 'D-MINUS', w: 1.4, cd: 16, maxAge: 55,
      text: '{sidekick} is failing chemistry, their lab partner {civ} has noticed the bruises, and there’s a parent-teacher conference on the same night as a jewel heist.',
      choices: [
        { label: 'Go to the conference', fx: { bond: 12, city: -3, burnout: -4 }, text: 'The teacher has a lot of notes. {sidekick} can’t stop grinning.' },
        { label: 'Stop the heist', fx: { bond: -8, saves: 5, city: 4 }, text: 'The jewels are safe. {sidekick} sits alone in the hallway.' },
        { label: 'Tutor them in chemistry on the stakeout', fx: { bond: 8, wits: 1, xp: 2 }, text: 'Stoichiometry by binocular. They get a B.' },
      ],
    },

    // ---------------------------------------------------------------- allies and friends
    {
      id: 'ally_call', cast: true, kindLabel: 'Your ally', needs: ['ally'], title: 'Distress Call', scene: 'cyan', art: 'city', sfx: 'BEEP BEEP', w: 2, cd: 14, tags: ['disaster'], noAssist: true,
      text: '{ally} is calling from three states away. Their city is flooding, and they’re in over their head. Meanwhile it’s a quiet night in {city}. Probably.',
      choices: [
        { label: 'Go', fx: { saves: 200, bondRole: { ally: 12 }, burnout: 8, city: -3 }, text: 'You spend the night pulling people out of the water with {ally}. It feels like old times.' },
        { label: 'Talk them through it from here', check: { stat: 'wits', diff: 55 }, fx: { saves: 150, bondRole: { ally: 6 }, wits: 1 }, text: 'You stay on the line for six hours. They do it themself.', fail: { fx: { casualties: 10, bondRole: { ally: -6 } }, text: 'The line goes dead at the worst moment.' } },
        { label: 'You can’t leave {city}', fx: { bondRole: { ally: -12 }, city: 3 }, text: 'Nothing happens in {city} that night. You check the news from their city in the morning.' },
      ],
    },
    {
      id: 'contact_tip', cast: true, kindLabel: 'Your contact', needs: ['contact'], title: 'The Signal', scene: 'night', art: 'city', sfx: 'CLICK', w: 2, cd: 10, tags: ['mystery'],
      text: '{contact} flicks the light on the precinct roof. They have a tip, an empty coffee cup, and a look that says this one will cost them their badge if it goes wrong.',
      choices: [
        { label: 'Do it by the book, for their sake', check: { stat: 'wits', diff: 52 }, fx: { gov: 8, saves: 12, bondRole: { contact: 6 } }, text: 'Every piece of evidence is admissible. {contact} gets a commendation.', fail: { fx: { gov: -3, bondRole: { contact: -4 } }, text: 'The suspect walks on a technicality.' } },
        { label: 'Do it your way', fx: { city: 6, saves: 12, gov: -4, bondRole: { contact: -6 }, win: 1 }, text: 'The case is closed. {contact} has a lot of paperwork, and some words for you.' },
      ],
    },
    {
      id: 'family_truth', cast: true, kindLabel: 'Family', needs: ['family'], title: 'The Talk', scene: 'magenta', art: 'home', sfx: '…', w: (run) => (!run.flags.familyKnows && run.exposure > 20 ? 1.8 : 0), once: true,
      text: 'Your {kin}, {rel}, is sitting at the kitchen table with your torn costume in their lap. They found it in the laundry.',
      choices: [
        { label: 'Tell them everything', fx: { bond: 20, flag: 'familyKnows', exposure: 4, burnout: -8, trait: { honesty: 8 } }, text: 'They listen to the whole thing. Then they get out a sewing kit and start mending.' },
        { label: 'Say it belongs to a friend', check: { stat: 'charm', diff: 55 }, fx: { bond: -4, exposure: -4, trait: { honesty: -6 } }, text: 'They pretend to believe you, which is worse.', fail: { fx: { bond: -15, flag: 'familyKnows' }, text: '“Don’t lie to me. Not you too.”' } },
      ],
    },
  ];

  // The calendar killer's last case: what the District Attorney did with the gun.
  CAST.push({
    id: 'cb_cal_kane', seed: 'cal_kane', title: 'The Coin Toss', scene: 'night', art: 'villain', sfx: 'CLINK', needs: ['newVillain'],
    villain: () => ({ style: 'mastermind', name: 'Two-Coin Kane', realName: 'Hollis Kane', power: 62, gimmick: 'a coin with two faces that decides everything' }),
    text: 'District Attorney Hollis Kane quit the office a year after the Calendar Killer case. Tonight they robbed a bank, flipping a coin to decide who got hurt. They left you the coin.',
    choices: [
      { label: 'Bring Kane in', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, rival: 'jailed', encounter: 1, win: 1, city: 6, trait: { mercy: 4 } }, text: 'They flip the coin one last time in the back of the police car. You don’t ask how it landed.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'minor' }, text: 'Heads, they escape.' } },
      { label: 'Try to reach the person they used to be', check: { stat: 'charm', diff: 60 }, fx: { addRival: true, rival: 'reformed', trait: { mercy: 10 }, gov: 6, log: 'Brought Hollis Kane back from the edge.', w: 5 }, text: 'They hand you the coin. “You decide, then.” You put it in your pocket.', fail: { fx: { addRival: true, rivalGrudge: 20 }, text: 'Tails. They vanish into the night.' } },
    ],
  });

  HC.events.add(CAST);
})((globalThis.HC = globalThis.HC || {}));
