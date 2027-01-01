const { chromium, webkit, devices }=require('playwright');
const engine=process.env.YUIN_BROWSER||'chromium';
assertEngine(engine);
function assertEngine(value){if(!['chromium','webkit'].includes(value))throw Error('Unsupported browser '+value)}
const fs=require('fs');
const assert=require('node:assert/strict');
const http=require('http');
const path=require('path');
const dir=path.join(__dirname,'../public');
const feed=JSON.parse(fs.readFileSync(path.join(dir,'updates.json'),'utf8'));
feed.marks.push({id:'test-only-not-published',name:'テスト郵便局',kind:'風景印',pref:'東京都',status:'不明',start:'',end:'',address:'東京都',owned:false});
let shellRevision='';
const mime={'index.html':'text/html; charset=utf-8','updates.json':'application/json; charset=utf-8','sw.js':'application/javascript; charset=utf-8','manifest.webmanifest':'application/manifest+json','icon-192.png':'image/png','icon-512.png':'image/png','fonts/Yomogi-Regular.ttf':'font/ttf','header-logo.png':'image/png'};
const server=http.createServer((req,res)=>{
  const name=req.url.split('?')[0]==='/'?'index.html':req.url.split('?')[0].slice(1);
  if(!Object.hasOwn(mime,name)){res.writeHead(404);return res.end()}
  res.setHeader('Content-Type',mime[name]);
  res.setHeader('Cache-Control','no-store');
  const body=name==='updates.json'?JSON.stringify(feed):name==='index.html'?fs.readFileSync(path.join(dir,name),'utf8').replace('</html>',shellRevision+'</html>'):fs.readFileSync(path.join(dir,name));
  res.end(body);
});
(async()=>{
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const browser=await (engine==='webkit'?webkit:chromium).launch(engine==='webkit'?{headless:true}:{headless:true,args:['--no-sandbox']});
  try{
    const ctx=await browser.newContext({...devices['iPhone 13'],isMobile:true,hasTouch:true});
    // Test the fallback path for Safari versions without AbortSignal.timeout.
    await ctx.addInitScript(forceImageFallback=>{AbortSignal.timeout=undefined;if(forceImageFallback)globalThis.createImageBitmap=undefined},engine==='webkit');
    const page=await ctx.newPage();const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto('http://127.0.0.1:'+server.address().port);
    await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('変更'));
    assert.equal(await page.locator('#results article').count(),0);
    // Ensure the real, bundled Yomogi font is loaded (not merely a fallback name).
    assert.ok(await page.evaluate(async()=>{const faces=await document.fonts.load('16px Yomogi','風景印あつめ 郵便局');return faces.some(f=>f.family==='Yomogi'&&f.status==='loaded')}));
    assert.match(await page.locator('body').evaluate(b=>getComputedStyle(b).fontFamily),/^Yomogi/);
    assert.equal(await page.title(),'風景印あつめ');
    assert.equal(await page.locator('header .header-logo').count(),0);
    assert.equal(await page.locator('header h1').innerText(),'風景印あつめ');
    // Save the initial empty-collection screen for mobile visual review.
    if(process.env.YUIN_PREVIEW==='1'){
      const screenshot=await page.screenshot({type:'png',scale:'css'});
      const encoded=screenshot.toString('base64');
      for(let i=0;i<encoded.length;i+=4000)console.log('YUIN_PREVIEW:'+encoded.slice(i,i+4000));
    }
    // Washi cream, vermilion title, fixed bottom navigation with five line icons.
    assert.equal(await page.locator('header').evaluate(el=>getComputedStyle(el).backgroundColor),'rgba(0, 0, 0, 0)');
    assert.equal(await page.locator('body').evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(248, 243, 232)');
    assert.equal(await page.locator('header').evaluate(el=>getComputedStyle(el).color),'rgb(165, 66, 50)');
    assert.equal(await page.locator('#nav').evaluate(el=>getComputedStyle(el).position),'fixed');
    assert.ok(await page.locator('#nav').evaluate(el=>Math.abs(el.getBoundingClientRect().bottom-innerHeight)<3));
    assert.ok(await page.locator('#nav button').evaluateAll(buttons=>buttons.every(b=>{const r=b.getBoundingClientRect();return r.width>=44&&r.height>=44&&b.querySelector('svg')})));
    assert.equal(await page.locator('#nav button svg').count(),5);
    assert.equal(await page.locator('.collection-progress').count(),1);
    assert.equal(await page.getByRole('button',{name:'関連検索',exact:true}).count(),0);
    assert.equal(await page.getByRole('button',{name:'切手',exact:true}).count(),0);
    assert.equal(await page.locator('#nav button').count(),5);
    assert.equal(await page.locator('header .subtitle').innerText(),'風景印・小型印');
    assert.equal(await page.getByRole('button',{name:'地図 新着',exact:true}) .locator('span').innerText(),'地図・新着');
    assert.ok(await page.locator('#autoOpen').evaluate(b=>{const c=getComputedStyle(b);return c.borderRadius==='10px'&&(c.maskImage||c.webkitMaskImage)==='none'}));
    assert.match(await page.locator('#results').textContent(),/郵便局名・地域/);
    assert.equal(await page.evaluate(()=>document.querySelector('main').lastElementChild.id),'autoNotice');
    assert.ok(await page.evaluate(()=>{const a=document.querySelector('.catalog-heading h2').getBoundingClientRect(),b=document.querySelector('.catalog-heading p').getBoundingClientRect();return a.left<b.left && Math.abs(a.top-b.top)<16 && document.documentElement.scrollWidth<=innerWidth}));
    const busyPref=await page.evaluate(()=>prefs.find(p=>db.marks.some(m=>m.pref===p)));
    assert.ok(busyPref);
    assert.equal(await page.locator('.catalog-controls select').count(),0);
    await page.locator('#q').fill(busyPref);
    assert.equal(await page.locator('#results article').count(),await page.evaluate(p=>Math.min(50,db.marks.filter(m=>m.pref===p).length),busyPref));
    await page.locator('#q').fill('未収集');
    assert.equal(await page.locator('#results article').count(),50);
    const ordered=await page.locator('#results [data-owned]').evaluateAll(bs=>bs.map(b=>b.dataset.owned));
    assert.deepEqual(ordered,await page.evaluate(()=>newestMarks(db.marks.filter(m=>!m.owned),new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tokyo'})).slice(0,50).map(m=>m.id)));
    const initial=await page.evaluate(()=>db.marks.map(m=>m.id));const additions=feed.marks.filter(m=>!initial.includes(m.id)).length;const expected=initial.length+additions;assert.ok(additions>=1);
    const first=await page.locator('#results article').first().locator('b').textContent();
    await page.locator('#markNext').click();
    assert.notEqual(await page.locator('#results article').first().locator('b').textContent(),first);
    await page.locator('#q').fill('世田谷 若林'); 
    assert.ok(await page.locator('#results article').count()>=2);
    // Preserve one owned record + notes + photo through the published update.
    const id=await page.locator('#results [data-owned]').first().getAttribute('data-owned');
    assert.equal(await page.locator('#results [data-owned]').first().getAttribute('aria-pressed'),'false');
    assert.equal(await page.locator('#results [data-owned]').first().evaluate(b=>getComputedStyle(b).borderRadius),'14px');
    await page.locator('#results [data-owned]').first().click();
    await page.waitForFunction(()=>!storageBusy&&document.querySelector('#results [data-owned]').getAttribute('aria-pressed')==='true');
    assert.equal(await page.locator('#results [data-owned]').first().getAttribute('aria-pressed'),'true');
    assert.equal(await page.locator('#results [data-owned]').first().locator('.stamp-scene').count(),1);
    await page.evaluate(async id=>{const m=db.marks.find(x=>x.id===id);m.memo='既存メモ';m.tags='私の図柄タグ';db.photos.push({id:'existing-photo',mark:id,stamp:'',date:'2026-12-01',note:'既存作品',image:'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX1sAAAAASUVORK5CYII='});if(!await save())throw Error('save failed')},id);
    await page.locator('#autoOpen').click();
    assert.ok((await page.locator('#feedResult').textContent()).includes('新規 '+additions+'件'));
    const unexpectedDialogs=[];const onDialog=async d=>{unexpectedDialogs.push(d.message());await d.dismiss()};page.on('dialog',onDialog);
    await page.locator('#applyFeed').click();
    page.off('dialog',onDialog);assert.deepEqual(unexpectedDialogs,[]);
    await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('未反映の変更はありません'));
    assert.ok((await page.locator('#catalogSummary').textContent()).includes('風景印'));
    assert.deepEqual(await page.evaluate(id=>[db.marks.length,db.marks.find(x=>x.id===id).owned,db.marks.find(x=>x.id===id).memo,db.marks.find(x=>x.id===id).tags,db.photos[0].note],id),[expected,true,'既存メモ','私の図柄タグ','既存作品']);
    // The Asakusa record keeps its existing ID and opens the verified official design.
    await page.getByRole('button',{name:'風景印',exact:true}).click();
    await page.locator('#q').fill('浅草郵便局');
    const asakusa=page.locator('#results article').filter({has:page.locator('[data-owned="list-浅草-2012-04-23"]')});
    assert.equal(await asakusa.getByRole('link',{name:'公式情報を見る'}).getAttribute('href'),'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/detail.php?id=327');
    // A later foreground check detects a newly published row but never silently applies it.
    feed.marks.push({id:'test-periodic-only',name:'定期確認テスト郵便局',kind:'風景印',pref:'東京都',status:'不明',owned:false});
    await page.evaluate(()=>{lastAutoAttempt=Date.now()-CATALOG_CHECK_INTERVAL;return maybeCheckPublished()});
    await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('変更 1件'));
    assert.equal(await page.evaluate(()=>db.marks.some(m=>m.id==='test-periodic-only')),false);
    assert.equal(await page.evaluate(()=>db.marks.length),expected);
    feed.marks.pop();
    await page.evaluate(()=>{lastAutoAttempt=Date.now()-CATALOG_CHECK_INTERVAL;return maybeCheckPublished()});
    await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('未反映の変更はありません'));
    await page.getByRole('button',{name:'風景印',exact:true}).click();
    await page.locator('#q').fill('テスト郵便局');
    assert.equal(await page.locator('#results article').count(),1);
    assert.match(await page.locator('#results').textContent(),/開始日不明/);
    const photoId=await page.locator('[data-photo-mark]').getAttribute('data-photo-mark');
    await page.locator('[data-photo-mark]').click();
    assert.equal(await page.locator('#photo input:not([type=hidden]):not([type=file]),#photo select,#photo textarea').count(),0);
    assert.equal(await page.locator('#photo input[name=mark]').inputValue(),photoId);
    assert.equal(await page.locator('#photoSave').isEnabled(),true);
    await page.locator('#file').setInputFiles({name:'photo.png',mimeType:'image/png',buffer:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX1sAAAAASUVORK5CYII=','base64')});
    await page.locator('#photoSave').click();
    await page.waitForFunction(()=>db.photos.length===2&&!storageBusy&&document.querySelector('#photoGalleryStatus').textContent.includes('保存しました'));
    assert.deepEqual(await page.evaluate(()=>[db.photos[1].mark,db.photos[1].note]),[photoId,'']);
    assert.equal(await page.evaluate(id=>db.marks.find(m=>m.id===id).owned,photoId),true);
    assert.equal(await page.locator('#photoGalleryStatus').textContent(),'写真を保存しました。');
    // Gallery detail remains usable; old notes and dates remain stored, but no memo field.
    assert.equal(await page.locator('#galleryGrid .gallery-tile').count(),2);
    assert.equal(await page.locator('#galleryGrid .gallery-tile').first().getAttribute('data-gallery-photo'),'1');
    assert.equal(await page.locator('#galleryDetail').isVisible(),false);
    await page.locator('[data-gallery-photo="1"]').click();
    assert.equal(await page.locator('#galleryDetail').isVisible(),true);
    assert.equal(await page.locator('#galleryDetail img').count(),1);
    assert.equal(await page.locator('#galleryDetail input,#galleryDetail textarea,#photo input[name=note]').count(),0);
    assert.ok(!(await page.locator('#view').textContent()).includes('押印日'));
    assert.equal(await page.evaluate(()=>db.photos[0].date),'2026-12-01');
    assert.equal(await page.evaluate(()=>db.photos[0].note),'既存作品');

    // Photo-only registration, empty-file feedback and unsupported-image feedback.
    await page.locator('#galleryClose').click();
    assert.equal(await page.locator('#photo input[name=mark]').inputValue(),'');
    assert.equal(await page.locator('#photo label').textContent(),'写真登録');
    await page.locator('#photoSave').click();
    assert.match(await page.locator('#photoSaveStatus').textContent(),/写真を選択/);
    const imageBytes=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jX1sAAAAASUVORK5CYII=','base64');
    assert.equal(await page.locator('#file').evaluate(el=>el.multiple),true);
    await page.locator('#file').setInputFiles([{name:'valid.png',mimeType:'image/png',buffer:imageBytes},{name:'invalid.png',mimeType:'image/png',buffer:Buffer.from('bad image')}]);
    assert.match(await page.locator('#photoSelection').textContent(),/2枚選択済み/);
    await page.locator('#photoSave').click();
    await page.waitForFunction(()=>document.querySelector('#photoSaveStatus').textContent.includes('読み込めません'));
    assert.equal(await page.evaluate(()=>db.photos.length),2);
    assert.match(await page.locator('#photoSaveStatus').textContent(),/2\/2枚目/);
    assert.match(await page.locator('#photoSelection').textContent(),/2枚選択済み/);
    await page.locator('#photoClear').click();
    assert.match(await page.locator('#photoSelection').textContent(),/まだ選択されていません/);
    // iPhone can select one image at a time; subsequent chooser selections must accumulate.
    await page.locator('#file').setInputFiles({name:'photo-only-1.png',mimeType:'image/png',buffer:imageBytes});
    assert.match(await page.locator('#photoSelection').textContent(),/1枚選択済み/);
    await page.locator('#file').setInputFiles({name:'photo-only-2.png',mimeType:'image/png',buffer:imageBytes});
    assert.match(await page.locator('#photoSelection').textContent(),/2枚選択済み/);
    await page.locator('#photoSave').click();
    await page.waitForFunction(()=>db.photos.length===4&&!storageBusy&&document.querySelector('#photoGalleryStatus').textContent.includes('保存しました'));
    assert.deepEqual(await page.evaluate(()=>db.photos.slice(2).map(p=>p.mark)),['','']);
    assert.equal(await page.locator('#galleryGrid .gallery-tile').count(),4);
    assert.equal(await page.locator('#photoGalleryStatus').textContent(),'写真を2枚保存しました。');
    assert.match(await page.locator('#photoSelection').textContent(),/まだ選択されていません/);
    // An unlinked photo can be associated with an exact design without changing other photos.
    await page.locator('[data-gallery-photo="3"]').click();
    await page.locator('#galleryAssociate').click();
    await page.locator('#galleryMarkSearch').fill('免田 ハート');
    await page.locator('[data-link-photo-mark="jp-fuke-1001"]').click();
    await page.waitForFunction(()=>!storageBusy&&db.photos[3].mark==='jp-fuke-1001');
    assert.equal(await page.evaluate(()=>db.marks.find(m=>m.id==='jp-fuke-1001').owned),true);
    assert.equal(await page.evaluate(()=>db.photos[2].mark),'');
    await page.locator('#galleryClose').click();
    // Cancelled deletion is harmless; confirmed deletion removes just that photo.
    const beforeDelete=await page.evaluate(()=>JSON.stringify(db.photos));
    await page.locator('[data-gallery-photo="2"]').click();
    const cancelDelete=new Promise(resolve=>page.once('dialog',async d=>{const msg=d.message();await d.dismiss();resolve(msg)}));
    await page.locator('#galleryDelete').click();
    assert.match(await cancelDelete,/この写真を削除/);
    assert.equal(await page.evaluate(()=>JSON.stringify(db.photos)),beforeDelete);
    const expectedPhotos=await page.evaluate(()=>db.photos.filter((_,n)=>n!==2));
    const confirmDelete=new Promise(resolve=>page.once('dialog',async d=>{const msg=d.message();await d.accept();resolve(msg)}));
    await page.locator('#galleryDelete').click();
    assert.match(await confirmDelete,/この写真を削除/);
    await page.waitForFunction(()=>db.photos.length===3&&!storageBusy&&document.querySelector('#photoGalleryStatus').textContent.includes('削除しました'));
    assert.equal(await page.locator('#galleryGrid .gallery-tile').count(),3);
    assert.deepEqual(await page.evaluate(()=>db.photos),expectedPhotos);
    assert.deepEqual(await page.evaluate(async()=>unpackStorage(await readStored()).photos),expectedPhotos);


    await page.getByRole('button',{name:'地図 新着',exact:true}).click();
    assert.equal(await page.getByRole('link',{name:'風景印（公式）',exact:true}).getAttribute('href'),'https://www.post.japanpost.jp/enjoy/culture/stamp/fuke/');
    assert.equal(await page.getByRole('link',{name:'小型印（公式）',exact:true}).getAttribute('href'),'https://www.post.japanpost.jp/enjoy/culture/stamp/small/');
    assert.equal(await page.locator('#mapList article').count(),0);
    assert.equal(await page.locator('#japanRegionMap .region-tile').count(),9);
    assert.equal(await page.locator('#regions').isVisible(),false);
    assert.ok(await page.locator('#japanRegionMap .region-tile').evaluateAll(els=>els.every(e=>{const r=e.getBoundingClientRect();return r.width>=44&&r.height>=44})));
    await page.locator('[data-japan-region="中部"]').click();
    assert.equal(await page.locator('#regions button.region').count(),9);
    assert.equal(await page.locator('[data-japan-region="中部"]').getAttribute('aria-pressed'),'true');
    const region=page.locator('#regions button[data-region="岐阜県"]');
    assert.deepEqual(await region.evaluate(el=>{const c=getComputedStyle(el);return [c.borderRadius,c.boxShadow]}),['12px','none']);
    await region.click();
    assert.equal(await page.locator('#mapPref').inputValue(),'岐阜県');
    assert.equal(await page.locator('#mapList article').count(),await page.evaluate(()=>Math.min(50,db.marks.filter(m=>m.pref==='岐阜県').length)));
    await page.getByRole('button',{name:'更新',exact:true}).click();await page.locator('#bundledFeed').click();
    await page.waitForFunction(()=>document.querySelector('#feedResult').textContent.includes('未反映の変更はありません'));
    await page.reload();await page.waitForFunction(()=>storageReady);await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('未反映の変更はありません'));
    assert.deepEqual(await page.evaluate(()=>[db.marks.length,db.photos.length,db.photos[1].note,db.photos[0].date]),[expected,3,'','2026-12-01']);
    // Malformed backup must not display a replacement confirmation or mutate saved data.
    await page.getByRole('button',{name:'設定',exact:true}).click();
    const saved=await page.evaluate(()=>readStored());
    // Export the actual backup through the UI; it must contain the complete catalog,
    // private notes and photographs, not the compact internal storage format.
    const backup=await page.evaluate(()=>JSON.stringify(db));
    const downloadEvent=page.waitForEvent('download');
    await page.locator('#export').click();
    const downloaded=await downloadEvent;
    assert.equal(downloaded.suggestedFilename(),'yuin-backup.json');
    assert.equal(await downloaded.failure(),null);
    const exported=fs.readFileSync(await downloaded.path());
    assert.deepEqual(JSON.parse(exported.toString('utf8')),JSON.parse(backup));
    const badDialog=new Promise(resolve=>page.once('dialog',async d=>{const info=[d.type(),d.message()];await d.accept();resolve(info)}));
    await page.locator('#import').setInputFiles({name:'broken.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({marks:[null],stamps:[],photos:[]}))});
    assert.deepEqual(await badDialog,['alert','バックアップ形式が正しくありません']);
    assert.equal(await page.evaluate(()=>readStored()),saved);
    // Mutate private data, decline an import, then recover from the exported file.
    await page.evaluate(async id=>{const mark=db.marks.find(x=>x.id===id);mark.owned=false;mark.memo='復元前';db.photos[0].note='復元前';if(!await save())throw Error('save failed')},id);
    const changed=await page.evaluate(()=>readStored());
    assert.notEqual(changed,saved);
    const declineDialog=new Promise(resolve=>page.once('dialog',async d=>{const info=[d.type(),d.message()];await d.dismiss();resolve(info)}));
    await page.locator('#import').setInputFiles({name:'cancelled.json',mimeType:'application/json',buffer:exported});
    assert.deepEqual(await declineDialog,['confirm','現在の記録を上書きしますか？']);
    assert.equal(await page.evaluate(()=>readStored()),changed);
    assert.deepEqual(await page.evaluate(id=>[db.marks.find(x=>x.id===id).owned,db.photos[0].note],id),[false,'復元前']);
    const goodDialog=new Promise(resolve=>page.once('dialog',async d=>{const info=[d.type(),d.message()];await d.accept();resolve(info)}));
    await page.locator('#import').setInputFiles({name:'valid.json',mimeType:'application/json',buffer:exported});
    assert.deepEqual(await goodDialog,['confirm','現在の記録を上書きしますか？']);
    await page.waitForFunction(async expected=>!storageBusy&&JSON.stringify(db)===expected&&JSON.stringify(db)===JSON.stringify(unpackStorage(await readStored())),backup);
    assert.deepEqual(JSON.parse(await page.evaluate(()=>JSON.stringify(db))),JSON.parse(backup));
    // Playwright Chromium supports real service workers. WebKit exercises the
    // iPhone-size app and storage flow above; real iOS offline testing remains manual.
    if(engine==='chromium'){
      // Loopback HTTP is a secure context, but the app intentionally registers
      // only on HTTPS in production. Register the unmodified worker explicitly.
      await page.evaluate(async()=>{await navigator.serviceWorker.register('./sw.js');await navigator.serviceWorker.ready});
      await page.reload();await page.waitForFunction(()=>storageReady);
      await page.waitForFunction(()=>!!navigator.serviceWorker.controller);
      shellRevision='<div hidden id="shell-revision-test">current</div>';
      await page.reload();await page.waitForFunction(()=>storageReady);
      assert.equal(await page.locator('#shell-revision-test').count(),1);
      await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('未反映の変更はありません'));
      assert.equal(await page.evaluate(async()=>!!(await caches.match('./updates.json'))),false);
      assert.equal(await page.evaluate(async()=>!!(await caches.match('./fonts/Yomogi-Regular.ttf'))),true);
      // A later offline reload must use the refreshed shell, not the original
      // installed version, and restore the full catalog and private collection.
      await ctx.setOffline(true);
      await page.reload();await page.waitForFunction(()=>storageReady);
      assert.equal(await page.locator('#shell-revision-test').count(),1);
      assert.deepEqual(JSON.parse(await page.evaluate(()=>JSON.stringify(db))),JSON.parse(backup));
      await page.locator('#q').fill('世田谷 若林');
      await page.locator(`[data-owned="${id}"]`).click();
      await page.waitForFunction(()=>!storageBusy);
      assert.equal(await page.evaluate(id=>db.marks.find(m=>m.id===id).owned,id),false);
      await page.reload();await page.waitForFunction(()=>storageReady);
      assert.equal(await page.evaluate(id=>db.marks.find(m=>m.id===id).owned,id),false);
      assert.equal(await page.evaluate(()=>db.photos[0].note),'既存作品');
      await ctx.setOffline(false);
      await page.reload();await page.waitForFunction(()=>storageReady);
      await page.waitForFunction(()=>document.querySelector('#autoStatus').textContent.includes('未反映の変更はありません'));
      console.log('Offline service worker: fresh shell, full saved data, offline collection edit, online recovery passed.');
    }
    await page.getByRole('button',{name:'風景印',exact:true}).click();
    // Large catalog stress: no more than 50 cards per page; date display does not mutate persisted catalog.
    await page.evaluate(()=>{for(let i=0;i<1800;i++)db.marks.push({id:'test-'+i,name:'試験'+i+'郵便局',kind:'風景印',pref:'東京都',start:'2020-01-01',end:'',status:'不明',owned:false});render()});
    await page.locator('#q').fill('試験');
    assert.equal(await page.locator('#results article').count(),50);
    assert.equal(await page.evaluate(()=>db.marks.find(x=>x.id==='test-0').status),'不明');
    // Corrupt local storage must remain untouched, even if a collection action
    // or an official update is attempted. Export the original bytes for recovery.
    const corrupt='{"yuinStorage":999,"unreadable":"original raw data"}';
    await page.evaluate(raw=>writeStored(raw),corrupt);
    await page.reload();await page.waitForFunction(()=>storageReady);
    assert.match(await page.locator('#catalogSummary').textContent(),/保存を停止/);
    await page.locator('#q').fill('世田谷 若林');
    const writeWarning=new Promise(resolve=>page.once('dialog',async d=>{const msg=d.message();await d.accept();resolve(msg)}));
    await page.locator('#results [data-owned]').first().click();
    assert.match(await writeWarning,/上書きを防止/);
    assert.equal(await page.evaluate(()=>readStored()),corrupt);
    await page.getByRole('button',{name:'設定',exact:true}).click();
    const recoveryDownload=page.waitForEvent('download');
    await page.locator('#export').click();
    const recoveryFile=await recoveryDownload;
    assert.equal(recoveryFile.suggestedFilename(),'yuin-recovery.json');
    assert.equal(fs.readFileSync(await recoveryFile.path(),'utf8'),corrupt);
    const recoveryConfirm=new Promise(resolve=>page.once('dialog',async d=>{const msg=d.message();await d.accept();resolve(msg)}));
    await page.locator('#import').setInputFiles({name:'restore.json',mimeType:'application/json',buffer:exported});
    assert.match(await recoveryConfirm,/元のデータを保存済み/);
    await page.waitForFunction(expected=>!storageReadError&&!storageBusy&&JSON.stringify(db)===expected,backup);
    assert.equal(await page.evaluate(async()=>JSON.stringify(unpackStorage(await readStored()))),backup);
    const migrationCtx=await browser.newContext({...devices['iPhone 13'],isMobile:true,hasTouch:true});
    const legacy=JSON.parse(backup);
    const oldPhotos=legacy.photos.slice();
    await migrationCtx.addInitScript(data=>{if(!localStorage.getItem('yuin-biyori-v1'))localStorage.setItem('yuin-biyori-v1',JSON.stringify(data))},{marks:legacy.marks.slice(0,2),stamps:[],photos:oldPhotos});
    const migrated=await migrationCtx.newPage();
    await migrated.goto('http://127.0.0.1:'+server.address().port);
    await migrated.waitForFunction(()=>storageReady);
    assert.equal(await migrated.evaluate(()=>!!storageDB&&!storageReadError),true);
    assert.deepEqual(await migrated.evaluate(()=>db.photos),oldPhotos);
    // Simulate 30 substantial photographs (over 5 MB) and verify persistence after restart.
    assert.equal(await migrated.evaluate(async()=>{for(let i=0;i<30;i++)db.photos.push({id:'large-'+i,mark:'',note:'容量試験',image:'data:image/jpeg;base64,'+'A'.repeat(220000)});return await save()}),true);
    await migrated.reload();await migrated.waitForFunction(()=>storageReady);
    assert.equal(await migrated.evaluate(()=>db.photos.length),oldPhotos.length+30);
    assert.deepEqual(await migrated.evaluate(n=>db.photos.slice(0,n),oldPhotos.length),oldPhotos);
    await migrationCtx.close();
    assert.deepEqual(errors,[]);
    console.log('Mobile browser ('+engine+'): all 23+ assertions passed (updates, pagination, search, photos, map, reload, backup download/cancel/recovery, large catalog, no errors).');
  }finally{await browser.close();server.close()}
})().catch(e=>{console.error(e);server.close();process.exitCode=1})
