// Only the authenticated agent adapter interprets explicit, declared tool envelopes.
export function normalizeAgentTools(result, tools = []) {
 const choice=result?.choices?.[0], message=choice?.message;
 if(!message || message.tool_calls?.length || typeof message.content!=='string')return result;
 const text=message.content.trim(), blocks=[...text.matchAll(/```json\s*([\s\S]*?)```/g)];
 if(!blocks.length || blocks.length>20 || text.replace(/```json\s*[\s\S]*?```/g,'').trim())return result;
 const allowed=new Set(Array.isArray(tools)?tools.map(t=>t?.function?.name).filter(n=>typeof n==='string'):[]);
 let parsed;
 try{parsed=blocks.map(b=>JSON.parse(b[1]));}catch{return result}
 if(parsed.some(c=>!c || typeof c.name!=='string' || !allowed.has(c.name) || !c.arguments || typeof c.arguments!=='object' || Array.isArray(c.arguments)))return result;
 message.tool_calls=parsed.map((c,i)=>({id:'call_'+crypto.randomUUID()+'_'+i,type:'function',function:{name:c.name,arguments:JSON.stringify(c.arguments)}}));
 message.content='';choice.finish_reason='tool_calls';return result;
}
