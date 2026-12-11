/* ===== 知音 · 音源自动诊断模块（改造版注入） ===== */
(function installDiag(){
  if (window.__zhiyinDiagInstalled) return;
  window.__zhiyinDiagInstalled = true;
  var DIAG_BTN_ID = 'omDiagBtn';
  var PANEL_ID = 'omDiagPanel';

  function esc(s){ return String(s==null?'':s).replace(/[&<>"]/g,function(c){
    return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }

  // 用已有请求封装 j() 调 /status，拿到 sources + runtimes 状态
  function fetchStatus(cb, err){
    try {
      j('/status','GET',null,function(res){
        cb(res && res.data ? res.data : {});
      }, function(e){ err && err(e); });
    } catch(e){ err && err(e); }
  }

  // 并发探测音源响应速度：对每个启用音源发一次轻量搜索请求计时
  function probeLatency(sources, done){
    var results = {};
    var list = (sources||[]).filter(function(s){ return s && s.enabled !== false; });
    if (!list.length || typeof me !== 'string'){ done(results); return; }
    var remaining = list.length;
    list.forEach(function(s){
      var id = s.id || s.name || 'unknown';
      var t0 = Date.now();
      var finished = false;
      var timer = setTimeout(function(){ if(!finished){ finished=true; results[id]={ms:-1,ok:false}; check(); } }, 8000);
      function check(){ clearTimeout(timer); if(--remaining<=0) done(results); }
      // 通过已有封装发一次轻量搜索，验证该音源解析链路可用并计时
      try {
        j('/search','GET',{keyword:'test',source_id:id,limit:1},function(){
          if(!finished){ finished=true; results[id]={ms:Date.now()-t0,ok:true}; check(); }
        },function(){
          if(!finished){ finished=true; results[id]={ms:Date.now()-t0,ok:false}; check(); }
        });
      } catch(e){ if(!finished){ finished=true; results[id]={ms:-1,ok:false}; check(); } }
    });
  }

  function renderDiag(data, probe){
    var panel = document.getElementById(PANEL_ID);
    if(!panel) return;
    var sources = data.sources || [];
    var runtimes = {};
    (data.runtimes||[]).forEach(function(r){ runtimes[r.id]=r; });
    var rows = '';
    if(!sources.length){
      rows = '<div class="om-diag-empty">未检测到已安装的音源脚本。请先导入音源。</div>';
    } else {
      sources.forEach(function(s){
        var id = s.id || '';
        var rt = runtimes[id] || {};
        var p = probe[id] || {};
        var total = rt.totalCalls||0, succ = rt.successCalls||0;
        var rate = total? Math.round(succ*100/total):null;
        var ms = p.ms;
        var statusCls='ok', statusTxt='正常';
        if(s.enabled===false){ statusCls='off'; statusTxt='已禁用'; }
        else if(p.ok===false){ statusCls='bad'; statusTxt='异常'; }
        else if(rt.lastError){ statusCls='warn'; statusTxt='有报错'; }
        else if(rate!==null && rate<50){ statusCls='warn'; statusTxt='低成功率'; }
        var latency = ms==null? '—' : (ms<0? '超时' : ms+'ms');
        rows += '<div class="om-diag-row">'
          + '<div class="om-diag-name"><span class="om-diag-dot '+statusCls+'"></span>'+esc(s.name||id)+'</div>'
          + '<div class="om-diag-meta">'+esc(id)+'</div>'
          + '<div class="om-diag-cell">延迟 <b>'+esc(latency)+'</b></div>'
          + '<div class="om-diag-cell">成功率 <b>'+(rate===null?'—':rate+'%')+'</b></div>'
          + '<div class="om-diag-cell">调用 '+total+'</div>'
          + '<div class="om-diag-status '+statusCls+'">'+statusTxt+'</div>'
          + '</div>';
      });
    }
    var ts = new Date().toLocaleTimeString('zh-CN',{hour12:false});
    panel.innerHTML = '<div class="om-diag-head"><span>音源自动诊断</span>'
      + '<span class="om-diag-time">'+ts+' 检测</span></div>'
      + '<div class="om-diag-legend"><span><i class="om-diag-dot ok"></i>正常</span>'
      + '<span><i class="om-diag-dot warn"></i>需关注</span>'
      + '<span><i class="om-diag-dot bad"></i>异常</span>'
      + '<span><i class="om-diag-dot off"></i>禁用</span></div>'
      + '<div class="om-diag-list">'+rows+'</div>'
      + '<div class="om-diag-tip">诊断并发探测各音源响应；成功率为运行时统计（调用成功数/总调用数）。</div>';
  }

  function runDiag(){
    var panel = document.getElementById(PANEL_ID);
    if(!panel) return;
    if(panel.hidden){ panel.hidden=false; }
    panel.innerHTML = '<div class="om-diag-head"><span>音源自动诊断</span><span class="om-diag-time">检测中…</span></div>'
      + '<div class="om-diag-loading">正在并发探测音源，请稍候…</div>';
    fetchStatus(function(data){
      var sources = data.sources || [];
      probeLatency(sources, function(probe){ renderDiag(data, probe); });
    }, function(){
      panel.innerHTML = '<div class="om-diag-head"><span>音源自动诊断</span></div>'
        + '<div class="om-diag-empty">诊断请求失败，请检查插件服务是否正常。</div>';
    });
  }

  function ensureUI(){
    var header = document.querySelector('#omSourceMgr .om-source-mgr-actions');
    if(header && !document.getElementById(DIAG_BTN_ID)){
      var btn = document.createElement('button');
      btn.className = 'om-source-mgr-btn';
      btn.id = DIAG_BTN_ID;
      btn.textContent = '自动诊断';
      btn.addEventListener('click', function(e){ e.stopPropagation(); runDiag(); });
      header.insertBefore(btn, header.firstChild);
    }
    var box = document.querySelector('#omSourceMgr .om-source-mgr-box');
    if(box && !document.getElementById(PANEL_ID)){
      var panel = document.createElement('div');
      panel.id = PANEL_ID;
      panel.className = 'om-diag-panel';
      panel.hidden = true;
      box.insertBefore(panel, box.querySelector('.om-source-mgr-list'));
    }
  }

  // DOM 就绪后安装 UI（弹层为静态 HTML，可直接查找）
  if(document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ensureUI);
  else ensureUI();
  window.__zhiyinRunDiag = runDiag;
})();
/* ===== /音源自动诊断模块 ===== */
