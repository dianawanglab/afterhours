// 「调一调」：拖店里的东西，改颜色和大小。改的时候马上看得见；点「存好」写进 web/look.json，下次打开还在。
const SHOP = [['wall', '墙的颜色'], ['wood', '柜台颜色'], ['cloth', '门帘颜色'], ['bright', '整体亮度', .6, 1.4, .02], ['glow', '灯光', 0, 1, .05]];
const PERSON = [['size', '大小', .7, 1.3, .02], ['y', '高低', -40, 60, 2], ['head', '头的大小', .8, 1.25, .01], ['eye', '眼睛大小', .6, 1.8, .05], ['gap', '两眼距离', .7, 1.4, .02], ['brow', '眉毛高低', -8, 6, .5], ['blush', '腮红', 0, 1, .05], ['hair', '头发颜色'], ['coat', '外套颜色'], ['shirt', '里面衣服'], ['skin', '肤色']];
const THINGS = { 'h-trust': '灯笼', 'h-scene': '挂历', 'h-menu': '木牌菜单', 'h-close': '营业牌', 'h-diary': '日记本', 'h-brain': '调料瓶', 'h-view': '招财猫' };
let sel = null, saved = '{}';

function applyLook() {
  for (const k of ['wall', 'wood', 'cloth', 'bright', 'glow']) $('#stage').style.setProperty('--' + k, look(k));
  if (S?.open) { $('#guests').innerHTML = ''; draw(); mark(); }
}
const mark = () => sel && document.getElementById(sel)?.classList.add('sel');
const row = (key, name, now, min, max, step) => `<label><span>${name}</span>${min === undefined ? `<input type="color" data-k="${key}" value="${now}"><span></span>` : `<input type="range" data-k="${key}" min="${min}" max="${max}" step="${step}" value="${now}"><output>${+(+now).toFixed(2)}</output>`}</label>`;
function drawTuner() {
  const g = G();
  $('#tuner').innerHTML = `<h2>调一调</h2><div class="row"><button class="btn" id="t-save" type="button">存好</button><button class="btn quiet" id="t-reset" type="button">恢复原样</button><button class="btn quiet" id="t-done" type="button">关上</button></div>
  <p>店里的东西可以直接拖。点一下选中它，再改大小。</p>
  <h3>${sel ? THINGS[sel] : '还没选东西'}</h3>${sel ? row(sel + '.s', '大小', look(sel + '.s'), .3, 1.8, .02) : ''}
  <h3>店</h3>${SHOP.map(([k, n, ...r]) => row(k, n, look(k), ...r)).join('')}
  <h3>${esc(g.name)}</h3>${PERSON.map(([k, n, ...r]) => row(`${g.key}.${k}`, n, body(g.key, k), ...r)).join('')}`;
}
function tuning(on) { $('#stage').classList.toggle('tuning', on); $('#tuner').hidden = !on; if (on) drawTuner(); else { sel = null; if (S?.open) draw(); } }

$('#tuner').addEventListener('input', e => {
  const k = e.target.dataset.k; if (!k) return;
  P[k] = e.target.type === 'color' ? e.target.value : +e.target.value;
  if (e.target.nextElementSibling?.tagName === 'OUTPUT') e.target.nextElementSibling.textContent = P[k];
  applyLook();
});
// 在捕获阶段先接住，调的时候点东西就不会打开它
document.addEventListener('click', async e => {
  const id = e.target.closest('button')?.id;
  if (id === 'tune') { e.stopPropagation(); return busy ? 0 : tuning($('#tuner').hidden); }
  if (id === 'exit') { if (JSON.stringify(P) !== saved) { P = JSON.parse(saved); applyLook(); } return tuning(false); }
  if (id === 't-done') { P = JSON.parse(saved); applyLook(); return tuning(false); }
  if (id === 't-reset') { P = {}; applyLook(); drawTuner(); return toast('先看看，满意再点「存好」'); }
  if (id === 't-save') { try { await api('look', P); saved = JSON.stringify(P); toast('存好了，下次打开还是这样'); } catch (err) { toast(err.message); } return; }
  if ($('#stage').classList.contains('tuning') && e.target.closest('.hot')) e.stopPropagation();
}, true);
let drag = null;
$('#shop').addEventListener('pointerdown', e => {
  const t = e.target.closest('.hot'); if (!t || !$('#stage').classList.contains('tuning')) return;
  e.preventDefault(); sel = t.id; drag = { x: e.clientX, y: e.clientY, x0: look(sel + '.x'), y0: look(sel + '.y') }; applyLook(); drawTuner();
});
addEventListener('pointermove', e => {
  if (!drag) return; const k = 1600 / $('#shop').getBoundingClientRect().width;
  const dx = Math.round((e.clientX - drag.x) * k), dy = Math.round((e.clientY - drag.y) * k);
  if (Math.abs(dx) + Math.abs(dy) < 4) return;
  P[sel + '.x'] = drag.x0 + dx; P[sel + '.y'] = drag.y0 + dy; applyLook();
});
addEventListener('pointerup', () => drag = null); addEventListener('pointercancel', () => drag = null);
api('look').then(p => { P = p; saved = JSON.stringify(p); applyLook(); }).catch(() => applyLook());
