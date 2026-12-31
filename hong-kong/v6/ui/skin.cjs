const fs = require('node:fs')
const path = require('node:path')
module.exports = (name, target = '../web') => {
  if (!['adaptive', 'blind'].includes(name)) throw Error('Invalid stylesheet')
  const inputs =
    name === 'adaptive'
      ? ['../web/style', '../web/city', name, 'material', 'planRisk']
      : [name, 'flood', 'material', 'stations', 'modelEvidence', 'six', 'planRisk']
  const css =
    inputs.map((x) => fs.readFileSync(path.join(__dirname, x + '.css'), 'utf8').trim()).join('\n\n') +
    '\n'
  const dest = path.join(__dirname, target, name + '.css')
  fs.writeFileSync(dest + '.tmp', css)
  fs.renameSync(dest + '.tmp', dest)
}
