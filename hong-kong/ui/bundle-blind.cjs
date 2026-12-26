const esbuild = require('esbuild')
const path = require('node:path')
process.chdir(__dirname)
const target = process.argv.includes('--preview') ? '../.work/preview' : '../web'
const base = {
  absWorkingDir: __dirname,
  bundle: true,
  jsx: 'automatic',
  target: 'es2022',
  nodePaths: [path.resolve('../.work/judge/node_modules')],
  minify: true,
  legalComments: 'inline',
  define: { 'process.env.NODE_ENV': '"production"' },
}
if (process.argv.includes('--test')) {
  esbuild.buildSync({
    ...base,
    entryPoints: { meter: 'blindDevice.js', modelInstrument: 'modelInstrument.js' },
    outdir: '../.work',
    outExtension: { '.js': '.cjs' },
    entryNames: '[name]',
    format: 'cjs',
    platform: 'node',
  })
} else {
  esbuild.buildSync({
    ...base,
    external: ['/vendor/*'],
    entryPoints: ['blind.jsx'],
    outfile: target + '/tide.js',
    format: 'esm',
    platform: 'browser',
  })
  esbuild.buildSync({
    ...base,
    entryPoints: ['blindRemote.js'],
    outfile: target + '/blindRemote.js',
    format: 'esm',
    platform: 'browser',
  })
  require('./skin.cjs')('adaptive', target)
  require('./skin.cjs')('blind', target)
}
