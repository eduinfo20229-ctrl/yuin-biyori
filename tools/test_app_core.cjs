const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict'),path=require('path');
const root=path.join(__dirname,'../public'),s=fs.readFileSync(path.join(root,'index.html'),'utf8').split('<script>')[1].split('</script>')[0];
const payload=JSON.parse(fs.readFileSync(path.join(root,'updates.json'),'utf8'));
const els=new Map();function el(sel){if(!els.has(sel))els.set(sel,{innerHTML:'',textContent:'',querySelectorAll:()=>[],scrollIntoView(){},contains:()=>true});return els.get(sel)}
const data=new Map();const c={document:{querySelector:el,getElementById:x=>el('#'+x),querySelectorAll:()=>[],addEventListener(){}},localStorage:{getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v)},location:{protocol:'file:'},navigator:{},console,URL,AbortController,setTimeout,clearTimeout,alert:()=>{},payload};
vm.createContext(c);vm.runInContext(s,c);
const run=x=>vm.runInContext(x,c);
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
