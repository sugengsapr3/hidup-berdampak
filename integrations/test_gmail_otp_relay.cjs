// Synthetic Google services, real HMAC. No network and no real mail.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const crypto = require("node:crypto");
const path = require("node:path");
const key = "synthetic-relay-secret-".repeat(4);
const props = new Map([["OTP_RELAY_SECRET",key],["OTP_ALLOWED_RECIPIENTS","pilot@example.test"]]);
const sends = [];
let now = 1798790000;
const ctx = {
  Date:{now:()=>now*1000},
  PropertiesService:{getScriptProperties:()=>({getProperty:k=>props.get(k),setProperty:(k,v)=>props.set(k,v)})},
  Utilities:{Charset:{UTF_8:"utf8"},computeHmacSha256Signature:(data,key)=>[...crypto.createHmac("sha256",key).update(data).digest()]},
  LockService:{getScriptLock:()=>({tryLock:()=>true,releaseLock:()=>{}})},
  MailApp:{getRemainingDailyQuota:()=>100,sendEmail:m=>sends.push(m)},
  ContentService:{MimeType:{JSON:"json"},createTextOutput:s=>({setMimeType:()=>JSON.parse(s)})}
};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname,"gmail_otp_relay.gs"),"utf8"),ctx);
function signed(to="pilot@example.test", code="012345", ts=now){
  const nonce=crypto.randomBytes(16).toString("hex");
  const sig=crypto.createHmac("sha256",key).update(["hb-otp-v1",ts,nonce,to,code].join("\n")).digest("hex");
  return {ts,nonce,to,code,sig};
}
function post(req){return ctx.doPost({postData:{contents:JSON.stringify(req)}}).ok}
const valid=signed();
assert.equal(post({...valid,code:"999999"}),false);
assert.equal(post(signed("unauthorized@example.test")),false);
assert.equal(post(signed("pilot@example.test","012345",now-300)),false);
assert.equal(sends.length,0);
assert.equal(post(valid),true);
assert.equal(post(valid),false);
assert.equal(post(signed()),false);
assert.equal(sends.length,1);
assert.equal(sends[0].to,"pilot@example.test");
assert.equal(sends[0].subject,"Kode masuk Hidup Berdampak");
assert.match(sends[0].body,/012345/);
assert.equal(props.get("OTP_RELAY_STATE_V1").includes("012345"),false);
assert.equal(props.get("OTP_RELAY_STATE_V1").includes("pilot@example.test"),false);
now+=61;
assert.equal(post(signed()),true);
now+=61;
assert.equal(post(signed()),true);
now+=61;
assert.equal(post(signed()),false);
props.set("OTP_ALLOWED_RECIPIENTS","");
now+=900;
assert.equal(post(signed()),false);
console.log("Gmail OTP relay tests passed: signature, expiry, allowlist, replay, rate limit, privacy.");
