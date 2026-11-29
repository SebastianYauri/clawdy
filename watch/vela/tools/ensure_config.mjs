// Before a build: if `clawdy --watch-app` hasn't written src/config.js yet, start from the template.
import { copyFileSync, existsSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const dst = fileURLToPath(new URL('../src/config.js', import.meta.url))
if (!existsSync(dst)) {
  copyFileSync(fileURLToPath(new URL('../src/config.default.js', import.meta.url)), dst)
  console.log('src/config.js created from the template: run `clawdy --watch-app watch/vela` to point it at your PC')
}
