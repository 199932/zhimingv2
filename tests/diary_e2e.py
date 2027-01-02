#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
知命V2 统一日记 v3 全流程测试（测试先行编写；需先 node build.js 产出最新分块）。
覆盖：迁移、存储冲突与心情口径、IndexedDB 真落盘、同日碎片与回收站、搜索/那年今日、
灵感与今日引子、照片压缩与跨设备备份还原、语音降级、保存失败不假报、AES-GCM 信封加密、
恢复码一次性轮换、WebAuthn 真签名校验、全站加密/明文保险箱兼容、多入口与成长页双布局、主题对比度与触控。

用法：python3 tests/diary_e2e.py
"""
import functools
import signal
import json
import re
import socket
import struct
import sys
import threading
import time
import zlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _png(w, h):
    row = b'\x00' + (b'\x88\x44\x22' * w)
    raw = row * h

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n'
            + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 6))
            + chunk(b'IEND', b''))


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True
    def handle_error(self, request, client_address):
        pass


def start_server():
    s = socket.socket()
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    httpd = QuietServer(('127.0.0.1', port), functools.partial(QuietHandler, directory=str(ROOT)))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


RESULTS = []
ALL_CTXS = []


def check(name, ok, detail=''):
    RESULTS.append((name, bool(ok)))
    print(('  PASS ' if ok else '  FAIL ') + name + (('  -- ' + str(detail)[:360]) if (detail and not ok) else ''))


class _GroupTimeout(Exception):
    pass


def _alarm_handler(signum, frame):
    raise _GroupTimeout('group exceeded 75s')


signal.signal(signal.SIGALRM, _alarm_handler)


def run_group(title, fn):
    print('\n== ' + title + ' ==', flush=True)
    signal.alarm(75)
    try:
        fn()
    except Exception as e:
        import traceback
        check(title + ' 组内无未捕获异常', False, repr(e) + ' ' + traceback.format_exc(limit=2))
    finally:
        signal.alarm(0)
        for c in ALL_CTXS:
            try:
                c.close()
            except Exception:
                pass
        del ALL_CTXS[:]


def js(pg, code, arg=None):
    try:
        body = '(async()=>{' + code + '})()'
        raced = 'Promise.race([' + body + ', new Promise(function(_,rej){setTimeout(function(){rej(new Error("EVAL_TIMEOUT"));},15000);})])'
        if arg is None:
            r = pg.evaluate('() => ' + raced)
        else:
            r = pg.evaluate('(arg) => { var arg0=arg; return ' + raced + '; }', arg)
        return r if isinstance(r, dict) else {'_val': r}
    except Exception as e:
        return {'_err': str(e)[:500]}


def open_clean(browser, seed_js=None, init_js=None, viewport=None):
    ctx = browser.new_context(viewport=viewport or {'width': 390, 'height': 844}, service_workers='block', accept_downloads=True)
    ctx.set_default_timeout(5000)
    if init_js:
        ctx.add_init_script(init_js)
    ALL_CTXS.append(ctx)
    pg = ctx.new_page()
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(BASE + '/robots.txt', wait_until='domcontentloaded', timeout=30000)
    if seed_js:
        pg.evaluate(seed_js)
    pg.goto(BASE + '/index.html?t=' + str(time.time()), wait_until='domcontentloaded', timeout=45000)
    pg.wait_for_timeout(1400)
    return ctx, pg, errs


def idb_all(pg, store):
    return pg.evaluate("""(store)=>new Promise(function(resolve){
      var req=indexedDB.open('zhiming_diary_v3');
      req.onerror=function(){ resolve([]); };
      req.onsuccess=function(){
        var db=req.result;
        try{
          if(!db.objectStoreNames.contains(store)){ db.close(); resolve([]); return; }
          var tx=db.transaction(store,'readonly');
          var r=tx.objectStore(store).getAll();
          r.onsuccess=function(){
            function clean(x){
              if(x instanceof Blob) return {__blob:true,size:x.size,type:x.type};
              if(x instanceof ArrayBuffer) return {__buf:true,size:x.byteLength,head:Array.from(new Uint8Array(x).slice(0,3))};
              if(Array.isArray(x)) return x.map(clean);
              if(x&&typeof x==='object'){ var o={}; Object.keys(x).forEach(function(k){o[k]=clean(x[k]);}); return o; }
              return x;
            }
            var out=r.result||[]; db.close(); resolve(clean(out));
          };
          r.onerror=function(){ db.close(); resolve([]); };
        }catch(e){ try{db.close();}catch(_){} resolve([]); }
      };
    })""", store)


def wait_until(pg, fn_js, timeout_ms=10000):
    end = time.time() + timeout_ms / 1000
    while time.time() < end:
        try:
            if pg.evaluate(fn_js):
                return True
        except Exception:
            pass
        pg.wait_for_timeout(120)
    return False


def contrast_js():
    return """
    function lum(rgb){
      var m=String(rgb||'').match(/(\\d+)[,\\s]+(\\d+)[,\\s]+(\\d+)/); if(!m) return 1;
      var v=[+m[1]/255,+m[2]/255,+m[3]/255].map(function(x){return x<=0.03928?x/12.92:Math.pow((x+0.055)/1.055,2.4);});
      return 0.2126*v[0]+0.7152*v[1]+0.0722*v[2];
    }
    function ratio(a,b){var l1=lum(a),l2=lum(b);return (Math.max(l1,l2)+0.05)/(Math.min(l1,l2)+0.05);}
    function bgOf(el){var p=el;while(p){var bg=getComputedStyle(p).backgroundColor;if(bg&&bg!=='rgba(0, 0, 0, 0)'&&bg!=='transparent')return bg;p=p.parentElement;}return 'rgb(255,255,255)';}
    """


# ---------------- 1. 纯函数与无损迁移 ----------------
def test_pure_and_migration(browser):
    ctx, pg, errs = open_clean(browser)
    r = js(pg, """
      await window.__ensureMod('diary');
      await window.ZhimingDiary.ready();
      var u=window.ZhimingDiary.util;
      var v1=u.migrateRaw({hbd:{v:1,curBookId:'b1',books:[{id:'b1',name:'手札',roles:[{id:'r1',name:'我'},{id:'r2',name:'内心'}]}],
        entries:{e1:{id:'e1',bookId:'b1',date:'2026-12-31',title:'跨年',items:[
          {type:'msg',roleId:'r1',text:'你好'},{type:'nar',text:'旁白'},{type:'msg',roleId:'r2',text:'晚安'}],draft:'补一句'}}},diary:null,todayStr:'2027-01-02'});
      var ts1=new Date(2026,11,5,12,0).getTime();
      var v2=u.migrateRaw({hbd:{v:2,curBookId:'bA',books:[
        {id:'bA',name:'长卷',content:'开头无日期段\\n\\n【2026-12-01】 冬\\n第一段\\n\\n【2026-12-03】\\n第三段',createdAt:ts1-99999,updatedAt:ts1},
        {id:'bB',name:'空本',content:'',createdAt:ts1-88888,updatedAt:ts1-88888}
      ]},diary:null,todayStr:'2027-01-02'});
      var v2all=v2.entries.filter(function(e){return e.bookId==='bA';}).map(function(e){return (e.title||'')+' '+e.content;}).join(' ');
      var nonSpace=v2all.replace(/\\s+/g,'').length;
      var dm=u.migrateRaw({hbd:null,diary:{'2026-12-01':{moodIndex:3,note:'思考日'},'😄':{note:'异常键笔记'}},todayStr:'2027-01-02'});
      var big=new Uint8Array(200000); for(var i=0;i<big.length;i++) big[i]=i%251;
      var b64=u.bytesToB64(big), back=u.b64ToBytes(b64);
      return {wc:u.countChars(' a\\n中 文 '), m0:u.moodFromIndex(0), m2:u.moodFromIndex(2), m3:u.moodFromIndex(3), m4:u.moodFromIndex(4), mBad:u.moodFromIndex(-1),
        v1n:v1.books.length, v1e:v1.entries.length, v1date:v1.entries[0]&&v1.entries[0].date, v1title:v1.entries[0]&&v1.entries[0].title,
        v1content:v1.entries[0]&&v1.entries[0].content,
        v2books:v2.books.length, v2bBookCount:v2.entries.filter(function(e){return e.bookId==='bB';}).length,
        v2dates:v2.entries.filter(function(e){return e.bookId==='bA';}).map(function(e){return e.date;}).sort(), v2nonSpace:nonSpace,
        dmDate:dm.entries.filter(function(e){return e.content.indexOf('思考日')>=0;})[0].date,
        dmMood:dm.entries.filter(function(e){return e.content.indexOf('思考日')>=0;})[0].mood,
        rescued:dm.entries.some(function(e){return e.date==='2027-01-02' && e.content.indexOf('异常键笔记')>=0;}),
        b64ok:back.length===200000 && back[0]===0 && back[99999]===big[99999] && back[199999]===big[199999]};
    """)
    check('纯函数：字数/心情换算（思考→3平静）与异常下标拒绝', r.get('wc') == 3 and r.get('m0') == 1 and r.get('m2') == 3 and r.get('m3') == 3 and r.get('m4') == 5 and r.get('mBad') is None, r)
    check('v1 迁移：保留标题/角色名/旁白/草稿并留在原日期不串拼',
          r.get('v1n') == 1 and r.get('v1e') == 1 and r.get('v1date') == '2026-12-31' and r.get('v1title') == '跨年'
          and r.get('v1content') == '我：你好\n旁白\n内心：晚安\n补一句', r)
    check('v2 迁移：按【日期】标题拆回按天篇目、前缀段按更新日归档、空本不造空篇、字符守恒',
          r.get('v2books') == 2 and r.get('v2bBookCount') == 0 and r.get('v2dates') == ['2026-12-01', '2026-12-03', '2026-12-05'] and r.get('v2nonSpace') == 13, r)
    check('旧对象字典迁移：moodIndex 映射正确、非日期异常键文字被救回今天',
          r.get('dmDate') == '2026-12-01' and r.get('dmMood') == 3 and r.get('rescued') is True, r)
    check('大块二进制 Base64 分块往返不爆栈', r.get('b64ok') is True, r)

    der_r = js(pg, """var u=window.ZhimingDiary.util;
      var kp=await crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},false,['sign','verify']);
      var raw=new Uint8Array(await crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},kp.privateKey,new TextEncoder().encode('abc')));
      function encInt(u8){ var i=0; while(i<u8.length-1 && u8[i]===0) i++; var s=u8.slice(i); if(s[0]&128){ var t=new Uint8Array(s.length+1); t.set(s,1); s=t; }
        return new Uint8Array([2,s.length].concat(Array.from(s))); }
      var a=encInt(raw.slice(0,32)), b=encInt(raw.slice(32));
      var seq=new Uint8Array(2+a.length+b.length); seq[0]=48; seq[1]=a.length+b.length; seq.set(a,2); seq.set(b,2+a.length);
      var out=u.derToRaw64(seq); var ok=out.length===64 && out.every(function(x,i){return x===raw[i];});
      return {ok:ok, len:out.length};""")
    check('ECDSA 签名 DER→raw64 解码与 WebCrypto 原始签名逐字节一致', der_r.get('ok') is True, der_r)
    check('纯函数组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()

    # 真实 localStorage 混合迁移：幂等 + 原始快照留存 + 清旧明文
    ctx, pg, errs = open_clean(browser, seed_js=r"""
      localStorage.setItem('zhiming_v2_hbd_v1', JSON.stringify({v:2,curBookId:'b1',books:[
        {id:'b1',name:'生活手札',content:'【2026-11-01】 第一天\n正文甲',createdAt:1762000000000,updatedAt:1762000100000}
      ]}));
      localStorage.setItem('zhiming_v2_diary', JSON.stringify({'2026-11-01':{moodIndex:1,note:'月历备注'}}));
    """)
    r = js(pg, """
      await window.__ensureMod('diary');
      await window.ZhimingDiary.reload();
      var before=window.ZhimingDiary.getEntries().length;
      await window.ZhimingDiary.reload();
      var after=window.ZhimingDiary.getEntries().length;
      var arr=JSON.parse(localStorage.getItem('zhiming_v2_diary'));
      var day=window.ZhimingDiary.getByDate('2026-11-01');
      return {before:before, after:after, isArr:Array.isArray(arr), oldHbd:localStorage.getItem('zhiming_v2_hbd_v1'),
        dayN:day.length, dayMood:day[0]&&day[0].mood,
        hasA:day.some(function(e){return e.content.indexOf('正文甲')>=0;}),
        hasB:day.some(function(e){return e.content.indexOf('月历备注')>=0;})};
    """)
    backs = idb_all(pg, 'backups')
    check('真实迁移：数组合并幂等、LS 恒为数组、清掉 hbd 旧明文键、IDB 留有原始备份快照',
          r.get('before') == r.get('after') and r.get('isArr') is True and r.get('oldHbd') is None and len(backs) >= 1
          and r.get('dayN') == 1 and r.get('dayMood') == 2 and r.get('hasA') and r.get('hasB'), {'r': r, 'backs': len(backs)})
    check('迁移组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 2. 心情打卡 bug、存储冲突、自动保存、防串稿、碎片回收 ----------------
def test_editor_and_legacy(browser):
    ctx, pg, errs = open_clean(browser)
    r = js(pg, """
      await window.openDiaryCheckin();
      await new Promise(function(r){setTimeout(r,150);});
      var oldBox=getComputedStyle(document.getElementById('diaryCheckinBox')).display;
      var m=document.getElementById('hbdModal');
      return {oldBox:oldBox, unified:!!m, ta:!!(m&&m.querySelector('[data-dj-ta]')),
        moodBtns:m?m.querySelectorAll('[data-dj-mood]').length:0, tabs:m?m.querySelectorAll('[data-dj-tab]').length:0,
        initEntries:window.ZhimingDiary?window.ZhimingDiary.getEntries().length:-1};
    """)
    check('旧「心情打卡」入口进入统一写作界面且默认不造空白日记、底部仅 3 标签',
          r.get('oldBox') == 'none' and r.get('unified') and r.get('ta') and r.get('moodBtns') >= 5 and r.get('tabs') == 3 and r.get('initEntries') == 0, r)

    # 在统一界面里完成心情+文字打卡，验证不再写出空 {}
    try:
        pg.click('#hbdModal [data-dj-mood="2"]', timeout=4000)
        ta_sel = '#hbdModal [data-dj-ta]'
        pg.click(ta_sel, timeout=4000)
        pg.keyboard.type('心情打卡正文')
    except Exception as e:
        check('打卡页可点选心情并输入正文', False, repr(e)[:200])
    r = js(pg, """
      await window.confirmDiaryCheckin();
      var raw=localStorage.getItem('zhiming_v2_diary'), arr=JSON.parse(raw);
      var es=window.ZhimingDiary.getEntries();
      var mine=es.filter(function(e){return e.content.indexOf('心情打卡正文')>=0;})[0];
      return {raw:raw, isArr:Array.isArray(arr), len:mine?undefined:es.length, mood:mine&&mine.mood,
        mirrorMood:Array.isArray(arr)&&arr.length?arr[0].mood:null,
        getEntriesArr:Array.isArray(window.getDiaryEntries()), modalClosed:getComputedStyle(document.getElementById('hbdModal')).display==='none',
        streakType:typeof window.calcDiaryStreak()};
    """)
    check('打卡落盘：选中的心情 2 与正文写入 IDB 和数组镜像、弹窗关闭、旧统计不抛错',
          r.get('isArr') is True and r.get('mood') == 2 and r.get('mirrorMood') == 2 and r.get('getEntriesArr') and r.get('modalClosed') and r.get('streakType') == 'number', r)

    # 月历旧函数与五参数签名兼容 + linkDiaryToHist 不串改正文
    r = js(pg, """
      var t=window.ZhimingDiary.util.todayStr();
      await window.saveDiaryEntry('😃',2,'五参兼容测试',['标签A'],{bed:'23:00',q:4});
      await window.saveDiaryEntry('2027-03-04',{moodIndex:1, note:'关联时原有正文'});
      var five=window.ZhimingDiary.getByDate(t).filter(function(e){return e.content.indexOf('五参兼容测试')>=0;})[0]||{};
      var ld=window.loadDiaryEntry(t);
      window.linkDiaryToHist('2027-03-04','hist_link_1');
      await window.ZhimingDiary.flush();
      await new Promise(function(r){setTimeout(r,600);});
      var d4=window.ZhimingDiary.getByDate('2027-03-04')[0]||{};
      return {m5:five.mood, note5:five.content||'', tag5:(five.tags||[]).indexOf('标签A')>=0, bed5:five.bed, sq5:five.sq, ldNote:ld.note,
        m4:d4.mood, linked:d4.linkedHistId, content4:d4.content, isArr:Array.isArray(window.getDiaryEntries())};
    """)
    check('旧 saveDiaryEntry 五参兼容（今天/心情/文字/标签/睡眠不丢）、日期+moodIndex 适配，linkDiaryToHist 不覆盖正文',
          r.get('m5') == 2 and '五参兼容测试' in (r.get('note5') or '') and r.get('tag5') and r.get('bed5') == '23:00' and r.get('sq5') == 4
          and '五参兼容测试' in (r.get('ldNote') or '') and r.get('m4') == 2 and r.get('isArr')
          and r.get('linked') == 'hist_link_1' and r.get('content4') == '关联时原有正文', r)

    # 防串稿：连续切换日期/本子不等防抖，再 flush
    r = js(pg, """
      var Z=window.ZhimingDiary;
      await Z.open({view:'today', date:'2027-04-10'});
      await new Promise(function(r){setTimeout(r,150);});
      var ta=document.querySelector('#hbdModal [data-dj-ta]');
      ta.focus(); ta.value='留在十号的字'; ta.dispatchEvent(new Event('input',{bubbles:true}));
      document.querySelector('#hbdModal [data-dj="prev-day"]').click();
      await new Promise(function(r){setTimeout(r,100);});
      var ta2=document.querySelector('#hbdModal [data-dj-ta]');
      ta2.value='落在九号的字'; ta2.dispatchEvent(new Event('input',{bubbles:true}));
      await Z.flush();
      var d10=Z.getByDate('2027-04-10'), d9=Z.getByDate('2027-04-09');
      // 同日碎片：再记一条后胶囊出现；两步删除进回收站并可恢复/到期清理
      await Z.setCurrentDate('2027-04-10');
      await Z.insertFragment();
      var ta3=document.querySelector('#hbdModal [data-dj-ta]');
      ta3.value='十号第二条'; ta3.dispatchEvent(new Event('input',{bubbles:true}));
      await Z.flush();
      var frVisible=(function(){var el=document.querySelector('#hbdModal [data-dj-fragments]');return el&&getComputedStyle(el).display!=='none';})();
      var listBefore=Z.getByDate('2027-04-10');
      var victim=listBefore[listBefore.length-1].id;
      document.querySelector('#hbdModal [data-dj="delete-entry"]').click();
      await new Promise(function(r){setTimeout(r,80);});
      var arm=document.querySelector('#hbdModal [data-dj="confirm-delete"]');
      var stillActive=Z.getByDate('2027-04-10').length===2;
      if(arm) arm.click();
      await new Promise(function(r){setTimeout(r,250);});
      var afterDel=Z.getByDate('2027-04-10').length;
      var trash=Z.getEntries({includeTrash:true}).filter(function(e){return e.id===victim && e.deletedAt;})[0];
      await Z.restoreEntry(victim);
      var restored=Z.getByDate('2027-04-10').length;
      await Z.moveEntryToTrash(victim);
      await Z.purgeTrash(Date.now()+31*86400000);
      var purged=!Z.getEntries({includeTrash:true}).some(function(e){return e.id===victim;});
      return {c10:d10.map(function(e){return e.content;}), c9:d9.map(function(e){return e.content;}), frVisible:frVisible,
        stillActive:stillActive, afterDel:afterDel, trash:!!trash, restored:restored, purged:purged,
        singleFrHiddenAfterPurge:Z.getByDate('2027-04-10').length===1};
    """)
    check('切日期不串稿：十号与九号草稿各自精确落库', r.get('c10') == ['留在十号的字'] and r.get('c9') == ['落在九号的字'], r)
    check('同日碎片胶囊按需出现；回收站两次点击才删除、可恢复、30 天到期清理',
          r.get('frVisible') and r.get('stillActive') and r.get('afterDel') == 1 and r.get('trash') and r.get('restored') == 2 and r.get('purged') and r.get('singleFrHiddenAfterPurge'), r)
    check('编辑/旧接口组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 3. 搜索、那年今日、模板、今日引子、占卜引用 ----------------
def test_search_prompts_history(browser):
    ctx, pg, errs = open_clean(browser, seed_js=r"""
      var now=Date.now();
      localStorage.setItem('zhiming_v2_history', JSON.stringify([
        {id:'hist_d1',ts:now-10000,type:'tarot',accuracy:'pending',input:{cards:[{id:0,reversed:false}]},result:{},note:'今日之问'}
      ]));
    """)
    r = js(pg, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary, now=new Date(), y=now.getFullYear(), m=now.getMonth()+1, d=now.getDate();
      function pad(n){return n<10?'0'+n:''+n;}
      var lastY=(y-1)+'-'+pad(m)+'-'+pad(d), todayS=y+'-'+pad(m)+'-'+pad(d);
      await Z.ready();
      await Z.saveEntry({date:lastY, content:'南山咖啡馆见老友', tags:['咖啡','朋友'], favorite:true, createdAt:now-100000, updatedAt:now-100000});
      await Z.saveEntry({date:todayS, content:'今年今日的另一篇加班', tags:['工作'], mood:4});
      var onThis=Z.getOnThisDay(todayS);
      var s1=Z.search('咖啡'), sTag=Z.search('朋友'), sFav0=Z.search('咖啡',{fav:false});
      // 灵感模板：不覆盖前文、同模板防重复刷屏
      await Z.open({view:'today', date:todayS});
      await new Promise(function(r){setTimeout(r,180);});
      var ta=document.querySelector('#hbdModal [data-dj-ta]');
      ta.value='保留前文'; ta.dispatchEvent(new Event('input',{bubbles:true}));
      var first=await Z.applyTemplate('gratitude');
      var second=await Z.applyTemplate('gratitude');
      var valAfter=ta.value;
      await Z.insertTodayContext();
      var al=window.buildAlmanac(new Date());
      var valCtx=ta.value;
      await Z.flush();
      return {onThisN:onThis.length, onThisLast:onThis.some(function(e){return e.content==='南山咖啡馆见老友';}),
        s1:s1.length===1 && s1[0].content==='南山咖啡馆见老友', tagHit:sTag.length===1, fav0:sFav0.length===0,
        first:first, second:second, prefixKept:valAfter.indexOf('保留前文')===0,
        promptCount:valAfter.split('今天值得感谢的三件事：').length-1,
        ctxHasGz:valCtx.indexOf(al.dayGZ)>=0 && (!al.yi.length || valCtx.indexOf(al.yi[0])>=0), ctxKept:valCtx.indexOf('保留前文')>=0};
    """)
    check('那年今日只含往年同月同日（不含今年今天）；正文/标签/收藏筛选准确',
          r.get('onThisN') == 1 and r.get('onThisLast') and r.get('s1') and r.get('tagHit') and r.get('fav0'), r)
    check('灵感模板保留前文且防重复插入；今日引子带真实日柱干支/宜忌并保留前文',
          r.get('first') is True and r.get('second') is False and r.get('promptCount') == 1 and r.get('prefixKept') and r.get('ctxHasGz') and r.get('ctxKept'), r)

    # 翻一翻 UI：搜索框输入后不失焦、结果实时收敛；那年今日卡可见
    r = js(pg, """
      document.querySelector('#hbdModal [data-dj-tab="timeline"]').click();
      await new Promise(function(r){setTimeout(r,100);});
      var inp=document.querySelector('#hbdModal [data-dj-search]');
      inp.focus(); inp.value='咖啡'; inp.dispatchEvent(new Event('input',{bubbles:true}));
      await new Promise(function(r){setTimeout(r,260);});
      var cards=document.querySelectorAll('#hbdModal [data-dj-entry-card]');
      var txt=document.querySelector('#hbdModal [data-dj-list]').textContent;
      inp.value=''; inp.dispatchEvent(new Event('input',{bubbles:true}));
      await new Promise(function(r){setTimeout(r,260);});
      var mem=document.querySelector('#hbdModal [data-dj-onthisday]');
      return {focused:document.activeElement===inp, oneCard:cards.length===1 && txt.indexOf('南山咖啡馆')>=0,
        onThisCard:!!(mem && getComputedStyle(mem).display!=='none' && mem.textContent.indexOf('南山咖啡馆')>=0)};
    """)
    check('翻一翻 UI 搜索不失焦、结果精确收敛、清空后「那年今日」卡展示往年内容',
          r.get('focused') and r.get('oneCard') and r.get('onThisCard'), r)

    # 旧占卜日记入口：进入统一应用、当日占卜抽屉默认展开且可引用进正文
    r = js(pg, """
      window.closeStoryDiary();
      await window.openDiaryModal();
      await new Promise(function(r){setTimeout(r,200);});
      var oldDisp=getComputedStyle(document.getElementById('diaryModal')).display;
      var dr=document.querySelector('#hbdModal [data-dj-history-drawer]');
      var drawerOpen=dr && getComputedStyle(dr).display!=='none';
      var ta=document.querySelector('#hbdModal [data-dj-ta]');
      ta.value='原正文'; ta.dispatchEvent(new Event('input',{bubbles:true}));
      var qb=document.querySelector('#hbdModal [data-dj="quote-hist"]');
      if(qb) qb.click();
      await new Promise(function(r){setTimeout(r,100);});
      return {oldDisp:oldDisp, newOpen:getComputedStyle(document.getElementById('hbdModal')).display!=='none',
        drawerOpen:drawerOpen, quoted:ta.value.indexOf('原正文')===0 && ta.value.length>3, hasQuoteBtn:!!qb};
    """)
    check('旧 openDiaryModal 兼容：开统一界面+展开当日占卜抽屉+一键引用不覆盖正文、旧弹窗不弹',
          r.get('oldDisp') == 'none' and r.get('newOpen') and r.get('drawerOpen') and r.get('hasQuoteBtn') and r.get('quoted'), r)
    check('检索/灵感/占卜组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 4. 照片压缩持久化、语音降级、写失败不假报 ----------------
def test_media_voice_quota(browser):
    png = _png(2400, 1800)
    ctx, pg, errs = open_clean(browser)
    try:
        pg.evaluate("window.openStoryDiary()")
        pg.wait_for_selector('#hbdModal [data-dj-ta]', state='visible', timeout=8000)
        pg.set_input_files('#hbdModal input[data-dj-photo-input]', files=[{'name': 'big.png', 'mimeType': 'image/png', 'buffer': png}])
    except Exception as e:
        check('照片入口与文件选择框可用', False, repr(e)[:200])
    ok_wait = wait_until(pg, "!!document.querySelector('#hbdModal [data-dj-photo-strip] img')", 12000)
    pg.wait_for_timeout(600)
    rows = idb_all(pg, 'photos')
    es = pg.evaluate("window.ZhimingDiary ? window.ZhimingDiary.getEntries() : []")
    p0 = rows[0] if rows else {}
    check('照片压缩：2400×1800 等比缩到 1600×1200、只存 IndexedDB、无文字纯图片也成完整篇',
          ok_wait and len(rows) == 1 and p0.get('width') == 1600 and p0.get('height') == 1200 and (p0.get('size') or 0) > 0
          and len(es) == 1 and es[0].get('content') == '' and len(es[0].get('photos') or []) == 1,
          {'rows': [{'w': x.get('width'), 'h': x.get('height'), 'size': x.get('size')} for x in rows], 'esN': len(es)})

    # 刷新后 Blob 仍能显示真实图像
    pg.reload(wait_until='domcontentloaded')
    pg.wait_for_timeout(1500)
    r = js(pg, """
      await window.openStoryDiary();
      await new Promise(function(r){setTimeout(r,300);});
      var img=document.querySelector('#hbdModal [data-dj-photo-strip] img');
      if(!img) return {img:false};
      await new Promise(function(res){ if(img.complete) res(); else { img.onload=res; img.onerror=res; setTimeout(res,4000); } });
      return {img:true, nw:img.naturalWidth, src:(img.getAttribute('src')||'').slice(0,5)};
    """)
    check('照片刷新持久化：重开后 Blob URL 可解码出 1600 宽真实图像', r.get('img') and r.get('nw') == 1600 and r.get('src') == 'blob:', r)
    ctx_nv, pg_nv, errs_nv = open_clean(browser, init_js="(function(){try{Object.defineProperty(window,'SpeechRecognition',{value:undefined,configurable:true});Object.defineProperty(window,'webkitSpeechRecognition',{value:undefined,configurable:true});}catch(e){window.SpeechRecognition=undefined;window.webkitSpeechRecognition=undefined;}})();")
    try:
        pg_nv.evaluate("window.openStoryDiary()")
        pg_nv.wait_for_selector('#hbdModal [data-dj-ta]', state='visible', timeout=8000)
    except Exception:
        pass
    check('浏览器无语音接口时语音按钮隐藏', pg_nv.locator('#hbdModal [data-dj="voice"]').count() == 0, pg_nv.locator('#hbdModal [data-dj="voice"]').count())
    ctx_nv.close()

    # IDB 写失败：不假报已保存，恢复后可重试成功
    r = js(pg, """
      window.__origPut=IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put=function(){ if(this.name==='entries') throw new DOMException('simulated quota','QuotaExceededError'); return window.__origPut.apply(this,arguments); };
      var ta=document.querySelector('#hbdModal [data-dj-ta]');
      ta.focus(); ta.value='失败也要留住我的草稿'; ta.dispatchEvent(new Event('input',{bubbles:true}));
      await new Promise(function(r){setTimeout(r,600);});
      var stEl=document.querySelector('#hbdModal [data-dj-save-status]');
      var failedTxt=stEl?stEl.textContent:'';
      var retry=document.querySelector('#hbdModal [data-dj="retry-save"]');
      var retryShown=!!(retry && retry.getBoundingClientRect().width>0);
      IDBObjectStore.prototype.put=window.__origPut;
      if(retry) retry.click();
      await new Promise(function(r){setTimeout(r,700);});
      var st2=stEl?stEl.textContent:'';
      var found=window.ZhimingDiary.getEntries().some(function(e){return e.content==='失败也要留住我的草稿';});
      return {failedTxt:failedTxt, retryShown:retryShown, st2:st2, found:found};
    """)
    check('落库失败诚实显示「保存失败」与重试按钮，恢复存储后点重试真实写入',
          r.get('failedTxt') == '保存失败' and r.get('retryShown') and r.get('st2') == '已保存' and r.get('found'), r)
    check('媒体/配额组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()

    # 语音模拟浏览器外部边界：真实处理 interim/final 与 network 降级
    sr_init = r"""
      window.__srList=[];
      window.SpeechRecognition=window.webkitSpeechRecognition=function(){
        this.lang=''; this.interimResults=false; this.continuous=true; this.onresult=null; this.onerror=null; this.onend=null;
        this.started=false; window.__srList.push(this);
      };
      window.SpeechRecognition.prototype=window.webkitSpeechRecognition.prototype;
      window.SpeechRecognition.prototype.start=function(){this.started=true;};
      window.SpeechRecognition.prototype.stop=function(){this.started=false; if(this.onend) this.onend({});};
      window.SpeechRecognition.prototype.abort=function(){this.started=false;};
    """
    ctx, pg, errs = open_clean(browser, init_js=sr_init)
    try:
        pg.evaluate("window.openStoryDiary()")
        pg.wait_for_selector('#hbdModal [data-dj-ta]', state='visible', timeout=8000)
    except Exception as e:
        check('语音测试编辑框可打开', False, repr(e)[:200])
    r = js(pg, """
      var ta=document.querySelector('#hbdModal [data-dj-ta]');
      ta.value='前半后半'; ta.focus(); ta.setSelectionRange(2,2);
      document.querySelector('#hbdModal [data-dj="voice"]').click();
      await new Promise(function(r){setTimeout(r,80);});
      var inst=window.__srList[window.__srList.length-1];
      function evRes(text,isFinal){ return {resultIndex:0, results:Object.assign([{0:{transcript:text},length:1,isFinal:isFinal}],{length:1})}; }
      inst.onresult(evRes('语音',false));
      var interimVal=ta.value;
      inst.onresult(evRes('语音内容',true));
      var finalVal=ta.value;
      inst.onerror({error:'network'});
      await new Promise(function(r){setTimeout(r,120);});
      var btn=document.querySelector('#hbdModal [data-dj="voice"]');
      var btnHidden=!btn || getComputedStyle(btn).display==='none';
      var hint=(document.querySelector('#hbdModal')||{}).innerText||'';
      return {lang:inst.lang, interimVal:interimVal, finalVal:finalVal, btnHidden:btnHidden, hint:hint.indexOf('键盘')>=0};
    """)
    check('语音转写：中文设置、interim 被 final 原位替换不重复、network 错误隐藏按钮并提示键盘语音',
          r.get('lang') == 'zh-CN' and r.get('interimVal') == '前半语音后半' and r.get('finalVal') == '前半语音内容后半' and r.get('btnHidden') and r.get('hint'), r)
    check('语音组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 5. 真加密、隐私镜像、恢复码轮换、跨设备/合并备份 ----------------
def test_crypto_and_backups(browser):
    ctx, pg, errs = open_clean(browser, seed_js="""
      localStorage.setItem('zhiming_v2_diary', JSON.stringify([{date:'2027-01-01',mood:3,note:'迁移前机密Q'}]));
    """)
    r = js(pg, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-02', content:'机密正文_xyz789', tags:['秘密标签abc'], mood:2, bed:'23:10'});
      var cvs=document.createElement('canvas'); cvs.width=400; cvs.height=300;
      var cx=cvs.getContext('2d'); cx.fillStyle='#7a3b2e'; cx.fillRect(0,0,400,300);
      var pblob=await new Promise(function(r){cvs.toBlob(r,'image/png');});
      await Z.addPhotoFile(new File([pblob],'secret.png',{type:'image/png'}));
      await Z.flush();
      var en=await Z.enableLock('DiaryPass!123');
      var secGet=[];
      try{ secGet=await new Promise(function(res){
        var done=false; function fin(v){if(!done){done=true;res(v);}}
        var q=indexedDB.open('zhiming_diary_v3'); q.onerror=function(){fin([]);};
        q.onsuccess=function(){var db=q.result;try{if(!db.objectStoreNames.contains('entries')){db.close();fin([]);return;}
          var t=db.transaction('entries').objectStore('entries').getAll();t.onsuccess=function(){db.close();fin(t.result);};t.onerror=function(){db.close();fin([]);};
        }catch(e){db.close();fin([]);}};
        setTimeout(function(){fin([]);},2500);
      }); }catch(e){}
      var lsRaw=localStorage.getItem('zhiming_v2_diary')||'';
      return {enOk:en&&en.ok, code:en&&en.recoveryCode, unlockedAfterEnable:!Z.isLocked(), allEnc:secGet.length>0 && secGet.every(function(x){return x.enc===1 && !x.content && !x.bookId;}),
        rawNoSecret:JSON.stringify(secGet).indexOf('机密正文_xyz789')<0 && JSON.stringify(secGet).indexOf('秘密标签abc')<0,
        lsNoSecret:lsRaw.indexOf('机密正文_xyz789')<0 && lsRaw.indexOf('秘密标签abc')<0,
        weakReject:(await Z.enableLock('12345')).ok===false};
    """)
    check('开启密码锁：6 位以下拒绝；开启后原文明密文落 IDB（enc:1）、LS 镜像与所有文本不含正文/标签机密',
          r.get('enOk') and r.get('weakReject') and r.get('allEnc') and r.get('rawNoSecret') and r.get('lsNoSecret') and r.get('unlockedAfterEnable'), r)

    photos_enc = idb_all(pg, 'photos')
    photo_ok = (len(photos_enc) >= 1 and all(x.get('enc') == 1 for x in photos_enc)
                and all(bool(x.get('ct')) and not str(x.get('ct', '')).startswith('/9j/') for x in photos_enc))
    check('照片加密落库：IDB 中没有明文 JPEG 或原始 Blob，全部 enc=1', photo_ok, photos_enc)
    backs_enc = idb_all(pg, 'backups')
    backs_str = json.dumps(backs_enc, ensure_ascii=False)
    check('开启密码锁后 IDB backups 迁移前快照也被加密（无迁移前机密明文残留）',
          '迁移前机密Q' not in backs_str and len(backs_enc) >= 1, backs_str[:180])

    r = js(pg, """
      var Z=window.ZhimingDiary;
      await Z.lock();
      await window.openStoryDiary();
      var lockScreen=!!document.querySelector('#hbdModal [data-dj-lock-screen]');
      var bodyTxt=document.body.innerText;
      var oldReader=typeof window._zmTodayDiary==='function'?window._zmTodayDiary():null;
      var exportWhileLocked=await Z.exportEncryptedBackup('DiaryPass!123');
      window.__diaryBkText=exportWhileLocked.text;
      return {locked:Z.isLocked(), lockScreen:lockScreen, leakInDom:bodyTxt.indexOf('机密正文_xyz789')>=0 || bodyTxt.indexOf('秘密标签abc')>=0,
        noteApi:Z.getNoteForDate('2027-01-02'), oldNote:oldReader&&oldReader.note||'',
        searchLocked:Z.search('机密').length,
        stillLockedAfterExport:Z.isLocked(), pk:exportWhileLocked.pack && exportWhileLocked.pack.app};
    """)
    check('锁定后内存与界面全面清场（含旧「那一天/_zmTodayDiary」不泄露正文），锁定状态也能导出加密备份',
          r.get('locked') and r.get('lockScreen') and not r.get('leakInDom') and r.get('noteApi') == '' and '机密正文' not in (r.get('oldNote') or '')
          and r.get('searchLocked') == 0 and r.get('stillLockedAfterExport') and r.get('pk') == 'zhimingv2-diary', r)

    # 导出文件本身不含明文（外层也加密）
    bk_text = pg.evaluate("window.__diaryBkText")
    check('导出的 .zenc 备份文件全文不含任何明文机密', '机密正文_xyz789' not in bk_text and '秘密标签abc' not in bk_text and 'DiaryPass!123' not in bk_text, len(bk_text))

    r = js(pg, """
      var Z=window.ZhimingDiary;
      var wrong=await Z.unlockWithPassword('wrong-pass');
      var stillLocked=Z.isLocked();
      var ok=await Z.unlockWithPassword('DiaryPass!123');
      var got=Z.getNoteForDate('2027-01-02').indexOf('机密正文_xyz789')>=0;
      var lsStillClean=(localStorage.getItem('zhiming_v2_diary')||'').indexOf('机密正文_xyz789')<0;
      return {wrongFalse:wrong===false, stillLocked:stillLocked, ok:ok, got:got, lsStillClean:lsStillClean};
    """)
    check('解锁：错误密码拒绝；正确密码恢复正文；解锁态下磁盘 LS 仍不落明文正文',
          r.get('wrongFalse') and r.get('stillLocked') and r.get('ok') and r.get('got') and r.get('lsStillClean'), r)

    # 改密码与关闭加密恢复明文镜像
    r = js(pg, """
      var Z=window.ZhimingDiary;
      var badChange=await Z.changePassword('bad-old','ShouldFail123');
      var goodChange=await Z.changePassword('DiaryPass!123','NewPass!456');
      await Z.lock();
      var oldFail=!(await Z.unlockWithPassword('DiaryPass!123'));
      var newOk=await Z.unlockWithPassword('NewPass!456');
      var badOff=await Z.disableLock('wrong-off');
      var goodOff=await Z.disableLock('NewPass!456');
      await new Promise(function(r){setTimeout(r,200);});
      var mirror=localStorage.getItem('zhiming_v2_diary')||'';
      return {badChange:badChange===false, goodChange:goodChange, oldFail:oldFail, newOk:newOk, badOff:badOff===false, goodOff:goodOff,
        plainMirror:mirror.indexOf('机密正文_xyz789')>=0};
    """)
    check('改密码与关闭加密：旧密码校验、改后旧密码失效、关闭后 IDB/镜像恢复可读明文',
          all([r.get('badChange'), r.get('goodChange'), r.get('oldFail'), r.get('newOk'), r.get('badOff'), r.get('goodOff'), r.get('plainMirror')]), r)
    ctx.close()

    # 跨设备恢复 + 合并到另一把锁 + 撤销合并（全新 context 当新手机）
    ctx2, pg2, errs2 = open_clean(browser)
    # 把源备份文本带到全新设备（pg2 已在干净上下文）
    r_setup = js(pg2, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-02', content:'目标机原有内容'});
      return {beforeN:Z.getEntries().length};
    """)
    n_before_bad = int(r_setup.get('beforeN') or 0)
    js(pg2, "return await window.ZhimingDiary.importPackText(%s, 'wrong-pass');" % json.dumps(bk_text))
    try:
        n_after_bad = int(pg2.evaluate("window.ZhimingDiary.getEntries().length"))
    except Exception:
        n_after_bad = -1
    r2 = js(pg2, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      var bad=await Z.importPackText(%s, 'wrong-pass');
      var pv=await Z.importPackText(%s, 'DiaryPass!123');
      var preview=pv && pv.preview;
      var okImp=await Z.confirmImport(pv.token,'overwrite');
      var lockedAfterOverwrite=Z.isLocked();
      var unlockOk=await Z.unlockWithPassword('DiaryPass!123');
      var contentOk=Z.getNoteForDate('2027-01-02').indexOf('机密正文_xyz789')>=0;
      // 打开界面渲染加密恢复后的内容并验证 DOM 出现
      await window.openStoryDiary({date:'2027-01-02'});
      await new Promise(function(r){setTimeout(r,250);});
      var domHas=(document.getElementById('hbdModal').textContent||'').indexOf('机密正文_xyz789')>=0 || (document.querySelector('#hbdModal [data-dj-ta]')||{value:''}).value.indexOf('机密正文_xyz789')>=0;
      var pimg=document.querySelector('#hbdModal [data-dj-photo-strip] img');
      if(pimg){ await new Promise(function(r){ if(pimg.complete) r(); else { pimg.onload=r; pimg.onerror=r; setTimeout(r,3500); } }); }
      var photoOk=!!(pimg && pimg.naturalWidth===400 && pimg.naturalHeight===300);
      return {badOk:bad.ok===false, pvOk:pv.ok===true, preview:preview, okImp:okImp && okImp.ok===true,
        lockedAfterOverwrite:lockedAfterOverwrite, unlockOk:unlockOk, contentOk:contentOk, domHas:domHas, photoOk:photoOk, beforeN:%d, badUnchanged:%s};
    """ % (json.dumps(bk_text), json.dumps(bk_text), int(n_after_bad), 'true' if (n_before_bad==n_after_bad) else 'false'))
    check('跨设备恢复：错误备份密码拒绝不改数据；正确密码覆盖还原正文、照片与密码锁并可用原密码解锁',
          r2.get('badOk') and r2.get('pvOk') and r2.get('okImp') and r2.get('lockedAfterOverwrite') and r2.get('badUnchanged') and r2.get('unlockOk') and r2.get('contentOk') and r2.get('domHas') and r2.get('photoOk'), r2)
    check('跨设备目标组页面零 JS 异常', len(errs2) == 0, errs2[:3])
    ctx2.close()

    # 合并导入到已上另一把密码锁的设备：使用目标 DEK 加密，不覆盖目标 security，且可撤销
    ctx3, pg3, errs3 = open_clean(browser)
    r3 = js(pg3, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-03', content:'目标机原有内容'});
      var en=await Z.enableLock('TargetLock!99');
      var pv=await Z.importPackText(%s, 'DiaryPass!123');
      var beforeMergeN=Z.getEntries().length;
      var cm=await Z.confirmImport(pv.token,'merge');
      var afterMerge=Z.getEntries();
      var hasBoth=afterMerge.some(function(e){return e.content.indexOf('目标机原有内容')>=0;}) && Z.getNoteForDate('2027-01-02').indexOf('机密正文_xyz789')>=0;
      await Z.lock();
      var targetUnlock=await Z.unlockWithPassword('TargetLock!99');
      var undo=await Z.undoLastImport();
      var afterUndo=Z.getEntries();
      return {pvOk:pv.ok===true, cmOk:cm && cm.ok===true, beforeMergeN:beforeMergeN, hasBoth:hasBoth,
        targetUnlock:targetUnlock, undo:undo===true, backToBefore:afterUndo.length===beforeMergeN
          && afterUndo.some(function(e){return e.content==='目标机原有内容';})};
    """ % json.dumps(bk_text))
    check('跨密码合并：源备份合入已上另一把锁的本机、沿用目标锁加密与解锁，撤销后精确回到合并前',
          r3.get('pvOk') and r3.get('cmOk') and r3.get('hasBoth') and r3.get('targetUnlock') and r3.get('undo') and r3.get('backToBefore'), r3)
    check('合并组页面零 JS 异常', len(errs3) == 0, errs3[:3])
    ctx3.close()

    # 恢复码一次性轮换与作废验证（独立干净上下文）
    ctx4, pg4, errs4 = open_clean(browser)
    r4 = js(pg4, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-04', content:'恢复码验证正文'});
      var en=await Z.enableLock('FirstPass!123');
      var R1=en.recoveryCode;
      await Z.lock();
      var rec1=await Z.unlockWithRecovery(R1,'SecondPass!234');
      var R2=rec1&&rec1.recoveryCode;
      await Z.lock();
      var reuseOld=await Z.unlockWithRecovery(R1,'HackerPass999');
      var lockedAfterReuse=Z.isLocked();
      var p2Ok=await Z.unlockWithPassword('SecondPass!234');
      await Z.lock();
      var rec2=await Z.unlockWithRecovery(R2,'ThirdPass!345');
      var R3=rec2&&rec2.recoveryCode;
      await Z.lock();
      var r3Unlock=await Z.unlockWithPassword('ThirdPass!345');
      return {fmt:R1 && /^([0-9a-f]{4}-){7}[0-9a-f]{4}$/.test(R1), rotated:R2&&R1!==R2, rec1:rec1&&rec1.ok,
        reuseRejected:reuseOld && reuseOld.ok===false, lockedAfterReuse:lockedAfterReuse, p2Ok:p2Ok,
        rec2:rec2&&rec2.ok && R3!==R2, r3Unlock:r3Unlock};
    """)
    check('恢复密钥：格式规范、重置密码后生成新恢复码、旧恢复码立即作废、新密码生效',
          all(r4.get(k) is True for k in ['fmt','rotated','rec1','reuseRejected','lockedAfterReuse','p2Ok','rec2','r3Unlock']), r4)
    check('恢复码组页面零 JS 异常', len(errs4) == 0, errs4[:3])
    ctx4.close()


# ---------------- 6. 导出格式、WebAuthn 真签名、自动锁定 ----------------
def test_export_bio_autolock(browser):
    ctx, pg, errs = open_clean(browser)
    r = js(pg, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2026-05-01', title:'初夏', content:'<img src=x onerror="window.__xss=1"> 正文安全', tags:['旅行'], mood:2});
      var txt=Z.exportText({kind:'all',format:'txt'});
      var md=Z.exportText({kind:'all',format:'md'});
      var html=await Z.exportHtml({kind:'all'});
      var en=await Z.enableLock('AutoLock!123');
      await Z.updateSettings({autoLockMinutes:0.02});
      Object.defineProperty(document,'visibilityState',{value:'hidden',configurable:true});
      document.dispatchEvent(new Event('visibilitychange'));
      await new Promise(function(r){setTimeout(r,1900);});
      var autoLocked=Z.isLocked();
      Object.defineProperty(document,'visibilityState',{value:'visible',configurable:true});
      return {enOk:en.ok, txt:txt.indexOf('正文安全')>=0 && txt.indexOf('2026-05-01')>=0,
        md:md.indexOf('# ')>=0 && md.indexOf('初夏')>=0,
        htmlOk:html.indexOf('<html')>=0 && html.indexOf('<img src=onerror')<0 && html.indexOf('<img src=x')<0 && html.indexOf('&lt;img')>=0 && !window.__xss,
        autoLocked:autoLocked};
    """)
    check('导出 TXT/Markdown/自包含图文 HTML：内容完整且用户输入严格转义无 XSS',
          r.get('enOk') and r.get('txt') and r.get('md') and r.get('htmlOk'), r)
    check('自动上锁：进入后台超过设定时间自动锁定', r.get('autoLocked') is True, r)
    check('导出/自动锁组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()

    # WebAuthn：外部认证器边界用真 ECDSA 密钥对产生 DER 签名，验证生产端签名/UV/挑战/哈希校验
    bio_init = r"""
      (function(){
        var keyPair=null, credId=new Uint8Array(32); crypto.getRandomValues(credId);
        window.__bioFlags={dropUV:false, tamper:false, supported:true};
        function b64u(buf){var u=new Uint8Array(buf),s='';for(var i=0;i<u.length;i++)s+=String.fromCharCode(u[i]);return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');}
        function raw64ToDer(raw){
          function part(arr){var i=0;while(i<arr.length-1&&arr[i]===0)i++;var s=arr.slice(i);if(s[0]&128){var t=new Uint8Array(s.length+1);t.set(s,1);s=t;}var o=new Uint8Array(s.length+2);o[0]=2;o[1]=s.length;o.set(s,2);return o;}
          var a=part(raw.slice(0,32)),b=part(raw.slice(32));var out=new Uint8Array(2+a.length+b.length);out[0]=48;out[1]=a.length+b.length;out.set(a,2);out.set(b,2+a.length);return out;
        }
        function fakeId(){return credId.buffer.slice(0);}
        window.PublicKeyCredential = window.PublicKeyCredential || function(){};
        window.PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable=function(){return Promise.resolve(!!window.__bioFlags.supported);};
        navigator.credentials.create=function(opts){
          return crypto.subtle.generateKey({name:'ECDSA',namedCurve:'P-256'},true,['sign','verify']).then(function(kp){
            keyPair=kp;
            return crypto.subtle.exportKey('spki',kp.publicKey).then(function(spki){
              var cd=new TextEncoder().encode(JSON.stringify({type:'webauthn.create',challenge:b64u(opts.publicKey.challenge),origin:location.origin,crossOrigin:false}));
              return {id:b64u(credId),rawId:fakeId(),type:'public-key',response:{clientDataJSON:cd.buffer,getPublicKey:function(){return spki;}}};
            });
          });
        };
        navigator.credentials.get=function(opts){
          var cd=new TextEncoder().encode(JSON.stringify({type:'webauthn.get',challenge:b64u(opts.publicKey.challenge),origin:location.origin,crossOrigin:false}));
          return crypto.subtle.digest('SHA-256',new TextEncoder().encode(location.hostname)).then(function(rph){
            var ad=new Uint8Array(37); ad.set(new Uint8Array(rph),0); ad[32]=window.__bioFlags.dropUV?0x01:0x05; ad[36]=1;
            return crypto.subtle.digest('SHA-256',cd).then(function(cdh){
              var ch=new Uint8Array(cdh), msg=new Uint8Array(ad.length+32); msg.set(ad,0); msg.set(ch,ad.length);
              return crypto.subtle.sign({name:'ECDSA',hash:'SHA-256'},keyPair.privateKey,msg);
            }).then(function(raw){
              var sig=raw64ToDer(new Uint8Array(raw));
              if(window.__bioFlags.tamper) sig[ sig.length-1 ]^=1;
              return {id:b64u(credId),rawId:fakeId(),response:{authenticatorData:ad.buffer,clientDataJSON:cd.buffer,signature:sig.buffer}};
            });
          });
        };
      })();
    """
    ctx, pg, errs = open_clean(browser, init_js=bio_init)
    r = js(pg, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-05', content:'生物识别保护的秘密'});
      var lockEn=await Z.enableLock('BioPass!123');
      var sup=await Z.hasBiometricSupport();
      var en=await Z.enableBiometric();
      await Z.lock();
      var ok1=await Z.unlockWithBiometric();
      var got=Z.getNoteForDate('2027-01-05').indexOf('生物识别保护的秘密')>=0;
      await Z.lock();
      window.__bioFlags.dropUV=true;
      var noUv=await Z.unlockWithBiometric();
      var lockedNoUv=Z.isLocked();
      window.__bioFlags.dropUV=false;
      window.__bioFlags.tamper=true;
      var badSig=await Z.unlockWithBiometric();
      window.__bioFlags.tamper=false;
      var ok2=await Z.unlockWithBiometric();
      window.__bioFlags.supported=false;
      var supOff=await Z.hasBiometricSupport();
      return {lockEn:lockEn.ok,sup:sup,en:en,ok1:ok1,got:got,noUv:noUv===false,lockedNoUv:lockedNoUv,badSig:badSig===false,ok2:ok2,supOff:supOff===false};
    """)
    check('指纹/人脸解锁：真 ECDSA 签名+UV+挑战+rpIdHash 全验过才解锁；缺 UV、篡改签名、不支持设备全部拒绝',
          all(r.get(k) is True for k in ['lockEn','sup','en','ok1','got','noUv','lockedNoUv','badSig','ok2','supOff']), r)
    check('生物识别组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 7. 全站保险箱/加密备份打通与旧备份防误伤 ----------------
def _pin_keypad(pg, pin):
    pg.wait_for_selector('#pinPanel', state='visible', timeout=10000)
    for ch in pin:
        pg.evaluate("""(d)=>{var bs=document.querySelectorAll('#pinGrid button, #pinGrid div');for(var i=0;i<bs.length;i++){if(bs[i].textContent.trim()===d){bs[i].click();return;}}}""", ch)
        pg.wait_for_timeout(60)


def test_vault_and_pin(browser):
    ctx, pg, errs = open_clean(browser)
    r = js(pg, """
      await window.__ensureMod('diary');
      var Z=window.ZhimingDiary;
      await Z.ready();
      await Z.saveEntry({date:'2027-01-06', content:'保险箱里的秘密文章', tags:['超秘密标签xyz888']});
      var en=await Z.enableLock('VaultPin!123');
      // 预先按全站格式造 4 位全站 PIN（2468）配置，仅用于测试加密备份校验，不触发启动门禁
      var pin='2468', salt=crypto.getRandomValues(new Uint8Array(16)), iv=crypto.getRandomValues(new Uint8Array(12));
      var base=await crypto.subtle.importKey('raw',new TextEncoder().encode(pin),'PBKDF2',false,['deriveKey']);
      var key=await crypto.subtle.deriveKey({name:'PBKDF2',salt:salt,iterations:150000,hash:'SHA-256'},base,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
      var ct=new Uint8Array(await crypto.subtle.encrypt({name:'AES-GCM',iv:iv},key,new TextEncoder().encode('zhiming-lock-ok-v1')));
      function b64(u){var s='';for(var i=0;i<u.length;i++)s+=String.fromCharCode(u[i]);return btoa(s);}
      localStorage.setItem('zhiming_lock_v1',JSON.stringify({enabled:true,salt:b64(salt),iv:b64(iv),magic:b64(ct),at:Date.now()}));
      return {ok:en.ok};
    """)
    # 1) 明文全站备份：日记已加锁时绝不能包含明文正文
    try:
        with pg.expect_download(timeout=20000) as dl_info:
            pg.evaluate("window._vaultExport()")
        dl = dl_info.value
        p = Path(dl.path())
        raw_json = p.read_text(encoding='utf-8')
        pack = json.loads(raw_json)
        diary_mirror = json.dumps((pack.get('data') or {}).get('diary'), ensure_ascii=False)
        check('全站明文 JSON 备份在日记加密开启时不泄露正文与秘密标签（不含 diaryV3 明文包）',
              '保险箱里的秘密文章' not in raw_json and '超秘密标签xyz888' not in raw_json
              and diary_mirror.find('保险箱里的秘密文章') < 0 and not (pack.get('data') or {}).get('diaryV3'), 'len=' + str(len(raw_json)))
    except Exception as e:
        check('全站明文备份可下载且不含明文秘密', False, repr(e))

    # 2) 全站 .zenc 加密备份：包含加密日记原始库与照片结构，并可在重载后恢复
    try:
        with pg.expect_download(timeout=30000) as dl_info2:
            pg.evaluate("window._encExport()")
            _pin_keypad(pg, '2468')
        zenc_path = Path(dl_info2.value.path())
        zenc_text = zenc_path.read_text(encoding='utf-8')
        check('全站 .zenc 加密备份文件不含明文日记', '保险箱里的秘密文章' not in zenc_text and len(zenc_text) > 200, len(zenc_text))
        # 改坏当前日记内容，随后用全站 .zenc 恢复
        js(pg, "var Z=window.ZhimingDiary; if(Z.isLocked()) await Z.unlockWithPassword('VaultPin!123'); var es=Z.getEntries(); for(var i=0;i<es.length;i++) await Z.saveEntry({id:es[i].id, content:'已损坏的占位'}); return true;")
        # 构造真实 File 对象交给全站 _encImport，走真实 FileReader + 密码键盘
        js(pg, "window._encImport({files:[new File([%s], 'vault.zenc', {type:'application/json'})]}); return true;" % json.dumps(zenc_text))
        _pin_keypad(pg, '2468')
        pg.wait_for_timeout(5000)
        try:
            _pin_keypad(pg, '2468')
        except Exception:
            pass
        pg.wait_for_timeout(1800)
        r2 = js(pg, """
          await window.__ensureMod('diary');
          var Z=window.ZhimingDiary;
          await Z.ready();
          if(Z.isLocked()) await Z.unlockWithPassword('VaultPin!123');
          return {found:Z.getEntries().some(function(e){return e.content.indexOf('保险箱里的秘密文章')>=0;}), lockStill:Z.getSecurityMeta().enabled};
        """)
        check('全站 .zenc 跨刷新恢复：损坏后的日记正文与密码锁配置完整还原', r2.get('found') and r2.get('lockStill'), r2)
    except Exception as e:
        check('全站 .zenc 备份恢复链路无异常', False, repr(e))

    check('保险箱组页面零 JS 异常', len(errs) == 0, errs[:3])
    ctx.close()


# ---------------- 8. 多入口、成长页双布局、主题对比度与触控 ----------------
def test_entries_grow_theme(browser):
    for with_profile in (False, True):
        seed = """
          localStorage.setItem('zhiming_grow_seen_v1','1');
        """
        if with_profile:
            seed += """
          localStorage.setItem('zhiming_v2_profiles', JSON.stringify([{id:'pa',emoji:'甲',name:'测试',gender:'男',year:1995,month:3,day:21,hour:14,minute:30,cityName:'北京',cityLng:116.407,note:''}]));
          localStorage.setItem('zhiming_v2_active_profile','pa');
            """
        ctx, pg, errs = open_clean(browser, seed_js=seed)
        r = js(pg, """
          await window.__ensureMod('diary');
          var Z=window.ZhimingDiary;
          await window.openGrowJournal();
          await new Promise(function(r){setTimeout(r,350);});
          var jb=document.getElementById('gst-journal'), pane=document.getElementById('g-journal-pane');
          var et=pane&&pane.querySelector('[data-dj-ta]');
          var paneShownAtOpen=!!pane && pane.style.display!=='none' && getComputedStyle(pane).display!=='none';
          if(et){et.value='成长页内嵌写下的一句';et.dispatchEvent(new Event('input',{bubbles:true}));}
          await Z.flush();
          var bar1=jb?jb.parentNode.getBoundingClientRect():{top:-99}, r1=et?et.getBoundingClientRect():{top:99999,height:0};
          window._growSub('tools');
          var pTools=document.getElementById('g-p-tools')||document.getElementById('g-n-tools');
          var toolsOK=pane.style.display==='none' && (!pTools||getComputedStyle(pTools).display!=='none');
          window.openStoryDiary();
          await new Promise(function(r){setTimeout(r,250);});
          var fullTa=document.querySelector('#hbdModal [data-dj-ta]');
          var sharedText=fullTa && fullTa.value.indexOf('成长页内嵌写下的一句')>=0 && Z.getByDate(Z.util.todayStr()).length===1;
          window.closeStoryDiary();
          // 无弹窗 prompt/confirm 检查
          var np=0,nc=0,op=window.prompt,oc=window.confirm; window.prompt=function(){np++;return null;}; window.confirm=function(){nc++;return false;};
          await Z.createBook('工作手记');
          var bks=Z.getBooks(); var b2=bks.filter(function(b){return b.name==='工作手记';})[0];
          if(b2) await Z.renameBook(b2.id,'工作日记本');
          window.prompt=op; window.confirm=oc;
          return {btn:jb&&jb.textContent.indexOf('写日记')>=0, paneShown:paneShownAtOpen, hadEditor:!!et && et.value.indexOf('成长页内嵌')>=0,
            inView:bar1.top>=-10 && bar1.top<210 && r1.top<window.innerHeight-80 && r1.height>=170, toolsOK:toolsOK, sharedText:sharedText,
            renamed:Z.getBooks().some(function(b){return b.name==='工作日记本';}), noNative:np===0&&nc===0};
        """)
        label = '有档案布局' if with_profile else '无档案布局'
        check('成长页内嵌（' + label + '）：子签直写、可视区内聚焦尺寸、切走恢复、与全屏共享同一篇、改名无原生弹窗',
              r.get('btn') and r.get('paneShown') and r.get('inView') and r.get('toolsOK') and r.get('sharedText') and r.get('renamed') and r.get('noNative'), r)
        check('成长页组页面零 JS 异常（' + label + '）', len(errs) == 0, errs[:3])

        # 主题对比度与触控：写今天/翻一翻/日历 三视图 + 锁定页，在 light/dark/cn 下检查
        r = js(pg, """
          var out=[]; """ + contrast_js() + """
          function scan(label){
            var root=document.querySelector('#hbdModal .dj-root'); if(!root) return;
            var els=root.querySelectorAll('[data-dj-ta], .dj-btn, .dj-pill, .dj-muted, .dj-title, .dj-sub, .dj-card-title, .dj-card-ex, .dj-foot span, .dj-tab');
            var minR=99, minH=999, worst='';
            for(var i=0;i<els.length;i++){
              var el=els[i], r=el.getBoundingClientRect(); if(r.width===0&&r.height===0) continue;
              var cr=ratio(getComputedStyle(el).color,bgOf(el)); if(cr<minR){minR=cr;worst=label+':'+el.className;}
            }
            var bs=root.querySelectorAll('button'); for(var j=0;j<bs.length;j++){var br=bs[j].getBoundingClientRect(); if(br.width>0&&br.height>0&&br.height<minH)minH=br.height;}
            out.push({label:label, ratio:Math.round(minR*100)/100, minH:minH, worst:worst});
          }
          window.openStoryDiary();
          await new Promise(function(r){setTimeout(r,150);});
          var themes=['light','dark','cn'];
          for(var t=0;t<themes.length;t++){
            window.setTheme(themes[t]);
            for(var v=0;v<3;v++){
              var tabs=['today','timeline','calendar'];
              document.querySelector('#hbdModal [data-dj-tab="'+tabs[v]+'"]').click();
              await new Promise(function(r){setTimeout(r,80);});
              scan(themes[t]+'-'+tabs[v]);
            }
          }
          window.setTheme('light');
          window.closeStoryDiary(); window.switchTab('today');
          var pass=out.length===9 && out.every(function(x){return x.ratio>=4.5 && x.minH>=43.5;});
          return {pass:pass, minR:out.reduce(function(m,x){return Math.min(m,x.ratio);},99), bad:out.filter(function(x){return x.ratio<4.5||x.minH<43.5;}).slice(0,3)};
        """)
        check('三视图 × 浅/深/国风 9 态：可见文字对比度全 ≥4.5、按钮触控高度全 ≥44px', r.get('pass'), r)
        ctx.close()


def main():
    global BASE
    from playwright.sync_api import sync_playwright
    httpd, port = start_server()
    BASE = 'http://127.0.0.1:%d' % port
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, args=['--no-sandbox'])
            run_group('纯函数与无损迁移', lambda: test_pure_and_migration(b))
            run_group('编辑/心情打卡/防串稿/回收站', lambda: test_editor_and_legacy(b))
            run_group('检索/那年今日/灵感/当日占卜', lambda: test_search_prompts_history(b))
            run_group('照片/语音/配额假保存', lambda: test_media_voice_quota(b))
            run_group('真加密/恢复码/跨设备与合并备份', lambda: test_crypto_and_backups(b))
            run_group('导出/WebAuthn/自动锁定', lambda: test_export_bio_autolock(b))
            run_group('全站保险箱与全局 PIN 兼容', lambda: test_vault_and_pin(b))
            run_group('多入口/成长双布局/主题对比度', lambda: test_entries_grow_theme(b))
            b.close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    fails = [x for x in RESULTS if not x[1]]
    print('\n===== diary_e2e %d/%d 通过 =====' % (len(RESULTS) - len(fails), len(RESULTS)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
