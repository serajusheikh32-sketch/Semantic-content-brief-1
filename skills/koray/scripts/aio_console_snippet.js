// AI Overview cited links from a live Google results page (free, no API).
// 1. Search the query in an incognito Chrome window.
// 2. In the AI Overview click "Show more", then the sources "Show all".
// 3. F12 -> Console. The first time, type: allow pasting  (Enter)
// 4. Paste this whole file and press Enter. The CITED: lines are copied to the clipboard.
// Links that carry #:~:text= point at the passage Google used; a featured snippet link can also appear.
// Not tested on every layout: check that the count matches the sources the AI Overview shows.
(() => {
  const seen = new Set(), out = [];
  document.querySelectorAll('a[href]').forEach(a => {
    const h = a.href;
    if (!h.includes(':~:text=')) return;
    const u = new URL(h);
    const key = u.origin + u.pathname;
    if (seen.has(key)) return;
    seen.add(key);
    const frag = decodeURIComponent(h.split(':~:text=')[1] || '');
    out.push('CITED: ' + key + ' | ' + frag);
  });
  console.log(out.length + ' cited links\n' + out.join('\n'));
  copy(out.join('\n'));
})();
