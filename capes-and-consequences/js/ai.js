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

  HC.ai = { rewrite, parse, MODEL };
})((globalThis.HC = globalThis.HC || {}));
