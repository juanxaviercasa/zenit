function allowed(contents,permission,details,remote){try{return !!remote&&contents===remote&&permission==='media'&&new URL(details.requestingUrl).origin==='https://jarvis.forjavia.site'&&details.mediaTypes?.length===1&&details.mediaTypes[0]==='audio'}catch{return false}}
module.exports={allowed};
