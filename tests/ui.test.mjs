import test from 'node:test';
import assert from 'node:assert/strict';
import {existsSync,readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';

test('React build produces a server-ready SPA bundle',()=>{
 execFileSync(process.execPath,['node_modules/vite/bin/vite.js','build','--config','web-react/vite.config.js'],{cwd:new URL('../',import.meta.url),stdio:'ignore'});
 const html=readFileSync(new URL('../react-dist/index.html',import.meta.url),'utf8');
 assert(html.includes('<div id="root"></div>'));
 assert.match(html,/\/react\/assets\/.+\.js/);
 assert.match(html,/\/react\/assets\/.+\.css/);
 assert(existsSync(new URL('../react-dist/index.html',import.meta.url)));
});
