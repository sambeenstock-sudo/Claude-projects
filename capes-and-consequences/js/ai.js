// Optional: have Claude rewrite the Final Issue from the career's facts.
// Raw fetch from the browser because this is a no-build static app; the key
// is the player's own and is only ever sent to api.anthropic.com.
(function (HC) {
  'use strict';

  const MODEL = 'claude-opus-5-5';

  const SYSTEM =
    'You write the final page of a superhero’s life for a comic-book roguelike. ' +
    'You get the facts of one career as JSON. Write in the voice of the document named in "format": ' +
    '"obit" is a newspaper obituary in the style of that era’s paper, "plaque" is a Hall of Fame inscription, ' +
    '"tabloid" is a gossipy where-are-they-now piece. Use only the facts given; invent small texture ' +
    '(a street name, weather at the funeral) but no new major events. Keep the hero’s pronouns as they/them. ' +
    'Return exactly this layout and nothing else:\n' +
    'HEADLINE: <one line, under 60 characters>\n' +
    'QUOTE: <one short quote> | <who said it>\n' +
    '<three or four short paragraphs, 180 to 240 words total>';

  async function rewrite(apiKey, facts, doc) {
    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01',
        'anthropic-dangerous-direct-browser-access': 'true',
        'anthropic-beta': 'server-side-fallback-2026-07-01',
      },
      body: JSON.stringify({
        model: MODEL,
        max_tokens: 4000,
        output_config: { effort: 'low' },
        fallbacks: 'default',
        system: SYSTEM,
        messages: [{ role: 'user', content: JSON.stringify(facts) }],
      }),
    });
    let body;
    try {
      body = await res.json();
    } catch (e) {
      throw new Error('Unexpected response from the API (' + res.status + ').');
    }
    if (!res.ok) {
      const msg = body && body.error && body.error.message;
      if (res.status === 401) throw new Error('The API key was rejected. Check it in Settings.');
      if (res.status === 429) throw new Error('Rate limited. Wait a minute and try again.');
      throw new Error(msg || 'The API returned an error (' + res.status + ').');
    }
    if (body.stop_reason === 'refusal') throw new Error('Claude declined to write this one.');
    const text = (body.content || []).filter((b) => b.type === 'text').map((b) => b.text).join('\n').trim();
    if (!text) throw new Error('Claude returned an empty page.');
    return parse(text, doc);
  }

  function parse(text, doc) {
    const lines = text.split('\n');
    let headline = doc.headline;
    let quote = doc.quote;
    const paras = [];
    let buf = [];
    for (const raw of lines) {
      const line = raw.trim();
      const h = line.match(/^HEADLINE:\s*(.+)$/i);
      const q = line.match(/^QUOTE:\s*(.+?)\s*\|\s*(.+)$/i);
      if (h) headline = h[1].replace(/^["“]|["”]$/g, '');
      else if (q) quote = { text: q[1].replace(/^["“]|["”]$/g, ''), by: q[2] };
      else if (!line) {
        if (buf.length) paras.push(buf.join(' '));
        buf = [];
      } else buf.push(line.replace(/^#+\s*/, ''));
    }
    if (buf.length) paras.push(buf.join(' '));
    return {
      headline: doc.format === 'plaque' ? doc.headline : headline.toUpperCase(),
      quote,
      paragraphs: paras.length ? paras : doc.paragraphs,
    };
  }

  // ---------------------------------------------------------------- wildcard issues
  const EFFECTS = {
    type: 'object',
    additionalProperties: false,
    properties: {
      city: { type: 'integer' }, media: { type: 'integer' }, gov: { type: 'integer' }, body: { type: 'integer' },
      burnout: { type: 'integer' }, cash: { type: 'integer' }, exposure: { type: 'integer' }, power: { type: 'integer' },
      wits: { type: 'integer' }, charm: { type: 'integer' }, saves: { type: 'integer' },
    },
    required: ['city', 'media', 'gov', 'body', 'burnout', 'cash', 'exposure', 'power', 'wits', 'charm', 'saves'],
  };
  const WILD_SCHEMA = {
    type: 'object',
    additionalProperties: false,
    properties: {
      title: { type: 'string' },
      text: { type: 'string' },
      say: { type: 'string' },
      sfx: { type: 'string' },
      scene: { type: 'string', enum: ['red', 'cyan', 'yellow', 'purple', 'night', 'magenta', 'green', 'paper'] },
      choices: {
        type: 'array',
        items: {
          type: 'object',
          additionalProperties: false,
          properties: {
            label: { type: 'string' },
            result: { type: 'string' },
            log: { type: 'string' },
            effects: EFFECTS,
            risky: { type: 'boolean' },
            stat: { type: 'string', enum: ['power', 'wits', 'charm'] },
            failResult: { type: 'string' },
            failEffects: EFFECTS,
          },
          required: ['label', 'result', 'log', 'effects', 'risky', 'stat', 'failResult', 'failEffects'],
        },
      },
    },
    required: ['title', 'text', 'say', 'sfx', 'scene', 'choices'],
  };

  const WILD_SYSTEM =
    'You write one issue of a superhero-career comic for a single player. You get their hero\u2019s life so far as JSON. ' +
    'Write a situation that could only happen to this hero, drawing on their power, origin, city, rivals, people and past choices. ' +
    'It should be surprising and specific, with a real dilemma and no obviously right answer. ' +
    'Refer to the hero in second person ("you"), and use they/them for anyone whose pronouns are not given. ' +
    'Keep it tight: title under 30 characters, text two or three sentences, say is one short line spoken by someone in the scene (or empty), ' +
    'sfx is one comic sound effect in capitals. Give exactly three choices, each a short imperative label, a result of one or two sentences, ' +
    'and a log line in past tense for their life story. Effects are small integers from -15 to 15 (cash in thousands from -25 to 25, saves from 0 to 500). ' +
    'At least one choice should be risky, with a stat and a worse fail result.';

  async function wildcard(apiKey, facts) {
    const res = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: {
        'content-type': 'application/json',
        'x-api-key': apiKey,
        'anthropic-version': '2023-06-01',
        'anthropic-dangerous-direct-browser-access': 'true',
        'anthropic-beta': 'server-side-fallback-2026-07-01',
      },
      body: JSON.stringify({
        model: MODEL,
        max_tokens: 4000,
        output_config: { effort: 'low', format: { type: 'json_schema', schema: WILD_SCHEMA } },
        fallbacks: 'default',
        system: WILD_SYSTEM,
        messages: [{ role: 'user', content: JSON.stringify(facts) }],
      }),
    });
    const body = await res.json();
    if (!res.ok) throw new Error((body && body.error && body.error.message) || 'API error ' + res.status);
    if (body.stop_reason === 'refusal') throw new Error('refused');
    const text = (body.content || []).filter((b) => b.type === 'text').map((b) => b.text).join('');
    return JSON.parse(text);
  }

  function wildcardFacts(run) {
    return {
      hero: run.hero.heroName, realName: run.hero.name, age: run.age, year: run.year, city: run.cityName,
      cityType: (HC.world.CITY_TYPES.find((c) => c.id === run.cityType) || {}).label,
      power: (HC.data.POWERS.find((p) => p.id === run.hero.power) || {}).label,
      origin: (HC.data.ORIGINS.find((o) => o.id === run.hero.origin) || {}).label,
      era: HC.engine.eraFor(run).label, dayJob: run.job.status === 'ok' ? run.job.id : 'none',
      reputation: HC.engine.traitLabels(run).map((t) => t.label),
      approval: run.appr, stress: run.burnout, body: run.body, cash: run.cash, unmasked: !!run.flags.unmasked,
      rivals: run.rivals.map((r) => ({ name: HC.engine.rivalFull(r), status: r.status, style: r.style, gimmick: r.gimmick })),
      people: run.rels.filter((r) => r.status === 'ok').map((r) => ({ name: r.name, alias: r.alias, role: r.kin || r.role })),
      lifeSoFar: run.log.filter((e) => e.w >= 2).slice(-25).map((e) => e.y + ': ' + e.text),
    };
  }

  HC.ai = { rewrite, parse, wildcard, wildcardFacts, MODEL };
})((globalThis.HC = globalThis.HC || {}));
