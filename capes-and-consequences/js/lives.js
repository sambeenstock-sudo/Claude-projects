// Why you put on the mask, and what you do when you take it off.
//
// MOTIVES: the first issue offers four of twelve reasons to become a hero
// (one always fits your origin). Each reason has a payoff issue years later
// that tests it. DAY JOBS: seven more civilian lives, each with its own events.
(function (HC) {
  'use strict';

  // ---------------------------------------------------------------- motives
  // id, the first-issue choice, and the origins it fits best.
  const MOTIVES = [
    { id: 'protect', fits: ['alien', 'cosmic'], label: 'To protect people who can’t protect themselves', fx: { city: 8, burnout: 5, log: 'Swore to protect {city}.', trait: { mercy: 20, team: 8 } }, text: 'You pull a family from a burning tenement before dawn. Nobody knows your name yet.' },
    { id: 'fame', fits: ['cosmic'], label: 'To be somebody. Cameras, crowds, the works.', fx: { media: 10, exposure: 5, log: 'Debuted in front of every camera in {city}.', trait: { spotlight: 25 } }, text: 'You stop a purse-snatcher directly in front of a TV crew. Nobody knows your name yet, but they will.' },
    { id: 'justice', fits: ['military'], label: 'Because the system failed. Someone has to hit back.', fx: { power: 4, gov: -8, city: 3, log: 'Began a one-person war on crime.', trait: { mercy: -20, team: -10 } }, text: 'Three dealers wake up zip-tied to a lamppost. The police chief calls it vigilantism.' },
    { id: 'revenge', fits: ['rich'], label: 'Because someone took everything from you, and they’re still out there', fx: { power: 3, burnout: 8, log: 'Put on the mask to find the one who took everything.', trait: { mercy: -12 } }, text: 'You don’t sleep. You make a list. The first name on it is a question mark.' },
    { id: 'guilt', fits: ['lab', 'mutant'], label: 'Because you could have stopped something once, and didn’t', fx: { burnout: 6, city: 5, log: 'Put on the mask because of the one they didn’t save.', trait: { mercy: 12 } }, text: 'You let a thief run past you once, because it wasn’t your problem. It became your problem. You won’t let it happen again.' },
    { id: 'promise', fits: ['legacy'], label: 'Because you promised someone who isn’t here anymore', fx: { charm: 2, burnout: 4, log: 'Put on the mask to keep a promise.', trait: { honesty: 10 } }, text: 'You say the words out loud on the rooftop, to nobody. It still counts.' },
    { id: 'thrill', fits: ['mutant', 'cosmic'], label: 'Because nothing has ever felt this alive', fx: { power: 2, media: 4, burnout: -6, log: 'Put on the mask for the rush.', trait: { spotlight: 10 } }, text: 'You leap off a thirty-story building for no reason at all and laugh the whole way down.' },
    { id: 'money', fits: ['lab'], label: 'Honestly? The reward money. Rent is due.', fx: { cash: 8, gov: 2, log: 'Started as a bounty hunter in a cape.', trait: { honesty: 6 } }, text: 'Three bail-jumpers, one night, one very surprised bail bondsman. The rent is paid.' },
    { id: 'faith', fits: ['relic', 'alien'], label: 'Because you were given this for a reason', fx: { city: 5, burnout: -4, log: 'Put on the mask believing it was a calling.', trait: { mercy: 8 } }, text: 'You don’t know who gave it to you. You know what it’s for.' },
    { id: 'love', fits: ['legacy', 'rich'], label: 'Because someone you love still believes in heroes', fx: { bondAll: 10, burnout: -4, log: 'Put on the mask for someone who believed in heroes.', trait: { team: 8 } }, text: 'They don’t know it’s you. They cut your picture out of the paper anyway.' },
    { id: 'redemption', fits: ['reformed', 'military'], label: 'To make up for something you did', fx: { city: 4, gov: -3, burnout: 6, log: 'Put on the mask to pay a debt.', trait: { honesty: 10, mercy: 10 } }, text: 'You can’t undo it. You can outweigh it. You start counting.' },
    { id: 'prove', fits: ['mutant', 'time'], label: 'To prove everyone who doubted you wrong', fx: { power: 2, charm: 2, media: 5, log: 'Put on the mask to prove them all wrong.', trait: { spotlight: 12 } }, text: 'Your old gym teacher reads about you in the paper tomorrow. You hope they choke on their coffee.' },
  ];

  // Four reasons for this hero, one of them made for their origin.
  function motivesFor(run) {
    const rng = HC.rngFromString('motives:' + run.seed + ':' + run.hero.origin);
    const fit = MOTIVES.filter((m) => m.fits.includes(run.hero.origin));
    const first = fit.length ? rng.pick(fit) : rng.pick(MOTIVES);
    const rest = rng.shuffle(MOTIVES.filter((m) => m !== first)).slice(0, 3);
    return rng.shuffle([first].concat(rest)).map((m) => m.id);
  }

  // Replace the first issue's three choices with all twelve, each shown only
  // when it's one of this hero's four.
  const origin = HC.events.byId.origin;
  origin.choices = MOTIVES.map((m) => ({
    label: m.label,
    when: (run) => (run.motives || motivesFor(run)).includes(m.id),
    fx: Object.assign({ flag: 'motive_' + m.id, w: 3 }, m.fx),
    text: m.text,
  }));

  // Years later, the reason gets tested.
  const at = (n) => (run) => (run.issue >= n ? 3 : 0);
  const PAYOFFS = [
    { motive: 'protect', w: at(8), title: 'Who Protects the Protector?', scene: 'cyan', art: 'hospital', sfx: '…',
      text: 'The family you pulled out of that tenement on your very first night found out where you live. They’re on your doorstep with a casserole, and the youngest one is wearing a homemade version of your costume.',
      choices: [
        { label: 'Invite them in', fx: { burnout: -15, exposure: 6, bondAll: 4 }, text: 'You eat casserole with the first people you ever saved. The kid wants to be a firefighter now.' },
        { label: 'Thank them, and send them away', fx: { burnout: -6, exposure: -2 }, text: 'You can’t let anyone that close. But you keep the drawing the kid made.' },
      ] },
    { motive: 'fame', w: at(8), title: 'The Documentary', scene: 'magenta', art: 'press', sfx: 'ACTION!',
      text: 'A famous filmmaker wants to follow you for a year. Total access. It would make you the most famous hero in the world. It would also show everything.',
      choices: [
        { label: 'Total access', fx: { media: 18, exposure: 20, cash: 20, log: 'Let a documentary crew follow them for a year.', w: 3 }, text: 'It wins an Oscar. Your mailbox never recovers.' },
        { label: 'Only the highlights', check: { stat: 'charm', diff: 55 }, fx: { media: 10, cash: 10 }, text: 'The film is a hit, and you look great in it.', fail: { fx: { media: -6 }, text: 'The filmmaker walks. Their next film is about you anyway, and it isn’t kind.' } },
        { label: 'Turn it down. The work is enough now.', fx: { trait: { spotlight: -15 }, burnout: -8 }, text: 'You surprise yourself. Maybe you don’t need the cameras anymore.' },
      ] },
    { motive: 'justice', w: at(10), title: 'The System', scene: 'paper', art: 'press', sfx: 'BANG.',
      text: 'The district attorney, the last honest one, offers you a job: special investigator, with a badge. You could fix the system from inside, the one you swore failed everyone.',
      choices: [
        { label: 'Take the badge', fx: { gov: 15, flag: 'govSalary', trait: { mercy: 6 }, log: 'Took a badge to fix the system from inside.', w: 4 }, text: 'Paperwork. So much paperwork. But three crooked judges are gone by Christmas.' },
        { label: 'Stay outside it', fx: { city: 6, gov: -6 }, text: 'Somebody has to keep them honest from the outside.' },
      ] },
    { motive: 'revenge', w: at(9), title: 'The Name on the List', scene: 'night', art: 'villain', sfx: '…', needs: ['newVillain'],
      villain: () => ({ style: 'mastermind', power: 58, origin: 'the one who took everything from you', gimmick: 'an alibi for every night of their life' }),
      text: 'After all these years, you finally know who it was. {villain}. Old now, respectable, with grandchildren and a charity foundation. They don’t even remember your face.',
      choices: [
        { label: 'Make them remember', fx: { addRival: true, rival: 'dead', trait: { mercy: -30 }, burnout: -10, gov: -10, log: 'Found the one who took everything from them, and ended it.', w: 7 }, text: 'It’s over. You thought it would feel like something. It doesn’t.' },
        { label: 'Put them in front of a judge', check: { stat: 'wits', diff: 55 }, fx: { addRival: true, rival: 'jailed', trait: { mercy: 12 }, gov: 10, burnout: -20, log: 'Found the one who took everything from them, and let the law do it.', w: 7 }, text: 'Twenty years to life. You sit in the back of the courtroom every day of the trial.', fail: { fx: { addRival: true, rivalGrudge: 30, burnout: 12 }, text: 'Their lawyers are too good. They walk, and now they know your face.' } },
        { label: 'Walk away. You’re not who you were.', fx: { trait: { mercy: 20 }, burnout: -25, log: 'Found the one who took everything from them, and let it go.', w: 6 }, text: 'You leave them to their grandchildren. It is the hardest thing you have ever done, and you feel lighter than you have in years.' },
      ] },
    { motive: 'guilt', w: at(8), title: 'The One You Didn’t Stop', scene: 'paper', art: 'home', sfx: '…',
      text: 'The family of the person who died because you let that thief run past you, all those years ago, has found out who you are. They’ve asked to meet you.',
      choices: [
        { label: 'Go, and tell them everything', fx: { burnout: -18, trait: { honesty: 12 }, exposure: 6, log: 'Faced the family of the one they didn’t save.', w: 5 }, text: 'They don’t forgive you, exactly. But they tell you about the person you didn’t know, and you finally get to mourn them.' },
        { label: 'Send a letter instead', fx: { burnout: -6 }, text: 'You rewrite it forty times. They write back once.' },
        { label: 'You can’t face them', fx: { burnout: 10 }, text: 'You go on patrol instead. You save eleven people. It doesn’t help.' },
      ] },
    { motive: 'promise', w: at(9), title: 'The Letter', scene: 'yellow', art: 'home', sfx: '…',
      text: 'A lawyer hands you an envelope that was supposed to be opened “after ten years.” It’s from the person you made your promise to. The handwriting still makes your chest hurt.',
      choices: [
        { label: 'Open it now', fx: { burnout: -20, charm: 3, log: 'Read a letter ten years in the making.', w: 5 }, text: '“I knew you’d keep your promise. Now make me one more: don’t forget to live.”' },
        { label: 'Save it for the day you retire', fx: { flag: 'letterSaved', burnout: -6 }, text: 'You keep it in the costume, over your heart, unopened.' },
      ] },
    { motive: 'thrill', w: at(8), title: 'Adrenaline', scene: 'red', art: 'city', sfx: 'WHOOOSH',
      text: 'You’ve started taking stupid risks just to feel something: no net, no backup, no plan. Last night you jumped off a bridge before checking what was under it.',
      choices: [
        { label: 'Admit you have a problem', fx: { burnout: -10, trait: { team: 6 }, log: 'Admitted they were chasing the danger, not the good.', w: 3 }, text: 'You start telling someone where you’re going every night. It helps more than you expected.' },
        { label: 'Take up something even more dangerous', fx: { power: 3, injury: 'random', media: 6 }, text: 'Skydiving without a parachute is a real hobby now. Yours, specifically.' },
      ] },
    { motive: 'money', w: at(8), title: 'The Offer', scene: 'magenta', art: 'money', sfx: 'KA-CHING',
      text: 'A man in a very expensive suit offers you more money than you’ve made in your whole career, just to look the other way on one shipment. One night. Nobody gets hurt. Probably.',
      choices: [
        { label: 'Take the money', fx: { cash: 80, trait: { honesty: -25 }, seed: 'bribe_taken', log: 'Took a bribe to look the other way.', w: 5 }, text: 'You buy a house. You don’t ask what was in the shipment.' },
        { label: 'Take the money, then bust the shipment', check: { stat: 'wits', diff: 58 }, fx: { cash: 40, gov: 8, win: 1, trait: { honesty: -6 } }, text: 'You keep half the money and all the evidence. The man in the suit is not pleased.', fail: { fx: { injury: 'major', cash: 10 }, text: 'They were expecting that.' } },
        { label: 'Say no. It stopped being about money a long time ago.', fx: { trait: { honesty: 15 }, city: 6, burnout: -6 }, text: 'You realize you haven’t cashed a reward check in years.' },
      ] },
    { motive: 'faith', w: at(10), title: 'The Silence', scene: 'night', art: 'home', sfx: '…',
      text: 'You believed you were given this for a reason. Then you lost someone you couldn’t save, and for the first time, you can’t feel the reason anymore.',
      choices: [
        { label: 'Keep going on faith alone', fx: { burnout: 8, city: 4, trait: { mercy: 6 } }, text: 'You go out every night anyway. Some nights that is what faith is.' },
        { label: 'Talk to someone', fx: { burnout: -14, bondAll: 5 }, text: 'An old priest, a bartender, a friend. It doesn’t matter who. It helps.' },
        { label: 'Decide the reason was always you', fx: { power: 3, trait: { spotlight: 8 } }, text: 'Nobody gave you anything. You chose this. It feels lonely, and strong.' },
      ] },
    { motive: 'love', w: at(9), needs: ['loved'], title: 'Still Believing', scene: 'magenta', art: 'home', sfx: '♥',
      text: 'The person you did this for figured out it’s you. {rel} sits across from you at the kitchen table, holding a newspaper with your picture on it.',
      choices: [
        { label: '“It was always for you.”', fx: { bond: 25, exposure: 5, burnout: -15, log: 'Told {rel} they were the reason.', w: 5 }, text: 'They cry, and then they laugh, and then they ask if you can fly them somewhere.' },
        { label: 'Deny it', check: { stat: 'charm', diff: 55 }, fx: { bond: -5, exposure: -5 }, text: 'They pretend to believe you. They keep the newspaper.', fail: { fx: { bond: -15 }, text: '“You’re lying to me. You never lie to me.”' } },
      ] },
    { motive: 'redemption', w: at(9), title: 'The Ledger', scene: 'paper', art: 'home', sfx: '…',
      text: 'The person you hurt, the reason you started all this, is out of the hospital, out of prison or out of hiding, depending on how you tell the story. They want to see what you’ve become.',
      choices: [
        { label: 'Show them', fx: { burnout: -18, trait: { honesty: 10 }, city: 4, log: 'Showed the person they wronged what they had become.', w: 5 }, text: 'You take them on patrol. They watch you pull a kid out of the river. On the way back, they finally say your name.' },
        { label: 'You haven’t earned it yet', fx: { burnout: 6, saves: 20 }, text: 'You write back: “Not yet.” Then you go out and work twice as hard.' },
      ] },
    { motive: 'prove', w: at(9), title: 'Homecoming', scene: 'yellow', art: 'crowd', sfx: 'CHEERS',
      text: 'Your old high school wants to name its gym after {hero}. The principal who called you “a waste of potential” is giving the speech.',
      choices: [
        { label: 'Show up and be gracious', fx: { city: 8, media: 6, trait: { mercy: 6 }, burnout: -10 }, text: 'You shake their hand. They have no idea. It is the best revenge there is.' },
        { label: 'Show up and let them know', fx: { media: 10, exposure: 12, trait: { spotlight: 10 } }, text: 'You lean in and say your real name. The principal drops the microphone.' },
        { label: 'Skip it. You stopped needing that.', fx: { burnout: -12, trait: { spotlight: -8 } }, text: 'You spend the night at a youth center instead. Nobody takes pictures.' },
      ] },
  ];
  const cbBribe = {
    id: 'cb_bribe_taken', seed: 'bribe_taken', title: 'What Was in the Shipment', scene: 'red', art: 'press', sfx: 'THUD',
    text: 'You finally find out what was in the shipment you let through. Guns. Forty of them. One was used at {place} this morning.',
    choices: [
      { label: 'Confess publicly', fx: { scandal: 1, trait: { honesty: 20 }, cash: -40, burnout: -10 }, text: 'You give the money back to the victims’ families. All of it, and more.' },
      { label: 'Hunt down every gun', fx: { saves: 20, burnout: 15, body: -15 }, text: 'You get thirty-eight of them back. You never find the last two.' },
    ],
  };

  // ---------------------------------------------------------------- day jobs
  const JOBS = [
    { id: 'photo', label: 'Freelance Photographer', place: 'the darkroom', pay: 1, ranks: ['freelancer', 'staff photographer', 'photo editor', 'award-winning photojournalist'], blurb: 'Nobody gets better pictures of the hero than you do. Funny, that.' },
    { id: 'fire', label: 'Firefighter', place: 'the firehouse', pay: 2, ranks: ['probie', 'firefighter', 'lieutenant', 'captain'], blurb: 'Running into burning buildings is the day job. Try explaining the night job.' },
    { id: 'lawyer', label: 'Public Defender', place: 'the courthouse', pay: 2, ranks: ['junior attorney', 'trial attorney', 'senior counsel', 'chief public defender'], blurb: 'By night you catch them. By day you defend them.' },
    { id: 'bar', label: 'Bartender', place: 'the bar', pay: 1, ranks: ['barback', 'bartender', 'head bartender', 'owner'], blurb: 'Every secret in the city gets told over your counter after midnight.' },
    { id: 'mechanic', label: 'Mechanic', place: 'the garage', pay: 1, ranks: ['apprentice', 'mechanic', 'shop foreman', 'owner'], blurb: 'Grease under your nails, and the only person who can fix the hero car.' },
    { id: 'social', label: 'Social Worker', place: 'the family services office', pay: 1, ranks: ['caseworker', 'senior caseworker', 'supervisor', 'director'], blurb: 'You save people by day too. It’s slower, and it hurts more.' },
    { id: 'curator', label: 'Museum Curator', place: 'the museum', pay: 2, ranks: ['assistant curator', 'curator', 'chief curator', 'museum director'], blurb: 'Ancient artifacts, cursed relics and a night guard who asks too many questions.' },
  ];
  for (const j of JOBS) if (!HC.world.JOBS.some((x) => x.id === j.id)) HC.world.JOBS.splice(HC.world.JOBS.length - 1, 0, j);

  const JOB_EVENTS = [
    // photographer
    { id: 'photo_self', job: 'photo', title: 'Exclusive', scene: 'magenta', art: 'press', sfx: 'CLICK',
      text: 'The {paper} will pay triple for a close-up of {hero}. You are the only photographer in the city who could get one. Easily.',
      choices: [
        { label: 'Stage the perfect shot of yourself', check: { stat: 'wits', diff: 50 }, fx: { cash: 12, media: 6, job: 'promote' }, text: 'A timer, a rooftop, a heroic pose. It runs on the front page and you get a raise.', fail: { fx: { exposure: 15, cash: 4 }, text: 'Your editor notices the photo was taken from exactly where you were standing. “Lucky angle,” they say, slowly.' } },
        { label: 'Refuse. It feels like lying.', fx: { trait: { honesty: 8 }, cash: -2 }, text: 'Your rival at the paper gets a blurry shot instead. It sells anyway.' },
      ] },
    { id: 'photo_evidence', job: 'photo', title: 'The Negative', scene: 'night', art: 'press', sfx: 'DRIP', tags: ['mystery'],
      text: 'Developing last week’s film, you notice a face in the background of a crime scene: the same face, at three different crime scenes, always watching.',
      choices: [
        { label: 'Follow the watcher', check: { stat: 'wits', diff: 52 }, fx: { win: 1, saves: 3, gov: 5, job: 'promote' }, text: 'An arsonist who likes to watch. Your photos put them away, under your civilian name.', fail: { fx: { burnout: 6 }, text: 'They notice you noticing. The watcher disappears.' } },
        { label: 'Give the negatives to the police', fx: { gov: 6 }, text: 'The detectives are grateful, and a little confused about how you keep being there.' },
      ] },
    // firefighter
    { id: 'fire_both', job: 'fire', title: 'Two Uniforms', scene: 'red', art: 'fire', sfx: 'FWOOSH', tags: ['fire', 'rescue'],
      text: 'Your engine company is first on scene at a warehouse fire. There’s someone trapped on the fifth floor, and the ladder won’t reach. You could reach them. In about four seconds.',
      choices: [
        { label: 'Do it by the book, with your crew', check: { stat: 'power', diff: 52 }, fx: { saves: 12, job: 'promote', bondAll: 2 }, text: 'You go up the inside stairs with a hose team. It’s slow, and it’s how you were trained, and everyone gets out.', fail: { fx: { saves: 8, casualties: 1, burnout: 10 }, text: 'By the book isn’t fast enough. You know exactly how fast you could have been.' } },
        { label: 'Slip away and change', fx: { saves: 14, city: 5, job: 'fired', exposure: 6 }, text: 'You save them, and your captain notices you were gone for the whole fire. That’s the end of the job.' },
      ] },
    { id: 'fire_captain', job: 'fire', title: 'The Captain Knows', scene: 'yellow', art: 'hero', sfx: '…',
      text: 'Your captain corners you in the engine bay. “I’ve been doing this thirty years. Nobody walks out of a flashover without a scratch. Nobody but you and {hero}.”',
      choices: [
        { label: 'Tell them the truth', fx: { exposure: 8, flag: 'captainKnows', burnout: -8, job: 'promote' }, text: 'They nod once. From then on, your shifts line up with the bad nights.' },
        { label: 'Laugh it off', check: { stat: 'charm', diff: 50 }, fx: { exposure: -4 }, text: '“Lucky, I guess.” They don’t believe you, but they let it go.', fail: { fx: { exposure: 12 }, text: 'They don’t let it go.' } },
      ] },
    // public defender
    { id: 'law_client', job: 'lawyer', title: 'Your Client', scene: 'paper', art: 'press', sfx: 'BANG', needs: ['jailedRival'],
      text: 'Your newest case file lands on the desk: you’ve been appointed to defend {rival}, whom you personally put in that cell.',
      choices: [
        { label: 'Give them the best defense you can', fx: { trait: { honesty: 10, mercy: 8 }, gov: 4, rivalGrudge: -15, job: 'promote' }, text: 'You get the sentence reduced. {rival} studies your face across the table for a long time.' },
        { label: 'Recuse yourself', fx: { trait: { honesty: 4 } }, text: 'Conflict of interest. You don’t explain which kind.' },
        { label: 'Throw the case', fx: { trait: { honesty: -20 }, rivalGrudge: 10, seed: 'thrown_case' }, text: 'They get the maximum. Somewhere a bar association starts asking questions.' },
      ] },
    { id: 'cb_thrown_case', seed: 'thrown_case', title: 'Appeal', scene: 'paper', art: 'press', sfx: 'THUD',
      text: 'The appeals court just threw out the conviction you deliberately lost. Ineffective counsel. Your name is in the ruling.',
      choices: [
        { label: 'Face the bar association', fx: { job: 'fired', trait: { honesty: 10 }, media: -6 }, text: 'You lose your license. You keep your conscience, what’s left of it.' },
        { label: 'Fight it', check: { stat: 'charm', diff: 60 }, fx: { media: -3 }, text: 'Somehow, you keep your job.', fail: { fx: { job: 'fired', scandal: 1 }, text: 'Disbarred, and on the evening news.' } },
      ] },
    { id: 'law_innocent', job: 'lawyer', title: 'Wrong Man', scene: 'night', art: 'city', sfx: '…', tags: ['mystery'],
      text: 'Your client swears they’re innocent. They all do. But this one is facing life, and the evidence has a smell to it.',
      choices: [
        { label: 'Investigate it as {hero}', check: { stat: 'wits', diff: 54 }, fx: { gov: 6, city: 6, job: 'promote', trait: { mercy: 6 }, log: 'Proved a client innocent, in two different costumes.', w: 3 }, text: 'A crooked lab tech and a planted glove. Your client walks out a free person.', fail: { fx: { burnout: 10 }, text: 'You can’t prove it. They get life. You visit them every month.' } },
        { label: 'Take the plea deal', fx: { burnout: 6 }, text: 'Twelve years instead of life. It’s the smart play. It doesn’t feel like one.' },
      ] },
    // bartender
    { id: 'bar_whisper', job: 'bar', title: 'Last Call', scene: 'night', art: 'city', sfx: 'CLINK', tags: ['mystery'],
      text: 'Two regulars are drinking too much and talking too loud about a job on Friday. One of them has a tattoo you’ve seen on {rival}’s crew.',
      needs: ['rival'],
      choices: [
        { label: 'Keep pouring and listening', check: { stat: 'charm', diff: 48 }, fx: { wits: 2, encounter: 1, win: 1, rival: 'jailed', city: 5 }, text: 'By last call you know the time, the place and the getaway route. Friday goes badly for {rival}.', fail: { fx: { exposure: 6 }, text: 'One of them notices how interested you are.' } },
        { label: 'Cut them off and call a cab', fx: { trait: { mercy: 4 }, job: 'promote' }, text: 'Good bartending, bad detective work.' },
      ] },
    { id: 'bar_fight', job: 'bar', title: 'Bar Fight', scene: 'red', art: 'crowd', sfx: 'CRASH', tags: ['fight'],
      text: 'A bachelor party just started a brawl in your bar. Your boss is hiding in the office. You could end this in about two seconds, which is exactly the problem.',
      choices: [
        { label: 'Break it up like a normal bartender', check: { stat: 'charm', diff: 50 }, fx: { job: 'promote', cash: 3 }, text: 'You yell, you threaten, you turn the lights on. It works.', fail: { fx: { injury: 'minor', cash: -3 }, text: 'Somebody breaks a bottle on your head. You have to pretend it hurt more than it did.' } },
        { label: 'End it in two seconds', fx: { exposure: 12, win: 1, job: 'promote' }, text: 'Six grown men on the floor. The regulars stare at you. Tips have never been better.' },
      ] },
    // mechanic
    { id: 'mech_car', job: 'mechanic', title: 'The Car', scene: 'cyan', art: 'money', sfx: 'VROOM',
      text: 'You’ve been building something in the back of the garage after hours: armored, fast, and very, very black. It’s almost done.',
      choices: [
        { label: 'Finish it', fx: { cash: -12, gear: 'boots', media: 6, log: 'Built a hero car in the back of the garage.', w: 3 }, text: 'It isn’t exactly jet boots, but it does the job of them. The kids on the block lose their minds.' },
        { label: 'Sell it to a collector', fx: { cash: 30 }, text: 'A tech billionaire pays cash. You see it on television a month later and wince.' },
      ] },
    { id: 'mech_villain', job: 'mechanic', title: 'Customer', scene: 'night', art: 'villain', sfx: 'CLANK', needs: ['rival'],
      text: '{rival} pulls a van into your garage at 2 a.m. and needs a transmission by morning. They don’t recognize you without the mask.',
      choices: [
        { label: 'Fix it, and plant a tracker', check: { stat: 'wits', diff: 50 }, fx: { tracked: true, encounter: 1, cash: 4 }, text: 'They pay in cash and drive straight to their hideout. So do you.', fail: { fx: { exposure: 8 }, text: 'They find the tracker at the first red light. They know where you work now.' } },
        { label: 'Sabotage the brakes', fx: { trait: { mercy: -12 }, encounter: 1, win: 1, rival: 'jailed', city: 3 }, text: 'They don’t get far. The police find them in a ditch, alive and furious.' },
      ] },
    // social worker
    { id: 'social_case', job: 'social', title: 'Caseload', scene: 'paper', art: 'home', sfx: '…',
      text: 'One of your kids, a fourteen-year-old named {civ}, just ran away from a foster placement you signed off on. It’s snowing.',
      choices: [
        { label: 'Find them tonight, in costume', check: { stat: 'wits', diff: 45 }, fx: { saves: 1, burnout: -4, job: 'promote', trait: { mercy: 8 } }, text: 'Under the overpass, freezing. You bring them to a better home. They tell everyone {hero} found them.', fail: { fx: { burnout: 10 }, text: 'You find them three days later, in a hospital. They’ll be okay. You won’t, for a while.' } },
        { label: 'Follow procedure', fx: { gov: 3, burnout: 6 }, text: 'You file the report. You don’t sleep.' },
      ] },
    { id: 'social_villain_kid', job: 'social', title: 'The Villain’s Kid', scene: 'yellow', art: 'home', sfx: '…', needs: ['rival'],
      text: 'Your new case is a nine-year-old whose parent is in prison. The parent is {rival}. The kid has a drawing of {hero} on their bedroom wall, with the face scribbled out.',
      choices: [
        { label: 'Be there for the kid, as yourself', fx: { trait: { mercy: 12 }, rivalGrudge: -10, burnout: 4, seed: 'villain_kid' }, text: 'You take them to the zoo on Saturdays. They start drawing faces on the hero again.' },
        { label: 'Transfer the case', fx: { burnout: -2 }, text: 'Too close. Somebody else takes it. You check on them anyway.' },
      ] },
    { id: 'cb_villain_kid', seed: 'villain_kid', title: 'Graduation', scene: 'yellow', art: 'crowd', sfx: 'HOORAY',
      text: 'The villain’s kid you used to take to the zoo just graduated at the top of their class. They sent you an invitation, addressed to your real name.',
      choices: [
        { label: 'Go', fx: { burnout: -18, city: 4 }, text: 'In the speech they thank “someone who showed up.” You cry in the back row.' },
      ] },
    // curator
    { id: 'cur_relic', job: 'curator', title: 'Acquisitions', scene: 'purple', art: 'city', sfx: 'HMMMM', tags: ['mystery'],
      text: 'A new acquisition arrived at the museum: a bronze mask from a sunken temple. The night guard swears it moves when nobody’s looking, and this morning it was facing the other way.',
      choices: [
        { label: 'Study it after hours', check: { stat: 'wits', diff: 54 }, fx: { wits: 3, job: 'promote', log: 'Uncovered the secret of a cursed museum mask.', w: 3 }, text: 'It isn’t cursed. It’s a lock. What it locked is very old, and still asleep. You make sure it stays that way.', fail: { fx: { burnout: 10, injury: 'minor' }, text: 'It is absolutely cursed. You don’t sleep for a week.' } },
        { label: 'Send it back where it came from', fx: { trait: { honesty: 6 }, cash: -4 }, text: 'The board is furious about the shipping costs. The guard is very relieved.' },
      ] },
    { id: 'cur_heist', job: 'curator', title: 'The Gala Heist', scene: 'magenta', art: 'crowd', sfx: 'CRASH', tags: ['fight', 'crowd'],
      text: 'During the museum’s black-tie gala, thieves rappel through the skylight for the crown jewels exhibit. You’re holding a tray of champagne and wearing a name tag.',
      choices: [
        { label: 'Hit the lights and change in the dark', check: { stat: 'power', diff: 52 }, fx: { win: 1, saves: 20, city: 6, media: 6 }, text: 'Lights out. Lights on. The thieves are tied up in velvet rope, and the curator is nowhere to be seen.', fail: { fx: { casualties: 1, exposure: 10 }, text: 'You get the jewels back. Someone got a photo of your face in the dark.' } },
        { label: 'Stay the curator. Get the guests out.', fx: { saves: 25, job: 'promote', gov: 3 }, text: 'Two hundred guests out the back in four minutes. The jewels are gone. The board gives you a medal anyway.' },
      ] },
  ];

  HC.lives = { MOTIVES, motivesFor };
  HC.events.add(PAYOFFS.map((p) => Object.assign({ id: 'motive_' + p.motive, once: true, kindLabel: 'Why you started', cd: 0 }, p, { w: p.w })).concat([cbBribe], JOB_EVENTS));
})((globalThis.HC = globalThis.HC || {}));
