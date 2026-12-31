// 网页的动作：把你点的、说的发给 server.py，再把结果画出来。规则都在后台，这里不做决定。
const $ = q => document.querySelector(q);
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const acts = t => esc(t).replace(/（[^）]*）/g, m => `<i>${m}</i>`);       // （动作）写成另一种颜色
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let S = null, busy = false, typing = 0, returnTo = null;
let cur = null;                                               // 正在跟哪位客人说话（英文名）
let picked = {};                                              // 每位客人刚才想起的那几条
const G = () => S.guests.find(g => g.key === cur) || S.guests[0];
const mine = () => S.talk.filter(t => t.to === cur);          // 今晚跟这位说过的话
const ta = () => G().ta;                                      // 她 / 他
const at = key => SEATS[S.guests.find(g => g.key === key).seat];   // 每位客人有固定的座位，别人没来也不挪
let whisper = false;                                          // 小声说：只有正在说话的这位听得见
const who = key => document.querySelector(`.guest[data-key="${key}"]`);

async function call(path, body) {
  try {
    const r = await fetch('/api/' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined);
    var ok = r.ok, data = await r.json();
  } catch { throw Object.assign(new Error('后台没开着。双击 start.command 打开它，这一页不用刷新'), { cut: true }); }
  if (!ok) throw new Error(data.error);
  return data;
}
// 后台断过一次：等它回来，接着今晚聊到的地方，不用刷新网页。最多等 40 秒
let linking = null;
const relink = save => linking ||= (async () => {
  try {
    for (let i = 0; ; i++) {
      try {
        const now = await call('state');
        const back = now.open ? now : (await call('start', { slot: 'continue', save })).state;
        toast(''); return back;
      } catch (e) { if (!e.cut || i >= 40) throw e; }
      toast('后台断了一下，正在接回来……'); await nap(1000);
    }
  } finally { linking = null; }
})();
const gone = e => e.cut || e.message === '还没开张';
async function api(path, body) {
  const was = S?.open && !S.closed ? S : null;
  try { return await call(path, body); } catch (e) {
    if (!was || ['state', 'start', 'look', 'speakup'].includes(path) || !gone(e)) throw e;
    const back = await relink(was.which);
    if (path === 'aside' && body.do !== 'start') throw new Error('后台断了一下，已经接回来了。后厨这段没记上，可以再去一次');
    const last = back.talk.at(-1);                       // 断之前其实已经说完了：直接用那句，不重复说
    if ((path === 'say' || path === 'serve') && back.talk.length > was.talk.length && last.to === body.to) return { result: { kind: '回话', ...last }, state: back };
    return call(path, body);
  }
}
let toastTimer;
function toast(t) { $('#toast').textContent = t; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('#toast').textContent = '', 5000); }

function draw(fresh) {
  $('#wall').innerHTML = drawWall(S, G()); $('#bar').innerHTML = counter(); $('#counter').innerHTML = drawCounter(S, fresh);
  if ($('#guests').children.length !== S.guests.length) $('#guests').innerHTML = S.guests.map(g => guestSVG(g, g.seat)).join('');
  $('#stage').classList.toggle('closed', S.closed); $('#talk').hidden = S.closed;
  focus();
}
// 换一位客人说话：别人暗一点，对话框的小尖角指着她，灯笼换成她的
function focus() {
  document.querySelectorAll('.guest').forEach(e => e.classList.toggle('on', e.dataset.key === cur));
  $('#talk').style.setProperty('--at', at(cur) / 16 + '%');
  $('#name').textContent = G().name; $('#text').placeholder = `${whisper ? '小声跟' : '跟'}${G().name}说点什么……`;
  const near = S.guests.filter(g => g.key !== cur).map(g => g.name).join('、');       // 旁边有人，才有「小声说」
  $('#quietly').hidden = !near; $('#quietly').setAttribute('aria-pressed', whisper); $('#talk').classList.toggle('hushed', whisper);
  $('#quietly').dataset.tip = whisper ? `正在小声说，只有${G().name}听得见` : `点一下，只有${G().name}听得见`;
  $('#kitchen').hidden = !near || S.closed;
  $('#up').hidden = !G().wanted.length; $('#up').textContent = '端上 ' + G().wanted.join('、');
}
function show() {                        // 对话框里放她今晚最后说的那句
  const last = mine().at(-1);
  $('#you').textContent = '';
  $('#line').innerHTML = acts(last ? last.reply : G().opening);
}
function pick(key) { if (busy || S.closed || key === cur) return; typing++; const called = spoken === key; hushed(); cur = key; whisper = false; $('#thoughts').innerHTML = ''; draw(); show(); if (called) recall(key); $('#text').focus({ preventScroll: true }); }

// ---- 客人的样子：平时、眨眼、说话、吃东西 ----
function pose(key, p) { const e = who(key); if (e) e.dataset.pose = p; }
const eating = key => S.guests.find(g => g.key === key)?.table.some(d => !d.done && !['杯', '玻璃', '碟'].includes((LOOK[d.name] || [])[0]));
function mood(m) {
  const e = who(cur); if (!e) return;
  e.dataset.mood = m; pose(cur, m === 'thinking' && eating(cur) ? 'eat' : 'rest');
}
if (!still) {
  setInterval(() => S?.guests?.forEach(g => setTimeout(() => {              // 眨眼：每位客人错开一点
    const e = who(g.key); if (!e || e.dataset.mood === 'talking' || e.dataset.pose === 'eat') return;
    pose(g.key, 'blink'); setTimeout(() => e.dataset.pose === 'blink' && pose(g.key, 'rest'), 130);
  }, Math.random() * 1800)), 4200);
  setInterval(() => S?.guests?.forEach(g => {                               // 桌上还有没吃完的（甜点和饮料不用筷子，不算），就隔一会儿吃两口
    const e = who(g.key); if (!e || e.dataset.mood || !eating(g.key)) return;
    pose(g.key, 'eat'); setTimeout(() => !e.dataset.mood && pose(g.key, 'rest'), 3200);
  }), 9000);
}

// ---- 去后厨：客人自己聊。说不说、说什么、什么时候停，都是他们各自选的；这里只负责一句一句演出来 ----
const nap = ms => new Promise(d => setTimeout(d, ms));
let away = null;                         // 在后厨的时候：{shown 演了几句, asking 正在要的下一句, over}
async function goKitchen() {
  if (busy || S.closed || away) return;
  if (S.guests.length < 2) return toast(`今晚只有${G().name}一个人，没人陪${ta()}聊`);
  hushed();
  const me = away = { shown: 0, asking: null, over: false };
  setBusy(true); typing++; $('#thoughts').innerHTML = ''; $('#talk').hidden = true; $('#kitchen').hidden = true;
  $('#stage').classList.add('away'); $('#away').hidden = false; $('#both').hidden = true; $('#backin').disabled = false;
  $('#far').textContent = '你在后厨。他们以为你听不见。';
  const next = () => { const p = api('aside', { do: 'next' }); p.catch(() => {}); return p; };
  try {
    await api('aside', { do: 'start' });
    me.asking = next();
    while (away === me && !me.leaving) {
      const { line } = await me.asking;
      if (me.leaving) return;
      if (!line.who) break;
      me.shown++;
      const last = line.do === '不想聊了';
      me.asking = last ? null : next();                                      // 演这一句的时候，下一位已经在想了
      if (line.text) await bubble(line, me);
      if (last) break;
    }
    if (me.leaving) return;
    me.over = true; $('#gossip').innerHTML = ''; $('#both').hidden = !me.shown;
    $('#far').textContent = me.shown ? '他们不聊了，各吃各的。' : '他们谁也没开口。';
  } catch (e) { if (!me.leaving) { toast(e.message); $('#far').textContent = '没连上，他们没接着聊。'; $('#both').hidden = !me.shown; } }
}
async function bubble({ who: key, do: what, text }, me) {
  const [a, b] = [key, S.guests.find(g => g.key !== key).key].map(at), said = what !== '不说话';
  $('#gossip').innerHTML = `<p class="${a < b ? 'l' : 'r'}${said ? '' : ' mute'}" style="left:${(a + b) / 32}%">${said ? acts(text) : `<i>${esc(text)}</i>`}</p>`;
  const end = Date.now() + (said ? 1300 + text.length * 95 : 2000); let n = 0;
  while (Date.now() < end && !me.leaving) {
    if (said) pose(key, n++ % 2 || Date.now() > end - 900 ? 'rest' : 'talk');
    await nap(150);
  }
  pose(key, 'rest');
}
async function comeBack(read) {
  const me = away; if (!me || me.leaving) return;
  me.leaving = true; $('#gossip').innerHTML = ''; $('#backin').disabled = true; $('#both').hidden = true;
  $('#far').textContent = me.shown ? '他们把刚才聊的，各自记进日记……' : '你掀开门帘。';
  if (me.asking) await me.asking.catch(() => {});
  try { S = (await api('aside', { do: 'end', shown: me.shown })).state; } catch (e) { toast(e.message); }
  away = null; $('#stage').classList.remove('away'); $('#away').hidden = true;
  setBusy(false); draw(); show();
  if (read) PANELS.both(); else $('#text').focus({ preventScroll: true });
}

// ---- 主动开口：安静了一阵子，或者刚给旁边那位上了菜，就问问客人想不想说点什么。说不说由他们自己定 ----
const QUIET_FOR = 30000;                 // 你多久没动静，算「安静了一阵子」
let lastMove = Date.now(), asked = false, spoken = null;      // asked：这段安静已经问过了；spoken：旁边那位说了、你还没点他
function moved() { lastMove = Date.now(); }
function alone() { return S?.open && !S.closed && !busy && !away && $('#panel').hidden && $('#tour').hidden && $('#title').classList.contains('gone') && !document.hidden; }
async function invite(served) {
  asked = true;
  const night = S.night, save = S.which;
  const r = await api('speakup', served ? { served } : {}).catch(() => null);      // 没连上就算了，本来也没人问
  if (!r?.who) return;
  const line = r.result.reply, here = () => S.which === save && S.night === night && !S.closed && $('#title').classList.contains('gone');
  if (!busy && here()) S = r.state;
  while (here() && (busy || !$('#panel').hidden)) await nap(200);              // 你正翻着日记，就等你合上再说
  if (!here() || S.talk.at(-1)?.reply !== line) return;                        // 你先说了别的：不再演，「回看」里找得到
  picked[r.who] = r.result.picked; draw(); $('#thoughts').innerHTML = '';
  if (r.who === cur) { recall(cur); $('#you').textContent = ''; await type(line); moved(); }
  else callOut(r.who, line);
}
async function callOut(key, text) {      // 旁边那位开口：气泡冒在他那边，点一下就跟他说
  spoken = key;
  const a = at(key), b = at(cur);
  $('#gossip').innerHTML = `<button type="button" id="answer" class="${a < b ? 'l' : 'r'}" style="left:${(a + b) / 32}%" aria-label="${esc(S.guests.find(g => g.key === key).name)}跟你说话，点一下回答">${acts(text)}</button>`;
  const end = Date.now() + 700 + text.length * 90; let n = 0;
  while (Date.now() < end && spoken === key) { pose(key, n++ % 2 ? 'rest' : 'talk'); await nap(150); }
  pose(key, 'rest'); moved();
}
function hushed() { if (spoken) { spoken = null; $('#gossip').innerHTML = ''; } }
setInterval(() => { if (!asked && alone() && !$('#text').value && Date.now() - lastMove > QUIET_FOR) invite(); }, 1000);
['pointerdown', 'keydown', 'input'].forEach(k => document.addEventListener(k, moved, true));

function type(text) {                    // 一个字一个字地说
  const id = ++typing, chars = [...text]; let n = still ? chars.length : 0;
  mood('talking');
  return new Promise(done => (function step() {
    if (id !== typing) return done();
    const said = chars.slice(0, n).join(''), acting = said.lastIndexOf('（') > said.lastIndexOf('）');
    pose(cur, !acting && n % 6 < 3 ? 'talk' : 'rest');                      // 写动作的时候嘴不动
    $('#line').innerHTML = acts(chars.slice(0, n).join('').replace(/（[^）]*$/, m => m + '）').replace(/（）$/, '')); $('#line').scrollTop = 1e6;
    if (n++ < chars.length) return setTimeout(step, 34);
    mood(''); done();
  })());
}
function setBusy(on) { busy = on; $('#talk').classList.toggle('busy', on); $('#text').disabled = on; }

function recall(key) {                  // 小纸条：听到这句话，最先想起的两条日记
  const top = [...(picked[key] || [])].sort((a, b) => b.total - a.total).slice(0, 2);
  $('#thoughts').style.left = at(key) / 16 + 6.8 + '%';
  $('#thoughts').innerHTML = top.map((m, i) => `<p style="animation-delay:${i * .4}s"><b>想起第 ${m.night} 晚</b>${esc(m.text.length > 24 ? m.text.slice(0, 23) + '…' : m.text)}</p>`).join('');
}
async function speak(path, body, shown) {
  if (busy) return;
  hushed(); asked = false;
  setBusy(true); typing++; $('#thoughts').innerHTML = '';
  if (body.dishes) {                     // 先看见菜端过去，她再开口
    G().table.push(...body.dishes.map(name => ({ name, done: false, note: body.note || '' })));
    G().wanted = []; draw({ key: cur, names: body.dishes });
    if (!still) await new Promise(d => setTimeout(d, 900));
  }
  mood('thinking'); $('#you').textContent = shown; $('#line').innerHTML = '';
  try {
    const { result, state } = await api(path, { ...body, to: cur });
    S = state; draw();
    if (result.kind === '回话') {
      picked[cur] = result.picked; $('#you').textContent = '';
      recall(cur);
      await type(result.reply);
    } else {
      mood(''); $('#you').textContent = ''; $('#line').innerHTML = `<i>${{ 没接话: '（没接话。换句话试试？）', 没上成: '（没找到要上的菜。点墙上的菜单试试）' }[result.kind] || '（没连上模型，这句没算。再说一次试试）'}</i>`;
      if (body.text) $('#text').value = body.text;
    }
  } catch (e) { S = await api('state').catch(() => S); draw(); mood(''); show(); toast(e.message); if (body.text) $('#text').value = body.text; }
  draft(); setBusy(false); moved(); $('#text').focus({ preventScroll: true });
  if (body.dishes && S.guests.length > 1) invite(cur);         // 旁边那位看见你端菜了
}

// ---- 点开的页面 ----
function open(kind, html) {
  if ($('#panel').hidden) returnTo = document.activeElement;
  $('#panel').hidden = false;
  $('#panel').innerHTML = `<div class="sheet s-${kind}" role="dialog" aria-modal="true" tabindex="-1">${kind === 'close' ? '' : '<button class="x" aria-label="合上">合</button>'}${html}</div>`;
  $('.sheet').focus({ preventScroll: true });
}
const locked = () => !!$('.s-close');      // 打烊写日记的时候不能关
function shut() { if (locked()) return; $('#panel').hidden = true; $('#panel').innerHTML = ''; const again = returnTo?.id && document.getElementById(returnTo.id); (again || $('#text')).focus({ preventScroll: true }); }

const bar = (name, v, color) => `<span>${name} ${v.toFixed(2)}<i><b style="width:${Math.min(100, v * 100)}%;background:${color}"></b></i></span>`;
const ear = e => e.day ? '<small class="ear">白天</small>' : e.heard ? '<small class="ear">旁听</small>' : e.with ? '<small class="ear">闲聊</small>' : '';
// 一条旧看法后来怎么了：在后面几晚的「变化」里找。12 月 29 日以前的存档没记，就只说后来没再提起
const fate = (versions, line) => {
  if (versions.at(-1).看法.some(x => x.一句 === line)) return '现在还这么想';
  const c = versions.flatMap(v => (v.变化 || []).map(x => ({ ...x, night: v.night }))).find(x => x.原来 === line);
  return !c ? '后来没再提起' : c.怎么 === '放下了' ? '想起得少了，放下了' : `第 ${c.night} 晚${c.怎么 === '更清楚了' ? '看得更清楚了' : '不这么想了'}：${esc(c.现在)}`;
};
// 新近度 → 墨水深浅：0.35 以下都算最淡，中间拉开一些，不然隔几晚也看不出差别；最淡 0.4，字还认得出
const ink = clear => (.4 + .6 * Math.min(1, Math.max(0, (clear - .35) / .65)) ** 1.3).toFixed(2);
const PANELS = {
  diary() {
    const hit = new Set((picked[cur] || []).map(m => m.night + m.text)), nights = [...new Set(G().diary.map(e => e.night))].reverse();
    const recent = S.closed ? 0 : Math.min(5, mine().length);
    const now = [...(picked[cur] || [])].sort((a, b) => b.total - a.total);
    open('diary', `<div class="page"><h2>刚才想起来的</h2>${now.length ? `<p class="hint">听见你那句话，${ta()}从 ${G().diary.length} 条日记里想起了这 ${now.length} 条。三样加起来分高的先想起来，满分 3 分。</p>` + now.map(m => `<div class="mem"><div class="top"><span>第 ${m.night} 晚：${esc(m.text)}</span><b>${m.total.toFixed(2)}</b></div><div class="sum"><i style="width:${m.total / 3 * 100}%"></i></div><div class="bars">${bar('新近', m.recency, '#3d5560')}${bar('重要', m.importance, '#cf5a2e')}${bar('相关', m.relevance, '#d99a2b')}</div></div>`).join('') : `<p class="hint">还没有。跟${ta()}多聊几句，再回来看。</p>`}</div>
    <div class="page"><h2>${esc(G().name)}的日记</h2>${nights.length > 1 ? '<p class="hint">墨水越淡，忘得越多。重要的事淡得慢。</p>' : ''}${nights.length ? '' : `<p class="hint">还是空的。刚说的话${ta()}都记得原话；聊得久了，或者打烊以后，才写成日记。标着「旁听」的，是坐在旁边听见的；标着「闲聊」的，是你去后厨时客人自己聊的；标着「白天」的，是${ta()}来店里之前自己碰上的事。</p>`}${recent ? `<p class="hint">最近 ${recent} 个来回，${ta()}记得的是原话，点对话框里的「回看」能看到。超过 5 个来回，最早的就会写进日记；打烊时，剩下的一起写。</p>` : ''}${nights.map(n => `<h3>第 ${n} 晚</h3>` + G().diary.filter(e => e.night === n).map(e => `<p class="ent${hit.has(e.night + e.text) ? ' hit' : ''}" style="--ink-left:${ink(e.clear)}"><span>${ear(e)}${esc(e.text)}</span><em>重要 ${e.importance ?? '？'}<small>新近 ${Math.min(1, e.clear).toFixed(2)}</small></em></p>`).join('')).join('')}</div>`);
  },
  trust() {
    open('trust', `<h2>${esc(G().name)}信你几分</h2><p class="hint">灯笼亮得越多，${ta()}<b>愿意跟你说的越多</b>。做到${ta()}看重的事就加，踩到底线就减，每晚打烊后最多变一盏。你们见过 ${G().met} 次，现在最多能亮 ${G().ceiling} 盏。</p>
    <div class="lv">${[1, 2, 3, 4].map(i => `<div class="${i <= G().trust ? 'on' : ''}${i === G().trust ? ' now' : ''}"><small>第 ${i} 盏${i === G().trust ? '，现在' : ''}</small><b>${esc(G().cards[i][0])}</b><p>${esc(G().cards[i][1])}</p></div>`).join('')}</div>
    <h3>每一晚，你做了什么</h3>${[...G().log].reverse().map(l => `<div class="nt"><p>第 ${l.night} 晚</p><p>${l.信任[0]} 盏 → ${l.信任[1]} 盏</p><div>${l.老板做的事.map(d => `<p class="${d.类别 === '越界' ? 'bad' : 'good'}">${esc(d.对上哪一条 || d.类别)}：${esc(d.事)}</p>`).join('') || `<p>没有${ta()}特别在意的事</p>`}</div></div>`).join('') || `<p class="hint">还没打过烊，${ta()}还没想过你这个人。</p>`}`);
  },
  view() {                               // 每晚只列新想到的；原样留下来的旧看法不重复写，标一句「现在还这么想」
    const why = b => { const l = b.map(i => G().diary[i]).filter(Boolean); return `因为：${l.slice(0, 2).map(e => `第 ${e.night} 晚「${esc(e.text)}」`).join('；')}${l.length > 2 ? `，还有 ${l.length - 2} 条日记` : ''}`; };
    const now = G().view, held = new Set(now?.看法.map(x => x.一句)), nights = now ? [...G().pastViews, now].reverse() : [];
    open('view', `<h2>${esc(G().name)}没说出口的话</h2><p class="hint">每晚回家路上，${ta()}会回想今晚，琢磨<b>你是个什么样的人</b>，嘴上不会说，被招财猫听见了。每一句都要在日记里找得到根据，找不到的不算。<br><b>亮的</b>是${ta()}现在的看法，跟你说话时会带着；<b>暗的</b>是以前的看法，下面写着后来怎么了。</p>${nights.map(v => {
      const fresh = v.看法.filter(x => Array.isArray(x.根据));
      return `<h3>第 ${v.night} 晚${fresh.length ? `，${ta()}新想到` : '，没有改主意'}</h3>` + fresh.map(x => `<div class="slip${held.has(x.一句) ? '' : ' old'}"><p>${esc(x.一句)}</p><small>${why(x.根据)}</small><small class="held">${fate([...G().pastViews, now], x.一句)}</small></div>`).join('');
    }).join('') || `<div class="slip"><p>猫还没听见什么。等今晚打了烊，${ta()}回去路上会想想你。</p></div>`}`);
  },
  others() {                             // 客人眼里的另一位客人：最新的在上面，以前的暗一点
    const why = (g, b) => { const l = b.map(i => g.diary[i]).filter(Boolean); return `因为：${l.slice(0, 2).map(e => `第 ${e.night} 晚「${esc(e.text)}」`).join('；')}${l.length > 2 ? `，还有 ${l.length - 2} 条日记` : ''}`; };
    const pages = S.guests.flatMap(g => g.others.map(o => {
      const nights = o.now ? [...o.history, o.now].reverse() : [], held = new Set(o.now?.看法.map(x => x.一句));
      return `<section><h3>${esc(g.name)}眼里的${esc(o.name)}</h3>${o.now ? `<p class="tie">${esc(o.now.算什么)}</p><p class="hint">一起在店里 ${o.nights} 晚。愿意聊到：<b>${esc(o.talkNames[o.level])}</b>（第 ${o.level} 档，一共 4 档）</p>` : `<p class="hint">${o.nights > 1 ? `一起在店里 ${o.nights} 晚，还没想过。` : '今晚第一次在店里碰见，还没想过。'}打烊以后，回家路上才会想。</p>`}${nights.map(v => {
        const fresh = v.看法.filter(x => Array.isArray(x.根据));
        return `<h4>第 ${v.night} 晚${v === o.now ? '' : `，那时算「${esc(v.算什么)}」`}</h4>` + (fresh.map(x => `<div class="slip${held.has(x.一句) ? '' : ' old'}"><p>${esc(x.一句)}</p><small>${why(g, x.根据)}</small><small class="held">${fate([...o.history, o.now], x.一句)}</small></div>`).join('') || '<p class="hint">没有新的想法。</p>') + (v.处出来的事 || []).map(d => `<p class="hint">${d.类别 === '走近' ? '走近了一点' : '疏远了一点'}：${esc(d.事)}</p>`).join('') + (v.聊到 && v.聊到 !== v.原来聊到 ? `<p class="hint">愿意聊到：${esc(o.talkNames[v.原来聊到])} → <b>${esc(o.talkNames[v.聊到])}</b></p>` : '');
      }).join('')}</section>`;
    }));
    open('others', `<h2>他们眼里的对方</h2><p class="hint">每晚回家路上，客人也会想想坐在旁边的那一位。红边的是现在还这么想的，灰边的下面写着后来怎么了。</p>${pages.length ? `<div class="two">${pages.join('')}</div>` : '<p class="hint">还没有客人在店里碰见过别人。</p>'}`);
  },
  scene() {
    const t = G().table.map(d => esc(d.name) + (d.note ? `（${esc(d.note)}）` : '') + (d.done ? '，吃完了' : '')).join('；');
    open('scene', `<h2>店里的事</h2><p class="hint">这一页只有代码能写，${ta()}只能看，所以${ta()}不会记错第几晚，也吃不到没端上来的菜。</p><dl><dt>今晚</dt><dd>开张以来第 ${S.night} 晚</dd><dt>见过几次</dt><dd>这是${ta()}第 ${G().met} 次见到你</dd><dt>${esc(G().name)}面前</dt><dd>${t || '还空着'}</dd>${S.guests.length > 1 ? `<dt>旁边</dt><dd>${S.guests.filter(g => g !== G()).map(g => `${esc(g.name)}也在，你大声说的话${esc(g.name)}都听得见`).join('；')}</dd>` : ''}<dt>${ta()}想要</dt><dd>${G().wanted.map(esc).join('、') || '没有等着上的'}</dd></dl>`);
  },
  menu() {
    open('menu', `<h2>今晚的菜单</h2><div class="cols">${Object.entries(S.menu).map(([kind, items]) => `<section><h3>${kind}</h3>${items.map(d => `<button type="button" data-dish="${esc(d.name)}"><span>${esc(d.name)}</span><em>${d.price} 元</em></button>`).join('')}</section>`).join('')}</div><p class="hint">点一道，端给客人。</p>`);
  },
  brain() {
    const last = mine().findLast(t => t.player)?.player || '';
    const add = [   // [设计方案里的名字, 英文, 一句人话, 怎么做到的]
      ['人设 + 最近对话', 'Persona + Short-term Memory', '只记得刚才聊的。', '模型每次只看到人设和最近 10 条对话，更早的就忘了。'],
      ['日记本 + 场景记忆', 'Diary + Scene Memory', '把聊过的写成日记，下次来还记得。', 'AI 记录员把每轮旧对话写成一句要点，回话时带上最近 30 条。桌上有什么由代码记，不靠 AI。'],
      ['检索', 'Memory Retrieval', '听到你的话，只想起最该想起的事。', '每条日记按新近、重要、相关三项打分，取总分最高的 8 条。'],
      ['反思', 'Reflection', '打烊后琢磨你是个什么样的人。', 'AI 从日记里总结对你的看法，每句都要有依据；信任升降由代码计算。'],
    ];
    open('brain', `<h2>四味调料，四层记忆</h2><p>同一句话，用不同层的记忆各答一次，不写进日记。每一层都建立在前一层上。</p><div class="row"><input id="ask" maxlength="300" aria-label="想问${ta()}的话" value="${esc(last)}" placeholder="写一句想问${ta()}的话"><button class="btn" id="all" type="button">四味都尝</button></div>
    <div class="jars">${JARS.map((j, i) => `<article><svg viewBox="-12 -34 72 122" aria-hidden="true">${jar(j, i).replace(/translate\(\d+ 0\)/, 'translate(0 0)')}</svg><h3><small>第 ${i + 1} 层</small>${add[i][0]}<small>${add[i][1]}</small></h3><p class="gist">${add[i][2]}</p><p class="add">${add[i][3]}</p><p class="ans" id="ans${i + 1}" aria-live="polite"></p><button class="btn quiet" type="button" data-layer="${i + 1}">尝一口</button></article>`).join('')}</div>`);
  },
  log() {
    open('log', `<h2>今晚和${esc(G().name)}说过的话</h2>${mine().map(t => `${t.player ? `<p class="you">你${t.whisper ? '（小声）' : ''}：${esc(t.player)}</p>` : ''}<p class="her">${esc(G().name)}${t.player ? '' : '（主动开口）'}：${acts(t.reply)}</p>`).join('') || '<p class="hint">还没开口呢。</p>'}${S.asides.length ? '<button class="btn quiet" id="both2" type="button">你去后厨时，他们聊的</button>' : ''}`);
  },
  kitchen() { goKitchen(); },
  both() {                               // 同一段话，两本日记并排：各记各的
    const n = S.asides.length, lines = S.asides.at(-1) || [], name = k => esc(S.guests.find(g => g.key === k)?.name);
    open('both', `<h2>你去后厨的时候</h2><div class="heardall">${lines.map(l => l.do === '不说话' ? `<p class="hint">${name(l.who)}没说话${l.text ? '，' + esc(l.text) : ''}</p>` : l.text ? `<p><b>${name(l.who)}：</b>${acts(l.text)}</p>` : '').join('')}</div>
    <p class="hint">同一段话，各自记进自己的日记。没听见过对方的名字，就写不出名字。</p><div class="two">${S.guests.map(g => `<section><h3>${esc(g.name)}的日记</h3>${g.diary.filter(e => e.night === S.night && e.aside === n).map(e => `<p class="ent"><span>${esc(e.text)}</span><em>重要 ${e.importance ?? '？'}</em></p>`).join('') || '<p class="hint">这段没记下来。</p>'}</section>`).join('')}</div>`);
  },
  close() {
    if (S.closed) return;
    open('ask', `<h2>今晚就到这儿？</h2><p>打烊以后，客人会把今晚的事写进日记，再想想你这个人。</p><div class="row"><button class="btn" id="yes" type="button">打烊</button><button class="btn quiet" id="no" type="button">再坐一会儿</button></div>`);
  },
};
function order(name) {
  if (S.closed) return;
  if (G().table.some(t => t.name === name)) return toast(`${name} 已经端上去了`);
  const d = Object.values(S.menu).flat().find(x => x.name === name);
  open('order', `<h2>${esc(name)}</h2><svg viewBox="-90 -92 180 106" aria-hidden="true">${dish(name, false)}</svg><p class="hint">${d.price} 元。${G().wanted.includes(name) ? `${ta()}刚点的。` : `${ta()}还没点这道，端上去就是你自己的主意，${ta()}会记得。`}</p><label for="note">想照${ta()}的口味改一改吗？（可以不写）</label><input id="note" maxlength="30" autocomplete="off" placeholder="比如：不加葱"><button class="btn" id="dish" type="button" data-dish="${esc(name)}">端给${esc(G().name)}</button>`);
}
async function taste(layer) {
  const q = $('#ask').value.trim(), box = $('#ans' + layer), b = $(`[data-layer="${layer}"]`);
  if (!q) return toast(`先写一句想问${ta()}的话`);
  b.disabled = true; box.innerHTML = `<i class="act">（${ta()}在想……）</i>`;
  const same = q === mine().findLast(t => t.player)?.player;          // 和刚才那句一样，就回到说那句之前重问
  try {
    const r = await api('taste', { layer, question: same ? '' : q, to: cur });
    box.innerHTML = acts(r.reply || '（没接话）') + `<br><small class="hint">${ta()}手里有：最近 ${r.recent} 条对话，${r.diary ? r.diary + ' 条日记' : '没有日记'}</small>`;
  } catch (e) { box.textContent = '没尝到'; toast(e.message); }
  b.disabled = false;
}

async function closeShop() {
  hushed();
  setBusy(true); $('#thoughts').innerHTML = ''; $('#stage').classList.add('closed'); $('#talk').hidden = true;
  open('close', `<h2>门帘收了，灯暗下来</h2><p class="hint" id="now" role="status">${S.guests.map(g => esc(g.name)).join('、')}走在回家的路上，想着今晚的事……</p><ul id="pages"></ul><div id="end"></div>`);
  let gotState = null;
  const handle = e => {
    if (e.kind === '日记') { $('#pages').insertAdjacentHTML('beforeend', `<li>${S.guests.length > 1 ? esc(S.guests.find(g => g.key === e.who)?.name) + '：' : ''}${esc(e.text)}<em>${e.heard ? '旁听，' : e.with ? '闲聊，' : ''}重要 ${e.importance ?? '？'}</em></li>`); $('.sheet').scrollTop = 1e6; }
    if (e.kind === '反思中') $('#now').textContent = '日记写完了。睡前，又想了想你这个人……（要等一小会儿）';
    if (e.kind === '反思') {
      const c = e.change, say = e.new?.看法.filter(x => Array.isArray(x.根据)).map(x => `<p>${esc(x.一句)}</p>`).join('') || '<p>今晚没有改主意。</p>';
      $('#end').insertAdjacentHTML('beforeend', `<h3>${esc(S.guests.find(g => g.key === e.who).name)}心里的话</h3>${say}${c ? `<div class="res"><b>灯笼：${c.信任[0]} 盏 → ${c.信任[1]} 盏</b>${c.老板做的事.map(d => `<p>${esc(d.对上哪一条 || d.类别)}：${esc(d.事)}</p>`).join('')}${c.信任[0] === c.信任[1] && c.信任[1] === c.上限 && c.老板做的事.length ? '<p>见面的次数还不够多，再来几晚才会亮下一盏。</p>' : ''}</div>` : ''}`);
    }
    if (e.kind === '眼里' && e.new) $('#end').insertAdjacentHTML('beforeend', `<h3>${esc(S.guests.find(g => g.key === e.who).name)}眼里的${esc(S.guests.find(g => g.key === e.about).name)}：${esc(e.new.算什么)}</h3>${e.new.看法.filter(x => Array.isArray(x.根据)).map(x => `<p>${esc(x.一句)}</p>`).join('') || '<p>和以前想的一样。</p>'}`);
    if (e.kind === '出错') toast('没写完：' + e.why);
    if (e.kind === '好了') { gotState = e.state; $('#now').textContent = '今晚的事，都收好了。'; }
  };
  const save = S.which;
  try {
    if (!(await call('state').catch(() => null))?.open) await relink(save);
    const r = await fetch('/api/close', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (!r.ok) throw new Error((await r.json()).error);
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = '';
    for (;;) {
      const { value, done } = await reader.read(); if (done) break;
      buf += dec.decode(value, { stream: true }); const parts = buf.split('\n'); buf = parts.pop();
      parts.filter(Boolean).forEach(p => handle(JSON.parse(p)));
    }
  } catch (e) { toast(e.message); }
  if (!gotState) $('#now').textContent = '后台断了一下，今晚没有收完。接回来以后，再打烊一次就好。';
  S = gotState || await relink(save).catch(() => S); if (S.open) draw();
  if (!S.closed) { $('#end').insertAdjacentHTML('beforeend', '<div class="row"><button class="btn" id="resume" type="button">回到店里</button></div>'); return setBusy(false); }
  $('#end').insertAdjacentHTML('beforeend', `<div class="row"><button class="btn" id="next" type="button">第二天晚上，开门</button><button class="btn quiet" id="stay" type="button">先在店里看看</button></div>`);
  $('.sheet').scrollTop = 1e6; $('#next').focus({ preventScroll: true }); setBusy(false);
}

async function begin(slot, save) {
  if ($('#title').dataset.busy) return;
  $('#title').dataset.busy = 1; $('#wait').textContent = '擦桌子，写菜单，点灯……';
  try {
    S = (await api('start', { slot, save })).state;
    if (slot === 'new' && save === 'mine') { localStorage.removeItem('seen'); $('#text').value = ''; draft(); }
    enter(); if (slot === 'new' && save === 'mine') hello();
  } catch (e) { $('#wait').textContent = e.message; toast(e.message); }
  delete $('#title').dataset.busy;
}
function enter() {
  if (!S.guests.some(g => g.key === cur)) cur = S.guests[0].key;
  hushed(); asked = false; moved();
  whisper = false; picked = {}; S.talk.forEach(t => picked[t.to] = t.picked);
  $('#panel').hidden = true; $('#panel').innerHTML = ''; $('#thoughts').innerHTML = ''; $('#guests').innerHTML = '';
  draw(); $('#title').classList.add('gone'); $('#title').inert = true; $('#corner').hidden = false; setBusy(false); show();
  if (S.closed) nextButton(); else { $('#next2')?.remove(); $('#text').focus({ preventScroll: true }); }
  if (S.which === 'mine' && !S.closed && localStorage.getItem('seen')) tour();        // 第一次有两位客人时，补讲换人说话和后厨
}
function nextButton() {                 // 打烊以后在空店里看看，随时可以开第二晚
  $('#next2')?.remove();
  $('#stage').insertAdjacentHTML('beforeend', '<button class="btn" id="next2" type="button" >第二天晚上，开门</button>');
}

document.addEventListener('click', e => {
  const t = e.target.closest('.hot,.guest,button'); 
  if (e.target.id === 'panel') return shut();
  if (!t) return;
  if (t.dataset.dish && t.closest('.s-menu')) return busy ? 0 : order(t.dataset.dish);
  if (t.closest('.guest')) return pick(t.closest('.guest').dataset.key);
  const tag = e.target.closest('.tag[data-dish]'); if (tag) return busy ? 0 : order(tag.dataset.dish);
  if (t.id.startsWith('h-')) return busy ? 0 : PANELS[t.id.slice(2)]();
  if (t.classList.contains('x') || t.id === 'no') return shut();
  if (t.dataset.layer) return taste(+t.dataset.layer);
  if (t.dataset.slot) {
    if (t.dataset.slot === 'new' && t.dataset.sure === '0') { t.dataset.sure = 1; t.querySelector('span').textContent = '再点一次就重新开始。原来的存档会收起来，不会删'; return; }
    return begin(t.dataset.slot, t.dataset.save);
  }
  ({
    back: () => PANELS.log(), exit: () => busy || door(), all: () => [1, 2, 3, 4].forEach(taste), yes: closeShop,
    answer: () => pick(spoken), kitchen: () => PANELS.kitchen(), backin: () => comeBack(), both: () => comeBack(true), both2: () => PANELS.both(),
    quietly: () => { whisper = !whisper; focus(); $('#text').focus({ preventScroll: true }); },
    up: () => speak('serve', { dishes: G().wanted }, `（把${G().wanted.join('、')}端上桌）`),
    dish: () => { const n = $('#note').value.trim(), d = t.dataset.dish; $('#panel').hidden = true; $('#panel').innerHTML = ''; speak('serve', { dishes: [d], note: n }, `（把${d}${n ? `（${n}）` : ''}端上桌）`); },
    next: () => nextNight(t), next2: () => nextNight(t),
    resume: () => enter(), how: () => tour(true), tnext: () => step(1), tskip: () => endTour(), start1: () => { $('#panel').hidden = true; $('#panel').innerHTML = ''; tour(true); }, start2: () => { seeAll(); $('#panel').hidden = true; $('#panel').innerHTML = ''; $('#text').focus({ preventScroll: true }); },
    stay: () => { $('#panel').hidden = true; $('#panel').innerHTML = ''; nextButton(); },
  })[t.id]?.();
});
async function nextNight(b) {
  b.disabled = true;
  try {
    S = (await call('start', { slot: 'next' }).catch(async e => {        // 打烊以后后台重开过：它忘了刚打烊，从存档接着开下一晚
      if (!e.cut && e.message !== '今晚还没打烊') throw e;
      const was = S.which; let now = await relink(was); return { state: now };
    })).state; enter();
  } catch (e) { toast(e.message); b.disabled = false; }
}
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('#tour').hidden) return endTour();
  if (e.key === 'Escape' && !$('#panel').hidden) return shut();
  const t = e.target.closest?.('.hot,.guest');
  if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); t.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
  if (e.target.id === 'text' && e.key === 'Enter' && (e.isComposing || e.keyCode === 229)) e.preventDefault();   // 中文还在选字，不要发出去
  if (e.key === 'Tab' && !$('#panel').hidden) {                    // 点开的页面里，Tab 不跑到外面去
    const f = [...$('.sheet').querySelectorAll('button,input,summary')].filter(x => !x.disabled); if (!f.length) return;
    if (e.shiftKey && (document.activeElement === f[0] || document.activeElement === $('.sheet'))) { e.preventDefault(); f.at(-1).focus(); }
    else if (!e.shiftKey && document.activeElement === f.at(-1)) { e.preventDefault(); f[0].focus(); }
  }
});
$('#form').addEventListener('submit', e => { e.preventDefault(); const text = $('#text').value.trim(); if (!text || busy) return; if (text === '打烊') { $('#text').value = ''; return PANELS.close(); } $('#text').value = ''; speak('say', { text, whisper }, `你${whisper ? '（小声）' : ''}：` + text); });

// 门口：换存档、换人玩，都从这里进
function door() {
  hushed(); $('#tour').hidden = true;
  $('#panel').hidden = true; $('#panel').innerHTML = ''; $('#next2')?.remove(); $('#wait').textContent = '';
  const at = s => s.going ? `第 ${s.night} 晚，${s.said ? `说到第 ${s.said} 句` : '刚开门'}` : `第 ${s.night} 晚打烊了，接下来是第 ${s.night + 1} 晚`;
  const { mine: m, six, ten } = S.saves;
  const demo = (save, s, name, about) => `<div><button data-slot="${s ? 'continue' : 'new'}" data-save="${save}"><b>${name}</b><span>${s?.said || s && !s.going ? (s.going ? `上次到第 ${s.night} 晚第 ${s.said} 句` : `上次到第 ${s.night} 晚打烊`) : about}</span></button>${s?.said || s && !s.going ? `<button class="again" data-slot="new" data-save="${save}">重新开始</button>` : ''}</div>`;
  $('#starts').innerHTML = `<div class="play">${m ? `<div><button data-slot="continue" data-save="mine"><b>接着开店</b><span>${at(m)}</span></button></div>` : ''}<div><button data-slot="new" data-save="mine" ${m ? 'data-sure="0"' : ''}><b>从第一晚开始</b><span>谁都还不认识你</span></button></div></div>
    <p class="demos">演示用</p><div class="demo">${demo('six', six, '第六晚', '小白第一次来')}${demo('ten', ten, '第十晚', '阿梅和小白已经熟了')}</div>`;
  $('#title').classList.remove('gone'); $('#title').inert = false; $('#corner').hidden = true; $('#away').hidden = true; $('#stage').classList.remove('away');
}
// ---- 开头的介绍和按键引导：第一晚自己出来，以后点「怎么玩」再看 ----
function hello() {
  open('hello', `<h2>第一晚</h2><p>你刚接手街角这家小馆，店不大，里外都是你一个人。会推门进来的，多半是下班很晚的人。他们还不认识你。</p>
    <p>招呼他们，端点吃的，随便聊聊。<b>你说过的话、端过的菜，他们会写进自己的日记</b>，下次来还记得。</p><p>你叫什么、以前是做什么的，都由你自己决定。</p>
    <div class="row"><button class="btn" id="start1" type="button">看看怎么玩</button><button class="btn quiet" id="start2" type="button">直接开门</button></div>`);
}
const TOUR = [                           // [记号, 指着哪里, 说什么]
  ['say', () => $('#form'), '跟客人说话', '在这里打字，按回车说出口。'],
  ['menu', () => $('#h-menu'), '端菜', '点一块木牌，就把那道菜端给客人。他们没点的，也可以送。'],
  ['guest', () => document.querySelector('.guest:not(.on)'), '换一位客人', '点谁，就是跟谁说话。'],
  ['quiet', () => $('#quietly'), '小声说', '点一下再说，旁边那位就听不见。'],
  ['kitchen', () => $('#kitchen'), '去后厨', '你一走开，两位客人会自己决定要不要聊天，你能听见。'],
  ['diary', () => $('#h-diary'), '他们记得什么', '点日记本，看客人记住了哪些事。灯笼、招财猫、调料瓶也能点开，鼠标放上去会写着是什么。'],
  ['close', () => $('#h-close'), '打烊', '聊够了就点这里。客人回家写日记，明晚再来。'],
];
let steps = [], stepAt = 0;
const seen = () => (localStorage.getItem('seen') || '').split(' ').filter(Boolean);
const there = () => TOUR.filter(t => { const e = t[1](); return e && !e.closest('[hidden]'); });
const seeAll = () => localStorage.setItem('seen', [...new Set([...seen(), ...there().map(t => t[0])])].join(' '));
function tour(all) {
  if (S.closed || busy) return;
  steps = there().filter(t => all || !seen().includes(t[0])); stepAt = -1;
  if (steps.length) step(1);
}
function step(n) {
  stepAt += n; const s = steps[stepAt]; if (!s) return endTour();
  $('#tour').hidden = false;
  const box = $('#stage').getBoundingClientRect(), r = s[1]().getBoundingClientRect(), pad = 6, up = r.top + r.height / 2 > box.top + box.height / 2;
  Object.assign($('#ring').style, { left: r.left - box.left - pad + 'px', top: r.top - box.top - pad + 'px', width: r.width + pad * 2 + 'px', height: r.height + pad * 2 + 'px' });
  $('#tip').innerHTML = `<b>${s[2]}</b><p>${s[3]}</p><div class="row"><button class="btn" id="tnext" type="button">${stepAt + 1 < steps.length ? '下一个' : '知道了'}</button>${stepAt + 1 < steps.length ? '<button id="tskip" type="button">跳过</button>' : ''}<small>${stepAt + 1} / ${steps.length}</small></div>`;
  const w = $('#tip').offsetWidth, h = $('#tip').offsetHeight, x = Math.max(8, Math.min(box.width - w - 8, r.left - box.left + r.width / 2 - w / 2));
  const y = up ? r.top - box.top - h - 18 : r.bottom - box.top + 18;
  Object.assign($('#tip').style, { left: x + 'px', top: Math.max(8, Math.min(box.height - h - 8, y)) + 'px' });
  $('#tnext').focus({ preventScroll: true });
}
function endTour() { seeAll(); $('#tour').hidden = true; moved(); $('#text').focus({ preventScroll: true }); }

// 鼠标停在能点的东西上，写出它是什么
document.addEventListener('pointerover', e => {
  const t = e.target.closest?.('.hot,.guest'), box = $('#label'); box.hidden = true;
  if (!t || e.pointerType === 'touch' || S?.closed && t.matches('.guest')) return;
  const dishTag = e.target.closest('.tag[data-dish]');
  const words = t.matches('.guest') ? (t.dataset.key === cur ? '' : `点一下，跟${S.guests.find(g => g.key === t.dataset.key)?.name}说话`) : dishTag ? `端上${dishTag.dataset.dish}` : t.getAttribute('aria-label');
  if (!words) return;
  box.textContent = words; box.hidden = false;
  const b = $('#stage').getBoundingClientRect(), r = (dishTag || t).getBoundingClientRect(), low = r.top - b.top > b.height / 2;
  box.style.left = Math.max(4, Math.min(b.width - box.offsetWidth - 4, r.left - b.left + r.width / 2 - box.offsetWidth / 2)) + 'px';
  box.style.top = (low ? r.top - b.top - box.offsetHeight - 4 : Math.min(r.bottom - b.top + 6, b.height - box.offsetHeight)) + 'px';
});

// 打到一半的字：刷新、断线都还在
function draft() { sessionStorage.setItem('draft', $('#text').value); }
$('#text').value = sessionStorage.getItem('draft') || '';
$('#text').addEventListener('input', draft);

// 店里东西的位置、大小、颜色：团团调好的样子，存在 web/look.json
(async () => {
  P = await api('look').catch(() => P);
  for (const k of ['wall', 'wood', 'cloth', 'bright', 'glow']) $('#stage').style.setProperty('--' + k, look(k));
  try { S = await api('state'); S.open ? enter() : door(); } catch (e) { $('#wait').textContent = e.message; }
})();
