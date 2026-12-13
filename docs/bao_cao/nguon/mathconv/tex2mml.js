// Read JSON list of TeX strings from stdin; write JSON list of MathML strings (annotation removed).
const katex = require('katex');
let buf = '';
process.stdin.on('data', d => buf += d);
process.stdin.on('end', () => {
  const items = JSON.parse(buf);
  const out = items.map(tex => {
    const html = katex.renderToString(tex, {output: 'mathml', displayMode: true, throwOnError: true, strict: false});
    let m = html.slice(html.indexOf('<math'), html.lastIndexOf('</math>') + 7);
    m = m.replace(/<annotation[^>]*>[\s\S]*?<\/annotation>/g, '');
    m = m.replace(/<semantics>/g, '').replace(/<\/semantics>/g, '');
    return m;
  });
  process.stdout.write(JSON.stringify(out));
});
