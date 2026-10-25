// Only the authenticated agent adapter interprets explicit, declared tool envelopes.
export function normalizeAgentTools(result, tools = []) {
 const choice=result?.choices?.[0], message=choice?.message;
 if(choice?.finish_reason==='length' || !message || message.tool_calls?.length || typeof message.content!=='string')return result;
 const text=message.content.trim(), blocks=[...text.matchAll(/```json\s*([\s\S]*?)```/g)];
 if(blocks.length>20 || (blocks.length && text.replace(/```json\s*[\s\S]*?```/g,'').trim()))return result;
 const allowed=new Set(Array.isArray(tools)?tools.map(t=>t?.function?.name).filter(n=>typeof n==='string'):[]);
 let parsed;
 try{
  if(blocks.length)parsed=blocks.map(b=>JSON.parse(b[1]));
  else {
   parsed=[];let start=-1,depth=0,quoted=false,escaped=false;
   for(let i=0;i<text.length;i++){
    const c=text[i];
    if(start<0){if(/\s/.test(c))continue;if(c!=='{')return result;start=i;depth=1;continue;}
    if(quoted){if(escaped)escaped=false;else if(c==='\\')escaped=true;else if(c==='"')quoted=false;continue;}
    if(c==='"')quoted=true;else if(c==='{')depth++;else if(c==='}' && --depth===0){parsed.push(JSON.parse(text.slice(start,i+1)));start=-1;if(parsed.length>20)return result;}
   }
   if(start>=0 || !parsed.length)return result;
  }
 }catch{return result}
 if(parsed.some(c=>!c || typeof c.name!=='string' || !allowed.has(c.name) || !c.arguments || typeof c.arguments!=='object' || Array.isArray(c.arguments)))return result;
 message.tool_calls=parsed.map((c,i)=>({id:'call_'+crypto.randomUUID()+'_'+i,type:'function',function:{name:c.name,arguments:JSON.stringify(c.arguments)}}));
 message.content='';choice.finish_reason='tool_calls';return result;
}
