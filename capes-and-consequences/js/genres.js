// Genre issues: once in a while the comic turns into a different kind of
// comic for one issue. Horror, noir, a silent issue with no words, a romance
// comic, and a What If? The engine schedules at most one of each per career;
// the UI re-inks the page for the genre (body[data-genre]).
(function (HC) {
  'use strict';

  const G = [
    // ---------------------------------------------------------------- horror
    {
      id: 'g_horror_house', genre: 'horror', kindLabel: 'A horror story', title: 'The House on Hollow Hill', scene: 'night', art: 'home', sfx: 'creeeak…', cover: 'TALES OF TERROR!',
      caption: 'Midnight. The power is out on the whole hill.',
      text: 'Four teenagers went into the old Vance house on a dare. Three came out, and they won’t stop screaming. The fourth is still inside. Something upstairs is humming a lullaby, and it knows your name.',
      choices: [
        { label: 'Go up the stairs', check: { stat: 'power', diff: 55 }, fx: { saves: 1, city: 6, burnout: 12, log: 'Went into the house on Hollow Hill and came back out.', w: 4 }, text: 'At the top of the stairs is a nursery, and a rocking chair rocking by itself. You grab the kid and don’t look back. You never tell anyone what was in the crib.', fail: { fx: { saves: 1, burnout: 22, injury: 'minor' }, text: 'You get the kid out. Something grabs your ankle on the way. The bruise is shaped like a small hand, and it never fades.' } },
        { label: 'Sing the rest of the lullaby', check: { stat: 'charm', diff: 55 }, fx: { saves: 1, burnout: 6, charm: 2, trait: { mercy: 6 } }, text: 'Your voice shakes. The humming stops. The kid walks down the stairs on their own, and behind them, the house sighs.', fail: { fx: { burnout: 18 }, text: 'You get the words wrong. The house doesn’t like that.' } },
        { label: 'Burn it down with nobody inside', fx: { saves: 1, gov: -4, burnout: 8, districtSafety: 4 }, text: 'You pull the kid out through a window and light the match. The fire burns green. Nobody on the hill sleeps well again, but nobody goes missing either.' },
      ],
    },
    {
      id: 'g_horror_morgue', genre: 'horror', kindLabel: 'A horror story', title: 'Night Shift', scene: 'night', art: 'hospital', sfx: 'drip… drip…', cover: 'THEY WALK AGAIN!',
      caption: 'The county morgue, 3 a.m.',
      text: 'The night attendant called you, crying. Every body in the morgue is sitting up. They aren’t moving. They’re just sitting up, all facing the same wall, and on the other side of that wall is your {family}’s house.',
      choices: [
        { label: 'Find out what’s behind the wall', check: { stat: 'wits', diff: 58 }, fx: { wits: 3, burnout: 12, saves: 3, log: 'Solved the night the dead sat up.', w: 4 }, text: 'An old radio transmitter in the crawlspace, broadcasting a signal no one should know. You smash it. The bodies lie back down, one by one, gently.', fail: { fx: { burnout: 22, bondAll: -3 }, text: 'You never find it. The next night, they’re all lying down again, facing you.' } },
        { label: 'Get your {family} out of the house first', fx: { bondRole: { family: 10 }, burnout: 8 }, text: 'You carry them out in their pajamas. Behind you, every light in the morgue goes out at once.' },
      ],
    },

    // ---------------------------------------------------------------- noir
    {
      id: 'g_noir_client', genre: 'noir', kindLabel: 'A noir story', title: 'The Long Goodbye', scene: 'paper', art: 'city', sfx: 'TAP TAP', cover: 'CRIME NOIR!',
      caption: 'It was raining. It’s always raining.',
      text: 'They walked into my office like trouble in a borrowed coat. Their name was {civ}, their spouse was missing, and they were lying about at least two of those things. They put an envelope on the desk. It was thick. I needed the money. I always need the money.',
      choices: [
        { label: 'Take the case', check: { stat: 'wits', diff: 55 }, fx: { cash: 12, wits: 2, gov: 3, log: 'Took a case from a lying client and solved it anyway.', w: 3 }, text: 'The spouse wasn’t missing. They were hiding, from my client. I found them at the pier and let them get on the boat. My client paid me anyway. That’s the kind of town this is.', fail: { fx: { cash: 6, burnout: 8 }, text: 'I found the spouse at the bottom of the harbor. My client cried on cue. I kept the envelope. I’m not proud of it.' } },
        { label: 'Push the envelope back', fx: { trait: { honesty: 8 }, burnout: -4 }, text: 'I told them I don’t take money from people who lie to me. They smiled like they’d heard that before. Maybe they had.' },
        { label: 'Follow her instead', check: { stat: 'wits', diff: 60 }, fx: { win: 1, gov: 6, saves: 1, log: 'Uncovered a client’s plot before it was finished.', w: 3 }, text: 'They went straight to the spouse they said was missing, and handed over a gun. I got there first. I always get there first. Almost always.', fail: { fx: { injury: 'minor', burnout: 6 }, text: 'They were waiting for me in the alley. So was their friend with the pipe.' } },
      ],
    },
    {
      id: 'g_noir_rain', genre: 'noir', kindLabel: 'A noir story', title: 'Blue Hour', scene: 'night', art: 'city', sfx: '…', needs: ['rival'], cover: 'CRIME NOIR!',
      caption: 'A bar on the wrong side of the river.',
      text: 'I found {rival} in a bar where nobody knew either of our names. They bought me a drink. I let them. For one night we were just two tired people who were very good at the same terrible job.',
      choices: [
        { label: 'Drink with your enemy', fx: { burnout: -12, rivalGrudge: -12, trait: { mercy: 4 } }, text: 'We talked until closing. Neither of us said anything true. Both of us meant all of it. Tomorrow we’d be back to trying to kill each other.' },
        { label: 'Arrest them at closing time', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed', trait: { honesty: -4 } }, text: 'I waited until they finished their drink. It seemed only fair.', fail: { fx: { encounter: 1, loss: 1, injury: 'minor' }, text: 'They saw it coming. They always see it coming.' } },
      ],
    },

    // ---------------------------------------------------------------- silent (no words, just pictures)
    {
      id: 'g_silent_snow', genre: 'silent', silent: true, kindLabel: 'A silent issue', title: '…', scene: 'cyan', art: 'city', sfx: '', cover: 'THE SILENT ISSUE',
      caption: '…',
      text: '',
      choices: [
        { label: '(Offer the shivering stranger your cape.)', fx: { burnout: -10, city: 4, trait: { mercy: 6 } }, text: 'Snow falls on the city. A stranger on a bench stops shivering. You walk home cold, and it’s the warmest you’ve felt in years.' },
        { label: '(Follow the footprints in the snow.)', check: { stat: 'wits', diff: 48 }, fx: { saves: 2, win: 1, districtSafety: 3 }, text: 'Two sets of footprints, then one. A dark doorway. A struggle nobody hears. Two people walk out; one of them is in handcuffs.', fail: { fx: { burnout: 6 }, text: 'The snow fills the footprints before you reach the end of them.' } },
        { label: '(Sit on the rooftop and watch the snow.)', fx: { burnout: -16 }, text: 'For one night, nobody needs you. The whole city is quiet and white.' },
      ],
    },
    {
      id: 'g_silent_rooftop', genre: 'silent', silent: true, kindLabel: 'A silent issue', title: '…', scene: 'night', art: 'city', sfx: '', cover: 'THE SILENT ISSUE', needs: ['loved'],
      caption: '…',
      text: '',
      choices: [
        { label: '(Take off the mask.)', fx: { bond: 15, exposure: 4, burnout: -10 }, text: 'A rooftop. {rel}. You take off the mask. They take your hand. Neither of you says anything, and neither of you needs to.' },
        { label: '(Point at the city lights.)', fx: { bond: 10, burnout: -8 }, text: 'You show {rel} everything you protect, one light at a time. They lean their head on your shoulder.' },
      ],
    },

    // ---------------------------------------------------------------- romance comic
    {
      id: 'g_romance_gala', genre: 'romance', kindLabel: 'A romance story', title: 'Heart of a Hero', scene: 'magenta', art: 'home', sfx: '♥ ♥ ♥', cover: 'SECRET HEARTS!',
      caption: 'The Midsummer Ball. Could this be love?',
      text: 'Across the crowded ballroom, eyes meet. {civ} — elegant, mysterious, and holding a champagne glass as if it had personally wronged them. “You look like someone who saves people for a living,” they say. Your heart does something no villain has ever managed.',
      choices: [
        { label: 'Ask {civ} to dance', check: { stat: 'charm', diff: 50 }, fx: { addRel: 'partner', burnout: -10, log: 'Fell in love at the Midsummer Ball.', w: 3 }, text: 'One dance becomes three. By midnight you’ve forgotten there was ever such a thing as crime.', fail: { fx: { burnout: 4, media: 3 }, text: 'You step on their foot. Twice. A photographer gets it. They laugh, and it’s not unkind.' } },
        { label: '“I’m afraid my heart belongs to my city.”', fx: { city: 4, burnout: 4 }, text: 'You walk out onto the balcony, alone, dramatically. A single tear. The moon understands.' },
      ],
      when: (run, q) => !q.has('partner') && !q.married,
    },
    {
      id: 'g_romance_rival', genre: 'romance', kindLabel: 'A romance story', title: 'Forbidden', scene: 'magenta', art: 'villain', sfx: '♥ ?!', cover: 'FORBIDDEN LOVE!', needs: ['rival'],
      caption: 'Why must it be THEM?',
      text: 'On a rooftop in the rain, mid-fight, {rival} stops, and looks at you, and says: “Do you ever wonder what would happen if we stopped?” You hate them. You definitely hate them. Right?',
      choices: [
        { label: '“Every night.”', fx: { rivalGrudge: -25, burnout: -6, trait: { mercy: 8 }, log: 'Shared a moment with {rival} they will never talk about.', w: 3 }, text: 'Nothing happens. Nothing at all. You both think about it for years.' },
        { label: '“Never.” Punch them.', check: { stat: 'power', diff: 'rival' }, fx: { encounter: 1, win: 1, rival: 'jailed' }, text: 'You win. Why doesn’t it feel like winning?', fail: { fx: { encounter: 1, loss: 1, injury: 'minor' }, text: 'They were distracted too. Just not enough.' } },
      ],
    },

    // ---------------------------------------------------------------- What If?
    {
      id: 'g_whatif_villain', genre: 'whatif', kindLabel: 'What If…?', title: 'What If {hero} Had Become the Villain?', scene: 'purple', art: 'villain', sfx: 'WHAT IF…?', cover: 'WHAT IF…?', needs: ['nemesis'],
      caption: 'A story that never happened. Or did it?',
      text: 'Imagine a world where, on that first night, you made a different choice. You are the villain. And {rival} — noble, admired, tireless — is the hero hunting you. Tonight they have you cornered.',
      choices: [
        { label: '(As the villain) Take a hostage', fx: { wits: 2, rivalGrudge: -10, log: 'Imagined a world where they were the villain.', w: 2 }, text: 'In that world, it works, and you hate how easy it was. You wake up understanding {rival} a little better than you want to.' },
        { label: '(As the villain) Surrender', fx: { trait: { mercy: 6 }, burnout: -8 }, text: 'In that world, you surrender, and {rival} — the hero — offers you their hand. You wake up wondering if {rival} ever dreamed about you that way.' },
        { label: '(As the villain) Win', fx: { power: 2, trait: { mercy: -4 } }, text: 'In that world, you win, and the city is yours, and it’s very, very quiet. You wake up and go on patrol early.' },
      ],
    },
    {
      id: 'g_whatif_never', genre: 'whatif', kindLabel: 'What If…?', title: 'What If {first} Never Got Their Powers?', scene: 'purple', art: 'home', sfx: 'WHAT IF…?', cover: 'WHAT IF…?',
      caption: 'A story that never happened.',
      text: 'Imagine a world where {first} never became {hero}. No powers, no mask. {first} is {age}, with a normal job, a normal apartment and a normal life. And in that world, the night of the first fire you ever put out, nobody came.',
      choices: [
        { label: 'Look at that life for a while', fx: { burnout: -12, bondAll: 5 }, text: 'Birthdays. Weekends. Sleep. You wake up with tears on your face, and you go to work anyway.' },
        { label: 'Look at the fire nobody put out', fx: { burnout: 6, city: 3, power: 2 }, text: 'You can’t look away from it. You wake up and put your costume on before you’ve even had coffee.' },
      ],
    },
  ];

  HC.events.add(G);
})((globalThis.HC = globalThis.HC || {}));
