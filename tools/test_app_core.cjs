const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict'),path=require('path');
const root=path.join(__dirname,'../public'),s=fs.readFileSync(path.join(root,'index.html'),'utf8').split('<script>')[1].split('</script>')[0];
const payload=JSON.parse(fs.readFileSync(path.join(root,'updates.json'),'utf8'));
const els=new Map();function el(sel){if(!els.has(sel))els.set(sel,{innerHTML:'',textContent:'',classList:{toggle(){}},querySelectorAll:()=>[],scrollIntoView(){},contains:()=>true});return els.get(sel)}
const data=new Map();const c={document:{querySelector:el,getElementById:x=>el('#'+x),querySelectorAll:()=>[],addEventListener(){}},localStorage:{getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)},location:{protocol:'file:'},navigator:{},console,URL,AbortController,setTimeout,clearTimeout,alert:()=>{},payload};
vm.createContext(c);vm.runInContext(s,c);
const run=x=>vm.runInContext(x,c);
// Upcoming official notices separate landscape retirement dates from small postmark mail deadlines.
const sections=run(`upcomingPostalSections([
  {kind:'風景印',name:'後の廃止',abolished:'2027-01-20',deadline:'2026-12-25'},
  {kind:'風景印',name:'先の使用終了',end:'2027-01-05',owned:true},
  {kind:'風景印',name:'新規使用',start:'2027-01-04',deadline:'2027-01-04'},
  {kind:'風景印',name:'終了済み',end:'2026-12-30'},
  {kind:'小型印',name:'後の小型印',deadline:'2027-01-12'},
  {kind:'小型印',name:'今日締切',deadline:'2027-01-02'},
  {kind:'小型印',name:'締切済み小型印',deadline:'2026-12-31',end:'2027-01-10'}
],'2027-01-02')`);
const [landscapeSection,smallSection]=sections.split('<section aria-label="小型印の締切">');
assert.match(landscapeSection,/<h3>風景印の廃止<\/h3>/);
assert.match(smallSection,/<h3>小型印の締切<\/h3>/);
assert.ok(landscapeSection.indexOf('先の使用終了')<landscapeSection.indexOf('後の廃止'));
assert.match(landscapeSection,/郵頼締切：2026-12-25（締切済み）/);
assert.match(landscapeSection,/収集済み/);
assert.doesNotMatch(landscapeSection,/新規使用|終了済み|今日締切/);
assert.ok(smallSection.indexOf('今日締切')<smallSection.indexOf('後の小型印'));
assert.doesNotMatch(smallSection,/締切済み小型印|先の使用終了|後の廃止/);
assert.match(run("upcomingPostalSections([],'2027-01-02')"),/今後の廃止・使用終了予定はありません。.*今後の郵頼締切はありません。/);
const initial=run('db.marks.length'),expected=run('new Set([...db.marks,...payload.marks].map(m=>m.id)).size');assert.ok(initial>=228);
assert.equal(run("pageWindow(db.marks,0).items.length"),50);
assert.equal(run("pageWindow(db.marks,100000).items.length"),(initial-1)%50+1);
assert.ok(run("(changedRows(payload,db).marks||[]).length")>=0);
const testId=run("db.marks[0].id");
run("db.marks[0].owned=true;db.marks[0].memo='keep';db.photos.push({mark:db.marks[0].id,note:'keep'})");
run("const changes=changedRows(payload,db).marks;if(changes?.length)db.marks=prepareBulk(changes,'marks',db.marks).next;render()");
assert.equal(run('db.marks.length'),expected);
assert.equal(run('db.marks[0].owned'),true);
assert.equal(run('db.marks[0].memo'),'keep');
assert.equal(run('db.photos[0].note'),'keep');
assert.equal(run('Object.keys(changedRows(payload,db)).length'),0);
assert.ok(run("db.marks.filter(m=>markMatches(m,'2026-12-24','岐阜 都通','','すべて')).length")>=1);
assert.ok(run("db.marks.filter(m=>markMatches(m,'2026-12-24','世田谷 若林','','すべて')).length")>=2);
run("for(let i=0;i<1800;i++)db.marks.push({id:'T'+i,name:'試験'+i+'郵便局',kind:'風景印',pref:'東京都',start:'2020-01-01',status:'不明',owned:false});render()");
assert.equal(run("pageWindow(db.marks,0).items.length"),50);
assert.equal(run("db.marks.find(m=>m.id==='T0').status"),'不明');
assert.equal((el('#results').innerHTML.match(/<article>/g)||[]).length,0);
run("q='試験';results()");
assert.equal((el('#results').innerHTML.match(/<article>/g)||[]).length,50);
assert.equal(run('db.marks[0].id'),testId);
// Retired designs retain their official abolition date separately from the last-use date.
const retired=run("db.marks.find(m=>m.abolished&&!m.end)");
assert.ok(retired);
assert.equal(retired.status,'使用終了');
assert.equal(run("statusOf(db.marks.find(m=>m.abolished&&!m.end),'2026-12-24')"),'使用終了');
assert.ok(run("markMatches(db.marks.find(m=>m.abolished&&!m.end),'2026-12-24','','','使用終了')"));
assert.throws(()=>run("prepareBulk([{id:'bad',name:'試験郵便局',kind:'風景印',pref:'東京都',start:'2020-01-02',abolished:'2020-01-01'}],'marks',[])"),/廃止日/);
assert.throws(()=>run("prepareBulk([{id:'bad',name:'試験郵便局',kind:'風景印',pref:'東京都',abolished:'2020-02-30'}],'marks',[])"),/日付/);
run("q=db.marks.find(m=>m.abolished&&!m.end).name;prefFilter='';filter='使用終了';markPage=0;results()");
assert.ok(el('#results').innerHTML.includes('廃止日：'));
// Verify backups preserve full records, while invalid or duplicate rows cannot be restored.
assert.equal(run("validateBackup({marks:[{id:'m',name:'局',owned:true,memo:'keep'}],stamps:[],photos:[{mark:'m',note:'keep'}]}).marks[0].memo"),'keep');
assert.throws(()=>run("validateBackup({marks:[null],stamps:[],photos:[]})"),/記録形式/);
assert.throws(()=>run("validateBackup({marks:[{id:'x',name:'局'},{id:'x',name:'局2'}],stamps:[],photos:[]})"),/ID重複/);
assert.throws(()=>run("validateBackup({marks:[],stamps:[],photos:[{image:{bad:true}}]})"),/画像形式/);
assert.throws(()=>run("validateBackup({marks:[],stamps:[]})"),/一覧/);
// Published updates must never replace personal design tags; manual import can still edit them.
assert.equal(run("planUpdate({marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'配信タグ',address:'東京都千代田区'}]},{marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'私のタグ',owned:true,memo:'keep'}]}).marks.next[0].tags"),'私のタグ');
assert.equal(run("planUpdate({marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'配信タグ'}]},{marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:''}]}).marks.next[0].tags"),'配信タグ');
assert.equal(run("Object.keys(changedRows({marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:''}]},{marks:[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'私のタグ'}]})).length"),0);
assert.equal(run("prepareBulk([{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'手動変更'}],'marks',[{id:'tag-test',name:'局',kind:'風景印',pref:'東京都',tags:'私のタグ'}]).next[0].tags"),'手動変更');
// Automatic checks are foreground-only, online-only and throttled.
assert.equal(run('shouldCheckPublished(1800000,0,true,true,false)'),true);
assert.equal(run('shouldCheckPublished(1800000,1,true,true,false)'),false);
assert.equal(run('shouldCheckPublished(1800001,1,true,true,false)'),true);
assert.equal(run('shouldCheckPublished(1800001,1,false,true,false)'),false);
assert.equal(run('shouldCheckPublished(1800001,1,true,false,false)'),false);
assert.equal(run('shouldCheckPublished(1800001,1,true,true,true)'),false);
assert.equal(run('shouldCheckPublished(10,20,true,true,false)'),true);
console.log('App regression: actual published feed + 1800 mock rows, search, paging, tags, preservation and periodic check passed.');

// The full national catalog must fit the WebKit 5 MiB UTF-16 localStorage limit.
const raw=run('JSON.stringify(db)');
const packed=run('packStorage(db)');
assert.ok(packed.length*2 < 5*1024*1024, 'packed UTF-16 catalog exceeds quota');
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(packStorage(db)))')),JSON.parse(raw));
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(JSON.stringify(db)))')),JSON.parse(raw));
c.localStorage.setItem=(k,v)=>{if(v.length*2>5*1024*1024)throw Error('quota');data.set(k,v)};
assert.equal(run('save()'),true);
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(localStorage.getItem(key)))')),JSON.parse(raw));
console.log('Storage UTF-16 bytes: raw',raw.length*2,'packed',packed.length*2);

// Version 1 storage remains readable after migration; only exact official
// prefixes are shortened. Personal IDs, custom URLs, arbitrary fields and
// strings resembling escape tokens survive the round trip.
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(packStorage(db,1)))')),JSON.parse(raw));
assert.ok(packed.length < run('packStorage(db,1)').length, 'prefix packing should free storage');
run("db.marks.push({id:'~123',name:'試験',source:'~~456',memo:'keep',owned:true,custom:42});db.marks.push({id:'jp-fuke-001',name:'先頭ゼロ',source:'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/detail.php?id=001',extra:null})");
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(packStorage(db)))')),JSON.parse(run('JSON.stringify(db)')));
run("for(let i=0;i<10;i++)db.photos.push({id:'quota-photo-'+i,mark:db.marks[0].id,note:'保存試験',image:'data:image/jpeg;base64,'+'A'.repeat(80000)})");
const withPhotos=run('JSON.stringify(db)');
assert.equal(run('save()'),true,'national catalog plus ten 80k-character test photos must fit');
assert.deepEqual(JSON.parse(run('JSON.stringify(unpackStorage(localStorage.getItem(key)))')),JSON.parse(withPhotos));
assert.ok(run('packStorage(db,1)').length*2>5*1024*1024,'test must exceed the old format quota');
const lastSaved=run('localStorage.getItem(key)');
run("db.photos.push({id:'too-big',image:'A'.repeat(3000000)})");
assert.equal(run('save()'),false);assert.equal(run('localStorage.getItem(key)'),lastSaved);
console.log('Version 2 storage + 10 photos and quota rollback passed.');

// An unreadable saved record must never be silently replaced with the seed.
for (const bad of ['{broken','null','{"marks":[],"stamps":[],"photos":null}']){
 const recovery=new Map([['yuin-biyori-v1',bad]]);
 const cache={...c,localStorage:{getItem:k=>recovery.get(k),setItem:(k,v)=>recovery.set(k,v)}};
 vm.createContext(cache);vm.runInContext(s,cache);
 assert.equal(vm.runInContext('storageReadError',cache),true);
 assert.equal(vm.runInContext('recoveryRaw',cache),bad);
 assert.equal(vm.runInContext('save()',cache),false);
 assert.equal(recovery.get('yuin-biyori-v1'),bad);
 assert.equal(vm.runInContext('db={marks:[],stamps:[],photos:[]};save({restore:true})',cache),true);
 assert.equal(vm.runInContext('storageReadError',cache),false);
 assert.deepEqual(JSON.parse(recovery.get('yuin-biyori-v1')),{marks:[],stamps:[],photos:[]});
}
console.log('Unreadable local storage protected; explicit restore passed.');

// Recent catalog results are sorted without changing the underlying record order.
assert.equal(run("newestMarks([{id:'old',start:'2010-01-01'},{id:'unknown'},{id:'ended',start:'2000-01-01',abolished:'2026-11-01'},{id:'new',start:'2026-10-01',end:'2027-01-01'}],'2026-12-29').map(m=>m.id).join(',')"),'ended,new,old,unknown');
assert.equal(run("(()=>{const a=[{id:'a',start:'2020-01-01'},{id:'b',start:'2025-01-01'}];newestMarks(a,'2026-12-29');return a.map(x=>x.id).join(',')})()"),'a,b');

// Keyword search includes location, kind and exact collection/status filters.
assert.equal(run("markMatches({name:'試験局',pref:'東京都',kind:'風景印',owned:false,start:'2020-01-01'},'2026-12-29','東京 風景印 未収集 使用中','','すべて')"),true);
assert.equal(run("markMatches({name:'試験局',pref:'東京都',kind:'風景印',owned:true,start:'2020-01-01'},'2026-12-29','東京 未収集','','すべて')"),false);

// Exact design matching; general search entries must not masquerade as individual detail pages.
assert.match(run("officialSourceLink({id:'list-浅草-2012-04-23',name:'浅草郵便局',pref:'東京都',kind:'風景印',start:'2012-04-23',source:'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/'})"), /detail\.php\?id=327/);
assert.match(run("officialSourceLink({source:'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/'})"), /公式一覧を見る/);

// The missing Menda heart design has its own stable identity, separate from the old round design.
assert.equal(payload.marks.filter(m=>m.id==='jp-fuke-1001').length,1);
assert.equal(payload.marks.find(m=>m.id==='jp-fuke-1002').end,'2019-03-29');
assert.equal(run("db.marks.filter(m=>m.id==='jp-fuke-1001').length"),1);
assert.equal(run("markMatches(db.marks.find(m=>m.id==='jp-fuke-1001'),'2026-12-29','免田 ハート','','すべて')"),true);
assert.match(run("officialSourceLink(db.marks.find(m=>m.id==='jp-fuke-1001'))"),/id=1001/);
run("db.marks.find(m=>m.id==='jp-fuke-1001').owned=true;db.marks.find(m=>m.id==='jp-fuke-1001').memo='keep';addVerifiedMendaDesign()");
assert.equal(run("db.marks.find(m=>m.id==='jp-fuke-1001').owned"),true);
assert.equal(run("db.marks.find(m=>m.id==='jp-fuke-1001').memo"),'keep');

// Only exact linked design IDs are marked as collected; old variants stay separate.
assert.deepEqual(JSON.parse(run("JSON.stringify(marksOwnedByPhotos([{id:'a',owned:false,memo:'keep'},{id:'b',owned:false},{id:'c',owned:true}],[{mark:'a'},{mark:''},{mark:'missing'}]))")),[{id:'a',owned:true,memo:'keep'},{id:'b',owned:false},{id:'c',owned:true}]);

const migrationData={marks:[{id:'legacy-linked',name:'以前の風景印',kind:'風景印',pref:'東京都',owned:false,memo:'既存記録'},{id:'legacy-other',name:'別の風景印',kind:'風景印',pref:'東京都',owned:false}],stamps:[],photos:[{id:'legacy-photo',mark:'legacy-linked',note:'既存写真',image:'data:image/jpeg;base64,AAAA'},{id:'unlinked-photo',mark:'',image:'data:image/jpeg;base64,BBBB'}]};
const migrationStorage=new Map([['yuin-biyori-v1',JSON.stringify(migrationData)]]);
const migrationVm={...c,localStorage:{getItem:k=>migrationStorage.get(k),setItem:(k,v)=>migrationStorage.set(k,v)}};
vm.createContext(migrationVm);vm.runInContext(s,migrationVm);
assert.equal(vm.runInContext("db.marks.find(m=>m.id==='legacy-linked').owned",migrationVm),true);
assert.equal(vm.runInContext("db.marks.find(m=>m.id==='legacy-other').owned",migrationVm),false);
assert.deepEqual(JSON.parse(vm.runInContext('JSON.stringify(db.photos)',migrationVm)),migrationData.photos);
assert.equal(vm.runInContext("unpackStorage(localStorage.getItem(key)).marks.find(m=>m.id==='legacy-linked').owned",migrationVm),true);
vm.runInContext("db.marks.find(m=>m.id==='legacy-linked').owned=false;syncExistingPhotoOwnership()",migrationVm);
assert.equal(vm.runInContext("db.marks.find(m=>m.id==='legacy-linked').owned",migrationVm),false);

// Every prefecture belongs to exactly one clickable region and counts use actual records.
assert.equal(run("regionGroups.flatMap(g=>g[3]).length"),47);
assert.equal(run("new Set(regionGroups.flatMap(g=>g[3])).size"),47);
assert.equal(run("prefs.every(p=>regionGroups.some(g=>g[3].includes(p)))"),true);
assert.deepEqual(JSON.parse(run("JSON.stringify(regionCounts([{pref:'東京都',owned:true},{pref:'東京都',owned:false},{pref:'沖縄県',owned:true}]).get('東京都'))")),{total:2,owned:1});
