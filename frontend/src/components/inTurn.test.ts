import {expect,it} from 'vitest';
import {inTurn} from './inTurn';
it('keeps order, never runs more than two reads together, and passes a failure on',async()=>{
 let open=0,most=0;
 const read=async(n:number)=>{most=Math.max(most,++open);await new Promise(r=>setTimeout(r,1));open--;return n*2;};
 expect(await inTurn([1,2,3,4,5],read)).toEqual([2,4,6,8,10]);expect(most).toBe(2);expect(await inTurn([],read)).toEqual([]);
 await expect(inTurn([1],async()=>{throw new Error('gagal');})).rejects.toThrow('gagal');
});
