/** Reads a list two at a time, in order: the server refuses bursts of reads. */
export async function inTurn<T,R>(items:readonly T[],read:(item:T)=>Promise<R>):Promise<R[]>{
 const out:R[]=[];
 for(let at=0;at<items.length;at+=2)out.push(...await Promise.all(items.slice(at,at+2).map(read)));
 return out;
}
