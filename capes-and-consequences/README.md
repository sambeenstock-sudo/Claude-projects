# Capes & Consequences

A hero career roguelike for the phone. You play one hero's whole life, from origin to retirement or death: injuries, public approval, rivalries, sponsor deals and burnout. Each run ends with a generated obituary, Hall of Fame plaque or tabloid piece. The whole thing is styled like a 1970s comic printed on cheap newsprint.

It's a static web app with no build step and no dependencies. Open `index.html` from any web server and play.

## Play it on an iPhone

1. Host this folder somewhere with HTTPS. GitHub Pages works: set **Settings → Pages → Source** to **GitHub Actions**, then run the **Deploy game to GitHub Pages** workflow from the Actions tab.
2. Open the URL in Safari, tap **Share**, then **Add to Home Screen**.
3. It launches full screen like an app and works offline after the first load. Saves live on the device.

## What's in the game

- **Issues that skip ahead.** Each issue is one comic panel and one choice, and time jumps a year or two between issues. A full career that goes well takes about 30 choices; a short, violent one can end in 15. There are about 90 hand-written events with conditions, chains and era variants.
- **Three approval ratings.** City, Press and Government, which often disagree.
- **Persistent body.** Injuries heal slowly, bad ones can become permanent, and age lowers your ceiling. At zero body there's a coin flip with death, and the odds get worse each time.
- **Burnout.** Stress builds with the work and eases with the people you love. High stress gives you shaky choices; 100 forces a breakdown.
- **Rivals with memory.** Villains are generated characters with grudges. They age, escape from prison, team up, reform, retire, kidnap your family and come back for a final showdown.
- **Sponsors with clauses.** Mandatory appearances, non-disparagement, logo on the chest, exclusivity. Breaking a contract costs money and makes the news.
- **Secret identity.** An ID-risk meter. At 100 you're unmasked, and the game changes.
- **Relationships.** Family, partner, marriage, kids, sidekick and mentor.
- **Press conferences.** Three timed questions after big moments, drawn from what actually happened.
- **Eras.** Golden Age, Grim 'n' Gritty, then Cinematic Universe. Each era shifts public mood, pay and exposure, and re-inks the page.
- **Retcons.** A meta currency: undo your last choice once per hero. You earn more with a good legacy grade.
- **Legacy between runs.** The next hero starts years later in the same city. Past heroes become statues or mentors, their unbeaten villains return, and a disgraced hero creates a new villain.
- **Sidekick succession.** A loyal sidekick can take over the mantle, the reputation and the enemies.
- **The Final Issue.** An obituary, a Hall of Fame plaque or a tabloid piece written from the life log, with a legacy grade. It can be shared as an image.
- **Optional Claude rewrite.** Add an Anthropic API key in Settings and Claude rewrites the Final Issue in the voice of the era's paper. The key stays on the device.
- **Daily Issue.** Everyone gets the same seed each day, with best scores kept locally. You can also share any seed with a friend.
- **Generated portraits.** Every hero and villain gets a procedural portrait in a cel-shaded animated-series look: clean linework, flat color with one hard shadow, lens-eyed masks, and villain types from brutes and armored scientists to sorcerers, crime bosses and monsters.
- **Trading card, Long Box and Hall of Fame.** A stats card that flips, key issues as covers, and a shelf of finished heroes.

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
js/engine.js            simulation: turns, effects, injuries, rivals, sponsors, eras, scoring
js/events.js            the event deck (data)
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
