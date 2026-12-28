// 网页的动作：把你点的、说的发给 server.py，再把结果画出来。规则都在后台，这里不做决定。
const $ = q => document.querySelector(q);
const esc = t => String(t ?? '').replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const acts = t => esc(t).replace(/（[^）]*）/g, m => `<i>${m}</i>`);       // （动作）写成另一种颜色
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let S = null, busy = false, lastPicked = [], typing = 0, returnTo = null;

async function api(path, body) {
  const r = await fetch('/api/' + path, body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : undefined)
    .catch(() => { throw new Error('后台没开着。在终端运行 python3 server.py'); });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error);
  return data;
}
let toastTimer;
function toast(t) { $('#toast').textContent = t; clearTimeout(toastTimer); toastTimer = setTimeout(() => $('#toast').textContent = '', 5000); }

function draw() {
  $('#shop').innerHTML = drawShop(S);
  $('#stage').classList.toggle('closed', S.closed);
  $('#talk').hidden = S.closed;
  $('#name span').textContent = S.guest.name;
  $('#up').hidden = !S.wanted.length;
  $('#up').textContent = '端上 ' + S.wanted.join('、');
}
function mood(m) { $('#shop').classList.toggle('thinking', m === 'thinking'); $('#shop').classList.toggle('talking', m === 'talking'); }

function type(text) {                    // 一个字一个字地说
  const id = ++typing, chars = [...text]; let n = still ? chars.length : 0;
  mood('talking');
  return new Promise(done => (function step() {
    if (id !== typing) return done();
    $('#line').innerHTML = acts(chars.slice(0, n).join('').replace(/（[^）]*$/, m => m + '）').replace(/（）$/, ''));
    if (n++ < chars.length) return setTimeout(step, 34);
    mood(''); done();
  })());
}
function setBusy(on) { busy = on; $('#talk').classList.toggle('busy', on); $('#text').disabled = on; }

async function speak(path, body, shown) {
  if (busy) return;
  setBusy(true); typing++; mood('thinking'); $('#thoughts').innerHTML = '';
  $('#you').textContent = shown; $('#line').innerHTML = '<i>（她在听……）</i>';
  try {
    const { result, state } = await api(path, body);
    S = state; draw();
    if (result.kind === '回话') {
      lastPicked = result.picked;
      $('#you').textContent = '老板：' + result.player;
      const top = [...lastPicked].sort((a, b) => b.total - a.total).slice(0, 3);
      $('#thoughts').innerHTML = top.map((m, i) => `<p data-n="第${m.night}晚" style="animation-delay:${i * .35}s">${esc(m.text.length > 26 ? m.text.slice(0, 25) + '…' : m.text)}</p>`).join('');
      await type(result.reply);
    } else {
      mood(''); $('#line').innerHTML = `<i>${{ 没接话: '（她没接话。换句话试试？）', 没上成: '（没找到要上的菜。点一点墙上的木牌试试）' }[result.kind] || '（没连上模型，这句没算。再说一次试试）'}</i>`;
      if (body.text) $('#text').value = body.text;
    }
  } catch (e) { mood(''); $('#line').innerHTML = '<i>（……）</i>'; toast(e.message); if (body.text) $('#text').value = body.text; }
  setBusy(false); $('#text').focus({ preventScroll: true });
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
const PANELS = {
  diary() {
    const hit = new Set(lastPicked.map(m => m.night + m.text)), nights = [...new Set(S.diary.map(e => e.night))].reverse();
    const picked = [...lastPicked].sort((a, b) => b.total - a.total);
    open('diary', `<div class="page"><h2>刚才想起来的</h2>${picked.length ? `<p class="hint">听见你那句话，她从 ${S.diary.length} 条日记里想起了这 ${picked.length} 条。三样加起来分高的先想起来。</p>` + picked.map(m => `<div class="mem">第 ${m.night} 晚：${esc(m.text)}<div class="bars">${bar('新近', m.recency, '#35528a')}${bar('重要', m.importance, '#cf5a2e')}${bar('相关', m.relevance, '#d99a2b')}</div></div>`).join('') : '<p class="hint">还没有。跟她多聊几句，再回来看。</p>'}</div>
    <div class="page"><h2>${esc(S.guest.name)}的日记</h2>${nights.length ? '' : '<p class="hint">还是空的。刚说的话她都记得原话；聊得久了，或者打烊以后，才写成日记。</p>'}${nights.map(n => `<h3>第 ${n} 晚</h3>` + S.diary.filter(e => e.night === n).map(e => `<p class="ent${hit.has(e.night + e.text) ? ' hit' : ''}"><span>${esc(e.text)}</span><em>重要 ${e.importance ?? '？'}</em></p>`).join('')).join('')}</div>`);
  },
  trust() {
    open('trust', `<h2>她信你几分</h2><p class="hint">亮一盏，她就愿意多说一层。你们见过 ${S.met} 次，现在最多能亮 ${S.ceiling} 盏。每晚打烊以后才会变，一晚最多变一盏。</p>
    <div class="lv">${[1, 2, 3, 4].map(i => `<div class="${i <= S.trust ? 'on' : ''}${i === S.trust ? ' now' : ''}"><b>第 ${i} 盏</b>${esc(S.levels[i])}</div>`).join('')}</div>
    <h3>每一晚，你做了什么</h3>${[...S.log].reverse().map(l => `<div class="nt"><p>第 ${l.night} 晚</p><p>${l.信任[0]} 盏 → ${l.信任[1]} 盏</p><div>${l.老板做的事.map(d => `<p class="${d.类别 === '越界' ? 'bad' : 'good'}">${esc(d.对上哪一条 || d.类别)}：${esc(d.事)}</p>`).join('') || '<p>没有她特别在意的事</p>'}</div></div>`).join('') || '<p class="hint">还没打过烊，她还没想过你这个人。</p>'}`);
  },
  view() {
    const text = b => Array.isArray(b) ? '因为：' + b.map(i => S.diary[i] ? `第 ${S.diary[i].night} 晚「${esc(S.diary[i].text)}」` : '').filter(Boolean).join('；') : '还是以前那样想';
    const slips = v => v.看法.map(x => `<div class="slip"><p>${esc(x.一句)}</p><small>${text(x.根据)}</small></div>`).join('');
    open('view', `<h2>招财猫听来的心里话</h2><p class="hint">这些她不会当面跟你说。每一句都得在日记里找得到根据，找不到的不算。</p>${S.view ? `${slips(S.view)}${S.pastViews.length ? `<details><summary class="hint">以前她是怎么想的</summary>${[...S.pastViews].reverse().map(v => `<p class="hint" style="margin-top:.8em">第 ${v.night} 晚</p>${slips(v)}`).join('')}</details>` : ''}` : '<div class="slip"><p>猫还没听见什么。等今晚打了烊，她回去路上会想想你。</p></div>'}`);
  },
  scene() {
    const t = S.table.map(d => esc(d.name) + (d.note ? `（${esc(d.note)}）` : '') + (d.done ? '，吃完了' : '')).join('；');
    open('scene', `<h2>店里的事</h2><p class="hint">这一页只有代码能写，她只能看，所以她不会记错第几晚，也吃不到没端上来的菜。</p><dl><dt>今晚</dt><dd>开张以来第 ${S.night} 晚</dd><dt>见过几次</dt><dd>这是她第 ${S.met} 次见到你</dd><dt>她面前</dt><dd>${t || '还空着'}</dd><dt>她想要</dt><dd>${S.wanted.map(esc).join('、') || '没有等着上的'}</dd></dl>`);
  },
  brain() {
    const last = S.talk.at(-1)?.player || '';
    const add = ['只有人设，加上最近 10 条对话。和暑假的第一版差不多。', '加上日记本和店里的事。日记只看最近 30 条，不分轻重。', '加上回忆：从整本日记里挑出最该想起的 8 条。', '加上反思：她对你的看法，还有信你几分。'];
    open('brain', `<h2>四味调料，四层记忆</h2><p>同一句话，换一层记忆再问她一次。只是尝尝味道，不会写进日记。</p><div class="row"><input id="ask" maxlength="300" aria-label="想问她的话" value="${esc(last)}" placeholder="写一句想问她的话"><button class="btn" id="all" type="button">四味都尝</button></div>
    <div class="jars">${JARS.map((j, i) => `<article><svg viewBox="-12 -34 72 122" aria-hidden="true">${jar(j, i).replace(/translate\(\d+ 0\)/, 'translate(0 0)')}</svg><h3>第 ${i + 1} 层</h3><p class="add">${add[i]}</p><p class="ans" id="ans${i + 1}" aria-live="polite"></p><button class="btn quiet" type="button" data-layer="${i + 1}">尝一口</button></article>`).join('')}</div>`);
  },
  log() {
    open('log', `<h2>今晚说过的话</h2>${S.talk.map(t => `<p class="you">老板：${esc(t.player)}</p><p class="her">${esc(S.guest.name)}：${acts(t.reply)}</p>`).join('') || '<p class="hint">还没开口呢。</p>'}`);
  },
  close() {
    if (S.closed) return;
    open('ask', `<h2>今晚就到这儿？</h2><p>打烊以后，她会把今晚的事写进日记，再想想你这个人。</p><div class="row"><button class="btn" id="yes" type="button">打烊</button><button class="btn quiet" id="no" type="button">再坐一会儿</button></div>`);
  },
  leave() {
    if (S.closed || !S.talk.length) return door();
    open('ask', `<h2>回到门口？</h2><p>今晚还没打烊。现在走的话，今晚说的话她不会写进日记。</p><div class="row"><button class="btn" id="go" type="button">回门口</button><button class="btn quiet" id="no" type="button">再坐一会儿</button></div>`);
  },
};
function order(name) {
  if (S.closed) return;
  if (S.table.some(t => t.name === name)) return toast(`${name} 已经端上去了`);
  const d = Object.values(S.menu).flat().find(x => x.name === name);
  open('order', `<h2>${esc(name)}</h2><svg viewBox="-90 -92 180 106" aria-hidden="true">${dish(name, false)}</svg><p class="hint">${d.price} 元。${S.wanted.includes(name) ? '她刚点的。' : '她还没点这道，端上去就是你自己的主意，她会记得。'}</p><label for="note">想照她的口味改一改吗？（可以不写）</label><input id="note" maxlength="30" autocomplete="off" placeholder="比如：不加葱"><button class="btn" id="dish" type="button" data-dish="${esc(name)}">端上桌</button>`);
}
async function taste(layer) {
  const q = $('#ask').value.trim(), box = $('#ans' + layer), b = $(`[data-layer="${layer}"]`);
  if (!q) return toast('先写一句想问她的话');
  b.disabled = true; box.innerHTML = '<i class="act">（她在想……）</i>';
  const same = q === S.talk.at(-1)?.player;          // 和刚才那句一样，就回到说那句之前重问
  try {
    const r = await api('taste', { layer, question: same ? '' : q });
    box.innerHTML = acts(r.reply || '（没接话）') + `<br><small class="hint">她手里有：最近 ${r.recent} 条对话，${r.diary ? r.diary + ' 条日记' : '没有日记'}</small>`;
  } catch (e) { box.textContent = '没尝到'; toast(e.message); }
  b.disabled = false;
}

async function closeShop() {
  setBusy(true); $('#thoughts').innerHTML = ''; $('#stage').classList.add('closed'); $('#talk').hidden = true;
  open('close', `<h2>门帘收了，灯暗下来</h2><p class="hint" id="now" role="status">她走在回家的路上，想着今晚的事……</p><ul id="pages"></ul><div id="end"></div>`);
  let gotState = null;
  const handle = e => {
    if (e.kind === '日记') { $('#pages').insertAdjacentHTML('beforeend', `<li>${esc(e.text)}<em>重要 ${e.importance ?? '？'}</em></li>`); $('.sheet').scrollTop = 1e6; }
    if (e.kind === '反思中') $('#now').textContent = '日记写完了。睡前，她又想了想你这个人……（要等一小会儿）';
    if (e.kind === '反思') {
      const c = e.change, say = e.new?.看法.map(x => `<p>${esc(x.一句)}</p>`).join('') || '<p>今晚没有改主意。</p>';
      $('#end').insertAdjacentHTML('beforeend', `<h3>她心里的话</h3>${say}${c ? `<div class="res"><b>灯笼：${c.信任[0]} 盏 → ${c.信任[1]} 盏</b>${c.老板做的事.map(d => `<p>${esc(d.对上哪一条 || d.类别)}：${esc(d.事)}</p>`).join('')}${c.信任[0] === c.信任[1] && c.信任[1] === c.上限 && c.老板做的事.length ? '<p>见面的次数还不够多，再来几晚才会亮下一盏。</p>' : ''}</div>` : ''}`);
      $('#now').textContent = '今晚的事，她都收好了。';
    }
    if (e.kind === '出错') toast('没写完：' + e.why);
    if (e.kind === '好了') gotState = e.state;
  };
  try {
    const r = await fetch('/api/close', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
    if (!r.ok) throw new Error((await r.json()).error);
    const reader = r.body.getReader(), dec = new TextDecoder(); let buf = '';
    for (;;) {
      const { value, done } = await reader.read(); if (done) break;
      buf += dec.decode(value, { stream: true }); const parts = buf.split('\n'); buf = parts.pop();
      parts.filter(Boolean).forEach(p => handle(JSON.parse(p)));
    }
  } catch (e) { toast(e.message); }
  S = gotState || await api('state').catch(() => S); if (S.open) draw();
  $('#end').insertAdjacentHTML('beforeend', `<div class="row"><button class="btn" id="next" type="button">第二天晚上，开门</button><button class="btn quiet" id="stay" type="button">先在店里看看</button></div>`);
  $('.sheet').scrollTop = 1e6; $('#next').focus({ preventScroll: true }); setBusy(false);
}

async function begin(slot) {
  if ($('#title').dataset.busy) return;
  $('#title').dataset.busy = 1; $('#wait').textContent = '擦桌子，写菜单，点灯……';
  try {
    S = (await api('start', { slot })).state; enter();
  } catch (e) { $('#wait').textContent = e.message; toast(e.message); }
  delete $('#title').dataset.busy;
}
function enter() {
  lastPicked = S.talk.at(-1)?.picked || []; $('#panel').hidden = true; $('#panel').innerHTML = ''; $('#thoughts').innerHTML = '';
  draw(); $('#title').classList.add('gone'); $('#title').inert = true; $('#exit').hidden = false; setBusy(false);
  const last = S.talk.at(-1);
  $('#you').textContent = last ? '老板：' + last.player : `第 ${S.night} 晚${S.demo ? `（演示：你们已经认识 ${S.night - 1} 晚了）` : ''}`;
  if (last) $('#line').innerHTML = acts(last.reply); else $('#line').innerHTML = acts(S.guest.opening);
  if (S.closed) nextButton(); else { $('#next2')?.remove(); $('#text').focus({ preventScroll: true }); }
}
function nextButton() {                 // 打烊以后在空店里看看，随时可以开第二晚
  $('#next2')?.remove();
  $('#stage').insertAdjacentHTML('beforeend', '<button class="btn" id="next2" type="button" style="position:absolute;left:50%;bottom:5%;transform:translateX(-50%);font-size:clamp(20px,2.2cqw,36px)">第二天晚上，开门</button>');
}

document.addEventListener('click', e => {
  const t = e.target.closest('.hot,button'); 
  if (e.target.id === 'panel') return shut();
  if (!t) return;
  if (t.dataset.dish && t.classList.contains('plaque')) return busy ? 0 : order(t.dataset.dish);
  if (t.id.startsWith('h-')) return busy ? 0 : PANELS[t.id.slice(2)]();
  if (t.classList.contains('x') || t.id === 'no') return shut();
  if (t.dataset.layer) return taste(+t.dataset.layer);
  if (t.dataset.slot) {
    if (t.dataset.slot === 'new' && t.dataset.sure === '0') { t.dataset.sure = 1; t.querySelector('span').textContent = '再点一次就重新开始。原来的存档会收起来，不会删'; return; }
    return begin(t.dataset.slot);
  }
  ({
    back: () => PANELS.log(), exit: () => busy || PANELS.leave(), go: door, all: () => [1, 2, 3, 4].forEach(taste), yes: closeShop,
    up: () => speak('serve', { dishes: S.wanted }, `（把${S.wanted.join('、')}端上桌）`),
    dish: () => { const n = $('#note').value.trim(), d = t.dataset.dish; $('#panel').hidden = true; $('#panel').innerHTML = ''; speak('serve', { dishes: [d], note: n }, `（把${d}${n ? `（${n}）` : ''}端上桌）`); },
    next: () => nextNight(t), next2: () => nextNight(t),
    stay: () => { $('#panel').hidden = true; $('#panel').innerHTML = ''; nextButton(); },
  })[t.id]?.();
});
async function nextNight(b) {
  b.disabled = true;
  try { S = (await api('start', { slot: 'next' })).state; enter(); } catch (e) { toast(e.message); b.disabled = false; }
}
document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && !$('#panel').hidden) return shut();
  const t = e.target.closest?.('.hot');
  if (t && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); t.dispatchEvent(new MouseEvent('click', { bubbles: true })); }
  if (e.target.id === 'text' && e.key === 'Enter' && (e.isComposing || e.keyCode === 229)) e.preventDefault();   // 中文还在选字，不要发出去
  if (e.key === 'Tab' && !$('#panel').hidden) {                    // 点开的页面里，Tab 不跑到外面去
    const f = [...$('.sheet').querySelectorAll('button,input,summary')].filter(x => !x.disabled); if (!f.length) return;
    if (e.shiftKey && (document.activeElement === f[0] || document.activeElement === $('.sheet'))) { e.preventDefault(); f.at(-1).focus(); }
    else if (!e.shiftKey && document.activeElement === f.at(-1)) { e.preventDefault(); f[0].focus(); }
  }
});
$('#form').addEventListener('submit', e => { e.preventDefault(); const text = $('#text').value.trim(); if (!text || busy) return; if (text === '打烊') { $('#text').value = ''; return PANELS.close(); } $('#text').value = ''; speak('say', { text }, '老板：' + text); });

// 门口：换存档、换人玩，都从这里进
function door() {
  $('#panel').hidden = true; $('#panel').innerHTML = ''; $('#next2')?.remove(); $('#wait').textContent = '';
  const n = S.myNight;
  $('#starts').innerHTML = (n ? `<button data-slot="continue"><b>接着开店</b><span>你的小馆，已经开了 ${n} 晚</span></button>` : '')
    + `<button data-slot="new" ${n ? 'data-sure="0"' : ''}><b>从第一晚开始</b><span>你和她还不认识</span></button><button data-slot="demo"><b>熟客的第六晚</b><span>演示存档：你们已经认识五晚了</span></button>`;
  $('#title').classList.remove('gone'); $('#title').inert = false; $('#exit').hidden = true;
}
(async () => {
  try { S = await api('state'); S.open ? enter() : door(); } catch (e) { $('#wait').textContent = e.message; }
})();
