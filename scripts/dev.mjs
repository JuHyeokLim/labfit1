import {spawn,spawnSync} from 'node:child_process';
const startup=spawnSync('python3',['scripts/db.py','start'],{stdio:'inherit'});
if(startup.status!==0)process.exit(startup.status||1);
const api=spawn('python3',['-u','scripts/server.py'],{stdio:'inherit'});
const frontend=spawn(process.execPath,['node_modules/vite/bin/vite.js','--host','127.0.0.1'],{stdio:'inherit'});
let closing=false;
function stop(code=0){if(closing)return;closing=true;api.kill();frontend.kill();setTimeout(()=>process.exit(code),200);}
api.on('exit',code=>stop(code||0));frontend.on('exit',code=>stop(code||0));
process.on('SIGINT',()=>stop());process.on('SIGTERM',()=>stop());
