// Stories that grow out of what the player did: callbacks to old choices,
// events unlocked by the hero's reputation, and the rarer ways a career ends.
//
// Callback events have `seed: '<id>'`. A choice plants the seed with
// fx.seed, and the engine brings the payoff back three to six issues later
// with the original context (the same {civ}, {place} and {rival}).
(function (HC) {
  'use strict';

  const CALLBACKS = [
    { id: 'cb_spared_thug', seed: 'spared_thug', title: 'The Informant', scene: 'night', art: 'city', sfx: 'PSST',
      text: 'One of the bank robbers you talked down years ago is out on parole. He finds you on a rooftop. “You didn’t shoot me when you could have. So I’m giving you something.”',
      choices: [
        { label: 'Hear him out', check: { stat: 'wits', diff: 45 }, fx: { gov: 6, city: 5, saves: 12, wits: 2, log: 'A robber they once spared tipped them off to a bombing.', w: 4 }, text: 'A bomb under the courthouse steps. You find it with nine minutes to spare.', fail: { fx: { burnout: 6 }, text: 'The tip is good, but you’re too late to use it.' } },
        { label: 'Once a crook, always a crook', fx: { trait: { mercy: -6 }, city: -3 }, text: 'You leave. The next week, the courthouse steps are rubble.' },
      ] },
    { id: 'cb_mittens_kid', seed: 'mittens_kid', title: 'Mittens’ Owner', scene: 'yellow', art: 'crowd', sfx: 'MEOW',
      text: 'The kid whose cat you rescued, {civ}, is a teenager now. They run a {hero} fan club with four hundred members and a newsletter.',
      choices: [
        { label: 'Surprise the fan club meeting', fx: { city: 8, media: 6, burnout: -8, trait: { spotlight: 4 } }, text: 'Four hundred teenagers scream at once. Mittens, now very old, sleeps through it.' },
        { label: 'Offer {civ} a job as your sidekick', when: (run, q) => !q.has('sidekick'), fx: { addRel: { role: 'sidekick', name: '{civ}' }, gov: -3 }, text: 'They already have a costume. They’ve had one for years.' },
      ] },
    { id: 'cb_snubbed_kid', seed: 'snubbed_kid', title: 'The Kid You Walked Past', scene: 'purple', art: 'villain', sfx: 'MEOW…', needs: ['newVillain'],
      villain: (run, ctx) => ({ style: 'mystic', name: 'Mister Whiskers', realName: ctx.civ, origin: 'the crying child you once walked past', gimmick: 'an army of feral cats' }),
      text: 'Years ago you ignored a crying child with a cat stuck in a tree. That child is grown now, has powers, and a very long memory.',
      say: 'You didn’t even stop, {hero}.',
      choices: [
        { label: 'Apologize, sincerely', check: { stat: 'charm', diff: 55 }, fx: { addRival: true, rival: 'reformed', trait: { mercy: 10, honesty: 6 }, log: 'Apologized to the grown-up child they once ignored, and stopped a villain before it started.', w: 5 }, text: 'You say you were wrong. They cry. So, a little, do you.', fail: { fx: { addRival: true, rivalGrudge: 30 }, text: '“Too late.” Forty cats hiss at once.' } },
        { label: 'Stop them', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed' }, text: 'Cat hair everywhere, but they go quietly.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'minor' }, text: 'So many cats.' } },
      ] },
    { id: 'cb_riot_force', seed: 'riot_force', title: 'The Teenager', scene: 'paper', art: 'press', sfx: 'GAVEL',
      text: 'The teenager you tackled during the riots is a civil rights lawyer now. They’re suing you, and they have the footage.',
      choices: [
        { label: 'Apologize in public', fx: { city: 10, gov: -3, trait: { mercy: 10, honesty: 8 }, log: 'Publicly apologized to the teenager they tackled in the riots.', w: 4 }, text: 'You meet her on the courthouse steps and say you were wrong. She drops the case, and later you become friends.' },
        { label: 'Settle quietly', fx: { cash: -25, trait: { honesty: -4 } }, text: 'A check and a nondisclosure agreement. The footage still exists.' },
        { label: 'Fight it in court', check: { stat: 'charm', diff: 60 }, fx: { gov: 6, city: -6 }, text: 'You win. Half the city decides you’re the bad guy.', fail: { fx: { cash: -40, city: -10, scandal: 1 }, text: 'You lose, badly, on live TV.' } },
      ] },
    { id: 'cb_riot_stand', seed: 'riot_stand', title: 'The Mural', scene: 'yellow', art: 'crowd', sfx: 'SPLAT',
      text: 'The south side neighborhood where you stood between the rioters and the police painted a four-story mural of you. It’s being unveiled today.',
      choices: [
        { label: 'Show up to the unveiling', fx: { city: 10, burnout: -12, exposure: 4 }, text: 'The painter gave you slightly better cheekbones. You’ll take it.' },
        { label: 'Watch from a rooftop', fx: { burnout: -8, trait: { spotlight: -4 } }, text: 'You watch a kid point up at the mural and put on a paper mask.' },
      ] },
    { id: 'cb_cops_exposed', seed: 'cops_exposed', title: 'Payback', scene: 'night', art: 'city', sfx: 'BLAM BLAM', tags: ['fight'],
      text: 'Two of the detectives you exposed got out early. They’ve been waiting in your alley with shotguns.',
      choices: [
        { label: 'Take them down', check: { stat: 'power', diff: 50 }, fx: { win: 1, gov: 5, city: 4 }, text: 'Two ex-cops, zip-tied to their own squad car.', fail: { fx: { injury: 'major', gov: -3 }, text: 'Buckshot at close range.' } },
        { label: 'Record everything and let the new chief handle it', check: { stat: 'wits', diff: 50 }, fx: { gov: 10, trait: { honesty: 6 } }, text: 'Your recording puts them away for good, and takes their captain down with them.', fail: { fx: { injury: 'minor' }, text: 'They see the camera.' } },
      ] },
    { id: 'cb_first_contact', seed: 'first_contact', title: 'They’re Back', scene: 'purple', art: 'city', sfx: 'VWORP',
      text: 'The visitors you talked to years ago return. They brought a gift, and a warning about something else heading this way.',
      choices: [
        { label: 'Accept the gift', fx: { power: 5, wits: 4, log: 'Received a gift from the visitors they had first contacted.', w: 5 }, text: 'A small crystal. When you hold it, you understand things.' },
        { label: 'Share the warning with the world', fx: { gov: 12, media: 10, trait: { team: 8 } }, text: 'Every nation starts watching the sky together. It’s almost nice.' },
      ] },
    { id: 'cb_copycat_quit', seed: 'copycat_quit', title: 'The Kid Who Listened', scene: 'cyan', art: 'hospital', sfx: 'WEE-OO',
      text: 'The copycat kid took your advice and left the vigilante stuff to the pros. They’re a paramedic now, and tonight their ambulance is the one that finds you in the rubble.',
      choices: [
        { label: 'Let them patch you up', fx: { body: 25, heal: 3, burnout: -8 }, text: '“You told me to leave it to the pros. So here I am.”' },
        { label: 'Tell them they were a better hero than you', fx: { city: 4, trait: { mercy: 6 }, burnout: -4 }, text: 'They laugh. They also don’t disagree.' },
      ] },
    { id: 'cb_registered', seed: 'registered', title: 'A Favor', scene: 'paper', art: 'press', sfx: 'RING',
      text: 'You registered, so now they have your number. The Department of Superhuman Affairs needs you to break up a protest outside a federal building. Peacefully, they say.',
      choices: [
        { label: 'Do it', fx: { gov: 10, city: -10, trait: { mercy: -10 }, scandal: 1 }, text: 'It isn’t peaceful. The photos are everywhere.' },
        { label: 'Refuse and tear up your registration', fx: { gov: -15, city: 8, flag: 'outlaw', unflag: 'registered', trait: { honesty: 6 }, log: 'Tore up their federal registration on live TV.', w: 5 }, text: 'You tear it up on the courthouse steps. The crowd chants your name.' },
      ] },
    { id: 'cb_endorsed_winner', seed: 'endorsed_winner', title: 'Indicted', scene: 'paper', art: 'press', sfx: 'FLASH',
      text: 'The mayor you endorsed has been indicted for taking bribes. The reporters want to know what you knew.',
      choices: [
        { label: 'Denounce the mayor', fx: { media: 6, gov: -6, trait: { honesty: 8 } }, text: '“I was wrong about him.” The papers respect it.' },
        { label: 'Stand by the mayor', fx: { gov: 6, media: -10, trait: { honesty: -8 }, scandal: 1 }, text: 'He’s convicted anyway, and your name is in the transcript.' },
      ] },
    { id: 'cb_gala_billionaire', seed: 'gala_billionaire', title: 'The Investor', scene: 'magenta', art: 'money', sfx: 'KA-CHING',
      text: 'One of the billionaires from the gala wants to fund your hideout. “No strings. Well. Very small strings.”',
      choices: [
        { label: 'Take the money', fx: { hq: { med: 1, lab: 1 }, trait: { honesty: -4 }, seed: 'billionaire_strings' }, text: 'A medical bay and a lab by Tuesday. The billionaire texts you a lot now.' },
        { label: 'No strings means no deal', fx: { trait: { honesty: 6 } }, text: 'He respects it. He also funds your rival instead.' },
      ] },
    { id: 'cb_billionaire_strings', seed: 'billionaire_strings', title: 'The Strings', scene: 'magenta', art: 'money', sfx: 'TUG',
      text: 'The billionaire who built your medical bay calls in the favor: his son is in jail for a hit-and-run. He’d like the evidence to disappear.',
      choices: [
        { label: 'Refuse, and pay him back', fx: { cash: -30, trait: { honesty: 10 } }, text: 'You write a check you can’t afford. It’s worth it.' },
        { label: 'Make it disappear', fx: { cash: 10, gov: -8, trait: { honesty: -15, mercy: -6 }, scandal: 1, log: 'Destroyed evidence for a billionaire’s son.', w: 4 }, text: 'The boy walks. The family of the woman he hit never gets justice.' },
      ] },
    { id: 'cb_hospital_kid', seed: 'hospital_kid', title: 'Room 312, Years Later', scene: 'cyan', art: 'hospital', sfx: '♥',
      text: '{civ}, the kid from the children’s cancer ward, survived. They’re a surgeon now, and today they’re operating on you.',
      choices: [
        { label: 'Trust them with the old injury', fx: { cureChronic: true, body: 20, burnout: -10, log: 'Was operated on by the kid they once visited in the cancer ward.', w: 5 }, text: 'They fix what three other surgeons couldn’t. You still have the card trick he taught you.' },
        { label: 'Just catch up', fx: { burnout: -12 }, text: 'They still have the signed photo, framed in their office.' },
      ] },
    { id: 'cb_mob_money', seed: 'mob_money', title: 'The Guns', scene: 'red', art: 'city', sfx: 'BRRRAT', tags: ['fight'],
      text: 'The shipment you let through for the Delvecchios armed both sides of a gang war. There were fourteen funerals this month.',
      choices: [
        { label: 'Confess publicly', fx: { scandal: 1, city: -6, trait: { honesty: 15 }, burnout: -6, log: 'Confessed to letting mob guns into the city.', w: 5 }, text: 'You tell the whole truth. Some forgive you. Many don’t.' },
        { label: 'End the war yourself', check: { stat: 'power', diff: 58 }, fx: { win: 1, city: 8, saves: 30, trait: { mercy: -4 } }, text: 'You go through both gangs in one night.', fail: { fx: { injury: 'major', casualties: 5 }, text: 'Two gangs, one of you.' } },
      ] },
    { id: 'cb_jail_tip', seed: 'jail_tip', title: 'The Warning Was True', scene: 'purple', art: 'villain', sfx: 'CLICK', needs: ['newVillain'],
      villain: () => ({ style: 'mastermind', name: 'The Chairman', origin: 'the bigger player your jailed rival warned you about', gimmick: 'half the city’s debt' }),
      text: 'The villain you visited in prison warned you about a bigger player. Here he is: the Chairman, and he owns the bank that owns your mortgage.',
      choices: [
        { label: 'You were ready for him', check: { stat: 'wits', diff: 'rival', mod: -10 }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', gov: 8 }, text: 'You’ve had a file on him for years. He’s in handcuffs before lunch.', fail: { fx: { addRival: true, cash: -20 }, text: 'He forecloses on your hideout.' } },
      ] },
    { id: 'cb_lied_reporter', seed: 'lied_reporter', title: 'The Exposé', scene: 'paper', art: 'press', sfx: 'THUD',
      text: 'The journalist you fooled with planted evidence has figured it out. The story runs Sunday: “The Hero Who Lies.”',
      choices: [
        { label: 'Come clean before Sunday', fx: { media: -4, exposure: 10, trait: { honesty: 12 } }, text: 'You give them the real story, minus your name. It’s less damaging than the lie.' },
        { label: 'Discredit the journalist', check: { stat: 'wits', diff: 60 }, fx: { trait: { honesty: -10, mercy: -6 } }, text: 'The story dies. So does a good reporter’s career.', fail: { fx: { scandal: 1, media: -12, exposure: 20 }, text: 'It runs, with your attempt to kill it on page two.' } },
      ] },
    { id: 'cb_threatened_reporter', seed: 'threatened_reporter', title: 'The Book', scene: 'paper', art: 'press', sfx: 'THUD',
      text: 'The journalist you threatened wrote a book about it: “Behind the Mask: The Thug in the Cape.” It’s a bestseller.',
      choices: [
        { label: 'Apologize to them directly', fx: { media: 4, trait: { mercy: 8, honesty: 6 } }, text: 'They print your apology in the paperback edition.' },
        { label: 'Sue for libel', check: { stat: 'charm', diff: 60 }, fx: { cash: 15 }, text: 'You win. Nobody believes you did nothing wrong.', fail: { fx: { cash: -25, media: -10 }, text: 'Truth is a defense.' } },
      ] },
    { id: 'cb_evil_twin', seed: 'evil_twin', title: 'The Other You', scene: 'purple', art: 'hero', sfx: 'VWORP',
      text: 'The version of you from another universe, the one you talked down, has come back. “You helped me once. My turn.”',
      choices: [
        { label: 'Team up for a season', fx: { saves: 60, city: 8, power: 3, burnout: -10, log: 'Teamed up with their alternate self from another universe.', w: 5 }, text: 'Two of you. The criminals of {city} have a very bad summer.' },
        { label: 'Send them home to fix their own world', fx: { trait: { mercy: 6 } }, text: 'They go back to rebuild. They send postcards from a dead planet.' },
      ] },
    { id: 'cb_saved_jumper', seed: 'saved_jumper', title: 'The Hotline', scene: 'cyan', art: 'crowd', sfx: 'RING RING',
      text: 'The person you talked off the ledge at {place}, {civ}, now runs a crisis hotline. They’d like you to speak at their fundraiser.',
      choices: [
        { label: 'Speak', fx: { city: 8, burnout: -10, cash: -3 }, text: 'You tell the story from your side. {civ} tells it from theirs. There isn’t a dry eye in the room.' },
        { label: 'Volunteer on the hotline, anonymously', fx: { burnout: -14, trait: { spotlight: -8, mercy: 6 } }, text: 'Thursday nights. Nobody knows the calm voice is you.' },
      ] },
    { id: 'cb_alley_witness', seed: 'alley_witness', title: 'The Witness', scene: 'night', art: 'home', sfx: 'KNOCK',
      text: 'The woman you saved in the alley while out of costume finds your apartment. She knows your face. She needs help: her son owes money to the wrong people.',
      choices: [
        { label: 'Help her son', fx: { exposure: -5, city: 4, win: 1, trait: { mercy: 6 } }, text: 'The son’s debt disappears after a conversation you had with his bookie.' },
        { label: 'Refuse. She has no leverage.', fx: { exposure: 20, trait: { mercy: -6 } }, text: 'She does, it turns out. She tells her whole church.' },
      ] },
    { id: 'cb_betrayed_sponsor', seed: 'betrayed_sponsor', title: 'Corporate Revenge', scene: 'magenta', art: 'money', sfx: 'KA-CHUNK', needs: ['rival'],
      text: (run, ctx) => (ctx.brand || 'Your old sponsor') + ' never forgave you for breaking the contract. They’ve been quietly funding {rival}. The new gear arrived yesterday.',
      choices: [
        { label: 'Expose the funding', check: { stat: 'wits', diff: 55 }, fx: { media: 10, gov: 6, trait: { honesty: 6 }, log: 'Exposed a corporation funding a supervillain.', w: 4 }, text: 'Congressional hearings. The CEO resigns.', fail: { fx: { rivalPower: 8 }, text: 'No paper trail. {rival} is better armed than ever.' } },
        { label: 'Hit {rival} before they learn the new gear', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed' }, text: 'The gear still has the tags on it.', fail: { fx: { encounter: 1, loss: 1, injury: 'major', rivalPower: 8 }, text: 'The gear works.' } },
      ] },
    { id: 'cb_blood_bender', seed: 'blood_bender', title: 'What You Did', scene: 'red', art: 'press', sfx: 'CLICK',
      text: 'The cartel accountant you tortured has a lawyer, and the lawyer has hospital records.',
      choices: [
        { label: 'Confess', fx: { scandal: 1, gov: -10, trait: { honesty: 15, mercy: 6 }, burnout: -6 }, text: 'You tell the truth. The case against the cartel collapses, and so does your reputation.' },
        { label: 'Make the records disappear', fx: { trait: { honesty: -12, mercy: -8 }, burnout: 8 }, text: 'Easy. That’s what scares you.' },
      ] },
    { id: 'cb_diner_man', seed: 'diner_man', title: 'The Man From the Diner', scene: 'yellow', art: 'money', sfx: 'HONK',
      text: 'The man whose heart you restarted in the diner turns out to be the richest developer in {city}. He wants to thank you.',
      choices: [
        { label: 'Ask him to build affordable housing', fx: { city: 12, trait: { mercy: 6 }, log: 'Talked a developer into building affordable housing.', w: 4 }, text: 'Six hundred new apartments. There’s a plaque with your hero name on it.' },
        { label: 'Accept a thank-you check', fx: { cash: 30 }, text: 'A very large check. He also sends a fruit basket every Christmas.' },
      ] },
    { id: 'cb_insurance_fraud', seed: 'insurance_fraud', title: 'The Partner', scene: 'red', art: 'fire', sfx: 'FWOOSH', tags: ['fire'],
      text: 'The arsonist you caught had a partner. The partner just set your apartment building on fire.',
      choices: [
        { label: 'Get everyone out first', fx: { saves: 30, city: 6, cash: -10, exposure: 10 }, text: 'Everyone gets out. Your apartment doesn’t make it.' },
        { label: 'Chase the arsonist', check: { stat: 'power', diff: 50 }, fx: { win: 1, casualties: 2, trait: { mercy: -6 } }, text: 'You catch them. Two neighbors don’t get out.', fail: { fx: { casualties: 2, burnout: 12 }, text: 'You lose them and the building.' } },
      ] },
    { id: 'cb_window_lie', seed: 'window_lie', title: 'The Villain Who Didn’t Exist', scene: 'purple', art: 'villain', sfx: 'KA-BOOM', needs: ['newVillain'],
      villain: () => ({ style: 'tech', name: 'Sonic Boom', origin: 'inspired by a villain you invented to cover your own mistake', gimmick: 'a jetpack that breaks every window in a mile' }),
      text: 'Remember the sonic villain you invented to cover for your broken windows? Someone read the papers and decided to become them.',
      choices: [
        { label: 'Stop your own creation', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed' }, text: 'Under the helmet is a college dropout who just wanted to be famous.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'minor', cash: -10 }, text: 'Another sound barrier broken. Another window bill.' } },
        { label: 'Tell the truth about where the name came from', fx: { addRival: true, trait: { honesty: 12 }, media: -6 }, text: 'The papers love it. Sonic Boom is furious.' },
      ] },
    { id: 'cb_bullet_kid', seed: 'bullet_kid', title: 'The Bullet', scene: 'cyan', art: 'crowd', sfx: 'CLINK',
      text: 'The kid whose bullet you caught mid-air grew up to be a police detective. They found the bullet you left on their windowsill and figured it out.',
      choices: [
        { label: 'Make them your contact on the force', fx: { gov: 8, wits: 3, addRel: { role: 'mentor', name: 'Det. {civ}', alias: 'your inside contact' } }, text: 'Coffee every Tuesday. They have better files than the FBI.' },
        { label: 'Deny everything', fx: { exposure: 5, trait: { honesty: -4 } }, text: 'They smile and put the bullet back in their pocket.' },
      ] },
    { id: 'cb_mind_juror', seed: 'mind_juror', title: 'Tampering', scene: 'night', art: 'hospital', sfx: '…',
      text: 'The juror whose mind you changed has been having headaches ever since. Her doctors can’t find anything wrong.',
      choices: [
        { label: 'Go into her mind and undo it', check: { stat: 'wits', diff: 55 }, fx: { trait: { mercy: 10, honesty: 6 }, burnout: -6 }, text: 'You leave the way you came in, carefully this time. The headaches stop.', fail: { fx: { burnout: 15 }, text: 'You make it worse. You’ll never go into someone’s head uninvited again.' } },
        { label: 'Leave it', fx: { burnout: 10, trait: { mercy: -8 } }, text: 'You tell yourself it’s a side effect of justice.' },
      ] },
    { id: 'cb_hacker_kid', seed: 'hacker_kid', title: 'The Hacker, Grown Up', scene: 'purple', art: 'hero', sfx: 'BEEP', needs: ['newVillain'],
      villain: () => ({ style: 'tech', name: 'Zero Day', origin: 'the teenage hacker who once took over your armor', gimmick: 'every screen in the city' }),
      text: (run) => 'The fifteen-year-old who hacked your armor is twenty-two now. ' + (run.traits.mercy >= 0 ? 'She wants to work for you.' : 'She never forgot how you treated her. She calls herself Zero Day now.'),
      choices: [
        { label: 'Hire her', when: (run) => run.traits.mercy >= 0, fx: { wits: 5, hq: { lab: 1 }, trait: { team: 8 } }, text: 'She rebuilds your whole system in a weekend and complains the entire time.' },
        { label: 'Stop Zero Day', when: (run) => run.traits.mercy < 0, check: { stat: 'wits', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed' }, text: 'You unplug the city to catch her.', fail: { fx: { addRival: true, encounter: 1, loss: 1, cash: -20 }, text: 'She empties your bank account on the way out.' } },
      ] },
    { id: 'cb_armor_war', seed: 'armor_war', title: 'Your Armor, Their War', scene: 'red', art: 'press', sfx: '…',
      text: 'Footage from overseas: soldiers in suits built from your designs, firing on a village.',
      choices: [
        { label: 'Build a kill switch into every suit and use it', check: { stat: 'wits', diff: 58 }, fx: { gov: -15, city: 8, trait: { mercy: 12 }, log: 'Shut down every military suit built from their designs.', w: 6 }, text: 'Two hundred suits power down at once, all over the world.', fail: { fx: { gov: -10, burnout: 12 }, text: 'They already patched it out.' } },
        { label: 'Donate the money to the survivors', fx: { cash: -40, city: 4, burnout: -4 }, text: 'It isn’t enough, and you know it.' },
        { label: 'Not your responsibility', fx: { burnout: 12, trait: { mercy: -10 } }, text: 'You turn off the TV.' },
      ] },
    { id: 'cb_agency_debt', seed: 'agency_debt', title: 'The Gray Man Returns', scene: 'night', art: 'press', sfx: 'CLICK',
      text: 'The man in the gray suit is back. One more job: a foreign scientist, a shadow, a knife. “You’ve done worse for us.”',
      choices: [
        { label: 'Refuse. You’re done.', fx: { gov: -15, burnout: -6, trait: { mercy: 10 }, seed: 'agency_burn' }, text: 'He smiles. “We’ll be in touch.”' },
        { label: 'Do it', fx: { cash: 30, gov: 10, trait: { mercy: -25 }, burnout: 18, log: 'Carried out an assassination for the government.', w: 7 }, text: 'You don’t sleep for a month.' },
      ] },
    { id: 'cb_agency_burn', seed: 'agency_burn', title: 'Burned', scene: 'red', art: 'press', sfx: 'FLASH',
      text: 'The Agency leaks your black-ops file to the press, with your real name on it.',
      choices: [
        { label: 'Own everything you did', fx: { unmask: true, trait: { honesty: 15 }, city: -6, media: 8 }, text: 'You read the file aloud at a press conference. All of it.' },
        { label: 'Call it a forgery', check: { stat: 'charm', diff: 60 }, fx: { exposure: -10, trait: { honesty: -10 } }, text: 'Enough people believe you.', fail: { fx: { unmask: true, scandal: 1 }, text: 'Nobody believes you.' } },
      ] },
    { id: 'cb_rink_kid', seed: 'rink_kid', title: 'Gold', scene: 'cyan', art: 'crowd', sfx: 'CHEERS',
      text: 'One of the kids from the summer ice rink you built just won Olympic gold in figure skating. In her interview, she thanks you by name.',
      choices: [
        { label: 'Watch it again. And again.', fx: { city: 10, media: 8, burnout: -15 }, text: 'You cry every single time.' },
      ] },
    { id: 'cb_blood_money_leak', seed: 'blood_money_leak', title: 'The Ledger', scene: 'paper', art: 'press', sfx: 'THUD',
      text: 'A copy of your father’s gun-running ledger surfaces. It shows you knew and kept the money.',
      choices: [
        { label: 'Give it all away', fx: { cash: -60, city: 10, trait: { honesty: 12 } }, text: 'You’re not rich anymore. You sleep better.' },
        { label: 'Weather the storm', fx: { scandal: 1, media: -10 }, text: 'It passes. People remember.' },
      ] },
    { id: 'cb_cosmic_lie', seed: 'cosmic_lie', title: 'The Widow', scene: 'paper', art: 'home', sfx: '…',
      text: 'The widow of your shuttle’s pilot has read the classified report. She knows you lied at the funeral.',
      choices: [
        { label: 'Apologize and tell her everything', fx: { trait: { honesty: 12 }, burnout: -10, gov: -6 }, text: 'She slaps you, then hugs you. You deserved both.' },
        { label: 'Say NASA made you', fx: { trait: { honesty: -4 }, burnout: 8 }, text: 'It’s true, and it doesn’t help.' },
      ] },
    { id: 'cb_old_crew', seed: 'old_crew', title: 'The Crew Gets Out', scene: 'night', art: 'villain', sfx: 'CRACK', tags: ['fight'],
      text: 'Your old crew is out of prison. They know you were the one who warned the bank.',
      choices: [
        { label: 'Face them together', check: { stat: 'power', diff: 55 }, fx: { win: 1, city: 6 }, text: 'Back to prison they go. They won’t be the last to try.', fail: { fx: { injury: 'major' }, text: 'They still fight dirty.' } },
        { label: 'Offer them jobs', check: { stat: 'charm', diff: 55 }, fx: { trait: { mercy: 12, team: 8 }, city: 4 }, text: 'Three ex-cons now run your hideout’s security. They’re very good at it.', fail: { fx: { injury: 'minor', trait: { mercy: 4 } }, text: 'They take the job offer as an insult.' } },
      ] },
  ];

  // Reputation shapes what happens to you.
  const TRAITS = [
    { id: 'tr_protection', trait: true, title: 'Protection', scene: 'night', art: 'city', sfx: 'CLINK', w: 2.5, once: true, when: (run) => run.traits.mercy <= -30,
      text: 'Shopkeepers on Canal Street have started leaving envelopes at your drop point. “For your trouble.” Crime there is down to zero.',
      choices: [
        { label: 'Take the envelopes', fx: { cash: 20, trait: { honesty: -12 }, gov: -6 }, text: 'You tell yourself it’s a donation. It isn’t.' },
        { label: 'Send the money back with a note', fx: { city: 6, trait: { honesty: 8 } }, text: 'The note says: “I’m not a mob boss.” Some of them aren’t sure.' },
      ] },
    { id: 'tr_interrogation', trait: true, title: 'The Hard Way', scene: 'red', art: 'city', sfx: 'THWACK', w: 2.5, cd: 20, when: (run) => run.traits.mercy <= -40, tags: ['mystery'],
      text: 'A courier knows where the kidnapped kids are being held, and he’s smiling at you.',
      choices: [
        { label: 'Wipe the smile off', fx: { saves: 6, gov: -8, trait: { mercy: -10 }, injury: 'minor', log: 'Beat the location of kidnapped children out of a courier.', w: 3 }, text: 'He talks. The kids get home. The courier needs a new jaw.' },
        { label: 'Stop. Do it the slow way.', check: { stat: 'wits', diff: 55 }, fx: { saves: 6, trait: { mercy: 12 }, gov: 5 }, text: 'You follow him for two days. It works.', fail: { fx: { casualties: 1, burnout: 15, trait: { mercy: 8 } }, text: 'The slow way takes too long for one of them.' } },
      ] },
    { id: 'tr_halfway', trait: true, title: 'Halfway House', scene: 'yellow', art: 'home', sfx: '♥', w: 2.5, once: true, when: (run) => run.traits.mercy >= 30,
      text: 'You could open a halfway house for reformed villains: a place to sleep, a job, someone who believes in them.',
      choices: [
        { label: 'Open it', fx: { cash: -20, city: 6, gov: -4, trait: { mercy: 10 }, flag: 'halfway', log: 'Opened a halfway house for former supervillains.', w: 5 }, text: 'Your first tenant used to rob banks with a ray gun. He makes a great lasagna.' },
        { label: 'Too risky', fx: {}, text: 'You donate to a church instead.' },
      ] },
    { id: 'tr_halfway_rival', trait: true, title: 'A Bed for {rival}', scene: 'yellow', art: 'villain', sfx: 'KNOCK', w: 3, cd: 20, needs: ['jailedRival'], when: (run) => run.flags.halfway,
      text: '{rival} is up for parole, and the board will release them only if someone takes responsibility. Your halfway house has an open bed.',
      choices: [
        { label: 'Sponsor their parole', check: { stat: 'charm', diff: 'rival', mod: -15 }, fx: { rival: 'reformed', city: 6, log: 'Sponsored {rival}’s parole into their halfway house.', w: 5 }, text: '{rival} unpacks one small bag and cries in the shower.', fail: { fx: { rival: 'active', city: -8, rivalGrudge: 10 }, text: '{rival} is gone by morning, with the silverware.' } },
        { label: 'Not this one', fx: { trait: { mercy: -4 } }, text: 'Some people you can’t save.' },
      ] },
    { id: 'tr_blackmail', trait: true, title: 'The Files', scene: 'paper', art: 'money', sfx: 'CLICK', w: 2.5, once: true, when: (run) => run.traits.honesty <= -30,
      text: 'A senator has heard you keep files on everyone in {city}. He’d pay handsomely for the ones on his opponent.',
      choices: [
        { label: 'Sell', fx: { cash: 35, gov: 10, trait: { honesty: -10 }, seed: 'senator_owns' }, text: 'He wins in a landslide. He calls you his friend.' },
        { label: 'Burn the files', fx: { trait: { honesty: 20 }, burnout: -8 }, text: 'Twelve boxes. It takes all night to burn them.' },
      ] },
    { id: 'cb_senator_owns', seed: 'senator_owns', title: 'Owned', scene: 'paper', art: 'press', sfx: 'RING',
      text: 'The senator you helped win now wants a favor: lean on a whistleblower until she drops her story.',
      choices: [
        { label: 'Refuse', fx: { gov: -12, trait: { honesty: 10 } }, text: 'He makes sure your permits are never approved again.' },
        { label: 'Lean on her', fx: { gov: 8, trait: { honesty: -12, mercy: -10 }, scandal: 1 }, text: 'She drops the story. She also writes down your name.' },
      ] },
    { id: 'tr_witness', trait: true, title: 'Testify', scene: 'paper', art: 'press', sfx: 'GAVEL', w: 2.5, once: true, when: (run) => run.traits.honesty >= 30,
      text: 'Everyone knows you don’t lie. The prosecutor wants you to testify against Captain Meridian, a beloved hero who took bribes.',
      choices: [
        { label: 'Testify', fx: { gov: 10, trait: { team: -10, honesty: 6 }, media: 6, log: 'Testified against a corrupt fellow hero.', w: 4 }, text: 'Meridian is convicted. Half the hero community stops speaking to you.' },
        { label: 'Refuse. Heroes don’t turn on heroes.', fx: { trait: { team: 10, honesty: -10 }, gov: -8 }, text: 'Meridian walks. He sends you a fruit basket.' },
      ] },
    { id: 'tr_reality', trait: true, title: 'Cape Life', scene: 'magenta', art: 'press', sfx: 'ROLLING', w: 2.5, once: true, when: (run) => run.traits.spotlight >= 30,
      text: 'A network wants to make a reality show about you: cameras everywhere, twenty-four hours a day. It would be the biggest show on TV.',
      choices: [
        { label: 'Sign', fx: { cash: 45, media: 15, exposure: 25, burnout: 10, trait: { spotlight: 10 }, log: 'Starred in a reality TV show about their life.', w: 4, cover: 'NOW ON TV!' }, text: 'Season one is a smash. Season two, your family moves out.' },
        { label: 'Some things aren’t for sale', fx: { trait: { spotlight: -6 } }, text: 'They make a show about a rival hero instead. It’s bad.' },
      ] },
    { id: 'tr_legend', trait: true, title: 'Urban Legend', scene: 'night', art: 'city', sfx: 'whisper', w: 2.5, once: true, when: (run) => run.traits.spotlight <= -30,
      text: 'A poll says forty percent of {city} doesn’t believe you exist. Criminals believe it, though. They leave the lights on.',
      choices: [
        { label: 'Stay a legend', fx: { perk: 'ghost', city: -4, gov: -4 }, text: 'You become a story that criminals tell each other at night.' },
        { label: 'Step into the light once', fx: { city: 8, media: 8, trait: { spotlight: 12 } }, text: 'A daylight rescue in front of the cameras. Now they believe.' },
      ] },
    { id: 'tr_league', trait: true, title: 'Assemble Your Own', scene: 'red', art: 'hero', sfx: 'ASSEMBLE!', w: 2.5, once: true, when: (run) => run.traits.team >= 30 && !run.flags.team,
      text: 'You know every hero in the region by first name. They’d follow you, if you asked.',
      choices: [
        { label: 'Found your own team', fx: { flag: ['team', 'team_leader'], city: 8, media: 8, burnout: -8, log: 'Founded their own superhero team.', w: 6, cover: 'A NEW TEAM!' }, text: 'Seven heroes, one headquarters, and a group chat that never stops.' },
        { label: 'Stay a friend, not a boss', fx: { trait: { team: 4 } }, text: 'You stay the person everyone calls.' },
      ] },
    { id: 'tr_alone', trait: true, title: 'Nobody Came', scene: 'night', art: 'city', sfx: '…', w: 2.5, once: true, when: (run) => run.traits.team <= -30, tags: ['disaster'],
      text: 'A chemical plant fire, four square miles. You called every hero you know. Nobody answered.',
      choices: [
        { label: 'Do it alone', check: { stat: 'power', diff: 62 }, fx: { saves: 200, city: 10, burnout: 15, log: 'Held back a four-mile chemical fire alone.', w: 5 }, text: 'You do it alone. You always do.', fail: { fx: { saves: 100, casualties: 30, injury: 'major', burnout: 20 }, text: 'Alone wasn’t enough this time.' } },
        { label: 'Swallow your pride and beg for help on TV', fx: { saves: 180, trait: { team: 15 }, media: -4 }, text: 'Six heroes show up within the hour. One of them says: “All you had to do was ask.”' },
      ] },
  ];

  // Rarer ways to end a career.
  const ENDINGS = [
    { id: 'end_heel', ending: true, title: 'The Line', scene: 'red', art: 'hero', sfx: '…', w: 3, once: true, minIssue: 8,
      when: (run) => run.traits.mercy <= -40 && HC.engine.apprAvg(run) < 40,
      text: 'The papers call you a menace. The police want you in a cell. The criminals are terrified of you. Maybe they’re all right about you. Maybe it’s time to stop pretending.',
      choices: [
        { label: 'Stop pretending', fx: { end: { fate: 'villain', cause: 'crossed the line and became the villain {city} always said they were' } }, text: 'You take off the emblem. The city will learn a new name for you.' },
        { label: 'Step back from the edge', fx: { trait: { mercy: 25 }, burnout: -10, city: 3 }, text: 'You call the one person who still believes in you and talk until sunrise.' },
      ] },
    { id: 'end_arrest', ending: true, title: 'Surrounded', scene: 'night', art: 'city', sfx: 'WEE-OO WEE-OO', w: 4, cd: 20, minIssue: 5,
      when: (run) => run.flags.outlaw && run.appr.gov < 25,
      text: 'Forty federal agents, three helicopters and a power-dampening net. They finally have you cornered.',
      choices: [
        { label: 'Surrender', fx: { end: { fate: 'prison', cause: 'surrendered to federal agents and went to prison' } }, text: 'You kneel and lace your fingers behind your head.' },
        { label: 'Break out', check: { stat: 'power', diff: 64 }, fx: { gov: -10, city: 3, injury: 'minor' }, text: 'Through the net, through the roof, gone.', fail: { fx: { end: { fate: 'prison', cause: 'was captured by federal agents after a failed escape' } }, text: 'The net holds.' } },
        { label: 'Vanish across the border', fx: { end: { fate: 'vanished', cause: 'fled the country and was never seen in {city} again' } }, text: 'A fishing boat, a new name and a small town where nobody reads American papers.' },
      ] },
    { id: 'end_fakedeath', ending: true, title: 'Dead and Buried', scene: 'night', art: 'home', sfx: '…', w: 2, once: true, minIssue: 6,
      when: (run) => (run.flags.unmasked || run.exposure >= 70) && run.burnout >= 55 && run.age >= 28,
      text: 'Everyone knows who you are. There’s a way out: an explosion, a body that isn’t yours, a funeral, and a new life somewhere quiet.',
      choices: [
        { label: 'Fake your death', fx: { end: { fate: 'vanished', cause: 'faked their own death and disappeared' } }, text: 'You watch your own funeral from a hill. It’s a very nice funeral.' },
        { label: 'No. You don’t run.', fx: { burnout: -6, trait: { honesty: 6 } }, text: 'You tear up the fake passport.' },
      ] },
    { id: 'end_mayor', ending: true, title: 'Run for Office', scene: 'yellow', art: 'crowd', sfx: 'VOTE!', w: 2.5, once: true, minIssue: 10,
      when: (run) => run.appr.city >= 62 && run.appr.gov >= 45 && run.age >= 38 && run.stats.charm >= 48,
      text: 'Both parties want you on the ballot for mayor. The polls say you’d win in a landslide, but you’d have to hang up the cape.',
      choices: [
        { label: 'Run', check: { stat: 'charm', diff: 58 }, fx: { end: { fate: 'mayor', cause: 'was elected mayor of {city}' } }, text: 'You win by thirty points. Your first act is to buy the fire department new trucks.', fail: { fx: { media: -6, burnout: 8, log: 'Ran for mayor of {city} and lost.', w: 3 }, text: 'You lose a close race. You put the cape back on the next morning.' } },
        { label: 'Stay a hero', fx: { city: 4 }, text: '“I’m more useful on a rooftop.”' },
      ] },
    { id: 'end_fading', ending: true, title: 'Fading', scene: 'cyan', art: 'hospital', sfx: '…', w: 1.5, once: true, minIssue: 12, minAge: 48,
      text: 'Your powers are fading. Some mornings they don’t come at all. The doctors say it’s age, and it won’t stop.',
      choices: [
        { label: 'Let them go gracefully', fx: { end: { fate: 'depowered', cause: 'lost their powers to age and retired from the mask' } }, text: 'You hang the costume in a glass case in the living room.' },
        { label: 'Try the experimental treatment', fx: { cash: -20, body: -10, power: 5 }, text: 'It works, for now.' },
      ] },
    { id: 'grief_villain', title: 'Because of You', scene: 'purple', art: 'villain', sfx: 'KRAKOOM', w: 3, once: true, needs: ['newVillain'], when: (run) => run.counters.casualties >= 15,
      villain: (run, ctx) => ({ style: 'brute', name: 'Requiem', realName: ctx.civ, origin: 'who lost their family on a day you failed', gimmick: 'grief that turned into strength' }),
      text: 'A new villain calls you out on every channel: “My family died on a day {hero} didn’t save them. I’m going to take everything {hero} loves.”',
      choices: [
        { label: 'Meet them. Listen first.', check: { stat: 'charm', diff: 'rival' }, fx: { addRival: true, rival: 'reformed', trait: { mercy: 12 }, burnout: 8, log: 'Talked down Requiem, who blamed them for their family’s death.', w: 6 }, text: 'You tell them the truth: you think about that day every night. They put their fists down.', fail: { fx: { addRival: true, encounter: 1, injury: 'major', rivalGrudge: 30 }, text: 'Grief doesn’t listen.' } },
        { label: 'Stop them before they hurt anyone', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rival: 'jailed', burnout: 10 }, text: 'You win. It doesn’t feel like winning.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major' }, text: 'They’re stronger than you. Grief is heavy.' } },
      ] },
  ];

  HC.events.add(CALLBACKS.concat(TRAITS, ENDINGS));
})((globalThis.HC = globalThis.HC || {}));
