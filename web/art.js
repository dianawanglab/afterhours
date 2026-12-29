// 小馆里看得见的东西都画在这里，全是代码画的 SVG，没有图片。
// 颜色、大小、位置可以在网页的「调一调」里改，改完存在 web/look.json。
const SEATS = [800, 382, 1220];            // 三个座位的中心：第 1 位客人坐中间，第 2 位左边，第 3 位右边
const lines = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join('');

// ---- 能调的东西：名字、默认值。look.json 里只记改过的 ----
const LOOK0 = {
  wall: '#80583c', wood: '#c78950', cloth: '#3d5560', bright: 1, glow: .45, font: 1,
  'h-trust.s': 1, 'h-scene.s': 1.05, 'h-diary.s': 1.1, 'h-brain.s': .8, 'h-view.s': 1.12, 'h-close.s': 1.3, 'h-menu.s': 1,
};
const BODY0 = { size: 1, y: 0, head: 1, eye: 1, gap: 1, brow: 0, blush: .22, skin: '#f3c9a5', hair: '#3f2c2a', coat: '#b0835a', shirt: '#f3e6cd' };
let P = {};
const look = k => P[k] ?? LOOK0[k] ?? (k.endsWith('.s') ? 1 : 0);
// 每位客人和 BODY0 不一样的默认值；shirt 对小白来说是卫衣
const BODIES = { xiaobai: { skin: '#f5cfac', hair: '#8f5f3d', coat: '#58747f', shirt: '#ecc97a' } };
const body = (key, k) => P[`${key}.${k}`] ?? BODIES[key]?.[k] ?? BODY0[k];

const hot = (id, label, x, y, inner) =>
  `<g class="hot" id="${id}" role="button" tabindex="0" aria-label="${label}"><g transform="translate(${x + look(id + '.x')} ${y + look(id + '.y')}) scale(${look(id + '.s')})">${inner}</g></g>`;

const DEFS = `<defs>
<linearGradient id="wall" x2="0" y2="1"><stop style="stop-color:color-mix(in srgb,var(--wall),#000 30%)"/><stop offset="1" style="stop-color:var(--wall)"/></linearGradient>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#1b262c"/><stop offset="1" stop-color="#3b4c52"/></linearGradient>
<linearGradient id="top" x2="0" y2="1"><stop style="stop-color:color-mix(in srgb,var(--wood),#fff 10%)"/><stop offset="1" style="stop-color:color-mix(in srgb,var(--wood),#000 10%)"/></linearGradient>
<linearGradient id="front" x2="0" y2="1"><stop style="stop-color:color-mix(in srgb,var(--wood),#1c0d06 48%)"/><stop offset="1" style="stop-color:color-mix(in srgb,var(--wood),#1c0d06 70%)"/></linearGradient>
<linearGradient id="plank" x2="1"><stop stop-color="#c99c66"/><stop offset="1" stop-color="#bb8c57"/></linearGradient>
<radialGradient id="glow"><stop stop-color="#ffd38a" stop-opacity=".62"/><stop offset="1" stop-color="#ffb45a" stop-opacity="0"/></radialGradient>
<radialGradient id="lit"><stop stop-color="#ffe3a3"/><stop offset=".55" stop-color="#f58d3d"/><stop offset="1" stop-color="#a8452f"/></radialGradient>
<radialGradient id="dimlamp"><stop stop-color="#a06a58"/><stop offset="1" stop-color="#6e443b"/></radialGradient>
<radialGradient id="hush" cx=".5" cy=".62" r=".72"><stop offset=".35" stop-color="#1c1009" stop-opacity="0"/><stop offset="1" stop-color="#1c1009" stop-opacity=".5"/></radialGradient><clipPath id="glass"><rect x="268" y="262" width="232" height="238"/></clipPath>
</defs>`;

const cn = n => { const d = '零一二三四五六七八九'; return n < 10 ? d[n] : n > 99 ? String(n) : (n < 20 ? '' : d[Math.floor(n / 10)]) + '十' + (n % 10 ? d[n % 10] : ''); };
// 墙上的柿子画（柿柿如意），只是装饰，点不开
const persimmon = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#d9763a"/><path d="M${x - r * .55} ${y - r * .8}q${r * .55}-${r * .35} ${r * 1.1} 0-${r * .3} ${r * .5}-${r * .55} ${r * .35}-${r * .3} ${r * .1}-${r * .55}-${r * .35}z" fill="#6f7a4c"/>`;
const print = `<g transform="translate(1078 60)"><rect x="4" y="5" width="176" height="150" fill="#2a1810" opacity=".35"/><rect width="176" height="150" fill="#6b3f27"/><rect x="9" y="9" width="158" height="132" fill="#f0e2c4"/><path d="M30 30q44 4 62 26t46 20M92 56q10-16 28-20" stroke="#6b4a35" stroke-width="4" fill="none" stroke-linecap="round"/><path d="M58 34q14-14 26-4-10 12-26 4zM118 36q12-12 24-3-9 12-24 3z" fill="#8a9360"/>${persimmon(74, 78, 17)}${persimmon(112, 98, 19)}${persimmon(76, 114, 14)}</g>`;
// 照片墙：细绳上夹着几张拍立得，拍的都是小馆自己（没有人物，来哪位客人都合适）
const PHOTOS = [
  '<rect width="60" height="54" fill="#26343b"/><circle cx="46" cy="12" r="6" fill="#f0d79c"/><path d="M8 54V26H52V54z" fill="#6b3f28"/><path d="M4 28L10 18H50L56 28z" fill="#a8452f"/><rect x="14" y="33" width="14" height="13" fill="#f3c878"/><rect x="33" y="33" width="13" height="21" fill="#e8b06a"/>',
  '<rect width="60" height="54" fill="#d8b27c"/><path d="M24 14q-5-5 0-10M36 14q-5-5 0-10" stroke="#fff6df" stroke-width="2.4" fill="none" stroke-linecap="round"/><path d="M10 25H50Q48 46 36 47H24Q12 46 10 25z" fill="#f7eeda"/><ellipse cx="30" cy="25" rx="20" ry="6" fill="#8f4b34"/><path d="M12 32Q30 38 48 32" stroke="#3d5560" stroke-width="2.4" fill="none"/>',
  '<rect width="60" height="54" fill="#8fa6a8"/><path d="M0 42H60V54H0z" fill="#80583c"/><path d="M16 44Q14 26 24 24L23 14 30 20H36L43 14 42 25Q48 32 46 44z" fill="#fbf4e4"/><path d="M36 20L43 14 42 25z" fill="#d6a243"/><path d="M27 28q2 2 4 0M36 28q2 2 4 0" stroke="#3b2219" stroke-width="1.8" fill="none" stroke-linecap="round"/>',
  '<rect width="60" height="54" fill="#e9d8b4"/><path d="M30 54V22" stroke="#6b4a30" stroke-width="5"/><g fill="#d6a243"><circle cx="30" cy="17" r="13"/><circle cx="17" cy="24" r="10"/><circle cx="43" cy="24" r="10"/></g><path d="M0 47H60V54H0z" fill="#b98a4e"/><g fill="#d6a243"><circle cx="12" cy="47" r="2.5"/><circle cx="46" cy="48" r="2.5"/></g>'];
const photos = () => hot('h-others', '照片墙：客人眼里的另一位客人', 0, 0, `<rect x="1262" y="60" width="314" height="130" fill="transparent"/><g><path d="M1272 72Q1416 106 1566 72" fill="none" stroke="#cdb488" stroke-width="2.5"/><g fill="#c9a062"><circle cx="1272" cy="72" r="4.5"/><circle cx="1566" cy="72" r="4.5"/></g>${PHOTOS.map((art, i) => `<g transform="translate(${[1306, 1380, 1454, 1528][i]} ${[79, 87, 87, 79][i]}) rotate(${[-3, 2, -2, 4][i]}) scale(.94)"><rect x="-32" y="4" width="70" height="84" fill="#1c1009" opacity=".35"/><rect x="-35" width="70" height="84" fill="#f6ead0"/><g transform="translate(-30 6)">${art}</g><rect x="-4" y="-8" width="8" height="17" rx="2" fill="#a8713f"/></g>`).join('')}</g>`);

function room() {
  const bokeh = [[290, 430, 15, '#ffcf7a'], [335, 455, 10, '#e8b06a'], [380, 420, 19, '#ffdf9e'], [430, 452, 12, '#e8c88e'], [472, 425, 16, '#ffb86b'], [318, 400, 7, '#fff0c9'], [452, 392, 8, '#e8b06a']];
  return `<rect width="1600" height="900" fill="url(#wall)"/>
  ${lines(17, i => `<path d="M${i * 100} 300V620" stroke="#4a2e20" stroke-opacity=".28" stroke-width="3"/>`)}
  <rect y="500" width="1600" height="200" fill="#4f3021"/><rect y="494" width="1600" height="12" fill="#7b4e32"/>
  ${lines(27, i => `<path d="M${i * 62} 508V700" stroke="#3a2217" stroke-width="3"/>`)}
  <rect width="1600" height="34" fill="#3b2318"/><rect y="34" width="1600" height="7" fill="#2a1810"/>
  <g fill="#4a2c1d"><rect x="534" y="41" width="22" height="455"/><rect x="1024" y="41" width="22" height="455"/><rect y="226" width="1600" height="16"/></g><path d="M0 226h1600" stroke="#7b4e32" stroke-width="3"/>
  <g opacity=".86">${print}</g>
  <g clip-path="url(#glass)"><rect x="268" y="262" width="232" height="238" fill="url(#sky)"/>
    <circle cx="452" cy="306" r="19" fill="#fbeab8"/><circle cx="443" cy="301" r="18" fill="#1f2b31"/>
    <path d="M268 500V404h38v-34h44v52h34v-72h40v44h34v-28h42v134z" fill="#18232a"/>
    ${lines(14, i => `<rect x="${278 + (i * 47) % 214}" y="${386 + (i * 29) % 90}" width="6" height="8" fill="#f8cf7c" opacity="${.35 + (i % 3) * .25}"/>`)}
    ${bokeh.map(([x, y, r, c]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" opacity=".5"/>`).join('')}
    ${lines(9, i => `<circle class="star" cx="${282 + (i * 61) % 205}" cy="${274 + (i * 37) % 84}" r="${1.6 + i % 2}" fill="#fff0c9"/>`)}</g>
  <g fill="none" stroke="#3b2318"><rect x="262" y="256" width="244" height="250" stroke-width="14"/><path d="M384 262v238M268 380h232" stroke-width="8"/></g>
  <rect x="250" y="500" width="268" height="14" rx="3" fill="#8f5d3b"/>
  <g transform="translate(446 500)" fill="#c39a6b"><circle cx="-17" cy="-66" r="9"/><circle cx="17" cy="-66" r="9"/><path d="M-20 0Q-26-38 0-40 26-38 20 0z"/><circle cy="-52" r="23"/><ellipse cx="-17" cy="-5" rx="11" ry="8"/><ellipse cx="17" cy="-5" rx="11" ry="8"/><path d="M-19-28q-10 6-9 15M19-28q10 6 9 15" stroke="#b58a5b" stroke-width="9" stroke-linecap="round" fill="none"/><ellipse cy="-45" rx="10" ry="8" fill="#ecd9b6"/><g fill="#3b2219"><circle cx="-9" cy="-56" r="2.6"/><circle cx="9" cy="-56" r="2.6"/><ellipse cy="-48" rx="3.4" ry="2.5"/></g></g>
  <g><rect x="572" y="262" width="436" height="440" fill="#3b2318"/><rect x="586" y="276" width="408" height="424" fill="#22323a"/>
    <circle cx="640" cy="470" r="26" fill="#ffcf7a" opacity=".28"/><circle cx="940" cy="450" r="34" fill="#e8b06a" opacity=".24"/><circle cx="975" cy="520" r="18" fill="#ffdf9e" opacity=".3"/>
    <path d="M790 276v424M586 520h408" stroke="#3b2318" stroke-width="10"/></g>
  ${hot('h-kitchen', '门帘：去后厨，让客人自己待一会儿', 0, 0, `<g class="noren">${['小', '馆', '夜'].map((t, i) => `<g><path d="M${584 + i * 138} 268h134v128q-32 13-67 3t-67 5z" fill="${i % 2 ? 'color-mix(in srgb,var(--cloth),#000 12%)' : 'var(--cloth)'}"/><path d="M${584 + i * 138} 268h134v13H${584 + i * 138}z" fill="color-mix(in srgb,var(--cloth),#000 35%)"/>${i === 1 ? '' : `<text x="${651 + i * 138}" y="358"  font-size="66" fill="#f6ead0">${i ? '馆' : '小'}</text>`}</g>`).join('')}</g>`)}
  <rect x="566" y="258" width="448" height="12" rx="6" fill="#a36e43"/>
  <g transform="translate(1052 352)"><rect y="112" width="306" height="13" fill="#a36e43"/><path d="M18 125v20M286 125v20" stroke="#6b4329" stroke-width="7"/>
    ${[[8, 34, 92, '#66694a'], [48, 28, 78, '#7d4a30'], [84, 36, 100, '#465a5a'], [130, 30, 84, '#a97a3e'], [168, 34, 94, '#5e4232']].map(([x, w, h, c]) => `<g transform="translate(${x} ${112 - h})"><rect x="${w * .3}" width="${w * .4}" height="26" rx="3" fill="${c}"/><path d="M0 ${h}V38q0-12 ${w * .3}-16h${w * .4}q${w * .3} 4 ${w * .3} 16v${h - 38}z" fill="${c}"/><rect x="3" y="48" width="${w - 6}" height="26" fill="#f3e3c3"/><path d="M5 40v${h - 46}" stroke="#fff" stroke-opacity=".28" stroke-width="3"/></g>`).join('')}
    <g transform="translate(222 70)"><path d="M0 0h32v20q0 22-16 22T0 20z" fill="#efe1c8"/><path d="M0 8h32" stroke="#5f7c84" stroke-width="5"/></g><g transform="translate(278 112)"><path d="M0-40Q-4-78 14-104M-1-62Q-14-76-22-94M4-82Q18-86 28-98" stroke="#5e4232" stroke-width="3" fill="none" stroke-linecap="round"/><g fill="#d6a243"><path transform="translate(14 -102) rotate(12)" d="M0 0Q-13-5-14-17-7-22 0-17 7-22 14-17 13-5 0 0z"/><path transform="translate(-22 -92) rotate(-28)" d="M0 0Q-13-5-14-17-7-22 0-17 7-22 14-17 13-5 0 0z"/><path transform="translate(28 -96) rotate(42)" d="M0 0Q-13-5-14-17-7-22 0-17 7-22 14-17 13-5 0 0z"/><path transform="translate(-9 -72) rotate(-52)" d="M0 0Q-13-5-14-17-7-22 0-17 7-22 14-17 13-5 0 0z"/><path transform="translate(10 -86) rotate(64)" d="M0 0Q-13-5-14-17-7-22 0-17 7-22 14-17 13-5 0 0z"/></g><path d="M-7-44H7Q5-34 13-26 22-12 11 0H-11Q-22-12-13-26-5-34-7-44z" fill="#9db3a4"/><path d="M-10-20Q-14-12-9-5" stroke="#fff" stroke-opacity=".4" stroke-width="3" fill="none" stroke-linecap="round"/></g></g>`;
}

const counter = () => `<g transform="translate(0 64)"><rect y="612" width="1600" height="92" fill="url(#top)"/><path d="M0 616h1600" stroke="#f3c78c" stroke-width="5" opacity=".7"/>
  <g stroke="#a3683a" stroke-opacity=".45" stroke-width="3" fill="none"><path d="M0 646q340-14 700 2t900-6M0 676q500 12 880-2t720 6M180 662q90-9 190 0M1120 690q160-10 300 0"/></g>
  <rect y="704" width="1600" height="196" fill="url(#front)"/><rect y="704" width="1600" height="12" fill="#8f5a35"/>${lines(12, i => `<path d="M${60 + i * 136} 716v184" stroke="#37200f" stroke-opacity=".5" stroke-width="4"/>`)}</g>`;


// ---- 客人：身子和胳膊是一整块，五官只留最少的几笔。原点在柜台边的正中，往上画 ----
// 换一位客人，只要换颜色和 HAIR 里的发型。
const HAIR = {
  amei: {     // 侧边低低的丸子头，一根木簪子横穿过去
    back: `<path d="M-56-250C-64-316-36-347 2-347S66-316 57-250C56-232 60-216 50-206C36-198 20-204 10-212L-34-212C-48-216-54-234-56-250z"/><g stroke="#d3a266" stroke-linecap="round"><path d="M38-182L86-254" stroke-width="5.5"/><path d="M81-246L88-257" stroke-width="9.5"/></g><circle cx="60" cy="-215" r="25"/><path d="M48-223q12-14 28-3M50-208q12-9 25 2" stroke="color-mix(in srgb,var(--hair),#d9a06a 26%)" stroke-width="2.4" fill="none" stroke-linecap="round"/>`,
    front: `<path d="M-16-336C-46-334-64-300-57-240-56-224-52-212-47-204-50-226-48-250-40-268-32-288-20-300-10-306 6-292 30-284 44-262 50-250 52-238 52-226 60-246 64-290 44-316 28-336 6-340-16-336z"/><path d="M-14-330C-34-318-46-296-49-270M0-332C24-326 42-308 50-282" stroke="color-mix(in srgb,var(--hair),#d9a06a 26%)" stroke-width="2.4" fill="none" stroke-linecap="round"/>`,
    extra: ``,
  },

};
// 右眼：深色瞳孔加一道微微上扬的上眼线。左眼翻过来，眼神光留在同一边
const EYE = `<ellipse cx="1" cy="1" rx="4.9" ry="6.6" fill="#33201a"/><circle cx="2.8" cy="-1.8" r="1.7" fill="#fff"/><path d="M-9-1Q-3-8 4-7.5 9-7 14-9.5" fill="none" stroke="#2b1a16" stroke-width="2.9" stroke-linecap="round"/>`;
function guestSVG(g, i) {
  if (g.key === 'xiaobai') return xiaobaiSVG(g, i);
  const h = HAIR[g.key] || HAIR.amei, b = k => body(g.key, k), e = 20 * b('gap');
  const eyes = (inner) => [-e, e].map(x => `<g transform="translate(${x} -246)">${inner}</g>`).join('');
  return `<g class="guest" data-key="${g.key}" role="button" tabindex="0" aria-label="和${g.name}说话" style="--skin:${b('skin')};--hair:${b('hair')};--coat:${b('coat')};--shirt:${b('shirt')}"><g transform="translate(${SEATS[i]} ${706 + b('y')}) scale(${1.16 * b('size')})">
  <g class="sway">
    <g class="tilt"><g transform="translate(0 -200) scale(${b('head')}) translate(0 200)"><g fill="var(--hair)">${h.back}</g></g></g>
    <path d="M-17-222h34v52H-17z" fill="color-mix(in srgb,var(--skin),#a5562f 24%)"/>
    <path d="M-34-180Q0-160 34-180L46 0H-46z" fill="var(--shirt)"/>
    <path d="M-22-192C-58-178-98-172-112-124-124-78-132-34-130 4H-30L-13-96zM22-192C58-178 98-172 112-124 124-78 132-34 130 4H30L13-96z" fill="var(--coat)"/>
    <path d="M-20-203Q0-196 20-203L25-172Q0-160-25-172z" fill="color-mix(in srgb,var(--shirt),#a5733f 13%)"/>
    <g fill="color-mix(in srgb,var(--coat),#fff 13%)" stroke="color-mix(in srgb,var(--coat),#000 24%)" stroke-width="2.5" stroke-linejoin="round"><path d="M-23-194L-50-180-56-150-41-146-46-134-13-88z"/><path d="M23-194L50-180 56-150 41-146 46-134 13-88z"/></g>
    <g transform="translate(37 -160) rotate(28)"><ellipse rx="6.5" ry="9" fill="#3b2219" stroke="#e0b264" stroke-width="2"/><path d="M0-7Q4 0 0 7" stroke="#e0b264" stroke-width="1.8" fill="none"/></g>
    <g class="tilt"><g transform="translate(0 -200) scale(${b('head')}) translate(0 200)">
      <path d="M-49-264C-49-306-28-324 0-324S49-306 49-264C49-234 32-206 11-193Q0-187-11-193C-32-206-49-234-49-264z" fill="var(--skin)"/><path d="M1-236q4 8-2 10" fill="none" stroke="color-mix(in srgb,var(--skin),#a5562f 40%)" stroke-width="2.2" stroke-linecap="round"/>
      <g fill="#e27d62" opacity="${b('blush')}"><ellipse cx="-31" cy="-227" rx="11" ry="6"/><ellipse cx="31" cy="-227" rx="11" ry="6"/></g>
      <g class="open" fill="#3a2826">${[-1, 1].map(s => `<g transform="translate(${s * (e + 1)} -246) scale(${s * b('eye')} ${b('eye')})">${EYE}</g>`).join('')}</g>
      <g class="brow" fill="none" stroke="color-mix(in srgb,var(--hair),#a5562f 22%)" stroke-width="3.6" stroke-linecap="round" transform="translate(0 ${b('brow')})"><path d="M${-e - 13}-264Q${-e - 4}-272 ${-e + 9}-267M${e - 9}-267Q${e + 4}-272 ${e + 13}-264"/></g>
      <g class="shut" fill="none" stroke="#3a2826" stroke-width="3.2" stroke-linecap="round">${eyes('<path d="M-8-1Q0 6 8-1"/>')}</g>
      <path class="smile" d="M-9-212Q-1-206 9-214" fill="none" stroke="#a5513f" stroke-width="3.2" stroke-linecap="round"/><ellipse class="speak" cy="-211" rx="6.5" ry="5" fill="#a5513f"/>
      <g fill="var(--hair)">${h.front}</g>${h.extra}
    </g></g>
    <g class="arms"><path d="M-130 6C-138-34-122-58-94-54L-30-36V6z" fill="color-mix(in srgb,var(--coat),#fff 7%)"/><path d="M-94-54L-32-36" stroke="color-mix(in srgb,var(--coat),#000 16%)" stroke-width="3" stroke-linecap="round"/><path d="M-46-41L-29-37V5H-46z" fill="var(--shirt)"/><path d="M-32-34C-18-38 6-38 16-28 24-18 18 2 0 4H-32z" fill="var(--skin)"/></g>
    <g class="arm-rest"><path d="M130 6C138-34 122-58 94-54L30-36V6z" fill="color-mix(in srgb,var(--coat),#fff 7%)"/><path d="M94-54L32-36" stroke="color-mix(in srgb,var(--coat),#000 16%)" stroke-width="3" stroke-linecap="round"/><path d="M46-41L29-37V5H46z" fill="var(--shirt)"/><path d="M32-34C18-40-4-36-13-26-22-14-14 4 4 5H32z" fill="color-mix(in srgb,var(--skin),#fff 8%)"/></g>
    <g class="arm-eat"><g stroke="#8a4a30" stroke-width="4.5" stroke-linecap="round"><path d="M66-136L0-104M68-128L3-94"/></g><path d="M130 6C142-40 122-86 90-122L62-102C76-70 72-30 64 6z" fill="color-mix(in srgb,var(--coat),#fff 7%)"/><path d="M96-122L62-98Q46-110 48-126 54-146 74-146 92-144 96-122z" fill="var(--skin)"/></g>
  </g>
  <g class="dots" transform="translate(98 -318)"><rect x="-32" y="-17" width="64" height="34" rx="17" fill="#fff6e0"/><circle cx="-14" r="5"/><circle r="5"/><circle cx="14" r="5"/></g></g></g>`;
}
// ---- 小白：骨架、动作的名字都和阿梅一样，换了脸、卷发、卫衣加牛仔外套，脖子上挂着耳机 ----
const CURLS = [[-50, -268, 20], [-47, -297, 22], [-28, -320, 24], [1, -326, 25], [29, -319, 24], [48, -296, 22], [52, -267, 20], [-49, -244, 14], [50, -243, 14]].map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}"/>`).join('');
const ROUND_EYE = `<ellipse rx="6" ry="7.4" fill="#33201a"/><path d="M-9.5-5Q-1-12 10.5-3" fill="none" stroke="#2b1a16" stroke-width="2.8" stroke-linecap="round"/>`;
const mix = (c, d, n) => `color-mix(in srgb,${c},${d} ${n}%)`;
function xiaobaiSVG(g, i) {
  const b = k => body(g.key, k), e = 21 * b('gap'), edge = mix('var(--coat)', '#000', 20), hood = 'var(--shirt)', fold = mix(hood, '#7a4a20', 26);
  const headed = inner => `<g class="tilt"><g transform="rotate(-3 0 -200) translate(0 -200) scale(${b('head')}) translate(0 200)">${inner}</g></g>`;
  const sleeve = s => `<path d="M${s * 130} 6C${s * 138}-34 ${s * 122}-58 ${s * 94}-54L${s * 30}-36V6z" fill="${mix('var(--coat)', '#fff', 8)}"/><path d="M${s * 94}-54L${s * 32}-36" stroke="${edge}" stroke-width="3" stroke-linecap="round"/><path d="M${s * 48}-42L${s * 28}-37V5H${s * 48}z" fill="${hood}"/>`;
  return `<g class="guest" data-key="${g.key}" role="button" tabindex="0" aria-label="和${g.name}说话" style="--skin:${b('skin')};--hair:${b('hair')};--coat:${b('coat')};--shirt:${b('shirt')}"><g transform="translate(${SEATS[i]} ${706 + b('y')}) scale(${1.16 * b('size')})">
  <g class="sway">
    ${headed(`<g fill="var(--hair)">${CURLS}</g>`)}
    <path d="M-60-168C-70-208-36-222 0-222S70-208 60-168z" fill="${fold}"/>
    <path d="M-17-222h34v56H-17z" fill="${mix('var(--skin)', '#a5562f', 24)}"/>
    <path d="M-30-186C-66-176-98-166-110-122-122-78-131-34-129 4H129C131-34 122-78 110-122 98-166 66-176 30-186Q0-160-30-186z" fill="${hood}"/>
    <path d="M-46-184C-76-174-102-164-113-122-125-78-133-34-131 4H-46Q-34-90-46-184zM46-184C76-174 102-164 113-122 125-78 133-34 131 4H46Q34-90 46-184z" fill="var(--coat)"/><path d="M-46-180Q-35-90-46 0M46-180Q35-90 46 0" stroke="${edge}" stroke-width="2.6" fill="none"/>
    <path d="M-33-193C-56-188-62-168-46-154-31-142-13-140 0-128 13-140 31-142 46-154 62-168 56-188 33-193 28-174 13-162 0-158-13-162-28-174-33-193z" fill="${mix(hood, '#fff', 16)}" stroke="${fold}" stroke-width="2.4" stroke-linejoin="round"/>
    <path d="M-13-141Q-17-120-13-98M13-141Q17-122 14-106" stroke="#fff6e0" stroke-width="3.6" fill="none" stroke-linecap="round"/>
    <path d="M-47-164C-62-198-44-216 0-216S62-198 47-164" fill="none" stroke="#c9c4ba" stroke-width="9"/><path d="M-47-164C-62-198-44-216 0-216S62-198 47-164" fill="none" stroke="#fbf9f4" stroke-width="5.5"/>
    ${[-1, 1].map(s => `<g transform="translate(${s * 45} -157) rotate(${s * -22})"><rect x="-10" y="-17" width="20" height="34" rx="10" fill="#fbf9f4" stroke="#c9c4ba" stroke-width="2"/><path d="M${s * -4}-10V10" stroke="#ddd8cd" stroke-width="3" stroke-linecap="round"/></g>`).join('')}
    ${headed(`<g fill="var(--skin)"><ellipse cx="-49" cy="-246" rx="8" ry="11"/><ellipse cx="49" cy="-246" rx="8" ry="11"/><path d="M-49-264C-49-306-28-324 0-324S49-306 49-264C50-232 34-207 13-194Q0-188-13-194C-34-207-50-232-49-264z"/></g>
      <path d="M1-236q4 7-2 9" fill="none" stroke="${mix('var(--skin)', '#a5562f', 40)}" stroke-width="2.2" stroke-linecap="round"/>
      <g fill="#e27d62" opacity="${b('blush')}"><ellipse cx="-32" cy="-226" rx="11" ry="6"/><ellipse cx="32" cy="-226" rx="11" ry="6"/></g>
      <g class="open">${[-1, 1].map(s => `<g transform="translate(${s * e} -245) scale(${b('eye')})"><g transform="scale(${s} 1)">${ROUND_EYE}</g><circle cx="2.2" cy="-2.6" r="2.1" fill="#fff"/></g>`).join('')}</g>
      <g class="brow" fill="none" stroke="${mix('var(--hair)', '#3a2018', 25)}" stroke-width="4" stroke-linecap="round" transform="translate(0 ${b('brow')})"><path d="M${-e - 13}-264Q${-e - 3}-273 ${-e + 8}-270M${e - 8}-270Q${e + 3}-273 ${e + 13}-264"/></g>
      <g class="shut" fill="none" stroke="#3a2826" stroke-width="3.2" stroke-linecap="round">${[-e, e].map(x => `<path transform="translate(${x} -245)" d="M-8 2Q0-6 8 2"/>`).join('')}</g>
      <g class="smile"><path d="M-12-217Q0-213 12-217Q10-202 0-202T-12-217z" fill="#a5513f" stroke="#a5513f" stroke-width="2" stroke-linejoin="round"/><path d="M5-215.4L10-216 8-210z" fill="#fff"/></g><ellipse class="speak" cy="-210" rx="7.5" ry="6.5" fill="#a5513f"/>
      <path fill="var(--hair)" d="M-53-258C-64-312-34-342 0-342S64-312 53-258C54-272 49-281 41-287 35-272 21-271 14-284 6-270-9-271-15-284-22-271-37-272-42-287-49-281-54-272-53-258z"/>`)}
    <g class="arms">${sleeve(-1)}<path d="M-32-34C-18-39 6-39 16-28 24-18 18 2 0 4H-32z" fill="var(--skin)"/></g>
    <g class="arm-rest">${sleeve(1)}<path d="M32-34C18-40-4-36-13-26-22-14-14 4 4 5H32z" fill="${mix('var(--skin)', '#fff', 8)}"/></g>
    <g class="arm-eat"><g stroke="#8a4a30" stroke-width="4.5" stroke-linecap="round"><path d="M66-136L0-104M68-128L3-94"/></g><path d="M130 6C142-40 122-86 90-122L62-102C76-70 72-30 64 6z" fill="${mix('var(--coat)', '#fff', 8)}"/><path d="M96-122L62-98Q46-110 48-126 54-146 74-146 92-144 96-122z" fill="var(--skin)"/></g>
  </g>
  <g class="dots" transform="translate(98 -318)"><rect x="-32" y="-17" width="64" height="34" rx="17" fill="#fff6e0"/><circle cx="-14" r="5"/><circle r="5"/><circle cx="14" r="5"/></g></g></g>`;
}
// ---- 菜：每一类一个样子，颜色跟着菜变 ----
const LOOK = {
  红烧牛肉面: ['碗', '#a8431f', 'noodle'], 越南牛肉河粉: ['碗', '#e0b980', 'noodle'], 阳春面: ['碗', '#e8c581', 'noodle'], 水煮牛肉: ['碗', '#c5321d', 'chili'], 麻婆豆腐: ['碗', '#bf4322', 'cube'],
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
  const shadow = `<ellipse cy="${kind === '杯' || kind === '玻璃' ? 3 : 5}" rx="${{ 碗: 52, 锅: 58, 盘: 74, 碟: 54, 杯: 40, 玻璃: 28 }[kind]}" ry="9" fill="#6b3c1f" opacity=".38"/>`;
  const steam = done || !['碗', '锅', '杯'].includes(kind) ? '' : `<g class="steam" stroke="#fff3df" stroke-width="5" fill="none" stroke-linecap="round" transform="translate(0 ${kind === '杯' ? -48 : -70})"><path d="M-13 0q-9-13 0-24t0-22"/><path d="M11-3q-9-13 0-24t0-22"/></g>`;
  if (kind === '杯') return `${shadow}<path d="M26-32q22-2 20 12T22-8" stroke="#f4e9d6" stroke-width="7" fill="none"/><path d="M-30-40h60v22Q30 0 12 0h-24q-18 0-18-18z" fill="#f4e9d6"/><path d="M-30-30h60" stroke="#5a7ba6" stroke-width="5"/><ellipse cy="-40" rx="30" ry="7" fill="#fffaf0"/><ellipse cy="-39" rx="25" ry="5" fill="${done ? '#e6d8bd' : color}"/>${steam}`;
  if (kind === '玻璃') return `${shadow}<path d="M-25-76h50L19 0h-38z" fill="#fff" fill-opacity=".34"/>${done ? '' : `<path d="M-23-60h46L18-3h-36z" fill="${color}"/>${top ? [-10, 0, 10, -5, 6].map((x, i) => `<circle cx="${x}" cy="${i < 3 ? -9 : -18}" r="5" fill="#3a2119"/>`).join('') : ''}${name === '啤酒' ? '<path d="M-26-62q4-16 14-9 8-10 16 0 12-6 18 9z" fill="#fffaf0"/>' : ''}`}<path d="M-18-66l4 56" stroke="#fff" stroke-opacity=".6" stroke-width="4" stroke-linecap="round"/>`;
  if (kind === '碗' || kind === '锅') {
    const dark = kind === '锅';
    return `${shadow}<path d="M-54-40h108Q50 0 24 2h-48Q-50 0-54-40z" fill="${dark ? '#3b3331' : '#f4e9d6'}"/>${dark ? '<path d="M-60-38h-10M60-38h10" stroke="#3b3331" stroke-width="12" stroke-linecap="round"/>' : '<path d="M-52-26q52 14 104 0" stroke="#b8482f" stroke-width="5" fill="none"/>'}<ellipse cy="-40" rx="54" ry="14" fill="${dark ? '#574c48' : '#fffaf0'}"/><ellipse cy="-39" rx="47" ry="11" fill="${done ? '#e2d2b5' : color}"/>${done ? '' : `<g transform="translate(0 -39)" fill="${color}">${TOPS[top] || ''}</g>`}${steam}`;
  }
  const w = kind === '碟' ? 56 : 76;
  return `${shadow}<path d="M${-w}-13h${2 * w}Q${w - 16} 4 ${w - 30} 4h${-2 * (w - 30)}Q${-w + 16} 4 ${-w}-13z" fill="#e8dcc4"/><ellipse cy="-13" rx="${w}" ry="11" fill="#fffaf0"/><ellipse cy="-13" rx="${w - 14}" ry="7" fill="#f0e4cc"/>${done ? '<path d="M-12-14l5 2M8-11l7-2M22-15l3 2" stroke="#b98a5a" stroke-width="3" stroke-linecap="round"/>' : `<g transform="translate(0 -13)" fill="${color}">${TOPS[top] || ''}</g>`}`;
}

// ---- 点得开的东西 ----
const lantern = (i, on) => `<g class="lantern" transform="translate(${i * 104} 0)"><path d="M0-62v26" stroke="#2a1810" stroke-width="4"/>${on ? '<circle cy="16" r="98" fill="url(#glow)" class="flick"/>' : ''}<rect x="-20" y="-38" width="40" height="11" rx="3" fill="#2a1810"/><ellipse cy="16" rx="40" ry="46" fill="url(#${on ? 'lit' : 'dimlamp'})"/><g fill="none" stroke="${on ? '#a8371f' : '#432624'}" stroke-opacity=".5" stroke-width="2.5"><path d="M-33-8q33 9 66 0M-39 8q39 10 78 0M-39 25q39 10 78 0M-32 41q32 8 64 0"/></g><text  y="31" font-size="42" fill="${on ? '#7a1f12' : '#a97a6c'}">${'一二三四'[i]}</text><rect x="-20" y="58" width="40" height="10" rx="3" fill="#2a1810"/><path d="M0 68v20M-5 74v18M5 74v18" stroke="${on ? '#b5523a' : '#6b3f3a'}" stroke-width="3"/></g>`;
const lanterns = (n) => hot('h-trust', `灯笼：客人信你第 ${n} 档`, 92, 100, `<rect x="-52" y="-66" width="420" height="170" fill="transparent"/>${lines(4, i => lantern(i, i < n))}`);

const calendar = (n) => hot('h-scene', `挂历：第 ${n} 晚`, 46, 268, `<rect x="6" y="-32" width="128" height="196" fill="transparent"/><path d="M70-26L34 6M70-26l36 32" stroke="#2a1810" stroke-width="3"/><circle cx="70" cy="-26" r="5.5" fill="#c9a062"/>
  <rect x="17" y="7" width="116" height="156" rx="4" fill="#1c1009" opacity=".35"/><rect x="12" y="2" width="116" height="156" rx="4" fill="#f6ead0"/><path d="M12 6q0-4 4-4H124q4 0 4 4V62H12z" fill="#26343b"/>
  <path d="M12 62V46L20 36H46L54 46V52L62 42H92L100 52V44L106 36H128V62z" fill="#3d5560"/><g fill="#f0c878"><rect x="28" y="48" width="9" height="8"/><rect x="72" y="50" width="9" height="8"/><rect x="112" y="46" width="9" height="8"/></g>
  <text x="70" y="${n > 10 ? 114 : 121}" font-size="${n > 20 ? 34 : n > 10 ? 46 : 62}" fill="#3f2419">${cn(n)}</text><text x="70" y="147" font-size="21" fill="#8a5a41">第${cn(n)}晚</text>`);

// 线装的日记本：蓝布封面、白题签、右边缝线
const book = () => hot('h-diary', '日记本：客人记得的事', 22, 640, `<rect x="-8" y="-24" width="246" height="140" fill="transparent"/><ellipse cx="112" cy="94" rx="124" ry="11" fill="#6b3c1f" opacity=".4"/>
<path d="M0 72q0 18 10 20h188q6 0 8-5l30-71-4-16z" fill="#2f434c"/><path d="M8 72q-2 13 6 14h186l31-72-3-10z" fill="#f3e6cd"/><path d="M10 79h190l30-70" stroke="#cdb488" stroke-width="1.6" fill="none"/>
<path d="M150 84l6 24 7-7 9 5-6-24z" fill="#a8452f"/>
<g transform="matrix(1 0 -.42 1 34 -8)"><rect width="200" height="82" rx="9" fill="#3d5560"/><path d="M9 0H24V82H9Q0 82 0 73V9Q0 0 9 0z" fill="#2f434c"/><rect x="168" width="8" height="82" fill="#d6a243"/>
<g transform="translate(131 58) rotate(12) scale(.85)" fill="#d6a243"><path d="M0 0Q-22-8-24-28-12-37 0-28 12-37 24-28 22-8 0 0z"/><path d="M0 0q2 9 9 14" stroke="#d6a243" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M0-4V-26M-2-5L-14-26M2-5L14-26" stroke="#a97a2c" stroke-width="1.3"/></g><text x="66" y="54" font-size="38" fill="#f6ead0">日记</text></g>
<g transform="translate(34 102) rotate(-4)"><rect width="104" height="8" rx="4" fill="#2a2320"/><path d="M0 0l-15 4 15 4z" fill="#d6a243"/><rect x="66" width="5" height="8" fill="#d6a243"/></g></g></svg><figcaption>A 布面手账，银杏刺绣</figcaption></figure>
<figure style="border:0"><svg viewBox="-30 -60 300 200"><rect x="-30" y="16" width="300" height="130" fill="#c08a52"/><g>
<ellipse cx="116" cy="92" rx="130" ry="11" fill="#6b3c1f" opacity=".4"/>
<path d="M-6 78L34-8Q78-20 122 0 170-20 214-8L238 78Q176 66 118 88 58 66-6 78z" fill="#3d5560"/>
<path d="M4 70L40-12Q82-22 122-3L118 80Q62 58 4 70z" fill="#fbf1da"/><path d="M228 70L206-12Q166-22 122-3L118 80Q172 58 228 70z" fill="#f3e4c4"/><path d="M122-3L118 80Q100 70 84 67L98-13z" fill="#d9c398" opacity=".55"/>
<g stroke="#8a7355" stroke-width="2.4" stroke-linecap="round" fill="none"><path d="M50 8q26-5 50 4M44 21q28-5 54 4M38 34q28-5 58 4M32 47q22-4 40 0"/><path d="M140 38q30-10 62-6M140 51q32-10 66-6"/></g>
<g transform="translate(172 24) rotate(14)" fill="#d6a243"><path d="M0 0Q-18-7-20-23-10-30 0-23 10-30 20-23 18-7 0 0z"/><path d="M0 0q2 7 7 10" stroke="#d6a243" stroke-width="2.2" fill="none"/></g>
<path d="M120-2l-3 82 5 24 6-8 7 6-7-24z" fill="#a8452f"/>
<g transform="translate(150 74) rotate(-24)"><rect width="96" height="8" rx="4" fill="#2a2320"/><path d="M0 0l-15 4 15 4z" fill="#d6a243"/><rect x="60" width="5" height="8" fill="#d6a243"/></g>`);

const JARS = [['盐', '#f3ede0', '#8b9a94'], ['糖', '#d9a35c', '#a8643a'], ['酱油', '#40201a', '#a8371f'], ['辣', '#c0402a', '#6e2015']];
const jar = ([t, c, cap], i) => `<g transform="translate(${i * 62} 0)">${i === 2
  ? `<path d="M6 0h22v-20l8-6v-7H16v7L6-20z" fill="${cap}" transform="translate(3 0)"/><path d="M8 0h30q12 12 12 30v42q0 7-7 7H3q-7 0-7-7V30Q-4 12 8 0z" fill="${c}"/>`
  : i === 3 ? `<path d="M30 14L43-27" stroke="#c9a062" stroke-width="5" stroke-linecap="round"/><path d="M2-4H44V6Q52 12 52 22V70q0 9-9 9H3q-9 0-9-9V22Q-6 12 2 6z" fill="#fff" fill-opacity=".42"/><path d="M-3 20Q-3 15 1 12H45Q49 15 49 20V69q0 7-7 7H4q-7 0-7-7z" fill="${c}"/><path d="M-3 56q8-5 16 0t18 0 18-1V69q0 7-7 7H4q-7 0-7-7z" fill="${cap}"/><g fill="#f0c878"><circle cx="5" cy="70" r="1.8"/><circle cx="17" cy="72" r="1.8"/><circle cx="31" cy="70" r="1.8"/><circle cx="42" cy="72" r="1.8"/></g><rect x="-2" y="-8" width="50" height="7" rx="3.5" fill="#fff" fill-opacity=".6"/>`
    : `<rect x="0" y="-18" width="46" height="18" rx="5" fill="${cap}"/><circle cx="23" cy="-22" r="6" fill="${cap}"/><path d="M-4 6q0-6 8-6h38q8 0 8 6v66q0 7-7 7H3q-7 0-7-7z" fill="#fff" fill-opacity=".42"/><path d="M-1 ${20 + i * 9}h48v51q0 5-5 5H4q-5 0-5-5z" fill="${c}"/>`}<path d="M3 12v52" stroke="#fff" stroke-opacity=".5" stroke-width="4" stroke-linecap="round"/><rect x="${i === 3 ? 7 : 0}" y="${t.length > 1 ? 11 : i === 3 ? 22 : 24}" width="${i === 3 ? 32 : 46}" height="${t.length > 1 ? 55 : i === 3 ? 32 : 38}" rx="2" fill="#fbf1da"/>${[...t].map((w, k) => `<text x="23" y="${t.length > 1 ? 34 + k * 26 : i === 3 ? 48 : 54}" font-size="${t.length > 1 ? 26 : i === 3 ? 28 : 34}" fill="#4a2a1e">${w}</text>`).join('')}</g>`;
const spices = () => hot('h-brain', '四味调料：换一层记忆再问一次', 936, 668, `<rect x="-24" y="-34" width="286" height="132" fill="transparent"/><ellipse cx="116" cy="92" rx="154" ry="11" fill="#6b3c1f" opacity=".4"/>${JARS.map(jar).join('')}<path d="M-20 68h278l-7 26H-13z" fill="#8f5a35"/><path d="M-20 68h278v7H-20z" fill="#b87843"/>`);

const cat = () => hot('h-view', '招财猫：客人心里怎么看你', 1454, 626, `<rect x="-64" y="-76" width="160" height="186" fill="transparent"/><ellipse cx="4" cy="110" rx="76" ry="11" fill="#6b3c1f" opacity=".4"/><g transform="translate(34 48)"><g class="paw"><path d="M4 6Q58-14 56-78" fill="none" stroke="#d9c3a0" stroke-width="37" stroke-linecap="round"/><path d="M0 6Q58-14 56-78" fill="none" stroke="#fffaf0" stroke-width="33" stroke-linecap="round"/><path d="M50-92v9M61-92v9" stroke="#e3a897" stroke-width="3.5" stroke-linecap="round"/></g></g><path d="M-56 104q-14-66 18-92h72q34 26 20 92z" fill="#fffaf0"/><path d="M-46-32l-6-44 34 20q18-6 36 0l34-20-6 44q10 58-46 58t-46-58z" fill="#fffaf0"/><path d="M-44-42l-3-22 18 11zM44-42l3-22-18 11z" fill="#e8806b"/><path d="M14-55l38-21-6 44q-14 0-32-23z" fill="#d9964a"/><path d="M-27-22q8-9 16 0M11-22q8-9 16 0M-5-9q5 6 10 0M0-6v6m0 0q-7 8-13 1M0 0q7 8 13 1" stroke="#4a2a1e" stroke-width="3.5" fill="none" stroke-linecap="round"/><path d="M-60-10l18 3M-60 4l18-3M60-10l-18 3M60 4l-18-3" stroke="#4a2a1e" stroke-opacity=".5" stroke-width="2"/><path d="M-38 24q38 18 76 0" stroke="#a8452f" stroke-width="9" fill="none"/><circle cy="36" r="9" fill="#f0b338"/><ellipse cy="74" rx="24" ry="28" fill="#f0b338"/><text y="87"  font-size="34" fill="#7a3b1c">福</text>`);

const sign = (closed) => hot('h-close', closed ? '已经打烊' : '门牌：打烊', 1412, 288, `<path d="M56-34L14 6M56-34l42 40" stroke="#2a1810" stroke-width="3"/><circle cx="56" cy="-36" r="6" fill="#c9a062"/><rect x="5" y="9" width="112" height="82" rx="6" fill="#2a1810" opacity=".35"/><rect y="4" width="112" height="82" rx="6" fill="${closed ? '#5b3b2b' : '#e2b77c'}"/><rect x="6" y="10" width="100" height="70" rx="4" fill="none" stroke="${closed ? '#a97a5c' : '#8f5a35'}" stroke-width="2.5"/><text x="56" y="58"  font-size="${closed ? 38 : 30}" fill="${closed ? '#f3dcae' : '#7a1f12'}">${closed ? '打烊' : '营业中'}</text>`);

// 墙上的木牌菜单：一块牌子一道菜，点哪块就端哪道；最后一块是饮品和米饭，点开看整张。牌子上只写菜名
function menuBoard(menu) {
  const all = Object.values(menu).flat().map(d => d.name).filter(n => !['米饭', '手冲咖啡', '啤酒', '热茶', '鲜榨果汁', '珍珠奶茶'].includes(n)), gap = 520 / (all.length + 1);
  const tag = (n, i, more) => `<g class="tag"${more ? '' : ` data-dish="${n}"`} transform="translate(${i * gap} 0)"><title>${more ? '饮品和米饭：看整张菜单' : n}</title><path d="M14-8v14M36-8v14" stroke="#c9a062" stroke-width="3"/><rect x="4" y="7" width="50" height="160" rx="2" fill="#2a1810" opacity=".4"/><rect y="3" width="50" height="160" rx="2" fill="${more ? '#a8452f' : 'url(#plank)'}"/>${[...n].map((c, j) => `<text x="25" y="${(more ? 62 : 33) + j * 24.5}" font-size="${more ? 30 : 25}" fill="${more ? '#fbf1da' : '#3f2116'}">${c}</text>`).join('')}</g>`;
  return hot('h-menu', '墙上的木牌菜单：看今晚有什么', 540, 52, `<rect x="-4" y="-12" width="516" height="8" rx="3" fill="#2a1810"/>${all.map((n, i) => tag(n, i)).join('')}${tag('饮品', all.length, true)}`);
}

const spot = (i, n) => n === 1 ? 0 : (i - (n - 1) / 2) * Math.min(112, 180 / (n - 1));
const drawWall = (s, g) => DEFS + room() + SEATS.map(x => `<g class="pend" transform="translate(${x} 0)"><ellipse cy="250" rx="250" ry="250" fill="url(#glow)" style="opacity:var(--glow)"/></g>`).join('')
  + sign(s.closed) + menuBoard(s.menu) + photos() + `<rect width="1600" height="700" fill="url(#hush)" pointer-events="none"/>` + lanterns(g.trust) + calendar(s.night);
// 柜台上的：在客人前面。fresh 是刚端上来的菜，会从我们这边滑过去
function drawCounter(s, fresh = {}) {
  const taken = s.guests.map(g => { const i = g.seat; const t = g.table.slice(-3); return t.map((d, j) => `<g transform="translate(${SEATS[i] + spot(j, t.length)} 742)"><g class="dish${fresh.key === g.key && fresh.names.includes(d.name) ? ' fresh' : ''}"><title>${d.name}${d.done ? '（吃完了）' : ''}</title><g transform="scale(${t.length > 2 ? .78 : 1.05})">${dish(d.name, d.done)}</g></g></g>`).join(''); }).join('');
  const empty = s.closed ? '' : SEATS.filter((x, i) => !s.guests.some(g => g.seat === i)).map(x => `<g transform="translate(${x} 734) scale(1.25)"><title>这个座位还空着</title><ellipse cy="2" rx="26" ry="5" fill="#6b3c1f" opacity=".4"/><path d="M-19-24q0-5 5-5h28q5 0 5 5l4 26h-46z" fill="#e9dcc4"/><path d="M-22-8h44" stroke="#5f7c84" stroke-width="4"/></g>`).join('');
  const sticks = `<g transform="translate(588 690)"><ellipse cy="44" rx="38" ry="7" fill="#6b3c1f" opacity=".4"/><path d="M-14 0l-8-62M-5 0l-3-70M5 0l3-66M14 0l9-58" stroke="#a3683a" stroke-width="6" stroke-linecap="round"/><path d="M-24-8h48l-4 52h-40z" fill="#3d5560"/><path d="M-23 4h46M-22 12h44" stroke="#efe1c8" stroke-width="3"/></g>`;
  return sticks + empty + book() + spices() + cat() + taken;
}
