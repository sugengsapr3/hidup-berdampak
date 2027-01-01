/**
 * Hidup Berdampak — owner-authorized, send-only Gmail OTP relay.
 * Install privately in the dedicated Google account's Apps Script project.
 * Only doPost is public. No account creation or payment operations here.
 */
const SECRET_PROPERTY = "OTP_RELAY_SECRET";
const ALLOWLIST_PROPERTY = "OTP_ALLOWED_RECIPIENTS";
const STATE_PROPERTY = "OTP_RELAY_STATE_V1";
const MAX_DAILY = 30;

function setupRelay() {
  // Manually run once as the script owner, never called by a web request.
  const props = PropertiesService.getScriptProperties();
  if (!props.getProperty(SECRET_PROPERTY)) {
    const secret = Array.from({length: 3}, () => Utilities.getUuid().replace(/-/g, "")).join("");
    props.setProperty(SECRET_PROPERTY, secret);
  }
  // Request/validate only the MailApp send scope; no mail sent during setup.
  return {ready: !!props.getProperty(SECRET_PROPERTY), quota: MailApp.getRemainingDailyQuota()};
}

function reply_(ok) {
  return ContentService.createTextOutput(JSON.stringify({ok: ok === true}))
    .setMimeType(ContentService.MimeType.JSON);
}

function same_(a,b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let diff=0;
  for(let i=0;i<a.length;i++) diff |= a.charCodeAt(i)^b.charCodeAt(i);
  return diff===0;
}

function hmac_(secret, request) {
  const canonical = ["hb-otp-v1",request.ts,request.nonce,request.to,request.code].join("\n");
  return Utilities.computeHmacSha256Signature(canonical, secret, Utilities.Charset.UTF_8)
    .map(b => ((b+256)%256).toString(16).padStart(2,"0")).join("");
}

function doGet() { return reply_(false); }

function doPost(e) {
  try {
    if (!e || !e.postData || typeof e.postData.contents!=="string" || e.postData.contents.length>2048) return reply_(false);
    const req=JSON.parse(e.postData.contents);
    const now=Math.floor(Date.now()/1000);
    if (!Number.isSafeInteger(req.ts) || Math.abs(now-req.ts)>120 ||
        typeof req.nonce!=="string" || !/^[a-f0-9]{32}$/.test(req.nonce) ||
        typeof req.to!=="string" || req.to.length>254 ||
        !/^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}$/.test(req.to) ||
        typeof req.code!=="string" || !/^[0-9]{6}$/.test(req.code) ||
        typeof req.sig!=="string" || !/^[a-f0-9]{64}$/.test(req.sig)) return reply_(false);
    const props=PropertiesService.getScriptProperties();
    const secret=props.getProperty(SECRET_PROPERTY)||"";
    // Fail closed if the pilot recipient list has not been configured.
    const allow=(props.getProperty(ALLOWLIST_PROPERTY)||"").split(",").map(x=>x.trim().toLowerCase()).filter(Boolean);
    if (secret.length<48 || !allow.includes(req.to) || !same_(hmac_(secret,req),req.sig)) return reply_(false);
    const lock=LockService.getScriptLock();
    if (!lock.tryLock(3000)) return reply_(false);
    try {
      // Store only hashed recipient + nonce, never codes or full emails in the limiter.
      const prior=JSON.parse(props.getProperty(STATE_PROPERTY)||"[]").filter(x=>x.t>now-86400);
      const recipient=Utilities.computeHmacSha256Signature("recipient:"+req.to,secret,Utilities.Charset.UTF_8)
        .map(b=>((b+256)%256).toString(16).padStart(2,"0")).join("");
      const sameRecipient=prior.filter(x=>x.r===recipient);
      if (prior.length>=MAX_DAILY || prior.some(x=>x.n===req.nonce) ||
          sameRecipient.length>=8 || sameRecipient.filter(x=>x.t>now-900).length>=3 ||
          sameRecipient.some(x=>x.t>now-60) || MailApp.getRemainingDailyQuota()<1) return reply_(false);
      // Reserve before sending so replay and concurrent sends cannot bypass the limit.
      prior.push({t:now,n:req.nonce,r:recipient});
      props.setProperty(STATE_PROPERTY,JSON.stringify(prior));
    } finally { lock.releaseLock(); }
    MailApp.sendEmail({
      to:req.to,
      subject:"Kode masuk Hidup Berdampak",
      body:"Kode masuk: "+req.code+"\nBerlaku 10 menit. Jangan bagikan kode ini kepada siapa pun.\nJika kamu tidak meminta kode ini, abaikan pesan.",
      name:"Hidup Berdampak"
    });
    return reply_(true);
  } catch (_) { return reply_(false); }
}
