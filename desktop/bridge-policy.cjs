const origin='https://jarvis.forjavia.site';
function trustedConversation(event,contents){try{return !!contents&&event.sender===contents&&event.senderFrame===contents.mainFrame&&new URL(event.senderFrame.url).origin===origin}catch{return false}}
function trustedLocal(event,contents,url){return !!contents&&event.sender===contents&&event.senderFrame===contents.mainFrame&&event.senderFrame.url===url}
module.exports={trustedConversation,trustedLocal};
