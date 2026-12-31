// Run: node test_family_theme.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync(__dirname + '/static/js/family-theme.js', 'utf8');
const css = fs.readFileSync(__dirname + '/static/css/family-theme.css', 'utf8');
const picker = fs.readFileSync(__dirname + '/templates/_family_theme_picker.html', 'utf8');
const themes = ['burgundy','lavender','rose','black','gray','mocha','green'];

function simulate(defaultTheme, stored, blocked = false) {
  const map = new Map(stored ? [['hb-family-theme-v1', stored]] : []);
  const root = {dataset: {hbDefaultTheme: defaultTheme}};
  const bar = {hidden: true};
  const select = {value: '', closest: () => bar, addEventListener: (_, fn) => select.change = fn};
  const callbacks = {};
  const meta = {setAttribute: (_, value) => meta.value = value};
  const context = {
    document: {
      documentElement: root,
      getElementById: () => select,
      addEventListener: (name, fn) => callbacks[name] = fn,
      querySelector: () => meta
    },
    localStorage: {
      getItem: k => {if(blocked) throw Error(); return map.get(k);},
      setItem: (k,v) => {if(blocked) throw Error(); map.set(k,v);},
      removeItem: k => {if(blocked) throw Error(); map.delete(k);}
    },
    window: {addEventListener: (name, fn) => callbacks[name] = fn},
    getComputedStyle: () => ({getPropertyValue: () => '#241019'})
  };
  vm.runInNewContext(code, context);
  callbacks.DOMContentLoaded();
  return {root, select, bar, map, callbacks, meta};
}
function contrast(a,b) {
  const L = hex => {
    const c = hex.slice(1).match(/../g).map(v => parseInt(v,16)/255).map(x => x <= .04045 ? x/12.92 : Math.pow((x+.055)/1.055,2.4));
    return .2126*c[0]+.7152*c[1]+.0722*c[2];
  };
  const x=L(a),y=L(b);
  return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);
}
for(const theme of themes) {
  assert.ok(picker.includes('value="'+theme+'"'));
  const app = simulate('burgundy',theme);
  assert.equal(app.root.dataset.hbTheme, theme);
  assert.equal(app.select.value, theme);
  assert.equal(app.bar.hidden,false);
  const rule = theme==='burgundy' ? /:root\s*\{([^}]+)\}/ : new RegExp(':root\\[data-hb-theme="'+theme+'"\\]\\s*\\{([^}]+)\\}');
  const palette = Object.fromEntries(Array.from(css.match(rule)[1].matchAll(/--hb-([\w-]+):\s*(#[0-9a-f]{6})/g),m=>[m[1],m[2]]));
  for(const bg of ['bg','header','panel','raised']) for(const fg of ['text','muted','accent']) {
    assert.ok(contrast(palette[bg],palette[fg])>=4.5, theme+' contrast: '+bg+'/'+fg);
  }
  assert.ok(contrast(palette.accent,palette['accent-ink'])>=4.5, theme+' button contrast');
}
const app = simulate('mocha',null);
assert.equal(app.root.dataset.hbTheme,'mocha');
app.select.value='green'; app.select.change();
assert.equal(app.root.dataset.hbTheme,'green');
assert.equal(app.map.get('hb-family-theme-v1'),'green');
app.select.value='default'; app.select.change();
assert.equal(app.root.dataset.hbTheme,'mocha');
assert.equal(app.map.has('hb-family-theme-v1'),false);
app.callbacks.storage({key:'hb-family-theme-v1',newValue:'rose'});
assert.equal(app.root.dataset.hbTheme,'rose');
assert.equal(simulate('burgundy','nonsense').root.dataset.hbTheme,'burgundy');
const blocked=simulate('mocha',null,true);
blocked.select.value='gray'; blocked.select.change();
assert.equal(blocked.root.dataset.hbTheme,'gray');
console.log('PASS: 7 themes, contrast, persistent selection, reset, cross-tab updates and blocked storage');
