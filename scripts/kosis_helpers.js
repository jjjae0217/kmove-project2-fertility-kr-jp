window.kLoad = function(orgId, tblId, timeoutMs = 45000) {
  return new Promise((resolve, reject) => {
    const old = document.getElementById('kframe_' + tblId); if (old) old.remove();
    const f = document.createElement('iframe'); f.id = 'kframe_' + tblId; f.style.cssText = 'width:1200px;height:800px;position:absolute;left:-5000px;top:0';
    f.src = `/statHtml/statHtml.do?orgId=${orgId}&tblId=${tblId}&conn_path=I2`;
    document.body.appendChild(f);
    const t0 = Date.now();
    const iv = setInterval(() => {
      try {
        const rm = f.contentWindow.document.getElementById('iframe_rightMenu');
        const cm = rm && rm.contentWindow.document.getElementById('iframe_centerMenu1');
        const cw = cm && cm.contentWindow;
        if (cw && cw.$ && cw.$.ui && cw.$.ui.fancytree && cw.document.getElementById('ParamInfo') && cw.$.ui.fancytree.getTree('#fancytree_0') && cw.g_result) {
          clearInterval(iv); setTimeout(() => resolve(cw), 800);
        }
      } catch (e) {}
      if (Date.now() - t0 > timeoutMs) { clearInterval(iv); reject(new Error('timeout ' + tblId)); }
    }, 400);
  });
};
window.kMeta = function(cw) {
  const $ = cw.$; const form = cw.document.getElementById('ParamInfo');
  const meta = {tblNm: form.tblNm.value, prd: cw.g_result, defPrd: form.defaulPeriodArr && form.defaulPeriodArr.value, items: [], classes: []};
  $.ui.fancytree.getTree('#fancytree_0').visit(n => meta.items.push(n.data.itmId + ':' + n.title));
  JSON.parse(form.classSet.value).forEach((c, i) => {
    const a = []; $.ui.fancytree.getTree('#fancytree_' + (i + 1)).visit(n => a.push(n.data.itmId + ':' + n.title + ':L' + n.getLevel()));
    meta.classes.push({objVarId: c.objVarId, n: a.length, list: a.length > 40 ? a.slice(0, 40).concat(['...']) : a});
  });
  return meta;
};
window.kGrab = async function(cw, opts) {
  const $ = cw.$; const form = cw.document.getElementById('ParamInfo');
  const prdSe = opts.prdSe || 'Y';
  const periods = opts.periods || (() => { const a = []; for (let y = opts.y0; y <= opts.y1; y++) a.push(String(y)); return a; })();
  const fl = [{targetId: 'PRD', targetValue: '', prdValue: prdSe + ',' + periods.join(',') + ',@'}];
  const items = []; $.ui.fancytree.getTree('#fancytree_0').visit(n => { if (!opts.items || opts.items.includes(n.data.itmId)) items.push(n.data.itmId); });
  items.forEach(id => fl.push({targetId: 'ITM_ID', targetValue: id, prdValue: ''}));
  let mult = items.length * periods.length;
  JSON.parse(form.classSet.value).forEach((c, i) => {
    const f = opts.classes && opts.classes[i]; const codes = [];
    $.ui.fancytree.getTree('#fancytree_' + (i + 1)).visit(n => {
      const ok = !f ? true : (f.lvl ? n.getLevel() <= f.lvl : true) && (f.codes ? f.codes.includes(n.data.itmId) : true);
      if (ok) codes.push(n.data.itmId);
    });
    codes.forEach(code => fl.push({targetId: 'OV_L' + (i + 1) + '_ID', targetValue: code, prdValue: ''}));
    mult *= codes.length;
  });
  form.fieldList.value = JSON.stringify(fl);
  if (form.periodStr) form.periodStr.value = prdSe;
  form.view.value = 'csv'; form.viewSubKind.value = '2_3'; form.viewKind.value = '2';
  if (form.itemMultiply) form.itemMultiply.value = mult; if (form.dimCo) form.dimCo.value = mult;
  if (form.downGridCsvType) form.downGridCsvType.value = 'ANSI';
  const hdr = {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest'};
  const r1 = await cw.fetch('/statHtml/downGrid.do', {method: 'POST', headers: hdr, body: $(form).serialize()});
  const j = await r1.json();
  form.file.value = j.file;
  const r2 = await cw.fetch('/statHtml/downNormal.do', {method: 'POST', headers: {'Content-Type': 'application/x-www-form-urlencoded'}, body: $(form).serialize()});
  const buf = await r2.arrayBuffer(); form.file.value = ''; form.viewSubKind.value = '';
  return {mult, file: j.file, text: new TextDecoder('euc-kr').decode(buf)};
};
window.kPack = function(blocks) { return blocks.map(b => '@@DATA ' + b.name + ' ' + (b.note || '') + '\n' + b.text + '\n@@END').join('\n') + '\n' + '#'.repeat(130000); };
'helpers ready';
