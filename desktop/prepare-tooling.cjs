const fs=require('node:fs'),path=require('node:path'),{execFileSync}=require('node:child_process');
const target=path.join(__dirname,'tooling/npm');
fs.mkdirSync(target,{recursive:true});
const npmCli=process.env.npm_execpath;
if(!npmCli||!fs.existsSync(npmCli))throw Error('Ejecuta mediante npm run prepare:tooling');
const source=path.dirname(path.dirname(fs.realpathSync(npmCli)));
if(!fs.existsSync(path.join(source,'bin/npm-cli.js')))throw Error('Distribución npm no localizada');
fs.cpSync(source,target,{recursive:true});
console.log('Runtime npm preparado');
