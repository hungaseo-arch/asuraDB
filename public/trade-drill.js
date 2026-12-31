/* 거래 현황(구매/판매) 드릴다운: 월 → 인보이스 → 라인. Databases 화면의 표 행 클릭을 받아 모달로 표시한다. */
(function () {
  if (window.__tradeDrill) return; window.__tradeDrill = true;
  var SB = 'https://subatvlyfglztdmyexfl.supabase.co';
  var KEY = 'sb_publishable_WrhN3b7zIQKyb2VzjYLI6w_1dggY7GN';
  var SIDES = {
    sales:    { inv: 'sap_sales_invoices',    lines: 'sap_sales_invoice_lines',    pview: 'v_db_sales_by_customer',  pname: '고객', unit: '매출', title: '판매(A/R)' },
    purchase: { inv: 'sap_purchase_invoices', lines: 'sap_purchase_invoice_lines', pview: 'v_db_purchases_by_vendor', pname: '벤더', unit: '매입', title: '구매(A/P)' }
  };
  var cache = { partners: null, items: {} };

  function token() {
    try { var k = Object.keys(localStorage).filter(function (x) { return /^sb-.*-auth-token$/.test(x); })[0]; return JSON.parse(localStorage.getItem(k)).access_token; } catch (e) { return null; }
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function n(v) { return Number(v || 0); }
  function fmt(v) { return Math.round(n(v)).toLocaleString('en-US'); }
  function neg(v) { return n(v) < 0 ? ' style="color:#dc2626"' : ''; }
  async function get(path) {
    var out = [], off = 0, page = 1000;
    for (;;) {
      var r = await fetch(SB + '/rest/v1/' + path, { headers: { apikey: KEY, Authorization: 'Bearer ' + (token() || KEY), Range: off + '-' + (off + page - 1) } });
      if (!r.ok) throw new Error('조회 실패 ' + r.status);
      var rows = await r.json(); out = out.concat(rows);
      if (rows.length < page) break; off += page;
    }
    return out;
  }
  async function partners() {
    if (!cache.partners) { var rows = await get('sap_partners?select=id,name'); var byId = {}, byName = {}; rows.forEach(function (p) { byId[p.id] = p.name; byName[p.name.trim()] = p.id; }); cache.partners = { byId: byId, byName: byName }; }
    return cache.partners;
  }
  async function itemDesc(skus) {
    var need = skus.filter(function (s) { return !(s in cache.items); });
    for (var i = 0; i < need.length; i += 120) {
      var part = need.slice(i, i + 120);
      var rows = await get('sap_items?select=sku,description&sku=in.(' + part.map(function (s) { return '"' + s.replace(/"/g, '') + '"'; }).join(',') + ')');
      part.forEach(function (s) { cache.items[s] = ''; }); rows.forEach(function (r) { cache.items[r.sku] = r.description || ''; });
    }
  }
  function nextMonth(ym) { var y = +ym.slice(0, 4), m = +ym.slice(5, 7); return m === 12 ? (y + 1) + '-01-01' : y + '-' + String(m + 1).padStart(2, '0') + '-01'; }

  /* ── 모달 골격 ── */
  var ov, stack = [];
  function open() {
    if (ov) return;
    ov = document.createElement('div');
    ov.style.cssText = 'position:fixed;inset:0;z-index:60;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;padding:16px';
    ov.innerHTML = '<div id="td-box" class="bg-card border border-border rounded-2xl shadow-2xl" style="width:100%;max-width:1100px;max-height:88vh;display:flex;flex-direction:column;overflow:hidden"></div>';
    ov.addEventListener('click', function (e) { if (e.target === ov) close(); });
    document.body.appendChild(ov);
  }
  function close() { if (ov) { ov.remove(); ov = null; } stack = []; }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && ov) close(); });
  function box() { return ov.querySelector('#td-box'); }
  function frame(title, sub, bodyHtml, canBack) {
    box().innerHTML =
      '<div style="display:flex;align-items:flex-start;gap:12px;padding:16px 20px" class="border-b border-border">' +
      (canBack ? '<button id="td-back" class="border border-border rounded-md hover:bg-accent" style="padding:2px 10px;font-size:12px">‹ 뒤로</button>' : '') +
      '<div style="min-width:0"><div style="font-weight:600;font-size:14px">' + esc(title) + '</div><div class="text-muted-foreground" style="font-size:11px">' + esc(sub) + '</div></div>' +
      '<button id="td-x" class="ml-auto rounded hover:bg-accent text-muted-foreground" style="padding:2px 8px;font-size:16px">×</button></div>' +
      '<div style="flex:1;overflow:auto">' + bodyHtml + '</div>' +
      '<div class="text-muted-foreground border-t border-border" style="padding:10px 20px;font-size:11px">금액은 할인 후 순액(취소·반품 음수) · VAT 별도 · USD 는 인보이스 환율 기준 환산</div>';
    box().querySelector('#td-x').onclick = close;
    var b = box().querySelector('#td-back'); if (b) b.onclick = function () { stack.pop(); var f = stack[stack.length - 1]; if (f) f(); };
  }
  function push(fn) { stack.push(fn); fn(); }
  var TH = 'class="bg-muted text-muted-foreground" style="position:sticky;top:0;padding:8px 12px;font-size:11px;font-weight:600;';
  function th(label, right) { return '<th ' + TH + 'text-align:' + (right ? 'right' : 'left') + '">' + label + '</th>'; }
  var TD = 'padding:6px 12px;font-size:12px;';
  function td(v, right, extra) { return '<td style="' + TD + (right ? 'text-align:right;font-variant-numeric:tabular-nums;' : '') + (extra || '') + '">' + v + '</td>'; }
  function loading() { box().querySelector('div[style*="overflow:auto"]').innerHTML = '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>'; }

  /* ── 거래처 → 월별 ── */
  async function showPartnerMonths(side, pid, name, code) {
    var S = SIDES[side];
    frame(name, (code ? code + ' · ' : '') + S.title + ' 월별 내역 (전체 기간) — 월을 클릭하면 인보이스별 거래내역', '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>', stack.length > 1);
    try {
      var rows = await get(S.pview + '?select=year_month,doc_cnt,qty,amount_idr,amount_usd&partner_id=eq.' + pid + '&order=year_month.desc');
      var t = rows.reduce(function (a, r) { a.q += n(r.qty); a.i += n(r.amount_idr); a.u += n(r.amount_usd); a.d += n(r.doc_cnt); return a; }, { q: 0, i: 0, u: 0, d: 0 });
      var html = '<table style="width:100%;border-collapse:collapse;white-space:nowrap"><thead><tr>' + th('연월') + th('인보이스', 1) + th('수량 (EA)', 1) + th(S.unit + ' (IDR)', 1) + th(S.unit + ' (USD)', 1) + '</tr></thead><tbody>' +
        rows.map(function (r) {
          return '<tr class="border-t border-border/50 hover:bg-accent/40" data-ym="' + r.year_month + '" style="cursor:pointer">' + td('<span class="text-primary" style="font-weight:500">' + r.year_month + '</span>') + td(fmt(r.doc_cnt), 1) + td(fmt(r.qty), 1) + td(fmt(r.amount_idr), 1, n(r.amount_idr) < 0 ? 'color:#dc2626;' : '') + td(fmt(r.amount_usd), 1) + '</tr>';
        }).join('') +
        '<tr class="border-t border-border" style="font-weight:600">' + td('합계') + td(fmt(t.d), 1) + td(fmt(t.q), 1) + td(fmt(t.i), 1) + td(fmt(t.u), 1) + '</tr></tbody></table>';
      if (!rows.length) html = '<div style="padding:40px;text-align:center" class="text-muted-foreground">거래 내역이 없습니다.</div>';
      frame(name, (code ? code + ' · ' : '') + S.title + ' 월별 내역 (전체 기간) — 월을 클릭하면 인보이스별 거래내역', (side === 'purchase' ? tabBar('ap') : '') + html, stack.length > 1);
      bindTabs(side, pid, name, code);
      box().querySelectorAll('tr[data-ym]').forEach(function (tr) { tr.onclick = function () { push(function () { showInvoices(side, tr.getAttribute('data-ym'), pid, name); }); }; });
    } catch (e) { frame(name, '', '<div style="padding:40px;text-align:center;color:#dc2626">' + esc(e.message) + '</div>', stack.length > 1); }
  }

  /* ── 월(+거래처) → 인보이스 목록 ── */
  async function showInvoices(side, ym, pid, pname) {
    var S = SIDES[side];
    var title = ym + ' ' + S.title + ' 인보이스' + (pname ? ' — ' + pname : '');
    frame(title, '인보이스를 클릭하면 품목별 라인이 펼쳐집니다', '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>', stack.length > 1);
    try {
      var P = await partners();
      var q = S.inv + '?select=doc_no,inv_date,partner_id,po,ex_rate,status&inv_date=gte.' + ym + '-01&inv_date=lt.' + nextMonth(ym) + (pid ? '&partner_id=eq.' + pid : '') + '&order=inv_date.asc,doc_no.asc';
      var invs = await get(q);
      var lines = [];
      for (var i = 0; i < invs.length; i += 150) {
        var ids = invs.slice(i, i + 150).map(function (v) { return v.doc_no; }).join(',');
        lines = lines.concat(await get(S.lines + '?select=doc_no,line_no,sku,qty,unit_price_idr,disc_amount_idr&doc_no=in.(' + ids + ')&order=doc_no.asc,line_no.asc'));
      }
      var skus = Array.from(new Set(lines.map(function (l) { return l.sku; })));
      await itemDesc(skus);
      var by = {}; lines.forEach(function (l) { (by[l.doc_no] = by[l.doc_no] || []).push(l); });
      invs.forEach(function (v) { var ls = by[v.doc_no] || []; v.ls = ls; v.qty = ls.reduce(function (a, l) { return a + n(l.qty); }, 0); v.idr = ls.reduce(function (a, l) { return a + n(l.disc_amount_idr); }, 0); v.usd = n(v.ex_rate) ? v.idr / n(v.ex_rate) : 0; v.pn = P.byId[v.partner_id] || ''; });
      var tot = invs.reduce(function (a, v) { a.q += v.qty; a.i += v.idr; a.u += v.usd; return a; }, { q: 0, i: 0, u: 0 });
      var showP = !pid;
      var cols = showP ? 8 : 7;
      function statusTag(s) { var cx = /CXL/.test(s || ''); return '<span style="font-size:10px;font-weight:700;padding:1px 6px;border-radius:9999px;border:1px solid ' + (cx ? '#fca5a5;color:#dc2626' : 'rgba(128,128,128,.4)') + '">' + esc(cx ? '취소' : (s || '')) + '</span>'; }
      function render(filter) {
        var f = (filter || '').toLowerCase();
        var list = invs.filter(function (v) { return !f || (String(v.doc_no) + ' ' + v.pn + ' ' + (v.po || '')).toLowerCase().indexOf(f) >= 0; });
        var body = list.map(function (v) {
          var r = '<tr class="border-t border-border/50 hover:bg-accent/40" data-doc="' + v.doc_no + '" style="cursor:pointer">' +
            td('<span class="text-primary" style="font-weight:500">' + v.doc_no + '</span>') + td(v.inv_date) + (showP ? td(esc(v.pn)) : '') + td(esc(v.po || '—'), 0, 'color:#888;') + td(statusTag(v.status)) +
            td(fmt(v.qty), 1) + td(fmt(v.idr), 1, v.idr < 0 ? 'color:#dc2626;' : '') + td(fmt(v.usd), 1, 'color:#888;') + '</tr>';
          r += '<tr data-lines="' + v.doc_no + '" style="display:none"><td colspan="' + cols + '" style="padding:0 12px 10px 32px" class="bg-muted/40"><table style="width:100%;border-collapse:collapse"><thead><tr>' +
            ['SKU', '품명', '수량', '단가 (IDR)', '금액 (IDR)'].map(function (h, k) { return '<th style="padding:4px 8px;font-size:11px;font-weight:600;text-align:' + (k < 2 ? 'left' : 'right') + '" class="text-muted-foreground">' + h + '</th>'; }).join('') + '</tr></thead><tbody>' +
            v.ls.map(function (l) { return '<tr class="border-t border-border/40"><td style="padding:3px 8px;font-size:11px;font-family:monospace">' + esc(l.sku) + '</td><td style="padding:3px 8px;font-size:11px">' + esc(cache.items[l.sku] || '') + '</td><td style="padding:3px 8px;font-size:11px;text-align:right">' + fmt(l.qty) + '</td><td style="padding:3px 8px;font-size:11px;text-align:right">' + fmt(l.unit_price_idr) + '</td><td style="padding:3px 8px;font-size:11px;text-align:right;' + (n(l.disc_amount_idr) < 0 ? 'color:#dc2626' : '') + '">' + fmt(l.disc_amount_idr) + '</td></tr>'; }).join('') +
            '</tbody></table></td></tr>';
          return r;
        }).join('');
        var tl = list.reduce(function (a, v) { a.q += v.qty; a.i += v.idr; a.u += v.usd; return a; }, { q: 0, i: 0, u: 0 });
        var h = '<div style="padding:10px 20px" class="border-b border-border"><input id="td-q" placeholder="' + (showP ? S.pname + '·' : '') + '인보이스·PO 검색…" value="' + esc(filter || '') + '" class="bg-card border border-border rounded-lg" style="padding:6px 10px;font-size:12px;width:260px"> <span class="text-muted-foreground" style="font-size:11px;margin-left:8px">' + list.length.toLocaleString() + '건 · ' + fmt(tl.q) + ' EA · ' + fmt(tl.i) + ' IDR · USD ' + fmt(tl.u) + '</span>' + (side === 'purchase' ? '<button id="td-gr" class="border border-border rounded-md hover:bg-accent text-primary" style="padding:3px 10px;font-size:12px;margin-left:12px">GR 입고 내역 ›</button>' : '') + '</div>' +
          '<table style="width:100%;border-collapse:collapse;white-space:nowrap"><thead><tr>' + th('인보이스') + th('일자') + (showP ? th(S.pname) : '') + th('PO') + th('상태') + th('수량 (EA)', 1) + th(S.unit + ' (IDR)', 1) + th(S.unit + ' (USD)', 1) + '</tr></thead><tbody>' +
          (body || '<tr><td colspan="' + cols + '" style="padding:40px;text-align:center" class="text-muted-foreground">인보이스가 없습니다.</td></tr>') + '</tbody></table>';
        frame(title, invs.length.toLocaleString() + '건 · 인보이스를 클릭하면 품목별 라인이 펼쳐집니다', h, stack.length > 1);
        box().querySelectorAll('tr[data-doc]').forEach(function (tr) { tr.onclick = function () { var d = box().querySelector('tr[data-lines="' + tr.getAttribute('data-doc') + '"]'); d.style.display = d.style.display === 'none' ? '' : 'none'; }; });
        var gb = box().querySelector('#td-gr'); if (gb) gb.onclick = function () { push(function () { showGR(ym, pid, pname); }); };
        var inp = box().querySelector('#td-q'); inp.oninput = function () { var pos = inp.selectionStart; render(inp.value); var i2 = box().querySelector('#td-q'); i2.focus(); i2.setSelectionRange(pos, pos); };
      }
      render('');
    } catch (e) { frame(title, '', '<div style="padding:40px;text-align:center;color:#dc2626">' + esc(e.message) + '</div>', stack.length > 1); }
  }

  /* ── 구매: GR(입고) 내역 — sap_gr_lines (SAP 2.2 GR Detail List) ── */
  function tabBar(active) {
    function b(k, l) { var on = active === k; return '<button data-tab="' + k + '" class="rounded-md border ' + (on ? 'bg-primary/15 text-primary border-primary/30' : 'border-border text-muted-foreground hover:bg-accent') + '" style="padding:4px 12px;font-size:12px;font-weight:600;margin-right:6px">' + l + '</button>'; }
    return '<div style="padding:10px 20px" class="border-b border-border">' + b('ap', 'A/P 인보이스') + b('gr', 'GR 입고') + '</div>';
  }
  function bindTabs(side, pid, name, code) {
    if (side !== 'purchase') return;
    box().querySelectorAll('button[data-tab]').forEach(function (b) {
      b.onclick = function () {
        var k = b.getAttribute('data-tab');
        stack[stack.length - 1] = k === 'gr' ? function () { showPartnerGRMonths(pid, name, code); } : function () { showPartnerMonths('purchase', pid, name, code); };
        stack[stack.length - 1]();
      };
    });
  }
  async function showPartnerGRMonths(pid, name, code) {
    var sub = (code ? code + ' · ' : '') + 'GR 입고 월별 (SAP 2.2 GR Detail List) — 월을 클릭하면 GR 번호별 상세';
    frame(name, sub, tabBar('gr') + '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>', stack.length > 1); bindTabs('purchase', pid, name, code);
    try {
      var rows = await get('sap_gr_lines?select=gr_no,gr_date,rcv_qty,rcv_amt_idr&partner_id=eq.' + pid);
      var by = {}; rows.forEach(function (r) { var m = String(r.gr_date).slice(0, 7); var o = by[m] = by[m] || { docs: {}, q: 0, i: 0 }; o.docs[r.gr_no] = 1; o.q += n(r.rcv_qty); o.i += n(r.rcv_amt_idr); });
      var ms = Object.keys(by).sort().reverse(); var t = { d: 0, q: 0, i: 0 };
      var html = ms.length ? '<table style="width:100%;border-collapse:collapse;white-space:nowrap"><thead><tr>' + th('연월') + th('GR 건수', 1) + th('입고수량 (EA)', 1) + th('입고금액 (IDR)', 1) + '</tr></thead><tbody>' + ms.map(function (m) {
        var o = by[m], d = Object.keys(o.docs).length; t.d += d; t.q += o.q; t.i += o.i;
        return '<tr class="border-t border-border/50 hover:bg-accent/40" data-ym="' + m + '" style="cursor:pointer">' + td('<span class="text-primary" style="font-weight:500">' + m + '</span>') + td(fmt(d), 1) + td(fmt(o.q), 1) + td(fmt(o.i), 1) + '</tr>';
      }).join('') + '<tr class="border-t border-border" style="font-weight:600">' + td('합계') + td(fmt(t.d), 1) + td(fmt(t.q), 1) + td(fmt(t.i), 1) + '</tr></tbody></table>' : '<div style="padding:40px;text-align:center" class="text-muted-foreground">GR 입고 내역이 없습니다. (적재 범위 2026-01 ~)</div>';
      frame(name, sub, tabBar('gr') + html, stack.length > 1); bindTabs('purchase', pid, name, code);
      box().querySelectorAll('tr[data-ym]').forEach(function (tr) { tr.onclick = function () { push(function () { showGR(tr.getAttribute('data-ym'), pid, name); }); }; });
    } catch (e) { frame(name, '', '<div style="padding:40px;text-align:center;color:#dc2626">' + esc(e.message) + '</div>', stack.length > 1); }
  }
  async function showGR(ym, pid, pname) {
    var title = ym + ' GR 입고' + (pname ? ' — ' + pname : '');
    frame(title, 'GR 번호를 클릭하면 품목별 라인이 펼쳐집니다', '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>', stack.length > 1);
    try {
      var rows = await get('sap_gr_lines?select=gr_no,gr_date,brand,card_name,sku,description,po_qty,rcv_qty,rcv_amt_idr,po_ref&gr_date=gte.' + ym + '-01&gr_date=lt.' + nextMonth(ym) + (pid ? '&partner_id=eq.' + pid : '') + '&order=gr_date.asc,gr_no.asc,sku.asc');
      var g = {}, order = []; rows.forEach(function (r) { if (!g[r.gr_no]) { g[r.gr_no] = { no: r.gr_no, date: r.gr_date, brand: r.brand, name: r.card_name, ls: [], q: 0, i: 0 }; order.push(r.gr_no); } var o = g[r.gr_no]; o.ls.push(r); o.q += n(r.rcv_qty); o.i += n(r.rcv_amt_idr); });
      var docs = order.map(function (k) { return g[k]; }); var showP = !pid; var cols = showP ? 6 : 5;
      function render(filter) {
        var f = (filter || '').toLowerCase();
        var list = docs.filter(function (d) { return !f || (d.no + ' ' + d.name + ' ' + (d.brand || '') + ' ' + d.ls.map(function (l) { return l.sku + ' ' + (l.description || ''); }).join(' ')).toLowerCase().indexOf(f) >= 0; });
        var tl = list.reduce(function (a, d) { a.q += d.q; a.i += d.i; return a; }, { q: 0, i: 0 });
        var body = list.map(function (d) {
          return '<tr class="border-t border-border/50 hover:bg-accent/40" data-doc="' + d.no + '" style="cursor:pointer">' + td('<span class="text-primary" style="font-weight:500">' + d.no + '</span>') + td(d.date) + (showP ? td(esc(d.name)) : '') + td(esc(d.brand || '—'), 0, 'color:#888;') + td(fmt(d.q), 1) + td(fmt(d.i), 1) + '</tr>' +
            '<tr data-lines="' + d.no + '" style="display:none"><td colspan="' + cols + '" style="padding:0 12px 10px 32px" class="bg-muted/40"><table style="width:100%;border-collapse:collapse"><thead><tr>' + ['SKU', '품명', 'PO번호', 'PO수량', '입고수량', '입고금액 (IDR)'].map(function (h, k) { return '<th style="padding:4px 8px;font-size:11px;font-weight:600;text-align:' + (k < 3 ? 'left' : 'right') + '" class="text-muted-foreground">' + h + '</th>'; }).join('') + '</tr></thead><tbody>' +
            d.ls.map(function (l) { return '<tr class="border-t border-border/40"><td style="padding:3px 8px;font-size:11px;font-family:monospace">' + esc(l.sku) + '</td><td style="padding:3px 8px;font-size:11px">' + esc(l.description || '') + '</td><td style="padding:3px 8px;font-size:11px;font-family:monospace">' + esc(l.po_ref || '') + '</td><td style="padding:3px 8px;font-size:11px;text-align:right">' + fmt(l.po_qty) + '</td><td style="padding:3px 8px;font-size:11px;text-align:right">' + fmt(l.rcv_qty) + '</td><td style="padding:3px 8px;font-size:11px;text-align:right">' + fmt(l.rcv_amt_idr) + '</td></tr>'; }).join('') + '</tbody></table></td></tr>';
        }).join('');
        var h = '<div style="padding:10px 20px" class="border-b border-border"><input id="td-q" placeholder="' + (showP ? '업체·' : '') + 'GR번호·SKU·품명 검색…" value="' + esc(filter || '') + '" class="bg-card border border-border rounded-lg" style="padding:6px 10px;font-size:12px;width:260px"> <span class="text-muted-foreground" style="font-size:11px;margin-left:8px">' + list.length.toLocaleString() + '건 · ' + fmt(tl.q) + ' EA · ' + fmt(tl.i) + ' IDR</span></div>' +
          '<table style="width:100%;border-collapse:collapse;white-space:nowrap"><thead><tr>' + th('GR 번호') + th('입고일') + (showP ? th('업체') : '') + th('브랜드') + th('입고수량 (EA)', 1) + th('입고금액 (IDR)', 1) + '</tr></thead><tbody>' + (body || '<tr><td colspan="' + cols + '" style="padding:40px;text-align:center" class="text-muted-foreground">GR 입고 내역이 없습니다.</td></tr>') + '</tbody></table>';
        frame(title, docs.length.toLocaleString() + '건 · GR 번호를 클릭하면 품목별 라인이 펼쳐집니다', h, stack.length > 1);
        box().querySelectorAll('tr[data-doc]').forEach(function (tr) { tr.onclick = function () { var d = box().querySelector('tr[data-lines="' + tr.getAttribute('data-doc') + '"]'); d.style.display = d.style.display === 'none' ? '' : 'none'; }; });
        var inp = box().querySelector('#td-q'); inp.oninput = function () { var pos = inp.selectionStart; render(inp.value); var i2 = box().querySelector('#td-q'); i2.focus(); i2.setSelectionRange(pos, pos); };
      }
      render('');
    } catch (e) { frame(title, '', '<div style="padding:40px;text-align:center;color:#dc2626">' + esc(e.message) + '</div>', stack.length > 1); }
  }

  /* ── 표 행 클릭 감지 ── */
  function ctx(tbl) {
    var cap = tbl.querySelector('caption');
    if (!cap || cap.textContent.indexOf('거래 집계 표') < 0) return null;
    var p = Array.prototype.find.call(document.querySelectorAll('p'), function (x) { return x.textContent.indexOf('출처: SAP') >= 0; });
    if (!p) return null;
    var side = p.textContent.indexOf('판매(A/R)') >= 0 ? 'sales' : 'purchase';
    var h = tbl.querySelectorAll('thead th')[1]; var dim = h ? h.textContent.trim() : '';
    return { side: side, dim: dim === '연월' ? 'period' : (dim === '고객사' || dim === '벤더') ? 'partner' : '' };
  }
  document.addEventListener('click', async function (e) {
    var tr = e.target.closest && e.target.closest('tbody tr'); if (!tr) return;
    var tbl = tr.closest('table'); if (!tbl) return;
    var c = ctx(tbl); if (!c || !c.dim) return;
    var cell = tr.children[1]; if (!cell) return;
    if (c.dim === 'period') {
      var ym = cell.textContent.trim().slice(0, 7); if (!/^\d{4}-\d{2}$/.test(ym)) return;
      open(); stack = []; push(function () { showInvoices(c.side, ym, null, null); });
    } else {
      var nm = (cell.querySelector('.font-medium') || cell).textContent.trim(); var code = (cell.querySelector('.font-mono') || { textContent: '' }).textContent.trim();
      if (!nm) return;
      open(); stack = []; frame(nm, '', '<div style="padding:40px;text-align:center" class="text-muted-foreground">불러오는 중…</div>', false);
      try { var P = await partners(); var pid = P.byName[nm]; if (!pid) throw new Error('거래처를 찾지 못했습니다: ' + nm); push(function () { showPartnerMonths(c.side, pid, nm, code); }); }
      catch (err) { frame(nm, '', '<div style="padding:40px;text-align:center;color:#dc2626">' + esc(err.message) + '</div>', false); }
    }
  }, true);

  /* ── 클릭 가능 표시 ── */
  var mo = new MutationObserver(function () {
    document.querySelectorAll('table').forEach(function (tbl) {
      var c = ctx(tbl); if (!c || !c.dim) return;
      tbl.querySelectorAll('tbody tr').forEach(function (tr) { if (tr.children.length > 2 && !tr.__tdm) { tr.__tdm = 1; tr.style.cursor = 'pointer'; var f = tr.children[1].firstElementChild; if (f) f.classList.add('text-primary'); } });
    });
  });
  mo.observe(document.body, { childList: true, subtree: true });

  /* 주소로 바로 진입(#/databases?tab=sales&q=…)하면 거래 현황이 로드되지 않고 빈 표로 남는 문제를 보정:
     빈 표 + 기간 목록 없음이 감지되면 반대편 탭을 눌렀다 돌아와 로드를 유도한다(최대 2회). */
  var kick = 0;
  setInterval(function () {
    if (kick >= 2) return;
    var m = location.hash.match(/tab=(sales|purchase)/); if (!m) return;
    var main = document.querySelector('main'); if (!main) return;
    var t = main.innerText;
    if (t.indexOf('거래 집계 표') < 0 || t.indexOf('불러오는 중') >= 0 || t.indexOf('데이터가 없습니다') < 0) return;
    if (main.querySelector('select option')) return;
    var btns = Array.prototype.slice.call(main.querySelectorAll('button'));
    var cur = m[1] === 'sales' ? '판매 현황' : '구매 현황', other = m[1] === 'sales' ? '구매 현황' : '판매 현황';
    var bo = btns.filter(function (b) { return b.textContent.trim() === other; })[0], bc = btns.filter(function (b) { return b.textContent.trim() === cur; })[0];
    if (!bo || !bc) return;
    kick++; bo.click(); setTimeout(function () { bc.click(); }, 1500);
  }, 2500);
})();
