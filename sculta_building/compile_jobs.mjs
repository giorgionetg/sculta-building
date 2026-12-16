import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { spawnSync } from 'node:child_process';
import { join } from 'node:path';

function findSculta() {
  const cache = process.env.npm_config_cache || process.env.NPM_CONFIG_CACHE || join(homedir(), '.npm');
  const npmExec = join(cache, '_npx');
  const packages = [join(process.cwd(), 'node_modules', 'sculta-3d')];
  if (existsSync(npmExec)) {
    for (const entry of readdirSync(npmExec)) {
      packages.push(join(npmExec, entry, 'node_modules', 'sculta-3d'));
    }
  }
  for (const root of packages) {
    const cli = join(root, 'bin', 'sculta.mjs');
    if (existsSync(cli) && JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')).version === '0.4.7') {
      return cli;
    }
  }
  throw new Error('Configure Sculta in preferences or install sculta-3d@0.4.7 with npm.');
}

const [directory, executable, cliScript] = process.argv.slice(2);
const cli = cliScript || (executable ? null : findSculta());
const command = cli ? (executable || process.execPath) : executable;
const jobs = JSON.parse(readFileSync(join(directory, 'jobs.json'), 'utf8'));
for (const { id, code } of jobs) {
  const script = join(directory, id + '.sculta');
  const output = join(directory, id + '.glb');
  writeFileSync(script, code);
  const argumentsForSculta = ['eval', '--strict', '--scene', '--out', output, script];
  const result = spawnSync(command, cli ? [cli, ...argumentsForSculta] : argumentsForSculta,
                           { encoding: 'utf8', windowsHide: true });
  if (result.status !== 0 || !existsSync(output)) {
    const reason = result.stderr?.trim() || result.stdout?.trim() || result.error?.message;
    throw new Error(id + ' · ' + (reason || 'Sculta did not produce the GLB.'));
  }
}
