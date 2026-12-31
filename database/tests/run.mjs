import { PGlite } from '@electric-sql/pglite'
import { readFileSync, readdirSync } from 'node:fs'
import assert from 'node:assert/strict'

const db = new PGlite()
const root = new URL('../', import.meta.url)
const files = readdirSync(root).filter(f => /^\d{3}_.*\.sql$/.test(f)).sort()
assert.ok(files.length)
const ids = Object.fromEntries(['guest','host','admin','school','req'].map((key,i) =>
  [key, "'00000000-0000-4000-8000-00000000000" + (i+1) + "'"]))
const read = path => readFileSync(new URL(path, root), 'utf8')
try {
  // Disposable Supabase contract only. No URL, credentials or persistent storage.
  await db.exec(`
    create role authenticated;
    create role anon;
    create role service_role bypassrls;
    create schema auth;
    create table auth.users(id uuid primary key, label text, email text, email_confirmed_at timestamptz);
    insert into auth.users(id,label) values (${ids.guest},'dev_guest'),(${ids.host},'dev_host'),(${ids.admin},'dev_admin');
    grant usage on schema auth to authenticated;
    create function auth.uid() returns uuid language sql stable as
      $$ select current_setting('test.uid')::uuid $$;
    set test.uid = ${ids.guest};
  `)
  for (const file of files) await db.exec(read(file))
  for (const file of files) {
    const blocks = read('tests/'+file).replace(/:(\w+)/g, (_,k) => ids[k] ?? ':'+k)
      .split(/^-- (next|fails \w+)\r?$/m)
    await db.exec(blocks[0])
    for (let i=1; i<blocks.length; i+=2) {
      const run = () => db.exec(blocks[i+1])
      if (blocks[i] === 'next') await run()
      else await assert.rejects(run, {code: blocks[i].split(' ')[1]}).catch(e => { console.error('Expected',blocks[i], 'SQL', blocks[i+1]); throw e })
    }
    console.log('Passed',file)
  }
  const {rows} = await db.query(`
    select tablename from pg_tables t where schemaname='public' and
    (not rowsecurity or not exists (select from pg_policies p
       where p.schemaname='public' and p.tablename=t.tablename)
     or has_table_privilege('anon', 'public.'||tablename,'SELECT,INSERT,UPDATE,DELETE')
     or has_table_privilege('authenticated','public.'||tablename,'INSERT,UPDATE,DELETE'))
  `)
  assert.deepEqual(rows, [])
  await db.exec(`set test.uid = ${ids.admin}; set role authenticated;
    select 1/(1-count(*)) from guest_profiles;`)
  console.log('Passed privilege and cross-user checks')
  await db.exec('reset role; create schema preview; create table preview.installation (ready boolean not null)')
  const seedIds = {...ids, applicant: "'00000000-0000-4000-8000-000000000005'"}
  const seed = read('local/seed.sql')
    .replace(/^\\set.*$/gm, '')
    .replace(/:'(\w+)'/g, (_, key) => {
      if (!seedIds[key]) throw new Error(`Unknown local seed placeholder: ${key}`)
      return seedIds[key]
    })
  assert.match(seed, /'חיפה'/)
  assert.match(read('local/verify.py'), /"cities": \["חיפה"\]/)
  await db.exec(seed)
  const applicant = seedIds.applicant
  const {rows: fixture} = await db.query(`
    select h.city, h.application_status,
           exists(select from public.user_roles where user_id=${applicant}) as has_role
    from public.host_profiles h where h.user_id=${applicant}
  `)
  assert.deepEqual(fixture, [{city: 'חיפה', application_status: 'pending', has_role: false}])
  await db.exec(`insert into public.requests(guest_id,hosting_date,cities,guests_count,meals)
    values (${ids.guest}, current_date+30, '{חיפה}', 1, '{friday_dinner}')`)
  const {rows: matching} = await db.query(`
    select exists(
      select from public.host_profiles h
      join public.user_roles r on r.user_id=h.user_id and r.role='host'
      join public.requests q on h.city=any(q.cities)
      where h.application_status='approved' and q.hosting_date=current_date+30
    ) as matchable
  `)
  assert.equal(matching[0].matchable, true)
  await db.exec(`set role service_role; select public.approve_host(${ids.admin}, ${applicant}); reset role`)
  const {rows: approvedApplicant} = await db.query(`
    select role from public.user_roles where user_id=${applicant}
  `)
  assert.deepEqual(approvedApplicant, [{role: 'host'}])
  console.log('Passed role-less local applicant seed, locality match, and host approval')
} finally {
  await db.close()
}
