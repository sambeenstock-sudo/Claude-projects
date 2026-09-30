// Press conferences: three timed questions built from what has actually
// happened in the career. Each answer nudges city / media / government.
(function (HC) {
  'use strict';

  // Each topic: when it applies, the question, and three answer styles.
  const TOPICS = [
    {
      id: 'injury', when: (run) => run.injuries.length > 0,
      q: 'You were carried off on a stretcher not long ago. Are you still fit to serve?',
      a: [
        { text: 'Never been better.', fx: { media: 4, gov: -2 } },
        { text: 'I’m human. I’m healing. I’ll be ready.', fx: { city: 5, media: 2 } },
        { text: 'My medical history is private.', fx: { media: -3, gov: 1 } },
      ],
    },
    {
      id: 'rival', when: (run) => HC.engine.activeRivals(run).length > 0,
      q: (run) => HC.engine.activeRivals(run)[0].name + ' is still out there. Why haven’t you stopped them?',
      a: [
        { text: 'Their days are numbered. Mark my words.', fx: { media: 5, city: 2, burnout: 3 } },
        { text: 'I’m working with the police. These things take time.', fx: { gov: 5, media: -1 } },
        { text: 'Maybe ask the police commissioner.', fx: { gov: -5, media: 3 } },
      ],
    },
    {
      id: 'sponsor', when: (run) => run.sponsors.some((s) => s.active),
      q: (run) => 'Are you a hero, or a billboard for ' + run.sponsors.find((s) => s.active).brand + '?',
      a: [
        { text: 'The money funds the mission. Every cent.', fx: { city: 3, media: 1 } },
        { text: 'Heroes have rent too.', fx: { media: 4, city: -3 } },
        { text: 'That’s an insulting question.', fx: { media: -5 } },
      ],
    },
    {
      id: 'scandal', when: (run) => run.counters.scandals > 0,
      q: 'Do you regret what happened? Will you apologize?',
      a: [
        { text: 'I was wrong. I’m sorry, and I’ll do better.', fx: { city: 6, media: 4, burnout: -2 } },
        { text: 'I did what I had to do.', fx: { gov: 3, city: -2, media: -2 } },
        { text: 'I don’t answer to tabloids.', fx: { media: -7, city: 1 } },
      ],
    },
    {
      id: 'identity', when: (run) => run.exposure > 45 && !run.flags.unmasked,
      q: 'Sources say they know who you really are. Care to comment?',
      a: [
        { text: 'Whoever I am, I’m on your side.', fx: { city: 4, exposure: -3 } },
        { text: 'Your sources are wrong.', fx: { exposure: -8, media: -2 } },
        { text: '(Laugh it off.)', fx: { media: 3, exposure: 2 } },
      ],
    },
    {
      id: 'unmasked', when: (run) => run.flags.unmasked,
      q: 'Now that everyone knows who you are, how is your family coping?',
      a: [
        { text: 'Please give them their privacy.', fx: { city: 5, media: -2, bondAll: 3 } },
        { text: 'They’re proud of me.', fx: { media: 4 } },
        { text: '(Walk away from the podium.)', fx: { media: -6, burnout: -2 } },
      ],
    },
    {
      id: 'collateral', when: (run) => run.counters.casualties > 0,
      q: (run) => run.counters.casualties + ' people have died on your watch. Who is accountable?',
      a: [
        { text: 'I am. I carry every one of them.', fx: { city: 6, burnout: 4 } },
        { text: 'The villains who caused it.', fx: { media: 2, city: -1, gov: 2 } },
        { text: 'Without me that number would be thousands.', fx: { media: -3, gov: 3 } },
      ],
    },
    {
      id: 'registration', when: (run) => HC.engine.eraFor(run).id !== 'golden',
      q: 'Should masked heroes be licensed and registered by the government?',
      a: [
        { text: 'Accountability matters. I’d support it.', fx: { gov: 8, city: -3 } },
        { text: 'Never. The mask protects the people I love.', fx: { gov: -6, city: 4, media: 2 } },
        { text: 'That’s for Congress to decide.', fx: { media: -2, gov: 2 } },
      ],
    },
    {
      id: 'kids', when: (run) => HC.engine.eraFor(run).id === 'golden' || run.appr.city > 60,
      q: 'What would you like to say to the boys and girls watching at home?',
      a: [
        { text: 'Eat your vegetables and listen to your parents!', fx: { city: 5, media: 3 } },
        { text: 'You don’t need powers to help someone.', fx: { city: 7, media: 2 } },
        { text: 'Don’t try this at home.', fx: { gov: 3, media: 1 } },
      ],
    },
    {
      id: 'retire', when: (run) => run.age >= 42,
      q: 'You’re not getting any younger. When will you hang up the cape?',
      a: [
        { text: 'When the city doesn’t need me.', fx: { city: 5, burnout: 2 } },
        { text: 'Sooner than you think.', fx: { media: 4, burnout: -3 } },
        { text: 'Ask me that again and find out how old I feel.', fx: { media: -4, power: 1 } },
      ],
    },
    {
      id: 'team', when: (run) => run.flags.team,
      q: 'Is the Vanguard Six above the law?',
      a: [
        { text: 'No one is above the law.', fx: { gov: 6 } },
        { text: 'We answer to the people, not politicians.', fx: { city: 5, gov: -5 } },
        { text: 'We saved the planet twice last year. You’re welcome.', fx: { media: 3, gov: -2 } },
      ],
    },
    {
      id: 'general', when: () => true,
      q: (run) => 'What’s your message to the criminals of ' + run.cityName + '?',
      a: [
        { text: 'I’m coming for you.', fx: { media: 5, city: 2, gov: -1 } },
        { text: 'It’s never too late to turn yourself in.', fx: { city: 4, gov: 2 } },
        { text: '(Stare into the camera silently.)', fx: { media: 3, charm: 1 } },
      ],
    },
  ];

  const SILENCE = { text: '… (awkward silence)', fx: { media: -5, city: -1 } };

  function generate(run, topic) {
    const rng = HC.makeRng(run);
    const eligible = TOPICS.filter((t) => t.when(run));
    const first = eligible.find((t) => t.id === topic);
    const rest = rng.shuffle(eligible.filter((t) => t !== first && t.id !== 'general'));
    const chosen = (first ? [first] : []).concat(rest).slice(0, 3);
    while (chosen.length < 3) chosen.push(TOPICS.find((t) => t.id === 'general'));
    return chosen.map((t) => ({
      topic: t.id,
      q: typeof t.q === 'function' ? t.q(run) : t.q,
      answers: rng.shuffle(t.a),
    }));
  }

  // answers: array of answer objects (or null for a timeout).
  function resolve(run, answers) {
    const rng = HC.makeRng(run);
    const total = {};
    const charmBoost = 1 + (run.stats.charm - 50) / 150;
    const res = { text: '', deltas: {}, bursts: [], notes: [] };
    for (const a of answers) {
      const fx = (a || SILENCE).fx;
      for (const [k, v] of Object.entries(fx)) {
        const scaled = v > 0 && ['city', 'media', 'gov'].includes(k) ? Math.round(v * charmBoost) : v;
        total[k] = (total[k] || 0) + scaled;
      }
    }
    // Reuse the engine's effect application with an empty context.
    const apply = { ...total };
    HC.engine._applyFx(run, rng, apply, {}, res);
    run.counters.press++;
    const net = (total.city || 0) + (total.media || 0) + (total.gov || 0);
    res.verdict = net >= 12 ? 'TRIUMPH!' : net >= 4 ? 'SOLID.' : net > -4 ? 'MIXED.' : 'DISASTER!';
    if (net >= 12) HC.engine.logIt(run, 'Gave a legendary press conference.', 'media', 2);
    if (net <= -8) HC.engine.logIt(run, 'Bombed a press conference.', 'media', 2);
    return res;
  }

  HC.press = { generate, resolve, SILENCE, TOPICS };
})((globalThis.HC = globalThis.HC || {}));
