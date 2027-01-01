const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const code = fs.readFileSync(__dirname+'/static/js/family-theme.js','utf8');
const css = fs.readFileSync(__dirname+'/static/css/family-theme.css','utf8');
const picker = fs.readFileSync(__dirname+'/templates/_family_theme_picker.html','utf8');
for (const old of ['burgundy','lavender','rose','black','gray','mocha','green']) {
 const root={dataset:{hbDefaultTheme:old,hbTheme:old}};
 const meta={setAttribute:(_,v)=>meta.value=v};
 vm.runInNewContext(code,{document:{documentElement:root,querySelector:()=>meta,addEventListener:(_,fn)=>fn()}});
 assert.equal(root.dataset.hbTheme,'signature-2027');
 assert.equal(meta.value,'#18181B');
}
assert.ok(!picker.includes('<select'));
const p=Object.fromEntries(Array.from(css.matchAll(/--hb-([\w-]+):\s*(#[0-9a-f]{6})/gi),m=>[m[1],m[2]]));
function lum(h){const c=h.slice(1).match(/../g).map(v=>parseInt(v,16)/255).map(x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4);return .2126*c[0]+.7152*c[1]+.0722*c[2];}
function contrast(a,b){const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);}
for(const bg of ['bg','header','panel','raised']) for(const fg of ['text','muted','accent']) assert.ok(contrast(p[bg],p[fg])>=4.5,bg+'/'+fg);
assert.ok(contrast(p.accent,p['accent-ink'])>=4.5);
console.log('PASS: fixed signature theme, selector removed, palette contrast');
