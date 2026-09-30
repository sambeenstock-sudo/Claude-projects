# Capes & Consequences

A hero career roguelike for the phone. You play one hero's whole life, from origin to retirement or death: injuries, public approval, rivalries, sponsor deals and burnout. Each run ends with a generated obituary, Hall of Fame plaque or tabloid piece. The whole thing is styled like a 1970s comic printed on cheap newsprint.

It's a static web app with no build step and no dependencies. Open `index.html` from any web server and play.

## Play it on an iPhone

1. Host this folder somewhere with HTTPS. GitHub Pages works: set **Settings → Pages → Source** to **GitHub Actions**, then run the **Deploy game to GitHub Pages** workflow from the Actions tab.
2. Open the URL in Safari, tap **Share**, then **Add to Home Screen**.
3. It launches full screen like an app and works offline after the first load. Saves live on the device.

## What's in the game

**Every hero is different**
- **Origin storylines.** Each of the 10 origins has its own 4-5 chapter story that unfolds across the career and branches on your choices. Some endings end the career: take the cure, leave Earth, get possessed by the demon in the amulet.
- **Powers that matter.** All 14 powers add a SIGNATURE option to fights, fires, rescues, disasters, riots and mysteries, written for that power. Each has a drawback that shapes the career (a speedster's grocery bill, a telepath's stress, armor repairs) and 2-3 events nobody else sees.
- **City, secret, day job.** Every run rolls a city type (mob port, tech boomtown, company town, media capital, rust belt) and a personal secret (illness, gambling, a child you never met, a villain twin, a stolen name), and you pick a day job (reporter, ER doctor, cop, teacher, grad student or full-time hero). Each brings its own events.
- **Reputation.** Choices build four traits: merciful/ruthless, honest/scheming, showboat/shadow, team player/lone wolf. They open and close options, unlock events and perks, and show up in your obituary.

**Every issue plays differently**
- **Playable issues.** About five times a career, a risky choice turns into a quick mini-game instead of a dice roll: a three-round fight where you read the villain's tell (villains who know you fake it), a rescue where you pick who to reach first, an investigation where you follow leads and accuse a suspect, or a timed chase. How well you play sets the odds, and you can always just roll the dice.
- **Two alarms.** Sometimes two emergencies hit at once and you can only answer one. The other plays out without you: people die, the district gets worse, the villain holds a grudge, and it makes the paper.
- **Genre issues.** A few times a career the comic changes genre for one issue: a black-and-white horror story, a hard-boiled noir with typewriter narration, a silent issue with no words, a romance comic, or a What If? where you imagine being the villain.
- **Front pages and follow-ups.** Big outcomes get a newspaper headline. Results show the odds you rolled against, and often end with a line that ties them back to your people, your block, your nemesis or why you started.

**Every run is different**
- **Callbacks.** About 35 choices come back years later: the thug you spared, the kid you ignored, the reporter you lied to, the sponsor you betrayed.
- **Eleven kinds of villain.** Brutes, mad scientists, sorcerers, crime bosses and monsters, plus tricksters, living elements, animal hybrids, assassins, rogue machines and cult leaders, each with its own names, gimmicks and many portrait variants.
- **Villains who adapt.** Beat a villain the same way twice and they're READY for it. Villains who beat you get stronger and earn titles, auras and crowns; you leave scars on them.
- **Event sampling and variants.** Each run uses only about half of the general deck, and common events have alternate text. On average two careers share about 14% of their events.
- **Origin sagas.** Every origin has its own four-part saga that almost every career reaches: a clone who might be the original, the last survivors of your dead world with a plan that would kill everyone else, the secret society that killed your parents, a preacher's crusade against people born with powers, the demon in your amulet collecting on a bargain, the code word your old program buried in your head, the aunt who faked her death, the crewmate you left in the storm, the time police sent by your own descendant, and your old crew pretending to be heroes.
- **Sagas.** Every six to nine issues a saga begins: two to five issues played back to back with no time passing, each one an original story shaped like a classic comic storyline (the hero hitting rock bottom, a power that starts to consume them, being buried alive by a rival, a student kidnapped by the nemesis, a mole on the team, a visitor from a ruined future, a cosmic being snapping half the city away, and more, 40 in all, including a living black suit, shapeshifters hiding among your friends, the night every villain you ever fought comes for you at once, a neighborhood wiped off the map, a street-level fight for your own apartment building, and a hero's last year). A rumor foreshadows each new saga the issue before it starts, every part ends on a NEXT ISSUE cliffhanger, climaxes are often played as mini-games, and many endings come back years later. Choices in one part change the next, and a few can end the career. About three sagas per career.
- **Crossover events.** About every 12 issues, a three-part set piece hits the city (an alien armada, a supervillain syndicate, the Big One, a hero civil war) with no time passing between parts.
- **More endings.** Death, retirement, prison, a heel turn, faking your death, leaving Earth, losing your powers, or getting elected mayor. Each has its own Final Issue format: obituary, Hall of Fame plaque, tabloid, WANTED poster, election night or missing-person special.

**The city and the career**
- **Ambitions and challenges.** Pick one of three ambitions at setup (end your nemesis, save ten thousand, never get unmasked, raise a successor, clean up the city...) for a big score bonus. Every seven to ten issues someone offers a short challenge with a deadline and a reward.
- **Districts and a map.** The city has six districts that get safer when you work there and slide back when you don't. A safe city lifts your City rating; a lost one fights back. The MAP shows them all.
- **Your block.** A bodega owner, a night cab driver and a kid who grows up across your career, into a hero, a cop or a villain, depending on how you treated them.
- **Gear.** A grapple line, police scanner, armored cape, smoke pellets, med kit, rebreather, tracker darts, jet boots, camera drone and a lucky coin. Active gear adds GEAR options to matching crises and helps in the mini-games; it can break. Buy and repair it in the HQ armory.
- **Issues that skip ahead.** Each issue is one choice and jumps a year or two, except inside sagas. A good career is about 30 to 40 choices.
- **Careers of 20 to 50 years.** Every hero has a hidden career span. Injuries and near-deaths shorten it; a med bay and the right perk stretch it. From the tenth year on, chances to walk away start appearing, and you never know exactly when the end will come.
- **Why you started.** The first issue offers four of twelve reasons to put on the mask (one always fits your origin): protect, fame, justice, revenge, guilt, a promise, the thrill, the money, faith, love, redemption or proving them wrong. Years later, that reason gets tested.
- **Thirteen day jobs.** Reporter, ER doctor, cop, teacher, grad student, photographer, firefighter, public defender, bartender, mechanic, social worker, museum curator, or no job at all. Each has its own events.
- **Three approval ratings** (city, press, government), persistent injuries, burnout, sponsors with clauses and a secret identity.
- **A cast that matters.** Early on you choose who is in your corner: a student, a mentor, a police contact, or nobody. Students, allies, mentors, contacts and teams offer a TEAM-UP option in crises that gets easier the closer you are, and can get hurt or killed when it fails. Students grow up and take their own hero name, or turn on you if neglected. Teams have named members, morale, votes, traitors and losses. The rival who keeps coming back becomes your nemesis: they escape more often, fight harder, go after the people you love and get their own storylines. Your cast shows under the meters, with hearts for bond.
- **Perk drafts.** Three times per career you pick one of three perks, including one signature perk per power and perks unlocked by your reputation.
- **Headquarters.** Spend money on a medical bay, crime lab, training room, PR office and safehouse vault.
- **Press conferences** with about 80 questions drawn from your career (your nemesis, your student, your origin, your city, your reputation, the era) and never repeated back to back.
- **Retcons, eras** (Golden Age, Grim 'n' Gritty, Cinematic Universe) and **legacy between runs**: statues, mentors, returning villains, a former hero turned villain, and sidekick succession.

**Replay**
- **Achievements and unlocks.** 16 achievements unlock two more origins (Time-Displaced, Reformed Villain), two more powers (Undying, Size-shifting) and four challenge modes (No Mask, Broke, Grim Era Only, Chaos).
- **Detailed, aging portraits.** Procedural cel-shaded portraits for every hero and villain, with ten face shapes, several eye and nose shapes, freckles, and three alien species (Verdant, Azure, Umbral) you can pick in setup. Your hero visibly ages: gray hair, wrinkles, scars from real injuries, a cracked lens after a near-death, costume redesigns across eras. The Final Issue shows rookie and veteran side by side.
- **Optional Claude features.** With your own Anthropic API key: Claude rewrites the Final Issue in the era's newspaper voice, and once per career writes a one-off wildcard issue about your hero.
- **Daily issue, shareable seeds, Final Issue share image, trading card, Long Box, Hall of Fame.**

## Development

Requires Node 22+. Nothing to install for the game itself.

| Command | What it does |
| --- | --- |
| `npm test` | Simulates hundreds of careers: no crashes, every run ends, no unfilled text, seeds replay, retcon and legacy work |
| `npm run smoke` | Plays through the real UI in headless Chromium at iPhone size (needs Playwright) |
| `npm run build` | Writes `dist/capes-and-consequences.html`, a single self-contained file |
| `npm run icons` | Regenerates the home-screen icons (needs Playwright) |
| `npm run serve` | Local server on port 8080 |

### Layout

```
index.html              app shell, loads scripts in order
css/style.css           the comic-page design system (tokens, eras, components)
js/rng.js               seeded RNG; state lives in the run so seeds replay
js/names.js             heroes, powers, origins, villains, brands, places
js/world.js             city types, secrets, day jobs, perks, challenge modes, achievements
js/engine.js            simulation: turns, effects, traits, perks, HQ, adaptive villains, endings, scoring
js/events.js            the general event deck (data)
js/powers.js            per-power signature moves, drawbacks and power-only events
js/origins.js           origin storylines
js/stories.js           callbacks, reputation events, rare endings
js/worldevents.js       crossover events, city, secret and day-job events
js/sagas.js             multi-issue sagas inspired by classic storylines
js/sagas2.js            origin sagas and newer sagas, with rumors, cliffhangers and aftermath
js/lives.js             the twelve reasons to become a hero, and more day jobs
js/cast.js              nemesis, team, mentor, student, ally and contact events
js/city.js              townspeople, district, chase, gear and challenge events
js/genres.js            horror, noir, silent, romance and What If? issues
js/games.js             playable issues: fight, rescue triage, investigation, chase (DOM-free)
js/press.js             press conference questions and scoring
js/obituary.js          Final Issue generator (offline)
js/ai.js                optional Claude rewrite of the Final Issue
js/meta.js              saves, Hall of Fame, retcons, legacy, sidekick succession
js/art.js               procedural SVG scene backdrops
js/portraits.js         procedural hero and villain portraits (cel-shaded animated-series look)
js/share.js             renders the Final Issue to a PNG for the share sheet
js/ui.js                screens and input
sw.js                   offline cache
tests/sim.test.js       simulation tests
tools/                  smoke test, single-file build, icon renderer
```

### Adding events

Events are plain objects in `js/events.js`. The comment at the top lists every effect key. Choices with a `check` roll against a stat (`power`, `wits` or `charm`, or `diff: 'rival'` to use the bound rival's power) and take `fail` effects on a miss. The UI turns effects into hint tags automatically, so you never write tags by hand. Run `npm test` after adding events: it catches unfilled `{tokens}` and events that can never fire into bad text.
