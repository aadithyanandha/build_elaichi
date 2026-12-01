// POST /api/order  { table, name?, note?, items: [{ id, qty }] }
// Emails the order to the café (ORDER_EMAIL) through Resend. Prices come from api/menu.json on the
// server, never from the browser. Keys live in Vercel environment variables:
//   RESEND_API_KEY  the Resend API key
//   ORDER_EMAIL     where orders go
//   ORDER_FROM      optional sender, e.g. "Elaichi Orders <orders@yourdomain.com>" once a domain is verified
const { items: MENU } = require('./menu.json');

const TABLES = ['Table 1', 'Table 2', 'Table 3', 'Table 4', 'Table 5', 'Table 6', 'Table 7'];
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const clean = (s, n) => String(s == null ? '' : s).replace(/[\u0000-\u001f\u007f]+/g, ' ').trim().slice(0, n);

// a light brake on one visitor sending many orders (per running instance, which is enough for a demo)
const recent = new Map();
function tooMany(ip) {
  const now = Date.now(), list = (recent.get(ip) || []).filter((t) => now - t < 10 * 60 * 1000);
  list.push(now); recent.set(ip, list);
  return list.length > 12;
}

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'POST') { res.setHeader('Allow', 'POST'); return res.status(405).json({ error: 'Use POST.' }); }

  let b = req.body || {};
  if (typeof b === 'string') { try { b = JSON.parse(b || '{}'); } catch (e) { return res.status(400).json({ error: 'That order could not be read.' }); } }
  if (b.website) return res.status(200).json({ ok: true, no: 'E000000', total: 0 });     // a bot filled the hidden field

  const table = TABLES.includes(b.table) ? b.table : null;
  if (!table) return res.status(400).json({ error: 'Take a seat first, so we know where to bring it.' });

  const seen = {};
  (Array.isArray(b.items) ? b.items : []).slice(0, 30).forEach((x) => {
    const id = String(x && x.id || '');
    if (!Object.prototype.hasOwnProperty.call(MENU, id)) return;
    seen[id] = Math.min(9, (seen[id] || 0) + Math.max(1, Math.min(9, parseInt(x.qty, 10) || 1)));
  });
  const lines = Object.keys(seen).map((id) => ({ m: MENU[id], qty: seen[id] }));
  if (!lines.length) return res.status(400).json({ error: 'The order is empty.' });

  const { RESEND_API_KEY, ORDER_EMAIL } = process.env;
  if (!RESEND_API_KEY || !ORDER_EMAIL) return res.status(503).json({ error: 'Ordering is not switched on yet. Please try again later.' });

  const ip = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || 'unknown';
  if (tooMany(ip)) return res.status(429).json({ error: 'That is a lot of orders. Please wait a few minutes.' });

  const name = clean(b.name, 60), note = clean(b.note, 300);
  const total = lines.reduce((s, x) => s + x.m.price * x.qty, 0);
  const count = lines.reduce((s, x) => s + x.qty, 0);
  const no = 'E' + Date.now().toString(36).toUpperCase().slice(-6);
  const when = new Date().toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });

  const rows = lines.map((x) =>
    `<tr><td style="padding:9px 0;border-bottom:1px dashed #d8cdb9">${x.qty} × ${esc(x.m.name)}<br><span style="font-size:12px;color:#8a7766">${esc(x.m.group)}</span></td>` +
    `<td style="padding:9px 0;border-bottom:1px dashed #d8cdb9;text-align:right;vertical-align:top">₹${x.m.price * x.qty}</td></tr>`).join('');
  const html = `<div style="background:#f3ecdf;padding:28px 0">
  <div style="max-width:460px;margin:auto;background:#fffdf8;border-radius:6px;padding:26px 28px;color:#24180f;font-family:Helvetica,Arial,sans-serif;font-size:15px">
    <p style="margin:0;font-size:12px;letter-spacing:.16em;text-transform:uppercase;color:#1f4334">Elaichi · Coffee &amp; Kitchen</p>
    <h1 style="margin:6px 0 2px;font-family:Georgia,serif;font-weight:400;font-size:30px;color:#1f4334">${esc(table)}</h1>
    <p style="margin:0 0 18px;color:#5e3b27">Order ${no} · ${esc(when)}${name ? ' · ' + esc(name) : ''}</p>
    <table style="width:100%;border-collapse:collapse">${rows}
      <tr><td style="padding-top:12px"><b>Total · ${count} item${count > 1 ? 's' : ''}</b></td><td style="padding-top:12px;text-align:right"><b>₹${total}</b></td></tr>
    </table>
    ${note ? `<p style="margin:18px 0 0;padding:12px 14px;background:#f3ecdf;border-radius:4px"><b>Note:</b> ${esc(note)}</p>` : ''}
    <p style="margin:22px 0 0;font-size:12px;color:#8a7766">Sent from the Elaichi 360° café demo (buildelaichi.vercel.app).</p>
  </div></div>`;
  const text = [`${table} · Order ${no} · ${when}${name ? ' · ' + name : ''}`, '']
    .concat(lines.map((x) => `${x.qty} x ${x.m.name}  ₹${x.m.price * x.qty}`))
    .concat(['', `Total: ₹${total}`, note ? `Note: ${note}` : '']).join('\n');

  try {
    const r = await fetch('https://api.resend.com/emails', {
      method: 'POST',
      headers: { Authorization: `Bearer ${RESEND_API_KEY}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        from: process.env.ORDER_FROM || 'Elaichi Orders <onboarding@resend.dev>',
        to: [ORDER_EMAIL],
        subject: `${table} · Order ${no} · ₹${total}`,
        html, text
      })
    });
    if (!r.ok) {
      console.error('resend', r.status, await r.text().catch(() => ''));
      return res.status(502).json({ error: 'The kitchen did not get that. Please try again.' });
    }
  } catch (e) {
    console.error('resend', e);
    return res.status(502).json({ error: 'The kitchen did not get that. Please try again.' });
  }
  return res.status(200).json({ ok: true, no, total, count, table });
};
