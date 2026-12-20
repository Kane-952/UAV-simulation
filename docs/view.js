/* Offline reader. All traces and tables are produced by qualification/site.py. */
(() => {
  'use strict';
  const data = window.PROJECT;
  const $ = id => document.getElementById(id);
  const main = $('main');
  const esc = v => String(v ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;')
                   .replaceAll('>', '&gt;').replaceAll('"', '&quot;');
  const dec = (v, n = 2) => Number(v).toFixed(n);
  const sum = (rows, field) => rows.reduce((n, row) => n + Number(row[field]), 0);
  const tag = (v, ok) => `<span class="tag${ok ? '' : ' alert'}">${esc(v)}</span>`;
  const source = location.hostname.endsWith('.github.io')
    ? 'https://github.com/Kane-952/uav-engineering-qualification/blob/main/' : '../';
  const link = (path, name) => `<a href="${source}${esc(path)}" target="_blank" rel="noopener">${esc(name)}</a>`;
  const head = (title, subtitle, right = '') =>
    `<div class="heading"><div><h1>${title}</h1><p>${subtitle}</p></div>${right}</div>`;
  const choices = (name, items, index) =>
    `<select aria-label="${name}" id="selection">` + items.map((label, i) =>
      `<option value="${i}" ${i === index ? 'selected' : ''}>${esc(label)}</option>`).join('') + '</select>';
  const metrics = items => '<div class="metrics">' + items.map(([v,k]) =>
      `<div><b>${esc(v)}</b><span>${esc(k)}</span></div>`).join('') + '</div>';
  const box = (title, html) => `<section class="box"><h2>${title}</h2>${html}</section>`;
  const table = (headers, rows) => '<div class="table"><table><thead><tr>' +
    headers.map(k => `<th scope="col">${esc(k)}</th>`).join('') + '</tr></thead><tbody>' +
    rows.map(row => '<tr>' + row.map(v => `<td>${v}</td>`).join('') + '</tr>').join('') +
    '</tbody></table></div>';
  const details = (title, html) => `<details class="box"><summary>${title}</summary>${html}</details>`;
  const text = (x, y, value, anchor = 'start') =>
    `<text x="${x}" y="${y}" text-anchor="${anchor}">${esc(value)}</text>`;
  const line = (x, y, endX, endY) =>
    `<path d="M${x} ${y}L${endX} ${endY}" stroke="#d8e2eb" fill="none"/>`;
  const point = (x, y, id) =>
    `<circle id="${id}" cx="${x}" cy="${y}" r="6" stroke="white" stroke-width="2" fill="#005e56"/>`;
  const plot = (width, name, axes, coords, id) =>
    `<figure><figcaption>${name}</figcaption><svg viewBox="0 0 ${width} 260" role="img" aria-label="${name}">
      ${axes}<polyline points="${coords.join(' ')}" stroke="#b2c8db" stroke-width="3" fill="none"/>
      <polyline id="${id}line" stroke="#236ab7" stroke-linejoin="round" stroke-width="3" fill="none"/>
      ${point(0,0,id)}</svg></figure>`;
  let frame = 0;
  const names = ['常规巡检 01','常规巡检 02','常规巡检 03','AI 故障返航','低电量返航'];
  function flight(i = 0) {
    cancelAnimationFrame(frame);
    const {id,points,events} = data.flights[i];
    const run = data.missions.find(m => m.run_id === id);
    const rec = data.crosscheck.find(m => m.run_id === id);
    let map = '', alt = '';
    for (const n of [0,5,10,15]) {
      const x = 32+n*13, y = 224-n*13;
      map += line(x,29,x,224) + line(32,y,227,y) + text(x,246,n,'middle') + text(21,y+4,n,'end');
    }
    for (const [x,y,label] of [[41,212,'Home'],[41,50,'WP1'],[187,50,'WP2'],[187,212,'WP3']]) {
      map += text(x,y,label);
    }
    for (const n of [0,8,20,30]) {
      const y = 224-n*6;
      alt += line(32,y,417,y) + text(24,y+4,n,'end');
    }
    for (let n=0; n<=100; n+=20) alt += text(32+n*3.5,246,n+' s','middle');
    const t0 = points[0][0], t1 = points.at(-1)[0];
    const route = points.map(([,x,y]) => [32+x*13,224-y*13].map(v=>dec(v,1)).join(','));
    const heights = points.map(([t,,,z]) => [32+t*3.5,224-z*6].map(v=>dec(v,1)).join(','));
    const note = rec.fault_s ?
      `WP1 后在 ${rec.fault_s} s 注入${i===3?' AI 故障':'低电量信号'}，${rec.rtl_request_s} s 请求返航。首条空中返航遥测出现在 ${rec.first_rtl_sample_s} s。` :
      '三个航点均完成拍摄触发与离线推理，依次产生 1、2、0 个车辆候选。航点使用指定测试图片。WP3 收到有效的空结果，图中标注的车被漏检。';
    main.innerHTML = head('航点巡检与返航', '3 次常规巡检 · 2 次异常注入 · 5 次着陆并解除武装',
                          choices('切换飞行任务',names,i)) +
      metrics([[run.passed+' / '+run.checks,'本次检查通过'],[dec(run.duration_s)+' s','首末遥测时间差'],
               [dec(rec.min_sampled_hold_s,3)+' s','最短航点停留采样跨度'],[dec(rec.final_distance_m,3)+' m','最终距起点']]) +
      '<div class="grid">' +
      box('飞行回放',`<div class="figures">${plot(260,'东向 / 北向位移（m）',map,route,'map')}
        ${plot(435,'相对高度（m）',alt,heights,'alt')}</div>
        <div class="controls"><button id="play">播放 ×4</button>
        <input type="range" aria-label="飞行时间（秒）" step="0.001" min="${t0}" max="${t1}" id="seek">
        <output id="now" for="seek"></output></div><div id="readout"></div>`) +
      box('关键事件 · 点击定位', '<div id="timeline">' + events.map(([t,label,wp],index) =>
        `<button data-idx="${index}"><span>${dec(t,3)} s</span>${esc(wp)} ${esc(label)}</button>`).join('') + '</div>') +
      `</div><div class="panel">${note}　${link('evidence/runs/'+id+'/telemetry.csv','遥测')} ·
        ${link('evidence/runs/'+id+'/events.csv','事件')}</div>` +
      box('五次任务汇总',table(['场景','时长（s）','遥测行','事件数','停留次数','推理完成','首条返航遥测（s）','检查项'],
        data.missions.map((m,k) => {
          const item = data.crosscheck.find(c => c.run_id === m.run_id);
          return [names[k],m.duration_s,m.samples,m.events,item.holds,item.ai_completions,
                  item.first_rtl_sample_s,tag(m.passed+'/'+m.checks,m.status==='PASS')];
        })) + `<p class="note">回放时标从任务启动算起，时长取首末遥测时间差。共 ${sum(data.missions,'samples')} 条遥测、${sum(data.missions,'events')} 条事件与
        ${sum(data.missions,'checks')} 项检查。${link('reports/checks.csv','逐项结果')} ·
        ${link('evidence/attempts.json','完整九次尝试记录')}</p>`);
    const play = $('play'), slider = $('seek'), items = [...$('timeline').children];
    let previous = -2, playing = false, seconds = t0, before;
    function draw(t) {
      seconds = Math.min(t,t1);
      slider.value = seconds;
      let index = points.findLastIndex(p => p[0] <= seconds);
      if (index < 0) index = 0;
      const [sample,x,y,z,mode] = points[index];
      for (const [prefix,coords] of [['map',route],['alt',heights]]) {
        const [cx,cy] = coords[index].split(',');
        $(prefix).setAttribute('cx',cx);
        $(prefix).setAttribute('cy',cy);
        $(prefix+'line').setAttribute('points',coords.slice(0,index+1).join(' '));
      }
      $('now').textContent = dec(seconds,3)+' s';
      $('readout').textContent = `${mode}　东 ${dec(x)} m　北 ${dec(y)} m　高度 ${dec(z)} m　采样 ${dec(sample,3)} s`;
      const last = events.findLastIndex(e => e[0] <= seconds);
      if (last !== previous) {
        items.forEach((button,k) => button.classList.toggle('current',k === last));
        $('timeline').scrollTop = Math.max(0,(last-3)*items[0].offsetHeight);
        previous = last;
      }
    }
    function stop() {
      cancelAnimationFrame(frame);
      playing = false;
      play.textContent = '播放 ×4';
    }
    function tick(now) {
      draw(seconds + 4*(now-before)/1000);
      before = now;
      if (seconds < t1) frame = requestAnimationFrame(tick);
      else stop();
    }
    play.onclick = () => {
      if (playing) return stop();
      if (seconds >= t1) draw(t0);
      playing = true;
      play.textContent = '暂停';
      before = performance.now();
      frame = requestAnimationFrame(tick);
    };
    slider.oninput = () => { stop(); draw(Number(slider.value)); };
    items.forEach((button,k) => { button.onclick = () => { stop(); draw(events[k][0]); }; });
    $('selection').onchange = e => { flight(+e.target.value); $('selection').focus({preventScroll:true}); };
    draw(t1);
    $('timeline').scrollTop = 0;
  }

  const workLabels = ['确认变更范围','核对留出样本','固化成对测试输入','确认独立复核人',
                      '复核标注与来源','复测批次接口','比较两组阈值','验证任务交接','决定是否变更'];
  const gateLabels = ['整机与任务舱质量','动力与续航','检测基线','状态机与指令请求','巡检结果接口',
    '常规巡检','异常返航','独立遥测复算','导出完整性','人工复核','采购准备','阈值变更','整机实测','台架软件交接','相机采集实测','桌面底板几何'];
  function plan(i = 0) {
    const ids = ['one_reviewer','two_reviewers','sample_delay'];
    const rows = data.schedule.filter(row => row.plan === ids[i]);
    const last = Math.max(...rows.map(row => Number(row.finish)));
    const ticks = Array.from({length:10},(_,k)=>k+1);
    let grid = `<div class="table"><div class="gantt" style="grid-template-columns:224px 112px repeat(10,minmax(46px,1fr))">
      <div>工作包 / 责任职能</div><div>依赖</div>${ticks.map(d=>`<div class="tick">D${d}</div>`).join('')}`;
    rows.forEach((r,k) => {
      grid += `<div>${r.id}　${workLabels[k]} · ${esc(r.role)}</div><div>${r.after || '—'}</div>`;
      if (+r.queue_days) grid += `<div class="wait" style="grid-column:${+r.ready+2}/span ${r.queue_days}">等待 QA</div>`;
      grid += `<div class="bar ${r.role==='QA'?'test':''}" style="grid-column:${+r.start+2}/span ${r.finish-r.start+1}">${r.id}</div>`;
      if (+r.finish < 10) grid += `<div style="grid-column:${+r.finish+3}/-1"></div>`;
    });
    const choicesText = ['1 人复核 · 基准','2 人复核 · 并行','1 人复核 · 样本延迟 2 天'];
    const advice = ['W05 和 W06 都在 D4 就绪。先完成标注复核，接口测试等到 D6 开始。',
      '确认第二位复核人后，两项 QA 工作可在 D4 同时开始，评审提前 1 天。',
      '样本准备延迟 2 天。D4 先做接口测试，D6 开始标注复核，最终评审顺延 1 天。'];
    main.innerHTML = head('阈值变更的资源排期','CR-01 计划推演 · 范围确认后从 D1 起按工作日计算',
                         choices('切换资源情景',choicesText,i)) +
      metrics([['D'+last,'预计决策日'],[rows.length,'工作包'],[i===1?2:1,'可用 QA 人数'],
               [sum(rows,'queue_days')+' 天','资源排队时间']]) +
      box('评审计划与前置依赖',grid + '</div></div><p class="note">蓝色为 QA 工作包。' +
        link('reports/schedule.csv','导出三套计划') + '</p>') +
      `<div class="panel">${advice[i]}</div>` +
      box('行动清单',table(['编号','进展','职能','检查节点','工作项','完成条件'],
        data.actions.map(r=>[link(r.source,r.id),tag(r.status,r.status==='Done'),esc(r.role),esc(r.when),esc(r.action),esc(r.done_when)]))) +
      details('比赛阶段记录', table(['日期','里程碑','原始记录'],data.milestones.map(m=>[m.date,esc(m.milestone),esc(m.archive)]))) +
      `<p>${link('docs/program.md','项目进度')}　${link('docs/meetings.md','评审组织')}　${link('program/interfaces.csv','接口责任表')}</p>`;
    $('selection').onchange = e => { plan(+e.target.value); $('selection').focus({preventScroll:true}); };
  }
  function quality(i = 0) {
    const q = data.qualification, issues = data.issues, risks = data.risks;
    const done = q.filter(r=>r.status==='PASS').length;
    const shown = q.filter(r => i===0 || (i===1 ? r.status!=='PASS' : r.status==='PASS'));
    main.innerHTML = head('验证状态与问题跟踪','核对每条验收标准，按编号打开原始记录或处理说明',
                           choices('筛选验证状态',['全部要求','未通过或待办','已通过'],i)) +
      metrics([[done+' / '+q.length,'验证已通过'],[q.length-done,'待决或后续验证'],
         [issues.filter(r=>r.status==='Closed').length+' / '+issues.length,'问题已关闭'],[risks.length,'登记风险']]) +
      `<div class="panel">软件回放通过。人工复核和阈值变更待决定，电池询价暂缓放行。相机与整机实测分别登记。</div>` +
      box('需求与验收证据',table(['编号','对象','职能','状态','结果与待办','记录日期'],
        shown.map(r=>[link(r.evidence,r.id),gateLabels[+r.id.slice(1)-1],esc(r.role),tag(r.status,r.status==='PASS'),
                     esc(r.result),r.record_date || '—'])) +
        `<p class="note">${link('reports/qualification.csv','完整标准与版本')} · ${link('docs/review.md','独立复核流程')}</p>`) +
      box('问题处置',table(['编号','级别','状态','职能','问题','处理'],
        issues.map(r=>[link(r.evidence,r.id),r.priority,tag(r.status,r.status==='Closed'),esc(r.role),esc(r.problem),esc(r.disposition)]))) +
      box('风险与触发条件',table(['编号','级别','职能','风险','触发条件','应对措施','关联'],
        risks.map(r=>[r.id,r.priority,esc(r.role),esc(r.risk),esc(r.trigger),esc(r.mitigation),r.linked])));
    $('selection').onchange = e => { quality(+e.target.value); $('selection').focus({preventScroll:true}); };
  }
  const percent = n => dec(100*n)+'%';
  function vision() {
    const key = data.thresholds.find(r=>+r.confidence===0.25);
    const effects = data.change_impact;
    const dropped = effects.filter(r=>r.candidate_action==='REMOVE');
    const rejected = effects.filter(r=>r.review==='REJECTED');
    main.innerHTML = head('车辆检测阈值评审','Open Images · 20 张图像 · 18 个车辆标注框 · IoU ≥ 0.50') +
      metrics([[percent(key.ap50_all_candidates),'完整候选集 AP50'],[key.confidence,'现用阈值'],
               [percent(key.precision),'现用精确率'],[percent(key.recall),'现用召回率']]) +
      `<div class="panel"><b>保留 0.25。</b>　调到 0.35 可减少 ${dropped.length} 个未匹配框，但它们都曾被人工确认为车辆。另有 ${rejected.length} 个已否决的候选仍会保留。</div>` +
      box('三个航点的交接与检测结果',table(['航点','结果与归档一致','车辆标注','候选','匹配','未匹配','漏检'],
        data.waypoints.filter(r=>r.matched_receipts).map(r=>[esc(r.waypoint),tag(r.matched_receipts+' / 3',true),
        Number(r.tp)+Number(r.fn),r.candidates,r.tp,r.fp,Number(r.fn)>0?tag(r.fn+' 辆',false):r.fn])) +
        `<p class="note">三次巡检重复使用同一组三张图片。WP2 额外检出一个框，WP3 的空结果通过了交接校验，但漏掉一辆车。
        ${link('reports/waypoints.csv','逐图结果')} · ${link('docs/change.md','阈值复盘')}</p>`) +
      box('同一批预测上的五档阈值',table(['阈值','候选数','匹配','未匹配','漏检','精确率','召回率'],
        data.thresholds.map(r=>[+r.confidence===0.25?tag('0.25 基线',true):r.confidence,r.candidates,r.tp,r.fp,r.fn,
          percent(r.precision),percent(r.recall)]))) +
      box('受阈值变化影响的候选与两个人工否决项',table(['候选 ID','得分','标注匹配','历史复核','改为 0.35 后'],
        [...dropped,...rejected].map(r=>[r.detection_id,r.confidence,r.box_match,esc(r.review),
          r.candidate_action==='REMOVE'?'移除':'保留'])) +
        `<p class="note">${link('reports/change_impact.csv','全部 19 项')} · ${link('docs/change.md','CR-01 评审条件')}</p>`) +
      details('I11　降低阈值能找回 WP3 的车吗？',table(['阈值','WP3 匹配','WP3 未匹配','WP3 漏检','20 张图未匹配框','20 张图漏检'],
        data.waypoints.filter(r=>r.waypoint==='WP3').map(r=>[dec(r.threshold),r.tp,r.fp,r.fn,r.pilot_fp,r.pilot_fn])) +
        '<p class="note">0.20 新增的框与标注框的交并比为 9.4%，仍未匹配车辆。0.01 找回了这辆车，整批未匹配框增至 76 个。保留 0.25，优先复核无候选的图像。</p>') +
      box('下一轮数据准备','<p>已选出与首批样本 ID 互斥的 100 条候选元数据，含 60 张正样本和 40 张核验负样本，共 119 个标注框。先核对图像内容、使用条件与标注，再冻结后续测试集。</p>');
  }
  function design() {
    const base = data.batteries.find(r=>r.result==='PASS');
    main.innerHTML = head('从桌面任务舱开始','先验证图像采集、文件交接和地面推理，再评审机体与供电') +
      '<div class="grid">' + box('两种采集端，同一套地面推理',
        '<h3>01　现有电脑 + USB 或内置摄像头</h3><p>按提示依次拍摄 P1、P2、P3，程序存储三张 JPEG 和一份会话清单。</p>' +
        '<h3 class="note">02　Raspberry Pi Zero 2 W + Camera Module 3</h3><p>通过 CSI 连接模块，树莓派负责采集，将整个会话目录复制到电脑。</p>' +
        '<p class="note">' + [link('hardware/B01-R1-fit.pdf','A4 纸样'), link('hardware/B01-R1.stl','底板 STL'), link('hardware/B01-R1.dxf','DXF'), link('hardware/bench-bom.csv','台架物料表')].join(' · ') + '</p><h3 class="note">交接与验收</h3><p>校验来源、序号、文件指纹和图像解码，运行 CPU 模型并生成带框报告。文件联调已复现 1、2、0 个候选，实物相机验证登记为 Q15。</p>' +
        `<p class="note">${link('docs/hardware.md','接线与运行指南')} · ${link('program/bench-form.csv','记录表')} · ${link('evidence/bench_smoke.json','文件自检')}</p>`) +
      box('模块化机体设计', '<a target="_blank" rel="noopener" href="assets/airframe.png"><img src="assets/airframe.png" alt="460 mm 四旋翼方案"></a>') +
      '</div>' + metrics([[dec(base.total_g)+' g','整机质量预算'],[dec(base.headroom_g)+' g','剩余质量空间'],
               [dec(base.sizing_min)+' min','设计工况续航估计'],[dec(base.thrust_ratio,3),'折减后推重比']]) +
      box('电池替代评审',table(['型号','容量（Ah）','连接器记录','整机估算（g）','设计续航（min）','结论'],
        data.batteries.map(r=>[r.sku,r.capacity_Ah,r.failed_gates==='mass'?'XT60 / XT90 待核':r.connector,
          dec(r.total_g),dec(r.sizing_min),tag(r.result==='PASS'?'设计基线':(r.failed_gates==='mass'?'超重':'续航不足'),r.result==='PASS')])) +
          `<p class="note">设计要求为整机不超过 1,450 g，续航至少 10 分钟。采购前核实安装质量、接口与国内交期。
            ${link('reports/bom.csv','分层物料表')} · ${link('reports/stress.csv','敏感性分析')} · ${link('sourcing/request.md','询价清单')}</p>`) +
      details('任务舱接口与基板图', '<img loading="lazy" src="assets/interface.png" alt="接口与固定点"><img loading="lazy" src="assets/plate.png" alt="基板设计">');
  }
  function supply(idx = 0) {
    const routes = data.platforms;
    const selected = routes[idx];
    const route = selected.route;
    const scope = data.parts.filter(r => r.route === route);
    const actions = {
      A: '先确认成品托架与独立防脱，再定组装计划。同步核对生产者、激活和整机运行识别。',
      R: '原厂 31110 配合 S500 导轨。确认 D435 孔距、支架库存、机载电脑与独立稳压供电。',
      B: '询标准 RGB 整机及指导装配两种价格。先确认交付固件能导出原片和 PX4 日志。',
      C: '原厂 AL1 提供随动照明。装机后左右侧避障性能下降。优先比较借用和租用。',
      D: '使用原厂相机采集，保持机体原配。核对手机、充电设备及原片导出。'
    };
    const cost = (ccy, value) => value ? (ccy==='USD'?'US$':'¥') +
      Number(value).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}) : '待询';
    const phase = ['选型与回价','来料检查','地面联调','逐架次复核','基准飞行','带载对照','三次复测'];
    main.innerHTML = head('采购与试飞准备','点击方案编号查看明细。公开小计按数量汇总，含税到手价和交期由供应商确认。') +
      box('四类平台，五种配置',table(['方案','平台','已核价行','公开小计','选型条件'], routes.map((r,i)=>[
        `<button type="button" class="route" data-route="${i}" aria-pressed="${i===idx}" aria-label="查看方案 ${esc(r.route)}">${esc(r.route)}</button>`,
        esc(r.option),r.listed_lines+' / '+r.total_lines,cost(r.currency,r.listed_subtotal),actions[r.route]])) +
        `<p class="note">${link('docs/aircraft.zh-CN.md','采购与验证指南')} · ${link('sourcing/aircraft-rfq.md','询价稿')} · ${link('sourcing/aircraft.csv','全量清单')}</p>`) +
      box(esc(route)+'　'+esc(selected.option)+'　·　'+scope.length+' 项',table(['编号','用途','品名与来源','数量','单价','核对要求'],
        scope.map(p=>[esc(p.id),esc(p.label_zh),p.source.startsWith('https://') ?
          `<a href="${esc(p.source)}" target="_blank" rel="noopener noreferrer">${esc(p.item)}</a>` : esc(p.item),
          p.units,cost(p.currency,p.unit_reference),esc(p.confirm)]))) +
      details('交付与飞行验收计划',table(['阶段','责任角色','先决条件','验收要求','记录'], data.gates.map((g,i)=>[
        esc(g.id)+' '+phase[i],esc(g.lead),esc(g.entry),esc(g.acceptance),esc(g.record)]))+
        `<p class="note">${link('program/flight-plan.csv','分阶段计划')} · ${link('program/sortie-form.csv','单架次记录')}</p>`);
    document.querySelectorAll('.route').forEach(btn => btn.onclick = () => {
      const i = Number(btn.dataset.route);
      supply(i);
      document.querySelectorAll('.route')[i].focus({preventScroll:true});
    });
  }
  const pages = {flight,plan,quality,vision,design,supply};
  function go() {
    cancelAnimationFrame(frame);
    const id = location.hash.slice(1);
    const active = Object.hasOwn(pages,id) ? id : 'flight';
    document.querySelectorAll('nav button').forEach(b => {
      b.setAttribute('aria-current', String(b.dataset.page===active));
      b.onclick = () => { location.hash = b.dataset.page; };
    });
    pages[active]();
    window.scrollTo(0,0);
  }
  if (source.startsWith('https:')) {
    document.querySelector('.date').innerHTML = '<a href="https://github.com/Kane-952/uav-engineering-qualification">GitHub ↗</a>　2026.12.20';
  }
  window.addEventListener('hashchange',go);
  go();
})();
