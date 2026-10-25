export function clampPetPosition(position,viewport,pet={width:82,height:88}){
 const maxX=Math.max(8,viewport.width-pet.width-8),maxY=Math.max(8,viewport.height-pet.height-8);
 const x=Number.isFinite(position?.x)?position.x:maxX;
 const y=Number.isFinite(position?.y)?position.y:Math.max(8,maxY-120);
 return {x:Math.min(maxX,Math.max(8,x)),y:Math.min(maxY,Math.max(8,y))};
}
