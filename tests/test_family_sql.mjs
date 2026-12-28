// Optional local SQL contract test: npm install --no-save --no-package-lock @electric-sql/pglite
// Exercises the exact PostgreSQL statements from family_store.py in an in-memory PostgreSQL WASM engine.
import { PGlite } from "@electric-sql/pglite";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";

const SQL = JSON.parse(execFileSync("python", ["-c", `
import ast,json
tree=ast.parse(open("family_store.py").read())
queries={}
for node in tree.body:
    if isinstance(node,ast.FunctionDef):
        for call in ast.walk(node):
            if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and call.func.attr=="execute" and isinstance(call.args[0],ast.Constant):
                queries[node.name]=call.args[0].value
print(json.dumps(queries))
`], {encoding: "utf8"}));
const db = new PGlite();
const migration = readFileSync("migrations/001_family_membership.sql", "utf8");
const query = (name, params) => {
  let i = 0;
  return db.query(SQL[name].replaceAll("%s", () => "$" + ++i), params);
};
try {
  await db.exec(migration);
  await db.exec(migration);
  assert.equal((await db.query("select count(*)::int as n from hb_family_schema_version")).rows[0].n, 1);
  const a = randomUUID(), b = randomUUID();
  await query("register_family", [a, "subject-a", "a@example.test", "Alpha Parent", "test"]);
  await query("register_family", [b, "subject-b", "b@example.test", "Beta Parent", "test"]);
  await query("register_family", [randomUUID(), "subject-a", "a@example.test", "Duplicate", "test"]);
  assert.equal((await query("get_family", ["subject-a"])).rows[0].id, a);
  assert.equal((await db.query("select count(*)::int as n from hb_families")).rows[0].n, 2);
  const student = randomUUID();
  assert.equal((await query("add_student", [student, "First Child", "SD1", "subject-a"])).rows.length, 1);
  for (let i = 0; i < 5; i++) await query("add_student", [randomUUID(), "Dummy " + i, "TK", "subject-a"]);
  assert.equal((await query("list_students", ["subject-a"])).rows.length, 6);
  assert.equal((await query("list_students", ["subject-b"])).rows.length, 0);
  assert.equal((await query("add_student", [randomUUID(), "Orphan", "TK", "not-registered"])).rows.length, 0);
  assert.equal((await query("update_student", ["Hijack", "TK", "subject-b", student])).rows.length, 0);
  assert.equal((await query("delete_student", ["subject-b", student])).rows.length, 0);
  assert.equal((await query("update_student", ["Updated", "SD2", "subject-a", student])).rows.length, 1);
  const updated = (await query("list_students", ["subject-a"])).rows.find(s => s.id === student);
  assert.equal(updated.display_name, "Updated");
  assert.equal(updated.grade_code, "SD2");
  await assert.rejects(query("add_student", [randomUUID(), "Invalid", "NO_GRADE", "subject-a"]));
  assert.equal((await query("delete_student", ["subject-a", student])).rows.length, 1);
  assert.equal((await query("list_students", ["subject-a"])).rows.length, 5);
  console.log("PASS: migration repeatability, unique family, six profiles, ownership-scoped read/write/delete, no orphan and grade constraints.");
} finally {
  await db.close();
}
