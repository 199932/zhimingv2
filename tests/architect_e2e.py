#!/usr/bin/env python3
# v2.293.0 结果页建筑师端到端验证（含启动时序调试）
import subprocess, time, json, sys
from playwright.sync_api import sync_playwright

srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8899', '--bind', '127.0.0.1'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
  time.sleep(0.8)
  with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={'width': 420, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8899/', wait_until='networkidle')
    # 先确认页面加载完
    pg.wait_for_selector('#bz-result', state='attached', timeout=15000)
    # 切中式 tab（用 locator 直接点 btab）
    pg.locator('.btab[data-page="cn"]').click()
    time.sleep(0.8)
    # 直接填值
    pg.evaluate('''()=>{
      document.getElementById("bz-year").value="1990";
      document.getElementById("bz-month").value="6";
      document.getElementById("bz-day").value="15";
      document.getElementById("bz-hour").value="10";
      document.getElementById("bz-minute").value="30";
      var rr=document.querySelector('input[name="bz-gender"][value="男"]'); if(rr) rr.checked=true;
    }''')
    pg.evaluate('window.calcBazi()')
    pg.wait_for_selector('#copyBar[style*="flex"]', state='attached', timeout=25000)
    time.sleep(3.0)  # 等懒加载 mod-chart 挂载
    info = pg.evaluate('''()=>{
      const result = document.getElementById('bz-result');
      const diag2 = {
        resultExists: !!result,
        resultChildCount: result ? result.children.length : 0,
        firstChildCls: result && result.children[0] ? (result.children[0].className||'') : '',
        cardCount: document.querySelectorAll('#bz-result .card').length,
        hasBzArch: typeof window._bzArchitect==='function',
        hasEngine: typeof window.__bzArchEngine==='function',
      };
      if(!result) return {noResult:true, diag2, html:document.body.innerHTML.slice(0,500)};
      const nav = result.querySelector(':scope > .bz-arch-nav');
      const secs = ['chart','self','time','act'].map(k=>{
        const el = document.getElementById('bzsec-'+k);
        return {key:k, exists:!!el, bodyLen: el?el.querySelector('.bz-arch-body').children.length:0};
      });
      const pinned = Array.from(result.querySelectorAll(':scope > [data-bzpin="top"]'));
      const pinnedText = pinned.map(n=>n.textContent.replace(/\\s+/g,' ').slice(0,40));
      const fp = document.querySelector('#bzsec-chart .bz-arch-body > .card');
      const fpIs4p = !!(fp && fp.textContent.indexOf('四柱八字')>=0);
      const dayMain = document.querySelector('#bzsec-self .bz-arch-body > *');
      const dayMainText = dayMain ? dayMain.textContent.slice(0,40) : '';
      const dayun = !!Array.from(document.querySelectorAll('#bzsec-time .bz-arch-body .card-title'))
        .find(t=>t.textContent.indexOf('大运 (')>=0);
      const west = !!Array.from(document.querySelectorAll('#bzsec-act .bz-arch-body *'))
        .find(n=>n.textContent && n.textContent.indexOf('两套语言对照')>=0);
      const chips = nav ? Array.from(nav.querySelectorAll('.bz-arch-chip')).map(c=>({k:c.dataset.sec, n:c.querySelector('b').textContent, vis:getComputedStyle(c).display!=='none'})) : null;
      const firstSec = document.getElementById('bzsec-chart');
      if(firstSec){ firstSec.querySelector('.bz-arch-head').click(); }
      const closed = firstSec ? firstSec.classList.contains('bz-arch-closed') : null;
      if(firstSec){ firstSec.querySelector('.bz-arch-head').click(); }
      const navStyle = nav ? getComputedStyle(nav).position : '';
      return {nav:!!nav, navStyle, pinnedCount:pinned.length, pinnedText, secs, fpIs4p, dayMainText, dayun, west, chips, closed};
    }''')
    info['pageErrors'] = errs
    print(json.dumps(info, ensure_ascii=False, indent=2))
    ok = True
    def check(cond, msg):
      global ok
      if not cond: print('FAIL:', msg); ok=False
      else: print('OK  :', msg)
    if info.get('noResult'):
      check(False, 'bz-result 未挂载')
    else:
      check(info['nav'], '分区导航存在')
      check(info['navStyle']=='sticky', '导航 position:sticky')
      check(all(s['exists'] for s in info['secs']), '四分区均存在')
      check(info['secs'][0]['bodyLen']>=6, '命盘区至少 6 张卡')
      check(info['secs'][1]['bodyLen']>=3, '读懂自己区至少 3 张卡')
      check(info['secs'][2]['bodyLen']>=3, '运势节奏区至少 3 张卡')
      check(info['secs'][3]['bodyLen']>=1, '行动参考区至少 1 张卡')
      check(info['fpIs4p'], '四柱八字卡归入命盘区')
      check('日' in info['dayMainText'] or '性格' in info['dayMainText'], '日主性格卡归入读懂自己区')
      check(info['dayun'], '大运卡归入运势节奏区')
      check(info['west'], '两套语言对照归入行动参考区')
      check(info['pinnedCount']>=1, '至少 1 张置顶卡（30秒摘要）')
      check(any(t.find('30 秒')>=0 for t in info['pinnedText']), '置顶含 30 秒摘要')
      check(info['closed'], '分区头点击可折叠')
      check(not info['pageErrors'], '页面零 JS 错误')
      total = sum(s['bodyLen'] for s in info['secs'])
      check(total >= 18, '分区内卡总数 >= 18（实际 %d）'%total)
    b.close()
    sys.exit(0 if ok else 1)
finally:
  srv.terminate(); srv.wait()
