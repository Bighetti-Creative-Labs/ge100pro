// One-off: pull Mooer Studio's effect/parameter tables (names, ranges, units) into web/effects.json.
// Evaluates only the table slices of the renderer bundle, inside a vm with no require.
const fs = require('fs'), vm = require('vm')
const A = __dirname + '/../studio-asar/out/renderer/assets/'
const lines = f => fs.readFileSync(A + f, 'utf8').split('\n')
const strip = ls => ls.join('\n').replace(/^import .*$/gm, '').replace(/^export \{[^}]*\};?/gm, '')
const idx = lines('index-CodoWoX3.js')
const from = idx.findIndex(l => l.startsWith('var FxIndex ='))
const to = idx.findIndex(l => l.startsWith('const effect_list = ['))
const src = idx.slice(from, to).join('\n') + `
const { NS_EFFECT_LIST, NS_I18_EN } = (() => { ${strip(lines('ns-BgIhtug-.js'))}; return { NS_EFFECT_LIST, NS_I18_EN } })()
const { AMP_TYPE_LIST, CAB_TYPE, AMP2, CAB2 } = (() => { ${strip(lines('cab-Dxq3ZflG.js'))}; return { AMP_TYPE_LIST, CAB_TYPE, AMP2: AMP_I18_EN, CAB2: CAB_NAME_EN } })()` + `
;out = { lists: [effect_fx_list, effect_ds_list, effect_amp_list, effect_cab_list, NS_EFFECT_LIST, effect_eq_list, effect_mod_list, effect_delay_list, effect_reverb_list],
  en: Object.assign({}, FX_I18_EN, DS_I18_EN, AMP_I18_EN, CAB_I18_EN, NS_I18_EN, EQ_I18_EN, MOD_I18_EN, DELAY_I18_EN, REVERB_I18_EN, AMP2, CAB2),
  amps: AMP_TYPE_LIST, cabs: CAB_TYPE, subD: DELAY_MODE_ENUM.SUB_D }`
const ctx = { out: null }
vm.runInNewContext(src, ctx)
const { lists, en, amps, cabs, subD } = ctx.out
const T = ['FX', 'DS', 'AMP', 'CAB', 'NS', 'EQ', 'MOD', 'DLY', 'REV']
const types = lists.map((l, t) => ({
  type: T[t],
  effects: l.map(e => ({
    name: en[e.effect_name] || e.name || e.effect_name,
    ref: e.reference || '',
    params: (e.effect_param_list || []).map(p => ({ name: en[p.label] || p.label, label: p.label, min: p.min, max: p.max, step: p.step, unit: p.unit, kind: p.type, hidden: p.hidden })),
  })),
}))
fs.mkdirSync(__dirname + '/../web', { recursive: true })
fs.writeFileSync(__dirname + '/../web/effects.json', JSON.stringify({ types, amps: amps.map(a => a.name_en || a.name), cabs: cabs.map(c => c.name_en || c.name), subD }))
console.log(types.map(t => `${t.type}:${t.effects.length}`).join(' '), 'amps', amps.length, 'cabs', cabs.length)
