// Press conferences: three timed questions built from what has actually
// happened in the career. Each answer nudges city / media / government, and
// some nudge your reputation. The press remembers what it has already asked,
// so questions don't repeat until the pool runs dry.
(function (HC) {
  'use strict';

  const E = () => HC.engine;
  const nem = (run) => E().nemesisOf(run);
  const rel = (run, role) => E().relOf(run, role);
  const label = (r) => E().relLabel(r);
  const powerLabel = (run) => ((HC.data.POWERS.find((p) => p.id === run.hero.power) || {}).label || 'powers').toLowerCase();
  const era = (run) => E().eraFor(run).id;
  const hasTrait = (run, t, sign) => (sign > 0 ? run.traits[t] >= 30 : run.traits[t] <= -30);

  // Each question: the topic it belongs to (so one conference doesn't ask two
  // about the same thing), when it applies, and three answers.
  const QUESTIONS = [
    // ---------------------------------------------------------------- injuries and age
    { id: 'inj_fit', topic: 'injury', when: (run) => run.injuries.length > 0, q: 'You were carried off on a stretcher not long ago. Are you still fit to serve?',
      a: [{ text: 'Never been better.', fx: { media: 4, gov: -2 } }, { text: 'I’m human. I’m healing. I’ll be ready.', fx: { city: 5, media: 2 } }, { text: 'My medical history is private.', fx: { media: -3, gov: 1 } }] },
    { id: 'inj_chronic', topic: 'injury', when: (run) => E().chronicCount(run) > 0, q: 'Sources say you’re fighting through a permanent injury. How much longer can you do this?',
      a: [{ text: 'As long as it takes.', fx: { city: 4, burnout: 3 } }, { text: 'Pain is information. I listen to it.', fx: { media: 4, charm: 1 } }, { text: 'Whoever leaked that is fired.', fx: { media: -5, burnout: -2 } }] },
    { id: 'inj_near', topic: 'injury', when: (run) => run.counters.nearDeaths > 0, q: 'You were clinically dead for ninety seconds. What did you see?',
      a: [{ text: 'Everyone I haven’t saved yet.', fx: { city: 6, burnout: 3 } }, { text: 'A really bright light and a very long line.', fx: { media: 6 } }, { text: 'Nothing. And that’s why I’m still out here.', fx: { gov: 3, media: 2 } }] },
    { id: 'age_retire', topic: 'age', when: (run) => run.age >= 42, q: 'You’re not getting any younger. When will you hang up the cape?',
      a: [{ text: 'When the city doesn’t need me.', fx: { city: 5, burnout: 2 } }, { text: 'Sooner than you think.', fx: { media: 4, burnout: -3 } }, { text: 'Ask me that again and find out how old I feel.', fx: { media: -4, power: 1 } }] },
    { id: 'age_rookie', topic: 'age', when: (run) => run.issue <= 6, q: 'You’ve only been doing this a short while. What makes you think you’re ready?',
      a: [{ text: 'Nobody’s ever ready. You show up anyway.', fx: { city: 5 } }, { text: 'Watch me.', fx: { media: 5, trait: { spotlight: 4 } } }, { text: 'I’m learning from the best.', fx: { gov: 3, bondAll: 2 } }] },
    { id: 'age_legacy', topic: 'age', when: (run) => run.age >= 50, q: 'How do you want to be remembered?',
      a: [{ text: 'By the people who went home safe.', fx: { city: 6 } }, { text: 'I don’t. I want to be replaced by someone better.', fx: { media: 4, trait: { team: 4 } } }, { text: 'With a statue. A big one.', fx: { media: 5, city: -2, trait: { spotlight: 5 } } }] },

    // ---------------------------------------------------------------- rivals and the nemesis
    { id: 'riv_why', topic: 'rival', when: (run) => E().activeRivals(run).length > 0, q: (run) => E().rivalFull(E().activeRivals(run)[0]) + ' is still out there. Why haven’t you stopped them?',
      a: [{ text: 'Their days are numbered. Mark my words.', fx: { media: 5, city: 2, burnout: 3 } }, { text: 'I’m working with the police. These things take time.', fx: { gov: 5, media: -1 } }, { text: 'Maybe ask the police commissioner.', fx: { gov: -5, media: 3 } }] },
    { id: 'nem_personal', topic: 'rival', when: (run) => !!nem(run), q: (run) => 'Is it true that ' + E().rivalFull(nem(run)) + ' is obsessed with you personally?',
      a: [{ text: 'It isn’t about me. It’s about the people they hurt.', fx: { city: 5, gov: 2 } }, { text: 'Everybody needs a hobby.', fx: { media: 6, trait: { spotlight: 3 } } }, { text: 'No comment.', fx: { media: -3, exposure: -2 } }] },
    { id: 'nem_message', topic: 'rival', when: (run) => !!nem(run) && nem(run).status === 'active', q: (run) => E().rivalFull(nem(run)) + ' is probably watching this. Anything you want to say to them?',
      a: [{ text: 'It’s not too late to stop.', fx: { city: 4, trait: { mercy: 5 } } }, { text: 'I’m coming for you.', fx: { media: 6, trait: { mercy: -4 } } }, { text: '(Look straight into the camera and say nothing.)', fx: { media: 4, charm: 1 } }] },
    { id: 'nem_jail', topic: 'rival', when: (run) => !!nem(run) && nem(run).status === 'jailed', q: (run) => E().rivalFull(nem(run)) + ' has escaped before. Will the prison hold them this time?',
      a: [{ text: 'I have faith in the guards.', fx: { gov: 5 } }, { text: 'No. And I’ll be ready.', fx: { city: 4, media: 2, burnout: 2 } }, { text: 'Ask the warden. I have.', fx: { gov: -4, media: 4 } }] },
    { id: 'riv_killed', topic: 'rival', when: (run) => run.counters.rivalsKilled > 0, q: 'A villain is dead because of you. Are you judge, jury and executioner now?',
      a: [{ text: 'I regret it every day.', fx: { city: 5, trait: { mercy: 6 } } }, { text: 'I did what had to be done.', fx: { gov: 3, city: -2, trait: { mercy: -6 } } }, { text: 'I won’t discuss that case.', fx: { media: -5 } }] },
    { id: 'riv_reformed', topic: 'rival', when: (run) => run.counters.rivalsReformed > 0, q: 'You believe a former villain has changed. What if you’re wrong?',
      a: [{ text: 'Then I’ll be wrong in the right direction.', fx: { city: 6, trait: { mercy: 4 } } }, { text: 'I’m watching them. Closely.', fx: { gov: 5 } }, { text: 'People can change. I did.', fx: { media: 5, charm: 1 } }] },
    { id: 'riv_jailcount', topic: 'rival', when: (run) => run.counters.rivalsJailed >= 3, q: (run) => 'You’ve put ' + run.counters.rivalsJailed + ' major villains behind bars. Why do they keep getting out?',
      a: [{ text: 'Fund the prisons properly.', fx: { gov: -4, city: 5 } }, { text: 'Because I’m not done yet.', fx: { media: 4 } }, { text: 'Ask the parole board.', fx: { gov: -6, media: 3 } }] },
    { id: 'riv_turned', topic: 'rival', when: (run) => run.rivals.some((v) => v.turned && v.status === 'active'), q: (run) => 'Someone you trained is now a wanted criminal. Is ' + run.rivals.find((v) => v.turned && v.status === 'active').name + ' your fault?',
      a: [{ text: 'Yes. And I’ll bring them home.', fx: { city: 5, burnout: 4 } }, { text: 'They made their choices.', fx: { gov: 3, city: -2 } }, { text: '(Long silence.)', fx: { media: 2, burnout: 3 } }] },

    // ---------------------------------------------------------------- the cast
    { id: 'cast_sidekick', topic: 'cast', when: (run) => !!rel(run, 'sidekick'), q: (run) => 'Is it responsible to put a young person like ' + label(rel(run, 'sidekick')) + ' in danger?',
      a: [{ text: 'They chose this. I make sure they’re ready.', fx: { city: 3, bondAll: 2 } }, { text: 'You’re right. I think about it every night.', fx: { city: 5, burnout: 3 } }, { text: 'They’ve saved my life more than once.', fx: { media: 5, trait: { team: 4 } } }] },
    { id: 'cast_ally', topic: 'cast', when: (run) => !!rel(run, 'ally'), q: (run) => label(rel(run, 'ally')) + ' is a hero in their own right now. Are you proud?',
      a: [{ text: 'Prouder than anything I’ve done myself.', fx: { city: 5, bondAll: 3 } }, { text: 'They were always better than me.', fx: { media: 5, charm: 1 } }, { text: 'Ask me when they finally beat me in a race.', fx: { media: 6 } }] },
    { id: 'cast_mentor', topic: 'cast', when: (run) => !!rel(run, 'mentor'), q: 'Your mentor was a controversial hero in their day. Do you share their methods?',
      a: [{ text: 'I share their heart. Not all their methods.', fx: { city: 4, gov: 2 } }, { text: 'Everything I am, I owe to them.', fx: { media: 3, bondAll: 3 } }, { text: 'Times change. So do heroes.', fx: { media: 4 } }] },
    { id: 'cast_team', topic: 'cast', when: (run) => E().teamOn(run), q: (run) => 'Is ' + run.team.name + ' above the law?',
      a: [{ text: 'No one is above the law.', fx: { gov: 6 } }, { text: 'We answer to the people, not politicians.', fx: { city: 5, gov: -5 } }, { text: 'We saved the planet twice last year. You’re welcome.', fx: { media: 3, gov: -2 } }] },
    { id: 'cast_team_drama', topic: 'cast', when: (run) => E().teamOn(run) && run.team.morale < 45, q: (run) => 'Rumor has it ' + run.team.name + ' is falling apart. Are you breaking up?',
      a: [{ text: 'Families fight. We’re a family.', fx: { city: 4, teamMorale: 5 } }, { text: 'No comment.', fx: { media: -3 } }, { text: 'Some of us might need a break.', fx: { media: 5, teamMorale: -5 } }] },
    { id: 'cast_team_fallen', topic: 'cast', when: (run) => !!run.team && run.team.members.some((m) => m.status === 'dead'), q: (run) => 'What would ' + run.team.members.find((m) => m.status === 'dead').alias + ' say if they could see the team today?',
      a: [{ text: '“Stop moping and get back to work.”', fx: { city: 4, burnout: -3 } }, { text: 'I think about that every day.', fx: { city: 5, burnout: 3 } }, { text: '(Walk away from the podium.)', fx: { media: -4, burnout: -2 } }] },
    { id: 'cast_partner', topic: 'cast', when: (run) => !!rel(run, 'partner') && run.exposure > 30, q: 'Photographers keep catching you with the same mysterious someone. Is {hero} in love?',
      a: [{ text: 'With this city. Always.', fx: { city: 5, exposure: -3 } }, { text: '(Blush.)', fx: { media: 6, exposure: 4 } }, { text: 'Leave the people I care about out of this.', fx: { media: -3, bondAll: 3 } }] },
    { id: 'cast_contact', topic: 'cast', when: (run) => !!rel(run, 'contact'), q: 'Are you getting special treatment from someone inside the police department?',
      a: [{ text: 'The police and I share information. That’s all.', fx: { gov: 4 } }, { text: 'There are good cops in this city. I work with them.', fx: { city: 4, gov: 2 } }, { text: 'I don’t reveal sources.', fx: { media: -2, exposure: -2 } }] },
    { id: 'cast_lone', topic: 'cast', when: (run) => hasTrait(run, 'team', -1), q: 'Everyone else has a team or a partner. Why do you always work alone?',
      a: [{ text: 'Fewer people for villains to hurt.', fx: { city: 4, burnout: 2 } }, { text: 'I’m not good at sharing the spotlight.', fx: { media: 5, trait: { spotlight: 4 } } }, { text: 'Maybe it’s time that changed.', fx: { media: 3, trait: { team: 6 } } }] },
    { id: 'cast_loss', topic: 'cast', when: (run) => run.rels.some((r) => r.status === 'dead' && r.role !== 'mentor'), q: 'You’ve lost someone close to you in this life. Was it worth it?',
      a: [{ text: 'Ask me on a better day.', fx: { city: 4, burnout: 4 } }, { text: 'They thought so. I have to believe them.', fx: { city: 6, burnout: -2 } }, { text: '(Walk away.)', fx: { media: -4 } }] },

    // ---------------------------------------------------------------- the law, the government
    { id: 'gov_reg', topic: 'law', when: (run) => era(run) !== 'golden', q: 'Should masked heroes be licensed and registered by the government?',
      a: [{ text: 'Accountability matters. I’d support it.', fx: { gov: 8, city: -3 } }, { text: 'Never. The mask protects the people I love.', fx: { gov: -6, city: 4, media: 2 } }, { text: 'That’s for Congress to decide.', fx: { media: -2, gov: 2 } }] },
    { id: 'gov_outlaw', topic: 'law', when: (run) => !!run.flags.outlaw, q: 'You’re technically a fugitive. Why should anyone trust you?',
      a: [{ text: 'Because I’m still here, still saving them.', fx: { city: 6, gov: -3 } }, { text: 'Laws can be wrong. This one is.', fx: { media: 5, gov: -6 } }, { text: 'I’ll turn myself in when the city is safe.', fx: { gov: 5, city: 2 } }] },
    { id: 'gov_vigilante', topic: 'law', when: (run) => era(run) === 'grim', q: 'The district attorney calls you a vigilante. Are you?',
      a: [{ text: 'I’m a citizen doing what the law can’t.', fx: { city: 5, gov: -5 } }, { text: 'I work with the law, not around it.', fx: { gov: 6, media: -1 } }, { text: 'Call me what you want. Crime is down.', fx: { media: 4, trait: { mercy: -3 } } }] },
    { id: 'gov_damage', topic: 'law', when: (run) => run.counters.fightsWon >= 3, q: 'Taxpayers are paying for the property damage from your fights. Will you pay it back?',
      a: [{ text: 'Every cent, if the city bills me.', fx: { gov: 6, cash: -5 } }, { text: 'Send the bill to the villains.', fx: { media: 6, gov: -3 } }, { text: 'Buildings can be rebuilt. People can’t.', fx: { city: 6 } }] },
    { id: 'gov_mayor', topic: 'law', when: (run) => run.age >= 35 && run.appr.city >= 60, q: 'The polls say you’d win in a landslide. Will you run for mayor?',
      a: [{ text: 'Heroes shouldn’t hold office.', fx: { gov: 4, city: 2 } }, { text: 'Never say never.', fx: { media: 6, gov: -3 } }, { text: 'I’d rather clean the streets than sit in City Hall.', fx: { city: 5 } }] },
    { id: 'gov_red', topic: 'law', when: (run) => era(run) === 'golden', q: 'A senator says costumed heroes could be foreign agents. Are you loyal to this country?',
      a: [{ text: 'I’m loyal to the people in it.', fx: { city: 5, gov: -2 } }, { text: 'Absolutely. Check my records.', fx: { gov: 7, exposure: 4 } }, { text: 'That senator should get out more.', fx: { media: 6, gov: -5 } }] },

    // ---------------------------------------------------------------- money and media
    { id: 'money_sponsor', topic: 'money', when: (run) => run.sponsors.some((s) => s.active), q: (run) => 'Are you a hero, or a billboard for ' + run.sponsors.find((s) => s.active).brand + '?',
      a: [{ text: 'The money funds the mission. Every cent.', fx: { city: 3, media: 1 } }, { text: 'Heroes have rent too.', fx: { media: 4, city: -3 } }, { text: 'That’s an insulting question.', fx: { media: -5 } }] },
    { id: 'money_broke', topic: 'money', when: (run) => run.cash < 0, q: 'Reports say {hero} is in debt. How do you pay for all this?',
      a: [{ text: 'Carefully.', fx: { media: 4 } }, { text: 'Any donations welcome. Seriously.', fx: { city: 4, cash: 3 } }, { text: 'My finances are my business.', fx: { media: -4 } }] },
    { id: 'money_rich', topic: 'money', when: (run) => run.cash >= 60, q: 'You’re wealthy now. Have you lost touch with the streets you protect?',
      a: [{ text: 'I give most of it away.', fx: { city: 6, cash: -8 } }, { text: 'I never left those streets.', fx: { city: 4 } }, { text: 'Rich people deserve protecting too.', fx: { media: -4, gov: 3 } }] },
    { id: 'media_movie', topic: 'media', when: (run) => era(run) === 'cinematic', q: 'Who should play you in the movie?',
      a: [{ text: 'Someone who can do their own stunts.', fx: { media: 6 } }, { text: 'A nobody. Give an unknown a chance.', fx: { city: 4, media: 2 } }, { text: 'There will be no movie.', fx: { media: -3, exposure: -2 } }] },
    { id: 'media_social', topic: 'media', when: (run) => era(run) === 'cinematic', q: 'Your last rescue has more views than the Super Bowl. Do you film your own saves?',
      a: [{ text: 'Never. That’s somebody else’s camera.', fx: { city: 4 } }, { text: 'People need to see hope.', fx: { media: 6, trait: { spotlight: 4 } } }, { text: 'What’s a view?', fx: { media: 3, charm: 1 } }] },
    { id: 'media_comic', topic: 'media', when: (run) => era(run) === 'golden', q: 'Kids are buying comic books about you by the millions. Have you read them?',
      a: [{ text: 'Every issue. They get my cape wrong.', fx: { media: 6, city: 3 } }, { text: 'I’m too busy to read comics.', fx: { media: -2, gov: 2 } }, { text: 'I sign one for every kid who asks.', fx: { city: 6, burnout: 2 } }] },
    { id: 'media_grim', topic: 'media', when: (run) => era(run) === 'grim', q: 'The papers say heroes like you make the city more violent, not less. Your response?',
      a: [{ text: 'Walk these streets at night and tell me that.', fx: { city: 4, media: -2 } }, { text: 'Maybe they’re right. I’m listening.', fx: { media: 5, trait: { mercy: 4 } } }, { text: 'The papers sell fear. I sell nothing.', fx: { media: -3, city: 3 } }] },
    { id: 'media_showboat', topic: 'media', when: (run) => hasTrait(run, 'spotlight', 1), q: 'Critics say you only save people when there’s a camera around. Fair?',
      a: [{ text: 'You only hear about the ones with cameras.', fx: { media: 4, city: 3 } }, { text: 'Cameras keep me honest.', fx: { media: 5, trait: { spotlight: 3 } } }, { text: '(Turn and walk off camera.)', fx: { media: -3, trait: { spotlight: -8 } } }] },
    { id: 'media_shadow', topic: 'media', when: (run) => hasTrait(run, 'spotlight', -1), q: 'You avoid the press like the plague. What are you hiding?',
      a: [{ text: 'My face. That’s the point.', fx: { media: 3, exposure: -3 } }, { text: 'Nothing. I just hate press conferences.', fx: { media: 5 } }, { text: '(Stare until they ask another question.)', fx: { media: -2, charm: 1 } }] },

    // ---------------------------------------------------------------- scandals and blame
    { id: 'blame_scandal', topic: 'blame', when: (run) => run.counters.scandals > 0, q: 'Do you regret what happened? Will you apologize?',
      a: [{ text: 'I was wrong. I’m sorry, and I’ll do better.', fx: { city: 6, media: 4, burnout: -2, trait: { honesty: 4 } } }, { text: 'I did what I had to do.', fx: { gov: 3, city: -2, media: -2 } }, { text: 'I don’t answer to tabloids.', fx: { media: -7, city: 1 } }] },
    { id: 'blame_dead', topic: 'blame', when: (run) => run.counters.casualties > 0, q: (run) => run.counters.casualties + ' people have died on your watch. Who is accountable?',
      a: [{ text: 'I am. I carry every one of them.', fx: { city: 6, burnout: 4 } }, { text: 'The villains who caused it.', fx: { media: 2, city: -1, gov: 2 } }, { text: 'Without me that number would be thousands.', fx: { media: -3, gov: 3 } }] },
    { id: 'blame_ruthless', topic: 'blame', when: (run) => hasTrait(run, 'mercy', -1), q: 'Criminals are more afraid of you than of prison. Is that a good thing?',
      a: [{ text: 'Fear keeps people alive.', fx: { gov: 3, trait: { mercy: -3 } } }, { text: 'No. I’m trying to change that.', fx: { city: 5, trait: { mercy: 6 } } }, { text: 'Ask the criminals.', fx: { media: 5 } }] },
    { id: 'blame_schemer', topic: 'blame', when: (run) => hasTrait(run, 'honesty', -1), q: 'People say {hero} can’t be trusted. How do you answer that?',
      a: [{ text: 'By being here every night.', fx: { city: 5 } }, { text: 'I’ve lied to villains. Never to you.', fx: { media: 4, trait: { honesty: 4 } } }, { text: 'People say a lot of things.', fx: { media: -4 } }] },

    // ---------------------------------------------------------------- identity
    { id: 'id_sources', topic: 'identity', when: (run) => run.exposure > 45 && !run.flags.unmasked, q: 'Sources say they know who you really are. Care to comment?',
      a: [{ text: 'Whoever I am, I’m on your side.', fx: { city: 4, exposure: -3 } }, { text: 'Your sources are wrong.', fx: { exposure: -8, media: -2 } }, { text: '(Laugh it off.)', fx: { media: 3, exposure: 2 } }] },
    { id: 'id_unmasked', topic: 'identity', when: (run) => !!run.flags.unmasked, q: 'Now that everyone knows who you are, how is your family coping?',
      a: [{ text: 'Please give them their privacy.', fx: { city: 5, media: -2, bondAll: 3 } }, { text: 'They’re proud of me.', fx: { media: 4 } }, { text: '(Walk away from the podium.)', fx: { media: -6, burnout: -2 } }] },
    { id: 'id_dayoff', topic: 'identity', when: (run) => !!run.flags.unmasked, q: (run) => 'What does ' + run.hero.name + ' do on a day off?',
      a: [{ text: 'Sleep. Mostly sleep.', fx: { media: 5 } }, { text: 'Call my family.', fx: { city: 4, bondAll: 2 } }, { text: 'I don’t take days off.', fx: { city: 3, burnout: 3 } }] },
    { id: 'id_why', topic: 'identity', when: (run) => !run.flags.unmasked, q: 'Why the mask? What are you afraid of?',
      a: [{ text: 'Not for me. For the people I love.', fx: { city: 5, exposure: -2 } }, { text: 'The mask is the point. Anyone could be under it.', fx: { media: 5, city: 2 } }, { text: 'I’m afraid of nothing.', fx: { media: 2, trait: { spotlight: 3 } } }] },

    // ---------------------------------------------------------------- your power and origin
    { id: 'pow_how', topic: 'power', when: () => true, q: (run) => 'Scientists still can’t explain your ' + powerLabel(run) + '. Can you?',
      a: [{ text: 'Not really. I just try to use it well.', fx: { city: 4 } }, { text: 'Some things aren’t meant to be explained.', fx: { media: 4 } }, { text: 'I’m happy to help them study it.', fx: { gov: 6, exposure: 3 } }] },
    { id: 'pow_fear', topic: 'power', when: (run) => run.stats.power >= 70, q: 'You could level this city if you wanted to. Why should we trust you?',
      a: [{ text: 'Because I never have.', fx: { city: 5 } }, { text: 'You shouldn’t have to. Hold me accountable.', fx: { gov: 7, city: 2 } }, { text: 'If I wanted to, I would have.', fx: { media: 3, gov: -6, trait: { mercy: -3 } } }] },
    { id: 'pow_price', topic: 'power', when: (run) => !!(HC.powers.byId[run.hero.power] || {}).drawback, q: 'Is it true your powers come with a price?',
      a: [{ text: 'Everything costs something.', fx: { city: 4, burnout: -2 } }, { text: 'I manage it.', fx: { gov: 3 } }, { text: 'Who told you that?', fx: { media: -3, exposure: 3 } }] },
    { id: 'orig_alien', topic: 'origin', when: (run) => ['alien', 'cosmic'].includes(run.hero.origin), q: 'Are you here to protect us, or to report back to someone?',
      a: [{ text: 'This is my home now.', fx: { city: 6 } }, { text: 'If they come, I’ll be standing in front of you.', fx: { gov: 5, city: 3 } }, { text: 'I’m not going to dignify that.', fx: { media: -4 } }] },
    { id: 'orig_rich', topic: 'origin', when: (run) => run.hero.origin === 'rich', q: 'Wouldn’t your money do more good than your fists?',
      a: [{ text: 'I spend both.', fx: { city: 4, cash: -5 } }, { text: 'Money can’t stop a bullet.', fx: { media: 4 } }, { text: 'What money?', fx: { media: 3, exposure: -3 } }] },
    { id: 'orig_mil', topic: 'origin', when: (run) => run.hero.origin === 'military', q: 'Do you still take orders from the Pentagon?',
      a: [{ text: 'I take orders from my conscience.', fx: { city: 5, gov: -3 } }, { text: 'I serve my country. Always.', fx: { gov: 7, city: -1 } }, { text: 'That’s classified.', fx: { media: 3, gov: 2 } }] },
    { id: 'orig_reformed', topic: 'origin', when: (run) => run.hero.origin === 'reformed', q: 'How do the families of your old victims feel about {hero}?',
      a: [{ text: 'I visit them. Every year.', fx: { city: 5, burnout: 3 } }, { text: 'I don’t expect forgiveness. I work for it.', fx: { media: 5, trait: { honesty: 4 } } }, { text: 'That was a different person.', fx: { media: -5 } }] },
    { id: 'orig_mutant', topic: 'origin', when: (run) => run.hero.origin === 'mutant', q: 'Should people born with powers be tested at birth?',
      a: [{ text: 'Children aren’t weapons. No.', fx: { city: 5, gov: -4 } }, { text: 'Only if the families choose it.', fx: { gov: 3, city: 2 } }, { text: 'Next question.', fx: { media: -3 } }] },
    { id: 'orig_legacy', topic: 'origin', when: (run) => run.hero.origin === 'legacy' || !!run.hero.successorOf, q: 'Can you ever live up to the name you inherited?',
      a: [{ text: 'I don’t have to live up to it. I have to live it.', fx: { city: 5, media: 3 } }, { text: 'I’m going to make it mine.', fx: { media: 5, trait: { spotlight: 3 } } }, { text: 'Every day, I try.', fx: { city: 4, burnout: 2 } }] },

    // ---------------------------------------------------------------- the city
    { id: 'city_msg', topic: 'city', when: () => true, q: (run) => 'What’s your message to the criminals of ' + run.cityName + '?',
      a: [{ text: 'I’m coming for you.', fx: { media: 5, city: 2, gov: -1 } }, { text: 'It’s never too late to turn yourself in.', fx: { city: 4, gov: 2 } }, { text: '(Stare into the camera silently.)', fx: { media: 3, charm: 1 } }] },
    { id: 'city_kids', topic: 'city', when: (run) => era(run) === 'golden' || run.appr.city > 60, q: 'What would you like to say to the boys and girls watching at home?',
      a: [{ text: 'Eat your vegetables and listen to your parents!', fx: { city: 5, media: 3 } }, { text: 'You don’t need powers to help someone.', fx: { city: 7, media: 2 } }, { text: 'Don’t try this at home.', fx: { gov: 3, media: 1 } }] },
    { id: 'city_port', topic: 'city', when: (run) => run.cityType === 'port', q: 'The smuggling on the docks is worse than ever. Where were you?',
      a: [{ text: 'On the docks. Every night.', fx: { city: 4, burnout: 2 } }, { text: 'Follow the money, not the boats.', fx: { gov: 4, wits: 1 } }, { text: 'Ask the harbor commission.', fx: { gov: -4, media: 3 } }] },
    { id: 'city_company', topic: 'city', when: (run) => run.cityType === 'company', q: 'Does {hero} work for the company that owns this town?',
      a: [{ text: 'I work for the people who live here.', fx: { city: 6, gov: -2 } }, { text: 'They’ve been good to this city.', fx: { gov: 4, city: -3 } }, { text: 'Nobody owns me.', fx: { media: 5 } }] },
    { id: 'city_rust', topic: 'city', when: (run) => run.cityType === 'rust', q: 'The mills are closed and half the city is out of work. Can a hero fix that?',
      a: [{ text: 'No. But I can make sure nobody preys on them.', fx: { city: 6 } }, { text: 'I’ll lift steel myself if I have to.', fx: { media: 4, city: 3 } }, { text: 'That’s a job for the mayor.', fx: { gov: 2, city: -3 } }] },
    { id: 'city_boom', topic: 'city', when: (run) => run.cityType === 'boom', q: 'Rents have tripled since you started protecting this city. Is {hero} good for business, or just for the rich?',
      a: [{ text: 'I protect every block the same.', fx: { city: 5 } }, { text: 'Talk to the landlords, not me.', fx: { media: 3, gov: -2 } }, { text: 'I’ll look into who’s getting pushed out.', fx: { city: 6, burnout: 2 } }] },
    { id: 'city_metro', topic: 'city', when: (run) => run.cityType === 'metro', q: 'There are a dozen heroes in this city now. What makes you special?',
      a: [{ text: 'Nothing. That’s the point.', fx: { city: 5 } }, { text: 'I was here first.', fx: { media: 5, trait: { spotlight: 3 } } }, { text: 'I answer when others don’t.', fx: { city: 4, gov: 2 } }] },
    { id: 'city_quiet', topic: 'city', when: (run) => E().activeRivals(run).length === 0, q: 'Crime is at a ten-year low. Do we even need {hero} anymore?',
      a: [{ text: 'I hope not. That’s the goal.', fx: { city: 6 } }, { text: 'Quiet never lasts.', fx: { gov: 3, media: 2 } }, { text: 'You’re welcome.', fx: { media: 5, city: -2 } }] },

    // ---------------------------------------------------------------- light questions
    { id: 'fun_dayjob', topic: 'fun', when: (run) => run.job.id !== 'none' && run.job.status === 'ok', q: 'Do heroes have day jobs?',
      a: [{ text: 'Who has time?', fx: { media: 4, exposure: -3 } }, { text: 'Some of us have rent.', fx: { media: 5, exposure: 3 } }, { text: 'I couldn’t possibly say.', fx: { exposure: -2 } }] },
    { id: 'fun_food', topic: 'fun', when: () => true, q: 'Settle a bet for us: what’s {hero}’s favorite food?',
      a: [{ text: 'Whatever’s left in the fridge at 4 a.m.', fx: { media: 6 } }, { text: 'The pierogi at the corner of 5th and Main. Go there.', fx: { city: 6 } }, { text: 'I don’t eat. I brood.', fx: { media: 4, charm: 1 } }] },
    { id: 'fun_ride', topic: 'fun', when: (run) => ['wind', 'gravity', 'might', 'speed'].includes(run.hero.power), q: 'Would you give a ride to a lucky viewer?',
      a: [{ text: 'Enter the contest! For charity.', fx: { city: 5, media: 4, burnout: 2 } }, { text: 'I’m not an airline.', fx: { media: 3 } }, { text: 'Only if they’re under ten.', fx: { city: 6 } }] },
    { id: 'fun_vs', topic: 'fun', when: (run) => era(run) !== 'golden', q: 'Who would win in a fight: you, or the hero from the next city over?',
      a: [{ text: 'We’re on the same side.', fx: { gov: 3, trait: { team: 3 } } }, { text: 'Me. Obviously.', fx: { media: 6, trait: { spotlight: 4 } } }, { text: 'Let’s find out at the charity game.', fx: { media: 4, city: 3 } }] },
    { id: 'fun_holiday', topic: 'fun', when: (run) => run.season === 3 || run.season === 0, q: 'Does {hero} celebrate the holidays?',
      a: [{ text: 'On patrol, with a thermos of cocoa.', fx: { city: 5 } }, { text: 'I visit the children’s hospital.', fx: { city: 6, burnout: -2 } }, { text: 'Crime doesn’t take holidays, so neither do I.', fx: { gov: 3, burnout: 2 } }] },
    { id: 'fun_costume', topic: 'fun', when: () => true, q: 'Fashion critics hate the costume. Any plans to update it?',
      a: [{ text: 'It’s a uniform, not a fashion statement.', fx: { gov: 3 } }, { text: 'Tell them to try running in a cape.', fx: { media: 6 } }, { text: 'Somebody I love made the first one. It stays.', fx: { city: 5, bondAll: 2 } }] },
    { id: 'fun_dog', topic: 'fun', when: () => true, q: 'Is it true you once stopped a bank robbery to rescue a dog?',
      a: [{ text: 'The dog was also a hostage.', fx: { media: 6 } }, { text: 'I rescue everyone. Even dogs.', fx: { city: 6 } }, { text: 'That was two bank robberies, actually.', fx: { media: 4, charm: 1 } }] },
    { id: 'fun_sleep', topic: 'fun', when: (run) => run.burnout >= 50, q: 'You look exhausted. When did {hero} last sleep?',
      a: [{ text: 'Define “sleep.”', fx: { media: 5, burnout: 1 } }, { text: 'I’m taking a week off after this. I promise.', fx: { city: 3, burnout: -4 } }, { text: 'Heroes don’t get tired.', fx: { media: -2, burnout: 3 } }] },

    // ---------------------------------------------------------------- the big picture
    { id: 'big_going', topic: 'big', when: (run) => run.counters.sagas > 0, q: 'After everything you’ve lived through, what keeps you going?',
      a: [{ text: 'The people I’ve lost.', fx: { city: 5, burnout: 3 } }, { text: 'The people I haven’t yet.', fx: { city: 6 } }, { text: 'Coffee. Honestly.', fx: { media: 6, burnout: -2 } }] },
    { id: 'big_saves', topic: 'big', when: (run) => run.counters.saves >= 1000, q: (run) => 'You’ve saved over ' + (Math.floor(run.counters.saves / 1000) * 1000).toLocaleString('en-US') + ' people. Do you remember any of them?',
      a: [{ text: 'All of them.', fx: { city: 6, burnout: 3 } }, { text: 'The first one. Always the first one.', fx: { media: 5, city: 2 } }, { text: 'Numbers don’t matter. The next one does.', fx: { city: 4, gov: 2 } }] },
    { id: 'big_crossover', topic: 'big', when: (run) => run.counters.crossovers > 0, q: 'The world almost ended on your watch. Should we be ready for the next one?',
      a: [{ text: 'Always. That’s why we train.', fx: { gov: 5 } }, { text: 'Hug your families tonight.', fx: { city: 6 } }, { text: 'I’ve got it covered.', fx: { media: 4, trait: { spotlight: 3 } } }] },
    { id: 'big_merciful', topic: 'big', when: (run) => hasTrait(run, 'mercy', 1), q: 'You always give villains a second chance. Isn’t that dangerous?',
      a: [{ text: 'So is giving up on people.', fx: { city: 5, trait: { mercy: 3 } } }, { text: 'I give second chances. Not third ones.', fx: { gov: 4 } }, { text: 'Somebody gave me one.', fx: { media: 5, charm: 1 } }] },
    { id: 'big_why', topic: 'big', when: () => true, q: 'Why do you do this? Really?',
      a: [{ text: 'Because I can.', fx: { media: 4, trait: { spotlight: 2 } } }, { text: 'Because someone once did it for me.', fx: { city: 6 } }, { text: 'I ask myself that every night.', fx: { media: 3, burnout: 2 } }] },
  ];

  const SILENCE = { text: '… (awkward silence)', fx: { media: -5, city: -1 } };
  const MEMORY = 18;
  const LEAD = { injury: 'injury', rival: 'rival', scandal: 'blame' };

  function generate(run, topic) {
    const rng = HC.makeRng(run);
    const seen = run.pressSeen || [];
    const eligible = QUESTIONS.filter((x) => x.when(run));
    // Fresh questions first; recently asked ones only if the pool runs dry.
    const ordered = rng.shuffle(eligible.filter((x) => !seen.includes(x.id))).concat(rng.shuffle(eligible.filter((x) => seen.includes(x.id))));
    const chosen = [];
    const topics = new Set();
    const lead = LEAD[topic] && ordered.find((x) => x.topic === LEAD[topic]);
    if (lead) {
      chosen.push(lead);
      topics.add(lead.topic);
    }
    for (const x of ordered) {
      if (chosen.length >= 3) break;
      if (topics.has(x.topic) || chosen.includes(x)) continue;
      chosen.push(x);
      topics.add(x.topic);
    }
    for (const x of ordered) if (chosen.length < 3 && !chosen.includes(x)) chosen.push(x);
    run.pressSeen = seen.concat(chosen.map((x) => x.id)).slice(-MEMORY);
    return chosen.map((x) => ({
      topic: x.id,
      q: E().fill(run, typeof x.q === 'function' ? x.q(run) : x.q, {}),
      answers: rng.shuffle(x.a.map((a) => ({ text: E().fill(run, a.text, {}), fx: a.fx }))),
    }));
  }

  // answers: array of answer objects (or null for a timeout).
  function resolve(run, answers) {
    const rng = HC.makeRng(run);
    const total = {};
    const trait = {};
    const charmBoost = 1 + (run.stats.charm - 50) / 150 + (run.hq.pr || 0) * 0.1;
    const res = { text: '', deltas: {}, bursts: [], notes: [] };
    for (const a of answers) {
      const fx = (a || SILENCE).fx;
      for (const [k, v] of Object.entries(fx)) {
        if (k === 'trait') {
          for (const [t, n] of Object.entries(v)) trait[t] = (trait[t] || 0) + n;
          continue;
        }
        const scaled = v > 0 && ['city', 'media', 'gov'].includes(k) ? Math.round(v * charmBoost) : v;
        total[k] = (total[k] || 0) + scaled;
      }
    }
    const apply = { ...total };
    if (Object.keys(trait).length) apply.trait = trait;
    // Reuse the engine's effect application with an empty context.
    HC.engine._applyFx(run, rng, apply, {}, res);
    run.counters.press++;
    const net = (total.city || 0) + (total.media || 0) + (total.gov || 0);
    res.verdict = net >= 12 ? 'TRIUMPH!' : net >= 4 ? 'SOLID.' : net > -4 ? 'MIXED.' : 'DISASTER!';
    if (net >= 12) HC.engine.logIt(run, 'Gave a legendary press conference.', 'media', 2);
    if (net <= -8) HC.engine.logIt(run, 'Bombed a press conference.', 'media', 2);
    return res;
  }

  HC.press = { generate, resolve, SILENCE, QUESTIONS };
})((globalThis.HC = globalThis.HC || {}));
