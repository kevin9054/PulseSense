// Exercise the same offline GIF decoder, RGB565 encoder and ZIP writer used by the page.
'use strict';
let assert = require('node:assert/strict');
let fs = require('node:fs');
let path = require('node:path');
let root = path.join(__dirname, '..');
let html = fs.readFileSync(path.join(root, 'tools', 'PulseSense_WAIT_USB.html'), 'utf8');
let script = html.split('<script>')[1].split('</script>')[0];
new Function(script); // Check syntax including the UI. Run only the DOM-free part below.
let core = script.slice(script.indexOf("'use strict';"), script.indexOf('let $=id=>'));
let {parseGIF, compose, timing, pack, makeSketch} =
  new Function(core + '\nreturn {parseGIF, compose, timing, pack, makeSketch}')();

// A 3 × 9 image crosses an eight-row transfer boundary. Transparent pixels in
// frame two retain blue from frame one. Clear before each index keeps LZW at 3 bits.
function gifFrame(delay, row) {
  let data = [], bits = 0, n = 0;
  function put(code) {
    bits |= code << n;
    n += 3;
    if (n >= 8) { data.push(bits & 255); bits >>= 8; n -= 8; }
  }
  for (let y = 0; y < 9; y++) for (let i of row) { put(4); put(i); }
  put(5);
  if (n) data.push(bits);
  return [33,249,4,5,delay,0,0,0, 44,0,0,0,0,3,0,9,0,0,2, data.length,...data,0];
}
async function main() {
  let gif = Uint8Array.from([
    ...Buffer.from('GIF89a'),3,0,9,0,129,0,0, 0,0,0,255,0,0,0,0,255,0,255,0,
    ...gifFrame(11,[1,1,2]), ...gifFrame(24,[3,1,0]),59
  ]);
  assert.throws(() => parseGIF(gif.slice(0, -8)));
  let g = parseGIF(gif);
  assert.deepEqual(timing(g,10), [110,240]);
  let data = new Uint8ClampedArray(g.w * g.h * 4);
  let frames = g.frames.map(f => {
    let restore = compose(g,data,f);
    let bytes = pack({data},g.w,g.h,f.delay);
    restore();
    return {bytes};
  });
  let out = {w:g.w, h:g.h, frames, sz:frames.reduce((n,f)=>n+f.bytes.length,0)};
  for (let mode of ['fixed','touch']) {
    let sketch = makeSketch(mode, out);
    fs.writeFileSync(path.join(process.argv[2], mode+'.zip'), Buffer.from(await sketch.zip.arrayBuffer()));
  }
}
main().catch(e => {console.error(e); process.exitCode = 1});
