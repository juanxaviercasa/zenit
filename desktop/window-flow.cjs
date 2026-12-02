// One primary conversation window. The local editor is an explicit optional tool.
function windowFlow({local,openConversation}){let primary=null;return {
 start(){primary=openConversation();local.hide();return primary},
 activate(){if(primary&&!primary.isDestroyed()){if(primary.isMinimized())primary.restore();primary.show();primary.focus()}else this.start()},
 showProject(){local.show();local.focus()},
 closePrimary(){local.close()}
};}
module.exports={windowFlow};
