// Powers that matter: every power has its own signature move for each kind of
// crisis (injected by the engine as a fourth choice), a drawback that shapes
// the career, and a few events nobody else will ever see.
//
// moves[tag] = { label, text, fail, stat?, fx? }   tags: fight fire rescue disaster crowd mystery
// cost      = effects every use of a signature move carries
// passive   = per-season drift: { cash, burnout, exposure } (cash is a per-season cost when negative)
(function (HC) {
  'use strict';

  const byId = {
    water: {
      drawback: 'Dehydration. Every big move leaves you wrung out.',
      cost: { body: -5 },
      moves: {
        fight: { label: 'Knock {rival} flat with a firehose blast from the hydrants', text: 'Six hydrants burst at once. {rival} goes down in a flood and wakes up in cuffs.', fail: 'The water pressure is too low in this part of town.' },
        fire: { label: 'Pull the river up and drop it on the fire', text: 'A column of harbor water hangs over the roof, then falls. The fire is gone in four seconds.', fail: 'The river is too far away. You get a bucket’s worth.' },
        rescue: { label: 'Carry them out on a wave', text: 'You surf twenty people down the street on a wave of your own making.', fail: 'The wave gets away from you.' },
        disaster: { label: 'Pull the water out of the disaster’s path', text: 'You split the water around the neighborhood like a curtain.', fail: 'Too much water, and not enough of you.' },
        crowd: { label: 'Soak the crowd with a cold summer rain', text: 'Hard to riot when it’s raining. Everyone goes home.', fail: 'Now the crowd is wet and angry.' },
        mystery: { label: 'Read the water: every drain remembers what went in it', stat: 'wits', text: 'The storm drain gives up a gun, a ring and a name.', fail: 'The drains only tell you about pigeons.' },
      },
    },
    volt: {
      drawback: 'Blackouts. You fry the grid, and the neighbors’ TVs.',
      cost: { city: -2, cash: -2 },
      moves: {
        fight: { label: 'Arc a bolt through {rival}’s metal gear', text: 'Everything {rival} owns that conducts electricity becomes a problem for {rival}.', fail: 'They ground themselves. You didn’t think of that.' },
        fire: { label: 'Kill the building’s power before the wiring feeds it', text: 'You pull the building’s current into your body. The electrical fire stops spreading.', fail: 'A transformer explodes in your face.' },
        rescue: { label: 'Jump-start the stalled elevators and trains', text: 'Every stuck elevator in the building lurches to the lobby at once.', fail: 'You overload the system and the lights go out.' },
        disaster: { label: 'Become the city’s power plant for a night', text: 'The hospitals stay lit. You don’t sleep for thirty hours.', fail: 'You pass out in a substation at 3 a.m.' },
        crowd: { label: 'Light up every streetlight on the block at once', text: 'A sudden wall of light stops everyone mid-swing. It’s almost beautiful.', fail: 'You blow every bulb, and now it’s dark.' },
        mystery: { label: 'Wiretap the city’s phone lines with your fingertips', stat: 'wits', text: 'You listen to the city hum until one call stands out.', fail: 'Four hundred conversations at once. None useful.' },
      },
    },
    fire: {
      drawback: 'Collateral. Fire spreads, and the city sends you the bill.',
      cost: { cash: -4, gov: -2 },
      perkRemovesCost: true,
      moves: {
        fight: { label: 'Wrap {rival} in a ring of fire', text: '{rival} is trapped in a ring of flame and surrenders before their eyebrows go.', fail: 'The ring catches a parked car. It explodes.' },
        fire: { label: 'Walk in and eat the fire', text: 'You breathe the fire in like smoke from a cigarette. The room goes dark and cold.', fail: 'There’s too much of it, even for you.' },
        rescue: { label: 'Melt a door through the wall', text: 'You burn a person-sized hole through two feet of brick and walk them out.', fail: 'The wall was load-bearing.' },
        disaster: { label: 'Burn a firebreak through the wildfire’s path', text: 'Fighting fire with fire. The blaze starves at the line you drew.', fail: 'The wind turns. Your firebreak becomes more fire.' },
        crowd: { label: 'Draw a wall of flame between the two sides', text: 'Nobody crosses a wall of fire. Tempers cool behind it.', fail: 'Someone’s sleeve catches. The footage is bad.' },
        mystery: { label: 'Read the scorch patterns only a fire-starter would see', stat: 'wits', text: 'The burn marks tell you the arsonist was left-handed and in a hurry.', fail: 'Smoke tells no tales today.' },
      },
    },
    might: {
      drawback: 'Property damage. You break everything you touch.',
      cost: { cash: -3 },
      moves: {
        fight: { label: 'One punch. Just one.', text: 'You hit {rival} so hard the sound arrives a second later.', fail: 'They dodge. Your fist goes through a bus.' },
        fire: { label: 'Tear the burning wall off the building', text: 'You rip away the burning facade and throw it in the river. Twenty people wave from inside.', fail: 'The floor above comes down with it.' },
        rescue: { label: 'Lift the whole thing off them', text: 'Forty tons of concrete, lifted like a garage door.', fail: 'Something in your back goes pop.' },
        disaster: { label: 'Hold the collapsing structure up by hand', text: 'Your arms shake for an hour while the crews clear it. It stays up.', fail: 'You were strong enough. Your knees weren’t.' },
        crowd: { label: 'Stomp the ground. Everyone stops.', text: 'The asphalt cracks under your heel. The riot stops in an instant.', fail: 'You cracked a water main. Now it’s a riot in a flood.' },
        mystery: { label: 'Shake the truth out of the warehouse', text: 'You lift the warehouse off its foundation. The smuggled goods fall out.', fail: 'The warehouse was empty. The owner is suing.' },
      },
    },
    speed: {
      drawback: 'Metabolism. You eat 12,000 calories a day, and it costs you.',
      cost: { body: -4 },
      passive: { cash: -0.6 },
      moves: {
        fight: { label: 'Hit {rival} four hundred times in a second', text: '{rival} never sees you. They just fall down, very tired.', fail: 'They stick a leg out. At your speed, that’s a disaster.' },
        fire: { label: 'Clear the building before the smoke can move', text: 'Thirty trips in nine seconds. Everyone’s on the sidewalk, wondering how.', fail: 'Smoke inhalation at Mach 2 is still smoke inhalation.' },
        rescue: { label: 'Get everyone out before anyone blinks', text: 'By the time the news crews arrive, there’s nobody left to save. You did it all.', fail: 'You miss one floor.' },
        disaster: { label: 'Run the whole evacuation route a thousand times', text: 'You carry a neighborhood out of the flood zone one person at a time, very fast.', fail: 'Even you can’t be everywhere at once.' },
        crowd: { label: 'Swap everyone’s signs for kittens', text: 'In a blink every placard is a kitten photo. Nobody can stay angry.', fail: 'They think it’s a psy-op. It makes things worse.' },
        mystery: { label: 'Search every room in the city in an hour', stat: 'wits', text: 'You check nine thousand rooms. Room 8,412 has what you need.', fail: 'You were looking for the wrong thing, very quickly.' },
      },
    },
    wind: {
      drawback: 'Visibility. It’s hard to hide a flying person.',
      cost: { exposure: 3 },
      passive: { exposure: 0.8 },
      moves: {
        fight: { label: 'Take {rival} up. Way up.', text: 'At ten thousand feet {rival} becomes very reasonable.', fail: 'They’re heavier than they look. You both come down hard.' },
        fire: { label: 'Suck the oxygen out of the fire with a vortex', text: 'You spin a vacuum over the roof and the fire gasps and dies.', fail: 'The vortex feeds it instead.' },
        rescue: { label: 'Fly them out of the top floor', text: 'You fly out of the smoke with a family on your back.', fail: 'Too many passengers.' },
        disaster: { label: 'Turn the storm around', text: 'You fly into the eye of the storm and push. The storm turns back out to sea.', fail: 'The storm pushes back harder.' },
        crowd: { label: 'Hover over the crowd and speak', text: 'Hard to keep fighting when someone is floating overhead, asking you to stop.', fail: 'Someone throws a bottle. It hits.' },
        mystery: { label: 'Circle the city at dawn and look for what’s wrong', stat: 'wits', text: 'From up here you spot the one truck on the wrong road.', fail: 'Everything looks fine from up here. It isn’t.' },
      },
    },
    mind: {
      drawback: 'Noise. Other people’s thoughts never stop.',
      stat: 'wits',
      cost: { burnout: 4 },
      passive: { burnout: 0.8 },
      moves: {
        fight: { label: 'Walk into {rival}’s head and turn off the lights', text: '{rival} just sits down in the street and starts crying about their father.', fail: 'Their mind is a maze, and you get lost.' },
        fire: { label: 'Find every mind in the building', text: 'Eleven heartbeats, eleven terrified minds. You guide the firefighters to every one.', fail: 'The panic in there floods your head.' },
        rescue: { label: 'Talk them out, one calm thought at a time', text: 'You put a calm voice in forty heads at once. Everyone walks out in single file.', fail: 'One mind won’t stop screaming.' },
        disaster: { label: 'Coordinate every rescuer at once, telepathically', text: 'For six hours you’re the switchboard for the whole rescue.', fail: 'Too many minds. You black out.' },
        crowd: { label: 'Turn the crowd’s volume down', text: 'You reach into a thousand heads and lower the heat. People shake hands.', fail: 'The crowd feels you in there, and it’s ugly.' },
        mystery: { label: 'Read the suspect’s mind', text: 'It’s all there, behind a memory of a birthday party.', fail: 'They’ve been trained to think in static.' },
      },
    },
    tech: {
      drawback: 'Maintenance. The armor costs a fortune to keep running.',
      cost: { cash: -2 },
      passive: { cash: -1 },
      moves: {
        fight: { label: 'Fire everything the armor has at {rival}', text: 'Micro-missiles, repulsors and one very rude sticker. {rival} is down.', fail: 'The armor locks up mid-punch. Blue screen.' },
        fire: { label: 'Seal the suit and walk through the fire', text: 'The armor is rated for 2,000 degrees. You find out that’s accurate.', fail: 'It was rated for 1,800. The seals melt.' },
        rescue: { label: 'Deploy the rescue drones', text: 'Six drones lift six people out of the wreck at once.', fail: 'The drones lose signal inside the steel.' },
        disaster: { label: 'Rewire the city’s emergency systems from your helmet', stat: 'wits', text: 'Floodgates, sirens and traffic lights, all under your control.', fail: 'Someone else is already in the system.' },
        crowd: { label: 'Project a hologram of the mayor saying “go home”', stat: 'wits', text: 'It works, which is a little worrying.', fail: 'The hologram glitches. Now it’s a meme.' },
        mystery: { label: 'Run the crime scene through the suit’s forensics', stat: 'wits', text: 'DNA, ballistics and a thumbprint on the soda can.', fail: 'Corrupted data. You need a better lab.' },
      },
    },
    shadow: {
      drawback: 'The dark gets in. Every trip through the shadows takes something.',
      cost: { burnout: 5 },
      passive: { exposure: -0.8 },
      moves: {
        fight: { label: 'Step out of {rival}’s own shadow behind them', text: '{rival} turns around too late. Much too late.', fail: 'There’s no shadow under the floodlights.' },
        fire: { label: 'Walk them out through the shadows', text: 'Fire makes shadows. You pull the trapped out through the dark places it made.', fail: 'The fire eats the shadows too.' },
        rescue: { label: 'Fold the dark around them and carry them through', text: 'One by one they step into the dark and out onto the sidewalk.', fail: 'Someone panics halfway through the dark. You lose them for a minute.' },
        disaster: { label: 'Open a shadow door for the whole block', text: 'A door of darkness big enough for a hundred people. Nobody likes it, but everybody uses it.', fail: 'The door won’t hold that many.' },
        crowd: { label: 'Drop the whole street into darkness', text: 'Pitch black. Silence. Everyone goes home and has a think.', fail: 'In the dark, people panic.' },
        mystery: { label: 'Listen to what the shadows saw', stat: 'wits', text: 'The shadows under the pier saw everything, and they tell you.', fail: 'The shadows lie sometimes.' },
      },
    },
    ice: {
      drawback: 'Cold hands. You frighten the people you save.',
      cost: { media: -2 },
      moves: {
        fight: { label: 'Freeze {rival} to the pavement', text: 'An ice sculpture of a very surprised villain.', fail: 'They break free. Your ice was too thin.' },
        fire: { label: 'Flash-freeze the whole floor', text: 'The fire goes out with a crack like a gunshot. Frost on everything.', fail: 'Your ice turns to steam and blinds everyone.' },
        rescue: { label: 'Build an ice slide from the roof to the street', text: 'Forty-one people ride your ice slide to safety. Some of them go again.', fail: 'The slide cracks halfway down.' },
        disaster: { label: 'Freeze the flood solid', text: 'You stop a river mid-surge. It hangs there like glass.', fail: 'The ice dam breaks.' },
        crowd: { label: 'Make it snow in July', text: 'Snowflakes over a riot. People stop to look up.', fail: 'Now everyone is cold and angry.' },
        mystery: { label: 'Freeze the crime scene in time', stat: 'wits', text: 'Preserved perfectly: a footprint in frost tells you who ran.', fail: 'You froze the evidence too hard and shattered it.' },
      },
    },
    gravity: {
      drawback: 'A heavy hand. Gravity is hard to aim.',
      cost: { cash: -3, city: -1 },
      moves: {
        fight: { label: 'Make {rival} weigh ten tons', text: '{rival} is pinned to the sidewalk like a bug to a card.', fail: 'You make the sidewalk weigh ten tons instead.' },
        fire: { label: 'Lift the fire off the building', text: 'You reverse gravity on the burning roof and the flames fall upward into the sky.', fail: 'You lift the roof too.' },
        rescue: { label: 'Float everyone down gently', text: 'Thirty people drift down from the tower like dandelion fluff.', fail: 'Some of them drift a little too fast.' },
        disaster: { label: 'Hold the whole collapse in midair', text: 'A thousand tons of rubble hangs in the air while people walk out from under it.', fail: 'You drop it one second too soon.' },
        crowd: { label: 'Float the troublemakers ten feet up', text: 'Hard to throw punches while slowly rotating in the air.', fail: 'Now there are floating rioters AND angry lawyers.' },
        mystery: { label: 'Weigh the room. Something heavy is hidden here.', stat: 'wits', text: 'The floor is heavier than it should be. There’s a vault under it.', fail: 'It was just a heavy floor.' },
      },
    },
    sonic: {
      drawback: 'Your own voice is slowly taking your hearing.',
      cost: { body: -3 },
      moves: {
        fight: { label: 'Scream {rival} through a wall', text: 'The wall comes down, and so does {rival}.', fail: 'They wear earplugs now.' },
        fire: { label: 'Blow the fire out with a single note', text: 'One low note and the fire goes out like a birthday candle.', fail: 'Your note feeds it air instead.' },
        rescue: { label: 'Echolocate everyone buried in the rubble', text: 'You hear every heartbeat under the concrete and point the diggers to each one.', fail: 'Too much noise from the traffic.' },
        disaster: { label: 'Shatter the falling debris into dust', text: 'Chunks of building turn to harmless powder in midair.', fail: 'Some chunks were too big to shatter.' },
        crowd: { label: 'Hit the one frequency that makes people calm', text: 'A hum like a lullaby. The crowd sits down.', fail: 'Wrong frequency. Every car alarm goes off.' },
        mystery: { label: 'Listen through the walls of the whole building', stat: 'wits', text: 'Third floor, room 12: the ticking.', fail: 'All you hear is plumbing.' },
      },
    },
    necro: {
      drawback: 'Grave chill. People can smell the cemetery on you.',
      cost: { media: -2 },
      passive: { burnout: 0.5 },
      moves: {
        fight: { label: 'Let {rival} kill you, then get back up', text: 'The look on {rival}’s face when you stand back up is worth the pain.', fail: 'Getting back up takes longer than it used to.' },
        fire: { label: 'Walk into the fire. You’ve died worse ways.', text: 'You burn and you keep walking. Everyone gets out.', fail: 'Even you have limits.' },
        rescue: { label: 'Ask the building’s dead where the living are hiding', stat: 'wits', text: 'An old janitor’s ghost points the way.', fail: 'The dead here don’t want to talk.' },
        disaster: { label: 'Go where no living rescuer can', text: 'Into the gas, under the water, through the fire. You can’t die there, not for long.', fail: 'You come back slower every time.' },
        crowd: { label: 'Stand in front of the crowd with your wounds still open', text: 'Nobody wants to fight the person with the bullet holes who’s still standing.', fail: 'People scream and run the wrong way.' },
        mystery: { label: 'Ask the victim', stat: 'wits', text: 'The murdered woman whispers one name.', fail: 'The dead remember badly.' },
      },
    },
    size: {
      drawback: 'At full size you flatten cars, and someone has to pay for them.',
      cost: { cash: -5 },
      moves: {
        fight: { label: 'Grow to sixty feet and step on the problem (gently)', text: '{rival} looks up. And up. And surrenders.', fail: 'Growing takes a second too long.' },
        fire: { label: 'Pick up the burning house and dunk it in the river', text: 'Nobody has seen anything like it. The house is fine, if damp.', fail: 'The house comes apart in your hands.' },
        rescue: { label: 'Shrink down and crawl through the rubble', text: 'At two inches tall you find every pocket of air in the wreck.', fail: 'At two inches tall, a rat is a real problem.' },
        disaster: { label: 'Stand in the way at full height', text: 'The flood hits your shins and parts around the town.', fail: 'Even at a hundred feet, it knocks you over.' },
        crowd: { label: 'Kneel down to the crowd’s level and ask what’s wrong', text: 'A giant kneeling in the street, listening. It changes the mood.', fail: 'A giant in the street changes the mood, and not for the better.' },
        mystery: { label: 'Shrink and slip into the crime boss’s briefcase', stat: 'wits', text: 'You ride along to the meeting and hear everything.', fail: 'You get locked in a safe for a night.' },
      },
    },
  };

  // Stat bias: some powers solve problems with their head.
  byId.mind.stat = 'wits';

  // ------------------------------------------------------------------ power events
  const EVENTS = [
    // water
    { id: 'water_drought', power: 'water', title: 'Dry Season', scene: 'yellow', art: 'city', sfx: 'CRACK', w: 2, cd: 30,
      text: 'The reservoir is at nine percent. The mayor asks if you could fill it. Every day. Forever.',
      choices: [
        { label: 'Fill it every morning', fx: { city: 10, gov: 8, burnout: 14, log: 'Kept {city}’s reservoir full by hand through a drought.', w: 4 }, text: 'Two hours every dawn, pulling water from the sky. The city gets its lawns back.' },
        { label: 'Sell the water rights to Halvorsen Industries', fx: { cash: 35, city: -10, trait: { honesty: -5 }, scandal: 1 }, text: 'The water flows, at forty cents a gallon.' },
        { label: 'Teach the city to conserve', check: { stat: 'charm', diff: 50 }, fx: { city: 5, charm: 2 }, text: 'Your public service ad about short showers is surprisingly moving.', fail: { fx: { city: -5 }, text: 'Nobody wants a lecture from someone who makes water out of air.' } },
      ] },
    { id: 'water_wave', power: 'water', title: 'The Wall', scene: 'cyan', art: 'city', sfx: 'WHOOOOSH', w: 1.5, once: true, tags: ['disaster'], cover: 'TSUNAMI!',
      text: 'An undersea quake. A forty-foot wave is eleven minutes from the harbor.',
      choices: [
        { label: 'Stand on the pier and push back', check: { stat: 'power', diff: 68 }, fx: { saves: 4000, city: 15, media: 12, power: 3, log: 'Turned back a tsunami at the harbor.', w: 8 }, text: 'You meet the wave head on. It rises, it hangs, and it falls back into the sea.', fail: { fx: { injury: 'severe', saves: 2500, casualties: 40, burnout: 20, log: 'Held back most of a tsunami. Forty died.', w: 7 }, text: 'You break the wave, but part of it gets through.' } },
        { label: 'Split it around the city', check: { stat: 'wits', diff: 60 }, fx: { saves: 3500, city: 10, gov: 8 }, text: 'Two smaller waves slide past either side of the city into empty marshland.', fail: { fx: { saves: 2000, casualties: 60, burnout: 15 }, text: 'You split it, and one half hits the shipyards.' } },
      ] },
    { id: 'water_blood', power: 'water', title: 'Seventy Percent', scene: 'night', art: 'hero', sfx: '…', w: 1.2, once: true, minIssue: 5,
      text: 'You realize you can feel the water inside people. A cartel accountant won’t talk. You could make him.',
      choices: [
        { label: 'Squeeze. Just a little.', fx: { gov: 4, wits: 2, burnout: 8, trait: { mercy: -20 }, seed: 'blood_bender', log: 'Tortured a suspect with their own blood.', w: 4 }, text: 'He talks. You don’t sleep that night, and you don’t stop thinking about how easy it was.' },
        { label: 'Never. Some lines stay uncrossed.', fx: { burnout: -4, trait: { mercy: 15 } }, text: 'You leave the room. The case takes three more months.' },
      ] },
    // volt
    { id: 'volt_utility', power: 'volt', title: 'Power Company', scene: 'yellow', art: 'money', sfx: 'BZZT', w: 2, once: true,
      text: 'Consolidated Electric wants to put you on retainer as the city’s backup generator. Good money, a desk, a badge.',
      choices: [
        { label: 'Take the job', fx: { cash: 20, flag: 'govSalary', gov: 5, exposure: 10 }, text: 'Every heat wave, you sit in a substation holding two cables. It pays well.' },
        { label: 'Power the poor side of town for free instead', fx: { city: 10, cash: -4, gov: -4, trait: { mercy: 8 } }, text: 'The projects have air conditioning for the first time. Consolidated is furious.' },
      ] },
    { id: 'volt_heart', power: 'volt', title: 'Code Blue', scene: 'red', art: 'hospital', sfx: 'THUMP-THUMP', w: 2, cd: 20, tags: ['rescue'],
      text: 'A man collapses in a diner. No pulse. The ambulance is eight minutes out.',
      choices: [
        { label: 'Defibrillate him with your hands', check: { stat: 'wits', diff: 45 }, fx: { saves: 1, city: 6, media: 6, seed: 'diner_man' }, text: 'Two shocks. He gasps. The waitress faints.', fail: { fx: { casualties: 1, burnout: 12 }, text: 'Too much current. You’ll think about his face for years.' } },
        { label: 'Start CPR like anyone would', fx: { saves: 1, city: 3 }, text: 'You keep him going until the paramedics arrive.' },
      ] },
    { id: 'volt_storm', power: 'volt', title: 'Supercell', scene: 'night', art: 'hero', sfx: 'KRAKOOOM!', w: 1.5, cd: 30,
      text: 'The biggest lightning storm in fifty years. Every bolt that hits you makes you stronger. You could stand on the tower and drink it all in.',
      choices: [
        { label: 'Drink the storm', check: { stat: 'power', diff: 55 }, fx: { power: 7, media: 6, log: 'Absorbed a supercell storm and came back stronger.', w: 4 }, text: 'You glow for a week. The photos are legendary.', fail: { fx: { injury: 'major', burnout: 10, city: -3 }, text: 'Too much. You fall off the tower smoking.' } },
        { label: 'Redirect it away from the city', fx: { saves: 30, city: 6, burnout: 5 }, text: 'Two hundred strikes, all pulled into the lake. No fires tonight.' },
      ] },
    // fire
    { id: 'fire_framed', power: 'fire', title: 'Arson', scene: 'red', art: 'press', sfx: 'FWOOSH', w: 2, once: true, tags: ['mystery'],
      text: 'A warehouse burned last night. The fire marshal says it was started by someone with your powers. The papers already believe it.',
      choices: [
        { label: 'Find the real arsonist', check: { stat: 'wits', diff: 55 }, fx: { city: 8, media: 8, gov: 5, seed: 'insurance_fraud', log: 'Cleared their name in the warehouse arson case.', w: 3 }, text: 'An insurance scam with a flamethrower. You bring the owner in yourself.', fail: { fx: { media: -10, gov: -8, scandal: 1 }, text: 'You can’t prove it. The rumor sticks for years.' } },
        { label: 'Hold a press conference', fx: { press: 'scandal' }, text: 'You face the cameras.' },
      ] },
    { id: 'fire_winter', power: 'fire', title: 'The Long Night', scene: 'night', art: 'crowd', sfx: 'BRRRR', w: 2, cd: 30,
      text: 'Twenty below. The shelters are full and people are freezing on the street.',
      choices: [
        { label: 'Keep a warehouse warm all night with your body', fx: { saves: 60, city: 12, burnout: 12, trait: { mercy: 10 }, log: 'Kept 60 homeless people alive through a killing cold snap.', w: 4 }, text: 'You sit in the middle of the floor glowing like a stove until dawn.' },
        { label: 'Light the barrel fires and keep moving', fx: { saves: 25, city: 5, burnout: 4 }, text: 'Fire barrels on every corner of skid row.' },
      ] },
    { id: 'fire_temper', power: 'fire', title: 'Short Fuse', scene: 'red', art: 'home', sfx: 'FOOM', w: (run) => (run.burnout > 50 ? 3 : 0.5), cd: 20,
      text: 'An argument at home. You slam your hand on the table, and the table catches fire. So does the curtain.',
      choices: [
        { label: 'Put it out and apologize', fx: { bondAll: 4, cash: -5, burnout: -5 }, text: 'You buy a new table. You start meditating.' },
        { label: 'Storm out', fx: { bondAll: -8, burnout: 6, exposure: 8 }, text: 'The neighbors saw the flames. They saw you leave.' },
      ] },
    // might
    { id: 'might_gentle', power: 'might', title: 'Gentle', scene: 'yellow', art: 'home', sfx: 'crack', w: 2, once: true, needs: ['loved'],
      text: 'You hugged {relFull} too hard and cracked a rib. They laughed it off. You didn’t.',
      choices: [
        { label: 'Train gentleness like a weapon', fx: { bond: 10, charm: 3, burnout: 4 }, text: 'Eggs. Soap bubbles. Butterflies. For months. Now you can hold a newborn.' },
        { label: 'Keep your distance from now on', fx: { bond: -10, trait: { team: -8 } }, text: 'You stop hugging people. They notice.' },
      ] },
    { id: 'might_league', power: 'might', title: 'Draft Day', scene: 'magenta', art: 'money', sfx: 'HUT! HUT!', w: 1.5, once: true, maxAge: 40,
      text: 'A pro football team offers you a contract in secret. They’d make you the greatest linebacker who ever lived.',
      choices: [
        { label: 'Take the money', fx: { cash: 60, media: 8, scandal: 1, trait: { honesty: -12 }, log: 'Played a secret season of pro football.', w: 3 }, text: 'You win the championship. Then an ESPN reporter does the math.' },
        { label: 'That wouldn’t be fair', fx: { trait: { honesty: 10 } }, text: 'You watch the game on TV. You’d have won.' },
      ] },
    { id: 'might_bridge', power: 'might', title: 'Load-Bearing', scene: 'cyan', art: 'city', sfx: 'GRRRNNN', w: 1.5, cd: 30, tags: ['disaster'],
      text: 'The Harbor Bridge’s center span is buckling at rush hour.',
      choices: [
        { label: 'Get under it and hold', check: { stat: 'power', diff: 62 }, fx: { saves: 400, city: 12, media: 8, log: 'Held up the Harbor Bridge at rush hour.', w: 6 }, text: 'Four hundred cars roll off the bridge while you stand in the water holding it up.', fail: { fx: { injury: 'severe', saves: 300, casualties: 12 }, text: 'Something in your spine gives out first.' } },
        { label: 'Stop traffic at both ends', fx: { saves: 250, city: 5 }, text: 'Nobody on it when it goes. The city needs a new bridge.' },
      ] },
    // speed
    { id: 'speed_boom', power: 'speed', title: 'Sound Barrier', scene: 'cyan', art: 'city', sfx: 'KA-BOOM!', w: 2, once: true,
      text: 'You broke the sound barrier downtown. Every window on Fifth Avenue is gone. So is your deposit.',
      choices: [
        { label: 'Pay for the windows', fx: { cash: -25, gov: 6, city: 4, trait: { honesty: 8 } }, text: 'Glaziers across the city send you Christmas cards.' },
        { label: 'Blame a sonic villain', fx: { gov: -3, trait: { honesty: -12 }, seed: 'window_lie' }, text: 'The police start looking for a villain who doesn’t exist.' },
      ] },
    { id: 'speed_bullet', power: 'speed', title: 'Frozen Moment', scene: 'purple', art: 'hero', sfx: '…', w: 2, cd: 20, tags: ['rescue'],
      text: 'You move so fast the world stops. A bullet hangs in the air, three feet from a kid’s head.',
      choices: [
        { label: 'Pluck it out of the air', check: { stat: 'power', diff: 45 }, fx: { saves: 1, city: 8, media: 6, seed: 'bullet_kid' }, text: 'You put the bullet in your pocket. The kid never knows.', fail: { fx: { injury: 'minor', saves: 1, burnout: 6 }, text: 'You catch it with your hand. Your hand is not bulletproof.' } },
        { label: 'Move the kid, and the shooter', fx: { saves: 1, win: 1, city: 6 }, text: 'Kid on the sidewalk, gunman in a dumpster, bullet in a wall.' },
      ] },
    { id: 'speed_hunger', power: 'speed', title: 'The Grocery Bill', scene: 'yellow', art: 'money', sfx: 'CRUNCH MUNCH', w: (run) => (run.cash < 10 ? 3 : 1), cd: 20,
      text: 'You ate fourteen pizzas today and you’re still shaking. Rocket Burger has heard about your appetite.',
      choices: [
        { label: 'Become the face of Rocket Burger', fx: { cash: 25, media: 5, trait: { spotlight: 10 } }, text: 'Free burgers for life. Your face on every wrapper.' },
        { label: 'Eat rice and beans and be tired', fx: { burnout: 8, body: -8 }, text: 'You slow down, a little.' },
      ] },
    // wind
    { id: 'wind_plane', power: 'wind', title: 'Flight 214', scene: 'cyan', art: 'city', sfx: 'WHOOOSH', w: 1.5, once: true, tags: ['disaster'], cover: 'CATCH OF THE CENTURY!',
      text: 'An airliner lost both engines over the bay. Two hundred people aboard, and it’s gliding toward downtown.',
      choices: [
        { label: 'Catch it', check: { stat: 'power', diff: 66 }, fx: { saves: 214, city: 15, media: 15, log: 'Caught Flight 214 and set it down in the bay.', w: 8 }, text: 'You get under the wing and push. It settles in the bay like a duck.', fail: { fx: { injury: 'severe', saves: 180, casualties: 34 }, text: 'You slow it. It still hits the water hard.' } },
        { label: 'Guide it with the wind to the airport', check: { stat: 'wits', diff: 55 }, fx: { saves: 214, city: 10, gov: 6 }, text: 'A thousand small gusts, perfectly timed. A textbook landing.', fail: { fx: { saves: 150, casualties: 50 }, text: 'A crosswind you didn’t account for.' } },
      ] },
    { id: 'wind_photo', power: 'wind', title: 'Caught Flying Home', scene: 'night', art: 'press', sfx: 'CLICK', w: 2, cd: 20,
      text: 'A photographer with a long lens caught you flying into your own bedroom window.',
      choices: [
        { label: 'Buy the negatives', fx: { cash: -12, exposure: -10 }, text: 'Twelve thousand dollars. The photographer retires to Portugal.' },
        { label: 'Explain that you were visiting a friend', check: { stat: 'charm', diff: 50 }, fx: { exposure: -5 }, text: 'Somehow, it works.', fail: { fx: { exposure: 20 }, text: 'It runs on page three.' } },
      ] },
    { id: 'wind_joy', power: 'wind', title: 'Above the Clouds', scene: 'cyan', art: 'hero', sfx: 'ahhhh', w: (run) => (run.burnout > 40 ? 3 : 1), cd: 12,
      text: 'A clear night. You could fly just for yourself, higher than you ever have.',
      choices: [
        { label: 'Fly until the stars are close', fx: { burnout: -18 }, text: 'You float at forty thousand feet and remember why you loved this.' },
        { label: 'Take {family} with you', when: (run, q) => q.has('family'), fx: { burnout: -12, bondRole: { family: 12 }, exposure: 4 }, text: 'Your {family} screams the whole time and says it was the best night of their life.' },
      ] },
    // mind
    { id: 'mind_juror', power: 'mind', title: 'Twelve Angry Minds', scene: 'paper', art: 'press', sfx: '…', w: 2, once: true,
      text: 'At a mob trial, you hear a juror’s thoughts. She’s been paid off.',
      choices: [
        { label: 'Tell the judge how you know', fx: { gov: 6, exposure: 15, media: 5, trait: { honesty: 12 }, log: 'Exposed a bribed juror in open court.', w: 3 }, text: 'Mistrial. The defense lawyers start asking who else you’ve read.' },
        { label: 'Quietly change her mind', fx: { city: 4, trait: { honesty: -15 }, seed: 'mind_juror', burnout: 6 }, text: 'Guilty on all counts. She’ll never know why she voted that way.' },
        { label: 'Stay out of it', fx: { burnout: 6 }, text: 'The mobster walks. He waves at you on the courthouse steps.' },
      ] },
    { id: 'mind_privacy', power: 'mind', title: 'Overheard', scene: 'night', art: 'home', sfx: '…', w: 2, once: true, needs: ['loved'],
      text: 'You didn’t mean to. You heard what {relFull} really thinks about you.',
      choices: [
        { label: 'Tell them what you heard', fx: { bond: 8, burnout: 4, trait: { honesty: 10 } }, text: 'A long, hard conversation. You’re closer after.' },
        { label: 'Pretend it never happened', fx: { bond: -6, burnout: 8 }, text: 'You know. They don’t know you know.' },
        { label: 'Build a mental wall around the people you love', fx: { perk: 'zen', burnout: 4 }, text: 'Months of practice. Now the people you love are quiet, and that’s a gift.' },
      ] },
    { id: 'mind_stadium', power: 'mind', title: 'Stampede', scene: 'red', art: 'crowd', sfx: 'AAAAHHH', w: 1.5, cd: 30, tags: ['crowd'],
      text: 'A gas leak rumor at Memorial Stadium. Sixty thousand people are about to crush each other at the exits.',
      choices: [
        { label: 'Calm them all at once', check: { stat: 'wits', diff: 60 }, fx: { saves: 3000, city: 12, burnout: 12, log: 'Calmed sixty thousand minds at once.', w: 6 }, text: 'Sixty thousand heartbeats slow down together. They walk out singing the fight song.', fail: { fx: { saves: 2000, casualties: 18, burnout: 20, injury: 'minor' }, text: 'Too many. The panic rolls through you like a wave.' } },
        { label: 'Take over the announcer and talk them down', check: { stat: 'charm', diff: 50 }, fx: { saves: 2500, city: 8 }, text: 'Your voice on every speaker. It works.', fail: { fx: { saves: 1500, casualties: 25 }, text: 'Nobody listens to the PA.' } },
      ] },
    // tech
    { id: 'tech_hack', power: 'tech', title: 'Remote Access', scene: 'purple', art: 'hero', sfx: 'BEEP BOOP', w: 2, once: true, minIssue: 4,
      text: 'Your armor stops responding. A voice in your helmet: “You built a nice suit. It’s mine now.”',
      choices: [
        { label: 'Fight the hacker from inside the code', check: { stat: 'wits', diff: 58 }, fx: { wits: 4, seed: 'hacker_kid', log: 'Beat a hacker inside their own armor.', w: 3 }, text: 'Firewall by firewall, you take it back. You also find out the hacker is fifteen.', fail: { fx: { injury: 'major', cash: -15, city: -5 }, text: 'The suit walks you into traffic before you get out.' } },
        { label: 'Eject and fight in your pajamas', fx: { exposure: 12, cash: -10, win: 1 }, text: 'You win. There are photos of you in striped pajamas.' },
      ] },
    { id: 'tech_patent', power: 'tech', title: 'Defense Contract', scene: 'paper', art: 'money', sfx: 'KA-CHING', w: 1.5, once: true,
      text: 'The Pentagon wants to license your armor designs. A hundred suits for the Army.',
      choices: [
        { label: 'Sell', fx: { cash: 80, gov: 12, city: -6, trait: { mercy: -10 }, seed: 'armor_war', log: 'Sold their armor designs to the military.', w: 4 }, text: 'You’re rich. You try not to watch the news from overseas.' },
        { label: 'Refuse', fx: { gov: -10, trait: { mercy: 8 } }, text: 'A general tells you that you’ll regret it.' },
      ] },
    { id: 'tech_mk2', power: 'tech', title: 'Mark II', scene: 'yellow', art: 'hero', sfx: 'KLANG KLANG', w: (run) => (run.cash > 25 ? 2.5 : 0), once: true,
      text: 'You’ve sketched a new suit on napkins for years. It would cost everything you have.',
      choices: [
        { label: 'Build it', fx: { cash: -25, perk: 'p_tech', power: 4, cover: 'THE MARK II!' }, text: 'Lighter, faster, meaner. You never want to take it off.' },
        { label: 'Patch the old one again', fx: { cash: -3 }, text: 'Duct tape, mostly.' },
      ] },
    // shadow
    { id: 'shadow_lost', power: 'shadow', title: 'The Other Side', scene: 'night', art: 'villain', sfx: '…', w: 1.5, once: true, needs: ['newVillain'], villain: () => ({ style: 'monster', name: 'The Hollow', gimmick: 'hunger from the other side of the dark' }),
      text: 'You got lost in the shadow realm for a whole night. When you stepped out, something stepped out behind you.',
      choices: [
        { label: 'Turn and fight it here', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, rivalGrudge: 30, burnout: 10 }, text: 'You drive it back into an alley’s shadow. It will come back.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'major', burnout: 12 }, text: 'It has your scent now.' } },
        { label: 'Lead it back into the dark and lock the door', check: { stat: 'wits', diff: 55 }, fx: { burnout: 15, city: 3 }, text: 'You go back in. You come out alone. Your hair is a little whiter.', fail: { fx: { addRival: true, burnout: 20 }, text: 'The door won’t close.' } },
      ] },
    { id: 'shadow_agency', power: 'shadow', title: 'The Agency', scene: 'paper', art: 'press', sfx: 'CLICK', w: 1.5, once: true,
      text: 'A man in a gray suit: “A person who can walk through any shadow on Earth. Imagine what your country could do with you.”',
      choices: [
        { label: 'Run black-ops missions', fx: { gov: 15, cash: 30, burnout: 12, trait: { mercy: -12, spotlight: -10 }, seed: 'agency_debt', log: 'Worked black-ops missions for the government.', w: 4 }, text: 'You can’t talk about what you did. You don’t want to.' },
        { label: 'Decline', fx: { gov: -8 }, text: 'The gray man leaves a card. It has no name on it.' },
      ] },
    { id: 'shadow_scary', power: 'shadow', title: 'Boogeyman', scene: 'night', art: 'crowd', sfx: 'EEK', w: 2, cd: 30,
      text: 'A poll says children in {city} are more afraid of you than of the villains.',
      choices: [
        { label: 'Do a daytime school visit', check: { stat: 'charm', diff: 50 }, fx: { city: 8, media: 5, trait: { spotlight: 8 } }, text: 'You make shadow puppets. The kids lose their minds with joy.', fail: { fx: { city: -3 }, text: 'A first-grader cries. It’s on the news.' } },
        { label: 'Good. Criminals are kids too.', fx: { trait: { mercy: -8 }, gov: 3 }, text: 'Crime drops two percent in the dark neighborhoods.' },
      ] },
    // ice
    { id: 'ice_heat', power: 'ice', title: 'Heat Dome', scene: 'red', art: 'city', sfx: 'SIZZLE', w: 2, cd: 30, tags: ['disaster'],
      text: 'A week of 110-degree days. The elderly are dying in apartments without air conditioning.',
      choices: [
        { label: 'Go door to door cooling apartments', fx: { saves: 120, city: 12, burnout: 14, trait: { mercy: 8 }, log: 'Cooled a thousand apartments during a deadly heat wave.', w: 4 }, text: 'You spend the week as the city’s air conditioner.' },
        { label: 'Build an ice cooling center downtown', fx: { saves: 80, city: 8, gov: 4, burnout: 6 }, text: 'A glittering ice palace in the park. Lines around the block.' },
      ] },
    { id: 'ice_rink', power: 'ice', title: 'Winter in July', scene: 'cyan', art: 'crowd', sfx: 'WHEEE', w: 1.5, once: true,
      text: 'The kids on the south side have never seen ice skating. You could build them a rink in August.',
      choices: [
        { label: 'Build it', fx: { city: 10, media: 6, burnout: -6, seed: 'rink_kid' }, text: 'Two hundred kids in borrowed skates, falling down and laughing.' },
        { label: 'Crime doesn’t take the summer off', fx: { saves: 5 }, text: 'You patrol. The kids play in the hydrant spray.' },
      ] },
    { id: 'ice_hands', power: 'ice', title: 'Frostbite', scene: 'cyan', art: 'hospital', sfx: 'crack', w: (run) => (run.counters.moves > 3 ? 2.5 : 0.5), once: true,
      text: 'Your own fingertips are turning black. The doctor says your powers are freezing you from the inside.',
      choices: [
        { label: 'Use your powers less', fx: { power: -3, body: 15 }, text: 'You learn to do more with less. Your fingers recover.' },
        { label: 'Push through it', fx: { injury: 'major', part: 'hand', power: 3 }, text: 'You lose feeling in two fingers. You get colder, and stronger.' },
      ] },
    // gravity
    { id: 'gravity_sat', power: 'gravity', title: 'Falling Star', scene: 'purple', art: 'city', sfx: 'WHOOOOM', w: 1.5, once: true, tags: ['disaster'],
      text: 'A nuclear-powered satellite is falling out of orbit, and it’s coming down over {city}.',
      choices: [
        { label: 'Pull it down gently into the ocean', check: { stat: 'power', diff: 62 }, fx: { saves: 1000, gov: 12, city: 10, log: 'Caught a falling nuclear satellite and set it down in the ocean.', w: 6 }, text: 'It lands in the Atlantic as softly as a leaf.', fail: { fx: { saves: 700, casualties: 20, injury: 'major' }, text: 'It breaks up. Some pieces hit.' } },
        { label: 'Throw it back into orbit', check: { stat: 'power', diff: 70 }, fx: { saves: 1000, media: 15, power: 3 }, text: 'It’s someone else’s problem in eighty years.', fail: { fx: { saves: 500, casualties: 30, burnout: 15 }, text: 'Not enough. It comes back down worse.' } },
      ] },
    { id: 'gravity_float', power: 'gravity', title: 'Birthday Party', scene: 'yellow', art: 'home', sfx: 'FLOOOAT', w: 2, once: true,
      text: 'You sneezed at a birthday party and now the cake, the children and a pony are floating.',
      choices: [
        { label: 'Play it off as a magic act', check: { stat: 'charm', diff: 45 }, fx: { exposure: -2, charm: 1 }, text: 'Best party ever. You get booked for three more.', fail: { fx: { exposure: 15 }, text: 'A dad with a camcorder got the whole thing.' } },
        { label: 'Put everything down very carefully', fx: { exposure: 6 }, text: 'The pony is never the same.' },
      ] },
    { id: 'gravity_station', power: 'gravity', title: 'Heavy Lifting', scene: 'cyan', art: 'city', sfx: '3…2…1…', w: 1.2, once: true, minIssue: 6,
      text: 'NASA wants you to lift a space station module into orbit. It would save them four billion dollars.',
      choices: [
        { label: 'Go up', check: { stat: 'power', diff: 60 }, fx: { gov: 10, media: 12, cash: 20, log: 'Lifted a space station module into orbit.', w: 5, cover: 'HERO IN ORBIT!' }, text: 'You float the module up to the astronauts, who wave.', fail: { fx: { injury: 'major', media: -4 }, text: 'You black out at forty miles up. You wake up in the ocean.' } },
        { label: 'Stay home', fx: {}, text: 'NASA finds a rocket.' },
      ] },
    // sonic
    { id: 'sonic_label', power: 'sonic', title: 'Record Deal', scene: 'magenta', art: 'money', sfx: 'LA LA LA', w: 1.5, once: true,
      text: 'A record label heard your scream on the news. They think it’s the best vocal range in history.',
      choices: [
        { label: 'Cut an album', fx: { cash: 30, media: 12, trait: { spotlight: 15 }, log: 'Released a hit album under their hero name.', w: 3 }, text: 'Number one for six weeks. The concerts need a seismologist.' },
        { label: 'Your voice is for saving people', fx: { trait: { spotlight: -8 } }, text: 'A karaoke bar puts your photo on the wall anyway.' },
      ] },
    { id: 'sonic_deaf', power: 'sonic', title: 'Ringing', scene: 'cyan', art: 'hospital', sfx: 'EEEEEEE', w: (run) => (run.counters.moves > 2 ? 3 : 0.5), once: true,
      text: 'The audiologist says you’ve lost 40% of your hearing. Keep screaming and you’ll lose the rest.',
      choices: [
        { label: 'Learn sign language and keep going', fx: { burnout: 5, charm: 2, flag: 'deaf', log: 'Went deaf in the line of duty and kept going.', w: 4 }, text: 'You learn to feel sound in your bones instead.' },
        { label: 'Scream less', fx: { power: -3 }, text: 'You get quieter, and more precise.' },
      ] },
    { id: 'sonic_glass', power: 'sonic', title: 'Stained Glass', scene: 'purple', art: 'city', sfx: 'SHATTER', w: 2, once: true,
      text: 'You shattered the Old Cathedral’s 400-year-old stained glass during a fight.',
      choices: [
        { label: 'Pay to restore it', fx: { cash: -20, city: 5, trait: { honesty: 6 } }, text: 'It takes three years. The new window has a little figure of you in the corner.' },
        { label: 'Say the villain did it', fx: { trait: { honesty: -10 }, city: -2 }, text: 'The bishop knows. He prays for you.' },
      ] },
    // necro
    { id: 'necro_morgue', power: 'necro', title: 'Toe Tag', scene: 'night', art: 'hospital', sfx: 'GASP', w: 2, once: true,
      text: 'You wake up on a slab in the city morgue. The coroner is holding a bone saw and screaming.',
      choices: [
        { label: 'Swear her to secrecy', check: { stat: 'charm', diff: 50 }, fx: { exposure: -5, addRel: { role: 'mentor', name: 'Dr. Ines Achebe', alias: 'the Coroner' } }, text: 'She becomes your doctor, your confidante, and your biggest critic.', fail: { fx: { exposure: 25 }, text: 'She calls the papers.' } },
        { label: 'Climb out the window', fx: { exposure: 10 }, text: 'You walk home barefoot in a sheet.' },
      ] },
    { id: 'necro_voices', power: 'necro', title: 'Unfinished Business', scene: 'purple', art: 'hero', sfx: 'whisper…', w: 2, cd: 30, tags: ['mystery'],
      text: 'A murdered woman’s ghost won’t leave you alone until her killer is caught.',
      choices: [
        { label: 'Solve her murder', check: { stat: 'wits', diff: 50 }, fx: { gov: 6, city: 5, burnout: -8, log: 'Solved a cold-case murder for the victim’s ghost.', w: 3 }, text: 'Her husband. It’s always the husband. She finally rests.', fail: { fx: { burnout: 12 }, text: 'She keeps you up every night for a year.' } },
        { label: 'Tell her you can’t help every ghost', fx: { burnout: 8, trait: { mercy: -6 } }, text: 'She doesn’t leave. She just stops talking.' },
      ] },
    // size
    { id: 'size_stuck', power: 'size', title: 'Stuck', scene: 'yellow', art: 'city', sfx: 'BOOM. BOOM.', w: 2, once: true,
      text: 'You’re stuck at sixty feet tall. It’s been four days. Traffic is a nightmare.',
      choices: [
        { label: 'Make yourself useful while you wait', fx: { city: 8, saves: 20, exposure: 10, log: 'Spent a week stuck at sixty feet and helped rebuild a neighborhood.', w: 3 }, text: 'You rebuild a whole block of row houses in a week.' },
        { label: 'Lie down in the park and wait', fx: { city: -4, media: 6 }, text: 'Tourists take photos with your nose.' },
      ] },
    { id: 'size_kaiju', power: 'size', title: 'Kaiju', scene: 'purple', art: 'villain', sfx: 'SKRAAAAWNK', w: 1.5, once: true, tags: ['fight', 'disaster'], needs: ['newVillain'], villain: () => ({ style: 'monster', name: 'Gorgorath', power: 80, gimmick: 'three hundred feet of teeth' }), cover: 'GIANT BATTLE!',
      text: 'A three-hundred-foot monster just walked out of the harbor. You’re the only one its size.',
      choices: [
        { label: 'Grow to full height and fight', check: { stat: 'power', diff: 'rival' }, fx: { addRival: true, encounter: 1, win: 1, saves: 500, city: 12, cash: -15, log: 'Fought a kaiju at full height in the harbor.', w: 6 }, text: 'Two giants in the bay. Only one walks out, and it’s you.', fail: { fx: { addRival: true, encounter: 1, loss: 1, injury: 'severe', casualties: 30 }, text: 'It’s bigger than you. It goes back to the sea to heal, and so do you.' } },
        { label: 'Lure it back out to sea', check: { stat: 'wits', diff: 55 }, fx: { addRival: true, saves: 400, city: 6 }, text: 'A trail of tuna trucks. It follows them out.', fail: { fx: { addRival: true, casualties: 40 }, text: 'It’s not hungry for tuna.' } },
      ] },
  ];

  HC.powers = { byId };
  HC.events.add(EVENTS);
})((globalThis.HC = globalThis.HC || {}));
