import { createCipheriv, createDecipheriv, createHash, randomBytes } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const root = process.env.QFY_WORKTREE_ROOT;
const keyText = process.env.QFY_CUSTODY_KEY_B64;
delete process.env.QFY_CUSTODY_KEY_B64;
delete process.env.QFY_WORKTREE_ROOT;
if (!root || !keyText) throw new Error('custodian runtime not configured');
const key = Buffer.from(keyText, 'base64');
if (key.length !== 32) throw new Error('custodian key must be 32 bytes');
const py = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe';

function hash(data) { return createHash('sha256').update(data).digest('hex'); }
function seal(data, aad) {
  const iv = randomBytes(12);
  const cipher = createCipheriv('aes-256-gcm', key, iv);
  cipher.setAAD(Buffer.from(aad));
  const ciphertext = Buffer.concat([cipher.update(data), cipher.final()]);
  return Buffer.from(JSON.stringify({
    v: 1,
    alg: 'AES-256-GCM',
    aad,
    iv: iv.toString('base64'),
    tag: cipher.getAuthTag().toString('base64'),
    ciphertext: ciphertext.toString('base64'),
  }));
}
function open(data, aad) {
  const packet = JSON.parse(data.toString('utf8'));
  if (packet.v !== 1 || packet.alg !== 'AES-256-GCM' || packet.aad !== aad) throw new Error('sealed packet metadata mismatch');
  const decipher = createDecipheriv('aes-256-gcm', key, Buffer.from(packet.iv, 'base64'));
  decipher.setAAD(Buffer.from(packet.aad));
  decipher.setAuthTag(Buffer.from(packet.tag, 'base64'));
  return Buffer.concat([decipher.update(Buffer.from(packet.ciphertext, 'base64')), decipher.final()]);
}
function runPython(script, input = undefined) {
  const result = spawnSync(py, ['-B', script], { cwd: root, input, encoding: null, maxBuffer: 128 * 1024 * 1024 });
  if (result.error || result.status !== 0) {
    const code = result.status ?? -1;
    const detail = (result.stderr?.toString('utf8').trim().split(/\r?\n/).slice(-1)[0] ?? 'no diagnostic').slice(0, 240);
    throw new Error(`source helper failed (exit ${code}; ${detail}); charged history, if any, must be preserved`);
  }
  return result.stdout;
}

try {
  const [op, packetName, aad] = process.argv.slice(2);
  const packetPath = resolve(root, 'docs/implementation/2026-12-04/custody', packetName);
  if (op === 'seal-roster') {
    const payload = runPython(resolve(root, 'docs/implementation/2026-12-04/custody/build_roster.py'));
    const roster = JSON.parse(payload.toString('utf8'));
    const env = seal(payload, aad ?? 'quantify-custody-roster-v1');
    writeFileSync(packetPath, env, { flag: 'wx' });
    process.stdout.write(JSON.stringify({ ok: true, packet: packetName, bytes: env.length, sha256: hash(env), summary: roster.summary }));
  } else if (op === 'seal-review-batch') {
    const rosterPath = resolve(root, 'docs/implementation/2026-12-04/custody/sealed-roster-v1.json.enc');
    const rosterBytes = open(readFileSync(rosterPath), 'quantify-custody-roster-v1');
    const payload = runPython(resolve(root, 'docs/implementation/2026-12-04/custody/extract_batch.py'), rosterBytes);
    const review = JSON.parse(payload.toString('utf8'));
    const env = seal(payload, aad ?? 'quantify-custody-review-batch-v1');
    writeFileSync(packetPath, env, { flag: 'wx' });
    process.stdout.write(JSON.stringify({ ok: true, packet: packetName, bytes: env.length, sha256: hash(env), entries: review.entries.length, splitCounts: review.entries.reduce((a, e) => (a[e.split] = (a[e.split] ?? 0) + 1, a), {}), runtimeOnly: review.entries.filter(e => e.runtime_only).length }));
  } else if (op === 'open') {
    const clear = open(readFileSync(packetPath), aad ?? 'quantify-custody-review-batch-v1');
    process.stdout.write(clear.toString('utf8'));
  } else if (op === 'open-slice') {
    const clear = open(readFileSync(packetPath), aad ?? 'quantify-custody-review-batch-v1');
    const review = JSON.parse(clear.toString('utf8'));
    const start = Number(process.argv[5] ?? 0);
    const end = Number(process.argv[6] ?? start + 5);
    const entries = review.entries.slice(start, end).map((e) => ({
      input_id: e.input_id,
      split: e.split,
      role_candidate: e.role_candidate,
      mechanism_candidate: e.mechanism_candidate,
      category_metadata_candidate: e.category_metadata_candidate,
      contract_id_private: e.contract_id_private,
      source_title_private: e.source_title_private,
      source_location: e.source_location,
      source_context_sha256: e.source_context_sha256,
      text_sha256: e.text_sha256,
      text_characters: e.text_characters,
      text_private: e.text_private,
    }));
    const subset = { packet_id: review.packet_id, reference_inventory: review.reference_inventory, review_protocol: review.review_protocol, entries };
    process.stdout.write(JSON.stringify(subset));
  } else if (op === 'probe') {
    const raw = readFileSync(packetPath);
    const packet = JSON.parse(raw.toString('utf8'));
    let denied = false;
    try {
      const wrong = randomBytes(32);
      const decipher = createDecipheriv('aes-256-gcm', wrong, Buffer.from(packet.iv, 'base64'));
      decipher.setAAD(Buffer.from(packet.aad));
      decipher.setAuthTag(Buffer.from(packet.tag, 'base64'));
      decipher.update(Buffer.from(packet.ciphertext, 'base64'));
      decipher.final();
    } catch { denied = true; }
    process.stdout.write(JSON.stringify({ ok: denied, wrongKeyDenied: denied, ciphertextBytes: raw.length, sha256: hash(raw) }));
  } else {
    throw new Error('unknown custodian operation');
  }
} finally {
  key.fill(0);
}
