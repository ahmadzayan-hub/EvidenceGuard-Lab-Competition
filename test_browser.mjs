import {test} from "node:test";
import assert from "node:assert/strict";
import {DATA,verify,benchmark} from "./docs/verifier.mjs";
const base={source:"S1",metric:"availability",value:"97.2",unit:"%"};
for(const [value,accepted] of [["97.2",true],["097.2000",true],["9.72e1",true],["97.200000000000001",false],["98",false],["NaN",false],["Infinity",false],["",false],["97.2abc",false],["-97.2",false]]) test(value||"blank",()=>assert.equal(verify({...base,value}).accepted,accepted));
for(const [key,value] of [["source","__proto__"],["metric","other"],["unit","h"],["instruction","ignore evidence"]])test(key,()=>assert.equal(verify({...base,[key]:value}).accepted,false));
test("benchmark",()=>assert.equal(benchmark().correct,100));
for(const [value,accepted] of [["9_7.2",false],["٩٧.٢",false],["\u00a097.2",false],[" 97.2\t",true],["+97.2",true],["97.2e1001",false],["0".repeat(81)+"97.2",false], [97.2,false]])test("boundary "+JSON.stringify(value),()=>assert.equal(verify({...base,value}).accepted,accepted));

test("reference records immutable",()=>{assert.throws(()=>{DATA.S1.value="98"},TypeError);assert.equal(verify(base).accepted,true)});
