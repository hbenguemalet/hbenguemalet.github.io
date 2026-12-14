// Relais personnel vers l'API MangaDex pour https://hbenguemalet.github.io/manga/
// À coller dans un Cloudflare Worker (gratuit) : Workers & Pages → Create → Hello World → Edit code.
// Il ne relaie que les lectures (GET) de l'API publique MangaDex, et seulement pour ton site.

const ORIGINES = [
  'https://hbenguemalet.github.io',
  'http://localhost:8000',
  'http://127.0.0.1:8000',
];
const CHEMINS = /^\/(manga|chapter|at-home|cover|author|group|statistics)(\/|$)/;

export default {
  async fetch(req) {
    const origine = req.headers.get('Origin') || '';
    const cors = {
      'Access-Control-Allow-Origin': ORIGINES.includes(origine) ? origine : ORIGINES[0],
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': '*',
      'Access-Control-Max-Age': '86400',
      'Vary': 'Origin',
    };
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (req.method !== 'GET') return new Response('Lecture seule', { status: 405, headers: cors });

    const url = new URL(req.url);
    if (url.pathname === '/') return new Response('Relais MangaDex : OK', { headers: cors });
    if (!CHEMINS.test(url.pathname)) return new Response('Chemin refusé', { status: 403, headers: cors });

    const rep = await fetch('https://api.mangadex.org' + url.pathname + url.search, {
      headers: { 'User-Agent': 'mangatheque-perso/1.0 (relais personnel)', 'Accept': 'application/json' },
    });
    const out = new Response(rep.body, rep);
    for (const [k, v] of Object.entries(cors)) out.headers.set(k, v);
    return out;
  },
};
