// Minimal in-memory test doubles for controls. No network or DOM libraries.
const {strict:assert}=require("node:assert");
const vm=require("node:vm");
const {html,expected}=JSON.parse(require("node:fs").readFileSync(0,"utf8"));
const elements={};
for(const [,id] of html.matchAll(/\bid="([\w-]+)"/g)) {
  elements[id]={value:"",textContent:"",innerHTML:"",clientWidth:820,focus(){},querySelector(){return null;}};
}
elements.data.textContent=html.match(/<script id="data"[^>]*>([\s\S]*?)<\/script>/)[1];
let output;
const context=vm.createContext({
  document:{getElementById:id=>elements[id],querySelectorAll:()=>[],createElement:()=>({click(){}})},
  window:{innerWidth:1400,addEventListener(){}},
  Blob, URL:{createObjectURL(blob){output=blob;return "blob:example";}},setTimeout:()=>{}
});
const code=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const run=source=>vm.runInContext(source,context);
run(code);
assert.match(elements.detail.innerHTML,/Two devices fit/);
assert.match(elements.plot.innerHTML,/Laptop 07/);
assert.match(elements.plot.innerHTML,/\+18 s/);
assert.match(elements.queue.innerHTML,/192\.0\.2\.42/);
let count=0;
for(const [checked,seconds,answers] of expected){
  elements.tolerance.value=seconds;
  elements.apply.checked=checked;
  elements.tolerance.oninput();
  if(!answers) {
    assert.equal(elements.bad.hidden,false);
    assert.ok(elements.save.disabled);
    continue;
  }
  const rows=JSON.parse(run("JSON.stringify(results.map(({r})=>r))"));
  rows.forEach((row,i)=>{
    delete row.lines;
    row.devices.sort();
    assert.deepEqual(row,answers[i]);
    count++;
  });
}
elements.apply.checked=false;
elements.tolerance.value=30;
elements.tolerance.oninput();
elements.boundary.onclick();
assert.equal(elements.tolerance.value,18);
elements.tolerance.value=17;
elements.tolerance.oninput();
assert.match(elements.detail.innerHTML,/Laptop 07 fits/);
elements.search.value="E-002";
elements.search.oninput();
assert.match(elements.detail.innerHTML,/Lease records overlap/);
elements.search.value="none";
elements.search.oninput();
assert.equal(elements.save.disabled,true);
elements.search.value="";
elements.search.oninput();
elements.apply.checked=true;
elements.apply.onchange();
assert.match(elements.detail.innerHTML,/Laptop 07 fits/);
elements.save.onclick();
output.text().then(text=>{
  const event=JSON.parse(text);
  assert.equal(event.assessment.verdict,"stable");
  assert.deepEqual(event.effectiveOffsets,[4000000,8000000]);
  console.log(count+" Python/JS assessments matched. Search, boundary, clock checks and JSON export passed.");
});
