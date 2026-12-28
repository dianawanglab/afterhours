// 小馆里能看见的东西。店和客人是图片（art/ 文件夹，用 Canva 生成的），道具和菜是代码画的。
// 换图：把新图放进 art/，名字照旧就行。新客人要四张：<英文名>-rest（平时）、-blink（闭眼）、-talk（说话）、-eat（吃东西），
// 正方形、透明背景、头和身子的位置要一样。
const SEATS = [800, 343, 1258];            // 三个座位的中心，正好在三盏灯下面：第 1 位客人坐中间，第 2 位左边，第 3 位右边
const LINE = 'stroke="#76523a" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"';
const hot = (id, label, x, y, w, h, inner) =>
  `<g class="hot" id="${id}" role="button" tabindex="0" aria-label="${label}"><g transform="translate(${x} ${y})"><rect width="${w}" height="${h}" fill="#fff" fill-opacity="0"/>${inner}</g></g>`;

// ---- 菜：按碗、锅、盘、杯分，颜色跟着菜变 ----
const LOOK = {
  红烧牛肉面: ['碗', '#b0623c', 'noodle'], 越南牛肉河粉: ['碗', '#e0b980', 'noodle'], 阳春面: ['碗', '#e8c581', 'noodle'], 水煮牛肉: ['碗', '#c4513a', 'chili'], 麻婆豆腐: ['碗', '#bd5c3c', 'cube'],
  关东煮: ['碗', '#d8a960', 'oden'], 一人份寿喜烧: ['锅', '#7d4524', 'oden'], 韩式石锅拌饭: ['锅', '#f1e4c8', 'bibim'], 茶泡饭: ['碗', '#cfd69c', 'rice'], 米饭: ['碗', '#fffaf0', 'rice'],
  照烧鸡腿饭: ['盘', '#a7562a', 'meat'], 鳗鱼饭: ['盘', '#8f4321', 'meat'], 咖喱饭: ['盘', '#c98422', 'curry'], 西班牙海鲜饭: ['盘', '#eab13c', 'paella'], 寿司手卷: ['盘', '#2d4637', 'roll'],
  奶油培根意面: ['盘', '#f3dfae', 'pasta'], 千层面: ['盘', '#c9522d', 'slab'], 红烧小排: ['盘', '#8a3a20', 'meat'], 广式肠粉: ['盘', '#f6ecd9', 'roll2'], 饺子: ['盘', '#f3dcae', 'gyoza'],
  薯条: ['盘', '#f2bf49', 'fries'], 汉堡: ['盘', '#d68b3c', 'burger'], 蒜蓉炒青菜: ['盘', '#5f9148', 'green'], 番茄炒蛋: ['盘', '#e6552f', 'egg'],
  提拉米苏: ['碟', '#6b4029', 'cake'], 葡式蛋挞: ['碟', '#f2b63f', 'tart'], 冰淇淋厚多士: ['碟', '#d99a4e', 'toast'], 松饼: ['碟', '#d9964a', 'pancake'], 鲜花饼: ['碟', '#edb0ae', 'tart'],
  手冲咖啡: ['杯', '#4c2a1a', ''], 热茶: ['杯', '#a6b25d', ''], 啤酒: ['玻璃', '#f0b338', ''], 鲜榨果汁: ['玻璃', '#f08a35', ''], 珍珠奶茶: ['玻璃', '#cfa07a', 'pearl'],
};
const TOPS = {
  noodle: '<path d="M-44-4q22-9 44 0t44-1M-38 3q20-8 40 0t36-1" stroke="#f8e2ae" stroke-width="4" fill="none"/><ellipse cx="-18" cy="-6" rx="15" ry="6" fill="#6f331f"/><ellipse cx="7" cy="-8" rx="14" ry="6" fill="#7d3b24"/><path d="M24-7l12 5M30-10l6 8" stroke="#6b9a4a" stroke-width="4" stroke-linecap="round"/>',
  chili: '<ellipse cx="-20" cy="-3" rx="16" ry="6" fill="#8f4b34"/><ellipse cx="14" cy="-5" rx="18" ry="6" fill="#a05a3e"/><path d="M-34 2l9-5M2 4l9-4M30 0l8-4" stroke="#f04a24" stroke-width="5" stroke-linecap="round"/><circle cx="-4" cy="-6" r="4" fill="#6b9a4a"/>',
  cube: '<g fill="#fbeedb"><rect x="-32" y="-9" width="17" height="11" rx="2"/><rect x="-8" y="-11" width="17" height="11" rx="2"/><rect x="14" y="-7" width="17" height="11" rx="2"/></g><circle cx="4" cy="4" r="3" fill="#6b9a4a"/>',
  oden: '<ellipse cx="-24" cy="-6" rx="15" ry="9" fill="#f3e2bb"/><path d="M-4-14l24 0-5 16-14 0z" fill="#b98a5a"/><circle cx="32" cy="-4" r="9" fill="#fdf1d6"/><circle cx="32" cy="-5" r="4" fill="#f0a63a"/>',
  bibim: '<path d="M-42-2q14-12 28-3l-6 8zM42-2q-14-12-28-3l6 8z" fill="#6b9a4a"/><ellipse cx="0" cy="-5" rx="17" ry="8" fill="#fff8ea"/><circle cy="-6" r="6" fill="#f2a633"/><path d="M-20 4l14-2M12 4l13-3" stroke="#d3532e" stroke-width="5"/>',
  rice: '<path d="M-42 0Q-28-26 0-28T42 0z" fill="#fffaf0"/><path d="M-22-10l5-2M-3-18l5 1M15-11l5 2" stroke="#e5d8bf" stroke-width="3" stroke-linecap="round"/>',
  meat: '<path d="M-52-2q8-18 40-16t24 14z" fill="#fffaf0"/><path d="M-22-8q22-22 56-7 14 12-6 14h-42z"/><path d="M-10-10q18-9 36-3" stroke="#fff" stroke-opacity=".4" stroke-width="4" fill="none" stroke-linecap="round"/><circle cx="48" cy="-2" r="7" fill="#6b9a4a"/>',
  curry: '<path d="M-54-2q8-20 42-16l8 16z" fill="#fffaf0"/><path d="M-14-2q6-15 38-13t28 13z"/><rect x="6" y="-12" width="12" height="8" fill="#e6762e"/><rect x="28" y="-10" width="12" height="8" fill="#f1d28a"/>',
  paella: '<path d="M-54 0q14-18 54-18t54 18z"/><path d="M-24-10q8-13 18-2M8-12q10-11 18 1" stroke="#e55b35" stroke-width="7" fill="none" stroke-linecap="round"/><circle cx="-34" cy="-5" r="5" fill="#6b9a4a"/><ellipse cx="38" cy="-5" rx="9" ry="6" fill="#33324a"/>',
  roll: '<path d="M-42 0l14-30 20 30zM4 0l14-30 20 30z"/><circle cx="-28" cy="-25" r="9" fill="#ef7f58"/><circle cx="18" cy="-25" r="9" fill="#fff"/>',
  roll2: '<rect x="-46" y="-13" width="90" height="13" rx="6"/><rect x="-38" y="-22" width="76" height="12" rx="6"/><path d="M-30-20q30 12 62 1" stroke="#7d4524" stroke-width="5" fill="none"/>',
  pasta: '<path d="M-46 0q6-26 46-26T46 0z"/><path d="M-34-6q18-14 34-2t32-3M-22-15q18-8 40 0" stroke="#d9b978" stroke-width="4" fill="none"/><path d="M-12-16l10 5M14-14l9 5" stroke="#b9553d" stroke-width="6"/>',
  slab: '<rect x="-36" y="-30" width="72" height="30" rx="4"/><path d="M-36-20h72M-36-10h72" stroke="#f3d58c" stroke-width="5"/><path d="M-38-30h76" stroke="#f7e3a7" stroke-width="7" stroke-linecap="round"/>',
  gyoza: [-34, -10, 14, 38].map(x => `<path d="M${x - 18} 0q4-20 18-20t18 20z"/><path d="M${x - 10}-11l3 5M${x}-14v6M${x + 9}-11l-3 5" stroke="#c98f47" stroke-width="2.5"/>`).join(''),
  fries: '<g stroke="#f2bf49" stroke-width="8" stroke-linecap="round"><path d="M-30-4l-6-28M-16-4l0-34M0-4l6-32M14-4l0-28M28-4l9-24"/></g><path d="M-38-14h76l-8 14h-60z" fill="#d8573f"/>',
  burger: '<path d="M-36-22q4-24 36-24t36 24z"/><path d="M-38-20q10 8 19 0t19 0 19 0 19 0v7h-76z" fill="#7fae52"/><rect x="-36" y="-14" width="72" height="8" fill="#6f331f"/><rect x="-36" y="-7" width="72" height="8" rx="4"/><path d="M-14-37l4 2M4-39l4 2M16-32l4 2" stroke="#fbe6bd" stroke-width="3"/>',
  green: '<path d="M-46 0q4-20 24-14 8-14 24-4 16-10 24 6 14 0 20 12z"/><path d="M-30-3q10-10 20-1M0-5q12-10 24 0" stroke="#a5c97e" stroke-width="4" fill="none"/><circle cx="-4" cy="-10" r="3" fill="#fff4d8"/><circle cx="16" cy="-9" r="3" fill="#fff4d8"/>',
  egg: '<path d="M-46 0q6-20 30-16 18-12 34 0 20-2 28 16z" fill="#f6c94c"/><path d="M-30-3q10-12 20 0zM2-6q12-10 22 3z"/><circle cx="-4" cy="-12" r="3" fill="#6b9a4a"/>',
  cake: '<path d="M-32 0v-28h62V0z" fill="#f7e6c5"/><path d="M-32-18h62v7h-62z" fill="#a8744a"/><path d="M-34-34h66v9h-66z"/><circle cx="0" cy="-37" r="5" fill="#3a2119"/>',
  tart: '<path d="M-42 0l-6-13h34l-6 13zM12 0L6-13h34L34 0z" fill="#c98540"/><ellipse cx="-31" cy="-13" rx="17" ry="6"/><ellipse cx="23" cy="-13" rx="17" ry="6"/><circle cx="-34" cy="-14" r="3" fill="#9a5526"/><circle cx="26" cy="-13" r="3" fill="#9a5526"/>',
  toast: '<rect x="-32" y="-28" width="64" height="28" rx="5"/><path d="M-32-28h64v7h-64z" fill="#f7deb0"/><circle cx="0" cy="-38" r="15" fill="#fff4dc"/><path d="M-12-32q12 12 24-1" stroke="#8a4b24" stroke-width="4" fill="none"/>',
  pancake: '<rect x="-36" y="-11" width="72" height="11" rx="5"/><rect x="-34" y="-22" width="68" height="11" rx="5" fill="#e6ab5c"/><rect x="-32" y="-33" width="64" height="11" rx="5"/><rect x="-9" y="-41" width="18" height="9" rx="2" fill="#fbe58e"/><path d="M-20-33q2 14 7 14t4-13" fill="#a9581f"/>',
};
function dish(name, done) {
  const [kind, color, top] = LOOK[name] || ['盘', '#c98422', 'curry'];
  const cup = kind === '杯' || kind === '玻璃';
  const shadow = `<ellipse cy="3" rx="${{ 碗: 40, 锅: 50, 盘: 62, 碟: 44, 杯: 26, 玻璃: 20 }[kind]}" ry="6" fill="#6b3c1f" opacity=".22"/>`;
  const steam = done || !['碗', '锅', '杯'].includes(kind) ? '' : `<g class="steam" stroke="#fffaf0" stroke-width="4" fill="none" stroke-linecap="round" transform="translate(0 ${kind === '杯' ? -46 : -64})"><path d="M-10 0q-7-10 0-19t0-17"/><path d="M10-3q-7-10 0-19t0-17"/></g>`;
  if (kind === '杯') return `${shadow}<path d="M24-30q18-2 17 10T20-9" ${LINE} fill="none"/><path d="M-26-36h52v20Q26 0 10 0h-20q-16 0-16-16z" fill="#f7efe0" ${LINE}/><ellipse cy="-36" rx="26" ry="6" fill="${done ? '#efe4cf' : color}" ${LINE}/>${steam}`;
  if (kind === '玻璃') return `${shadow}<path d="M-21-66h42L16 0h-32z" fill="#fff" fill-opacity=".45" ${LINE}/>${done ? '' : `<path d="M-18-54h36L14-3h-28z" fill="${color}"/>${top ? [-8, 0, 8, -4, 5].map((x, i) => `<circle cx="${x}" cy="${i < 3 ? -8 : -16}" r="4" fill="#4a332a"/>`).join('') : ''}${name === '啤酒' ? '<path d="M-20-56q3-12 11-7 7-8 13 0 10-4 14 7z" fill="#fffaf0"/>' : ''}`}`;
  if (kind === '碗' || kind === '锅') {
    const dark = kind === '锅';
    return `${shadow}<path d="M-52-38h104Q48 0 22 2h-44Q-48 0-52-38z" fill="${dark ? '#5d5753' : '#f7efe0'}" ${LINE}/>${dark ? '' : '<path d="M-49-25q49 13 98 0" stroke="#54698c" stroke-width="4" fill="none"/>'}<ellipse cy="-38" rx="52" ry="13" fill="${dark ? '#736b66' : '#fffaf0'}" ${LINE}/><ellipse cy="-37" rx="45" ry="10" fill="${done ? '#eadfc8' : color}"/>${done ? '' : `<g transform="translate(0 -37) scale(.94)" fill="${color}">${TOPS[top] || ''}</g>`}${steam}`;
  }
  const w = kind === '碟' ? 52 : 70;
  return `${shadow}<path d="M${-w}-12Q${-w + 18} 3 ${-w + 30} 3h${2 * w - 60}Q${w - 18} 3 ${w}-12z" fill="#e9dcc4" ${LINE}/><ellipse cy="-12" rx="${w}" ry="10" fill="#f7efe0" ${LINE}/>${done ? '<path d="M-12-13l5 2M8-10l7-2M20-14l3 2" stroke="#b98a5a" stroke-width="2.5" stroke-linecap="round"/>' : `<g transform="translate(0 -13) scale(.92)" fill="${color}">${TOPS[top] || ''}</g>`}`;
}

// ---- 点得开的东西 ----
const JARS = [['盐', '#f3ede0', '#8fa0ac'], ['糖', '#dcb27a', '#a8714a'], ['酱油', '#5a3a30', '#b5533c'], ['七味', '#c9583f', '#7a3f31']];
const jar = ([t, c, cap], i) => `<g transform="translate(${i * 40} 0)"><rect x="8" y="-${i === 2 ? 14 : 9}" width="18" height="${i === 2 ? 16 : 11}" rx="3" fill="${cap}" ${LINE}/><rect width="34" height="50" rx="${i === 2 ? 11 : 6}" fill="${c}" ${LINE}/><rect x="3" y="15" width="28" height="22" rx="2" fill="#fbf4e4"/><text x="17" y="31" font-size="${t.length > 1 ? 12.5 : 16}" fill="#4a3226">${t}</text></g>`;
const lamp = (i, on) => `<g transform="translate(${i * 19} 0)"><ellipse rx="7" ry="8.5" fill="${on ? '#f6b04d' : '#8d7768'}"/><path d="M-3.5-9h7M-3.5 9h7" stroke="${on ? '#8a4a24' : '#5f4d43'}" stroke-width="2.5" stroke-linecap="round"/></g>`;

// 墙上的：在客人后面
function drawWall(s) {
  return `
  ${hot('h-scene', `挂历：第 ${s.night} 晚`, 560, 34, 100, 128, `<path d="M50-10L18 14M50-10l32 24" ${LINE} fill="none"/><rect x="8" y="12" width="84" height="110" rx="3" fill="#fbf4e4" ${LINE}/><path d="M8 15q0-3 3-3h78q3 0 3 3v20H8z" fill="#b5533c"/><text x="50" y="29" font-size="14" fill="#fbf4e4">小馆</text><text x="50" y="82" font-size="40" fill="#4a3226">${s.night}</text><text x="50" y="108" font-size="15" fill="#7d5b47">第 ${s.night} 晚</text>`)}
  ${hot('h-menu', '今晚的菜单', 912, 40, 150, 116, `<rect x="4" y="4" width="142" height="108" rx="4" fill="#b98a5a" ${LINE}/><rect x="12" y="12" width="126" height="92" fill="#fbf4e4"/><text x="75" y="38" font-size="19" fill="#4a3226">今晚的菜单</text>${[0, 1, 2, 3].map(i => `<path d="M28 ${54 + i * 13}h${[52, 40, 58, 46][i]}M106 ${54 + i * 13}h16" stroke="#b79c80" stroke-width="3" stroke-linecap="round"/>`).join('')}`)}
  ${hot('h-close', s.closed ? '已经打烊' : '门牌：打烊', 1088, 206, 50, 132, `<path d="M25-4v12" ${LINE}/><rect x="5" y="8" width="40" height="116" rx="4" fill="${s.closed ? '#6b5348' : '#e3bd86'}" ${LINE}/>${[...(s.closed ? '打烊了' : '营业中')].map((c, i) => `<text x="25" y="${44 + i * 32}" font-size="25" fill="${s.closed ? '#f1dfc0' : '#5a3a26'}">${c}</text>`).join('')}`)}`;
}
const spot = (i, n) => n === 1 ? 0 : (i - (n - 1) / 2) * Math.min(108, 176 / (n - 1));

// 柜台上的：在客人前面。fresh 是刚端上来的菜，会从我们这边滑过去
function drawCounter(s, fresh = {}) {
  const taken = s.guests.map((g, i) => {
    const t = g.table.slice(-3);
    return t.map((d, j) => `<g transform="translate(${SEATS[i] + spot(j, t.length)} 664)"><g class="dish${fresh.key === g.key && fresh.names.includes(d.name) ? ' fresh' : ''}" style="animation-delay:${j * .12}s"><title>${d.name}${d.done ? '（吃完了）' : ''}</title><g transform="scale(${t.length > 2 ? .8 : 1})">${dish(d.name, d.done)}</g></g></g>`).join('');
  }).join('');
  const empty = SEATS.slice(s.guests.length).map(x => `<g transform="translate(${x} 652)" opacity=".9"><title>这个座位还空着</title><ellipse cy="2" rx="22" ry="4" fill="#6b3c1f" opacity=".2"/><path d="M-17-20q0-5 5-5h24q5 0 5 5l4 21h-42z" fill="#a9b6c2" ${LINE}/></g>`).join('');
  return `
  ${hot('h-diary', '日记本：客人记得的事', 62, 584, 128, 74, `<ellipse cx="64" cy="70" rx="64" ry="6" fill="#6b3c1f" opacity=".2"/><path d="M4 22Q34 10 64 22 94 10 124 22v44Q94 56 64 67 34 56 4 66z" fill="#54698c" ${LINE}/><path d="M10 18Q38 6 64 18 90 6 118 18v42Q90 50 64 61 38 50 10 60z" fill="#fffaf0" ${LINE}/><path d="M64 18v43M24 26q16-5 28-1M24 37q16-5 28-1M76 25q14-4 28 1M76 36q14-4 28 1" stroke="#c9b194" stroke-width="2.5" fill="none" stroke-linecap="round"/><path d="M96 12v26l-5-5-5 5V12z" fill="#b5533c"/>`)}
  ${hot('h-brain', '四味调料：换一层记忆再问一次', 948, 590, 164, 66, `<ellipse cx="82" cy="64" rx="86" ry="6" fill="#6b3c1f" opacity=".2"/><g transform="translate(5 14)">${JARS.map(jar).join('')}</g>`)}
  ${hot('h-view', '招财猫：客人心里怎么看你', 1466, 548, 88, 108, `<ellipse cx="44" cy="105" rx="42" ry="6" fill="#6b3c1f" opacity=".2"/><g class="paw"><path d="M64 62V26q0-10 9-10t9 10v40z" fill="#fffaf0" ${LINE}/></g><path d="M12 100q-6-34 8-48h44q18 14 10 48-3 5-10 5H20q-6 0-8-5z" fill="#fffaf0" ${LINE}/><path d="M12 38L14 8l18 12h20L68 8l3 30q0 26-29 26T12 38z" fill="#fffaf0" ${LINE}/><path d="M26 40q5-5 10 0M48 40q5-5 10 0M39 48q3 4 6 0" stroke="#5a3a26" stroke-width="2.5" fill="none" stroke-linecap="round"/><path d="M20 64q22 9 44 0" stroke="#b5533c" stroke-width="5" fill="none"/><circle cx="42" cy="71" r="5" fill="#eeb64e" ${LINE}/>`)}
  ${s.closed ? '' : empty}${taken}`;
}

// 一位客人：四张图叠在一起，换哪张看她在做什么
const guestHTML = (g, i) => `<div class="guest" data-key="${g.key}" style="left:${SEATS[i] / 16}%"><button type="button" class="who" aria-label="和${g.name}说话"></button>${['rest', 'blink', 'talk', 'eat'].map(p => `<img class="${p}" src="art/${g.key}-${p}.webp" alt="" draggable="false">`).join('')}<div class="dots" aria-hidden="true"><i></i><i></i><i></i></div></div>`;
const plateHTML = (g, i) => `<div class="plate" data-key="${g.key}" style="left:${SEATS[i] / 16}%"><button type="button" class="pick">${g.name}</button><button type="button" class="trust" aria-label="${g.name}信你第 ${g.trust} 档，点开看"><svg viewBox="-9 -12 75 24" aria-hidden="true">${[0, 1, 2, 3].map(k => lamp(k, k < g.trust)).join('')}</svg></button></div>`;
